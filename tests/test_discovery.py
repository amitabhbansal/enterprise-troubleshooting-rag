import json
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError

from rag.discovery import collect_category_paths, select_articles
from rag.exceptions import (
    ConnectorApplicationError,
    ConnectorHTTPError,
    ConnectorResponseError,
)
from rag.models import ArticleAllowlist, CategoryNode
from rag.servicenow import ServiceNowConnector

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
# Independent baseline for the agreed MVP, separate from runtime configuration.
EXPECTED = {
    "KB0098389", "KB0098347", "KB0098413", "KB0098400", "KB0098387",
    "KB0042644", "KB0098314", "KB0098331", "KB0049026", "KB0098356",
    "KB0098352", "KB0098312", "KB0098377", "KB0098348", "KB0098393",
    "KB0098343",
}


@pytest.fixture
def listing():
    return json.loads((RAW / "rag-scope-fields.json").read_bytes())["result"]


@pytest.fixture
def paths():
    tree = CategoryNode.model_validate_json((RAW / "rag-tree.json").read_bytes())
    result = {}
    collect_category_paths(tree, [], result)
    return result


def test_full_discovery_and_exact_selection(listing, paths):
    assert len(paths) == 106
    assert paths["013eeaac1bb58690f3fc5287624bcb77"] == [
        "Synchronizations KB", "Synchronization Knowledge Base",
        "Status Details", "Failed to Access Data Source",
    ]
    calls = []
    meta = listing["meta"]

    def handler(request):
        assert request.method == "GET"
        assert request.url.path == "/api/sn_km_api/knowledge/articles"
        params = request.url.params
        for key in ("kb", "filter", "fields"):
            assert params[key] == meta[key]
        assert params["limit"] == "30"
        offset = int(params["offset"])
        rows = listing["articles"][offset:offset + 30]
        calls.append((offset, len(rows)))
        page = {"meta": dict(meta, start=offset, end=offset + 30), "articles": rows}
        return httpx.Response(200, json={"result": page})

    with httpx.Client(transport=httpx.MockTransport(handler), base_url="https://test") as client:
        stream = ServiceNowConnector(client).discover_articles(
            knowledge_base_id=meta["kb"], category_ids=list(paths), page_size=30
        )
        assert calls == []
        first = next(stream)
        assert calls == [(0, 30)]
        articles = [first, *stream]

    assert calls == [(0, 30), (30, 30), (60, 30), (90, 23)]
    assert len(articles) == len({a.id for a in articles}) == 113
    assert [a.id for a in articles] == [a["id"] for a in listing["articles"]]
    config = ArticleAllowlist.model_validate_json((ROOT / "config/mvp_articles.json").read_bytes())
    selected = select_articles(articles, config)
    assert len(selected) == 16
    assert {a.number for a in selected} == EXPECTED
    assert [a.number for a in selected] == config.article_numbers
    with pytest.raises(ConnectorResponseError, match="Missing articles"):
        select_articles(selected[:-1], config)


@pytest.mark.parametrize("values", [
    [], ["KB0098389", "KB0098389"], ["KB123"], [1], ["XYZ0098389"], ["KB0098389 "],
])
def test_invalid_allowlist(values):
    with pytest.raises(ValidationError):
        ArticleAllowlist(article_numbers=values)


def test_duplicate_category():
    tree = CategoryNode.model_validate_json((RAW / "rag-tree.json").read_bytes())
    tree.subcategories.append(tree.subcategories[0])
    with pytest.raises(ConnectorResponseError, match="Duplicate category"):
        collect_category_paths(tree, [], {})


@pytest.mark.parametrize("scenario, error", [
    ("repeated", ConnectorResponseError),
    ("duplicate_number", ConnectorResponseError),
    ("empty", ConnectorResponseError),
    ("count_change", ConnectorResponseError),
    ("wrong_offset", ConnectorResponseError),
    ("invalid_schema", ConnectorResponseError),
    ("wrong_category", ConnectorResponseError),
    ("missing_fields", ConnectorResponseError),
    ("wrong_filter", ConnectorResponseError),
    ("too_many", ConnectorResponseError),
    ("http", ConnectorHTTPError),
    ("application", ConnectorApplicationError),
    ("status", ConnectorApplicationError),
])
def test_bad_second_page_cannot_complete_selection(listing, paths, scenario, error):
    rows = listing["articles"]
    config = ArticleAllowlist(article_numbers=[rows[0]["number"]])

    def handler(request):
        offset = int(request.url.params["offset"])
        meta = dict(listing["meta"], start=offset, end=offset + 1, count=2)
        page = [rows[offset]]
        if offset == 1:
            if scenario == "repeated":
                page = [rows[0]]
            elif scenario == "duplicate_number":
                page = [dict(rows[0], id=rows[1]["id"])]
            elif scenario == "empty":
                page = []
            elif scenario == "count_change":
                meta["count"] = 3
            elif scenario == "wrong_offset":
                meta["start"] = 0
            elif scenario == "invalid_schema":
                meta["count"] = 2.5
            elif scenario == "wrong_category":
                page[0]["fields"]["kb_category"]["value"] = "outside"
            elif scenario == "missing_fields":
                page[0].pop("fields")
            elif scenario == "wrong_filter":
                meta["filter"] = ""
            elif scenario == "too_many":
                page.append(rows[2])
            elif scenario == "http":
                return httpx.Response(503)
            elif scenario == "application":
                return httpx.Response(200, json={"result": {"error_msg": "Failed"}})
            elif scenario == "status":
                meta["status"] = {"code": 500}
        return httpx.Response(200, json={"result": {"meta": meta, "articles": page}})

    with httpx.Client(transport=httpx.MockTransport(handler), base_url="https://test") as client:
        stream = ServiceNowConnector(client).discover_articles(
            knowledge_base_id=listing["meta"]["kb"], category_ids=list(paths), page_size=1
        )
        with pytest.raises(error):
            select_articles(stream, config)
