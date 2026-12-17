from datetime import UTC, datetime
from pathlib import Path

import httpx
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from rag.db.models import IngestionRun
from rag.db.repository import AUDIT_INSTANCE, save_article, save_categories
from rag.discovery import collect_category_paths, select_articles
from rag.exceptions import ConnectorApplicationError, ConnectorHTTPError, ConnectorResponseError
from rag.models import ArticleAllowlist, ArticleSummary
from rag.servicenow import ServiceNowConnector


ALLOWLIST = Path(__file__).resolve().parents[2] / "config/mvp_articles.json"
KB_ID = "1a4aaa6047f102909091861f536d431c"
ROOT_ID = "19a4ba64477502909091861f536d4379"
PORTAL_ID = "5b49418bdb4aa200b1f6f78eaf96195f"


def start_run(
    engine: Engine,
    source_instance: str,
    kb_id: str,
) -> int:

    with Session(engine) as session, session.begin():

        run = IngestionRun(
            source_instance=source_instance,
            kb_id=kb_id,
            mode="live",
        )

        session.add(run)
        session.flush()

        run_id = run.id

    return run_id


def discover_and_select_articles(
    engine: Engine,
    connector: ServiceNowConnector,
    run_id: int,
    kb_id: str,
    category_ids: list[str],
    allowlist: ArticleAllowlist,
    expected_count: int,
) -> list[ArticleSummary]:

    discovered_articles = []

    for article in connector.discover_articles(
        knowledge_base_id=kb_id,
        category_ids=category_ids,
        page_size=30,
    ):
        discovered_articles.append(article)

    if len(discovered_articles) != expected_count:
        raise ConnectorResponseError("Category and listing counts disagree.")

    selected_articles = select_articles(
        discovered_articles,
        allowlist,
    )

    selected_numbers = []

    for article in selected_articles:
        selected_numbers.append(article.number)

    with Session(engine) as session, session.begin():

        run = session.get(IngestionRun, run_id)

        if run is None:
            raise ValueError(f"Ingestion run {run_id} not found.")

        run.record_selection(
            discovered=len(discovered_articles),
            selected=selected_numbers,
        )

    return selected_articles


def process_article(
    engine: Engine,
    connector: ServiceNowConnector,
    run_id: int,
    summary: ArticleSummary,
    category_paths: dict[str, list[str]],
) -> None:

    fetched = connector.get_article(summary.number)

    fetched_at = datetime.now(UTC)

    with Session(engine) as session, session.begin():

        run = session.get(IngestionRun, run_id)

        if run is None:
            raise ValueError(f"Ingestion run {run_id} not found.")

        save_article(
            session,
            source=run.source_instance,
            kb_id=run.kb_id,
            summary=summary,
            fetched=fetched,
            fetched_at=fetched_at,
            paths=category_paths,
        )

        run.record_article(summary.number)


def finish_run(
    engine: Engine,
    run_id: int,
) -> None:

    with Session(engine) as session, session.begin():

        run = session.get(IngestionRun, run_id)

        if run is None:
            raise ValueError(f"Ingestion run {run_id} not found.")

        run.finish()


def run_ingestion(
    engine: Engine,
    connector: ServiceNowConnector,
    *,
    allowlist_path: Path = ALLOWLIST,
) -> int:
    """Discover the full branch, then fetch only the selected article bodies."""
    if str(connector.client.base_url).rstrip("/") != AUDIT_INSTANCE:
        raise ValueError("Expected the approved Bentley ServiceNow instance.")
    run_id = start_run(engine, AUDIT_INSTANCE, KB_ID)
    stage = "CONFIGURATION"
    try:
        allowlist = ArticleAllowlist.model_validate_json(allowlist_path.read_bytes())
        stage = "CATEGORY_DISCOVERY"
        root = connector.get_category_tree(
            portal_id=PORTAL_ID, knowledge_base_id=KB_ID, category_id=ROOT_ID
        )
        category_paths: dict[str, list[str]] = {}
        collect_category_paths(root, [], category_paths)

        stage = "ARTICLE_DISCOVERY"
        selected_articles = discover_and_select_articles(
            engine, connector, run_id, KB_ID, list(category_paths), allowlist, root.count
        )

        stage = "CATEGORY_PERSISTENCE"
        with Session(engine) as session, session.begin():
            save_categories(session, AUDIT_INSTANCE, KB_ID, root)

        stage = "ARTICLE_PROCESSING"
        for article in selected_articles:
            try:
                process_article(engine, connector, run_id, article, category_paths)
            except (ConnectorResponseError, ConnectorApplicationError, ConnectorHTTPError) as error:
                if isinstance(error, ConnectorHTTPError):
                    cause = error.__cause__
                    if not isinstance(cause, httpx.HTTPStatusError) or cause.response.status_code != 404:
                        raise
                with Session(engine) as session, session.begin():
                    run = session.get_one(IngestionRun, run_id)
                    run.record_article(article.number, error_code=type(error).__name__)

        stage = "FINALIZATION"
        finish_run(engine, run_id)
        return run_id

    except Exception as error:

        try:
            with Session(engine) as session, session.begin():

                run = session.get(IngestionRun, run_id)

                if run is not None and run.status == "RUNNING":
                    run.fail(f"{stage}_FAILED")

        except Exception:
            error.add_note(
                "Could not persist the ingestion failure status."
            )

        raise
