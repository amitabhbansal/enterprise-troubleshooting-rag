"""Run the real connector and orchestrator inside the test schema only."""
import json

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from rag.db.models import Category, Document, IngestionRun, RawDocument
from rag.exceptions import ConnectorResponseError
from rag.ingestion import orchestrator
from rag.db.repository import AUDIT_INSTANCE
from rag.exceptions import ConnectorHTTPError
from rag.servicenow import ServiceNowConnector
from tests.samples import category_tree, detail, listing_data


@pytest.fixture
def db(isolated_database):
    # A nested transaction makes each short-lived Session use its own savepoint.
    boundary = isolated_database.begin_nested()
    try:
        yield isolated_database
    finally:
        boundary.rollback()


def count(db, model):
    return db.scalar(select(func.count()).select_from(model))


def execute(db, scenario="success"):
    listing = listing_data()
    requested = []

    def handle(request):
        assert request.method == "GET"
        path = request.url.path
        params = request.url.params
        if path == "/api/now/sp/page":
            assert params["kb_category"] == orchestrator.ROOT_ID
            assert params["kb_id"] == orchestrator.KB_ID
            assert params["sysparm_portal"] == orchestrator.PORTAL_ID
            categories = [{"value": "unrelated"}]
            if scenario != "missing_root":
                categories.append(category_tree().model_dump())
            widget = {"widget": {"data": {"categories": categories}}}
            row = {"columns": [{"widgets": [{}, widget]}]}
            return httpx.Response(200, json={"result": {"containers": [{"rows": [row]}]}})
        if path == "/api/sn_km_api/knowledge/articles":
            offset = int(params["offset"])
            rows = listing["articles"][offset:offset + 30]
            if scenario == "empty" and offset == 30:
                rows = []
            meta = dict(listing["meta"], start=offset, end=offset + 30)
            if scenario == "count":
                meta["count"] = 112
                rows = rows[:112 - offset]
            return httpx.Response(200, json={"result": dict(meta=meta, articles=rows)})
        number = path.rsplit("/", 1)[1]
        requested.append(number)
        if number == "KB0098389":
            if scenario == "invalid":
                return httpx.Response(200, json={"result": {}})
            if isinstance(scenario, int):
                return httpx.Response(scenario)
        return httpx.Response(200, json=detail(number))

    with httpx.Client(base_url=AUDIT_INSTANCE, transport=httpx.MockTransport(handle)) as client:
        key = orchestrator.run_ingestion(db, ServiceNowConnector(client))
    expected = json.loads(orchestrator.ALLOWLIST.read_bytes())["article_numbers"]
    assert requested == expected and len(requested) == 16
    return key


def test_repeat_run(db):
    for _ in range(2):
        key = execute(db)
        with Session(db) as session:
            run = session.get_one(IngestionRun, key)
            assert run.status == "COMPLETED" and run.mode == "live"
            assert (run.discovered_count, run.selected_count, run.successful_count) == (113, 16, 16)
            assert run.failed_attempts == run.skipped_count == 0
    assert count(db, IngestionRun) == 2
    assert count(db, Category) == 3
    assert count(db, Document) == count(db, RawDocument) == 16


@pytest.mark.parametrize("scenario", ["invalid", 404])
def test_single_detail_failure(db, scenario):
    key = execute(db, scenario)
    with Session(db) as session:
        run = session.get_one(IngestionRun, key)
        assert run.status == "PARTIAL"
        assert run.failed_attempts == 1 and run.successful_count == 15
        assert run.details["outcomes"]["KB0098389"]["status"] == "FAILED"


@pytest.mark.parametrize("scenario", ["empty", "missing_root", "count", 403, 429, 503])
def test_fatal_source_failure(db, scenario):
    with pytest.raises(ConnectorHTTPError if isinstance(scenario, int) else ConnectorResponseError):
        execute(db, scenario)
    with Session(db) as session:
        run = session.scalars(select(IngestionRun)).one()
        assert run.status == "FAILED" and run.successful_count == 0
        if isinstance(scenario, str):
            assert run.discovered_count == 0 and count(db, Category) == 0
    assert count(db, Document) == count(db, RawDocument) == 0


def test_fatal_write_stops_after_first_commit(db, monkeypatch):
    original = orchestrator.save_article

    def fail_second(session, **kwargs):
        original(session, **kwargs)
        if kwargs["summary"].number == "KB0098347":
            raise OperationalError(None, None, RuntimeError("simulated database failure"))

    monkeypatch.setattr(orchestrator, "save_article", fail_second)
    with pytest.raises(OperationalError):
        execute(db)
    with Session(db) as session:
        run = session.scalars(select(IngestionRun)).one()
        assert run.status == "FAILED" and run.successful_count == 1
        assert run.details["failure"] == "ARTICLE_PROCESSING_FAILED"
    assert count(db, Document) == count(db, RawDocument) == 1
