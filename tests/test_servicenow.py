"""Offline contract checks for the connector using the saved audit responses."""

from copy import deepcopy
from json import JSONDecodeError
import json
from pathlib import Path
from typing import Any, Callable

import httpx
from pydantic import ValidationError
import pytest

from rag.exceptions import (
    ConnectorApplicationError,
    ConnectorHTTPError,
    ConnectorResponseError,
    ConnectorTransportError,
)
from rag.models import ArticleFetchResult, ContentSection, KnowledgeArticle
from rag.servicenow import ServiceNowConnector


RAW_DIRECTORY = Path(__file__).resolve().parent.parent / "data" / "raw"
BASE_URL = "https://servicenow.test"
ARTICLE_NUMBER = "KB0098389"
ARTICLE_PATH = f"/api/sn_km_api/knowledge/articles/{ARTICLE_NUMBER}"


def load_saved_response(filename: str) -> dict[str, Any]:
    """Read fixtures only; tests never change or regenerate these files."""
    with (RAW_DIRECTORY / filename).open(encoding="utf-8") as file:
        return json.load(file)


def mock_client(
    handler: Callable[[httpx.Request], httpx.Response],
) -> httpx.Client:
    """The caller owns the client's lifetime, just as in the application."""
    return httpx.Client(
        base_url=BASE_URL,
        headers={"Accept": "application/json"},
        transport=httpx.MockTransport(handler),
        timeout=1.0,
    )


@pytest.mark.parametrize("article_number", ["KB0098389", "KB0042644"])
def test_success_preserves_raw_response_and_validates_content(
    article_number: str,
) -> None:
    payload = load_saved_response(f"{article_number}.json")
    original_payload = deepcopy(payload)
    requests: list[httpx.Request] = []

    def handle_request(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=payload)

    with mock_client(handle_request) as client:
        connector = ServiceNowConnector(client)
        result = connector.get_article(article_number)

        assert connector.client is client
        assert not client.is_closed

    assert len(requests) == 1
    assert requests[0].method == "GET"
    assert str(requests[0].url) == (
        f"{BASE_URL}/api/sn_km_api/knowledge/articles/{article_number}"
    )
    assert requests[0].headers["Accept"] == "application/json"
    assert isinstance(result, ArticleFetchResult)
    assert result.raw_response == original_payload
    assert payload == original_payload
    assert isinstance(result.article, KnowledgeArticle)
    assert result.article.number == article_number
    assert result.article.short_description == payload["result"]["short_description"]
    assert result.article.language == payload["result"]["language"]

    if article_number == "KB0098389":
        assert isinstance(result.article.content, str)
        assert result.article.content == payload["result"]["content"]
    else:
        assert isinstance(result.article.content, list)
        assert len(result.article.content) == 2
        for section, raw_section in zip(
            result.article.content, payload["result"]["content"], strict=True
        ):
            assert isinstance(section, ContentSection)
            assert section.label == raw_section["label"]
            assert section.content == raw_section["content"]
            assert section.column == raw_section["column"]
            assert section.type == raw_section["type"]


def test_constructor_does_not_send_requests_and_client_can_be_reused() -> None:
    payload = load_saved_response(f"{ARTICLE_NUMBER}.json")
    requests: list[httpx.Request] = []

    def handle_request(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=payload)

    with mock_client(handle_request) as client:
        connector = ServiceNowConnector(client)
        assert requests == []
        connector.get_article(ARTICLE_NUMBER)
        connector.get_article(ARTICLE_NUMBER)
        assert len(requests) == 2
        assert not client.is_closed


@pytest.mark.parametrize("status_code", [301, 404, 408, 429, 500, 503])
def test_http_failure_is_checked_before_decoding_and_preserves_cause(
    status_code: int,
) -> None:
    def handle_request(request: httpx.Request) -> httpx.Response:
        # Deliberately not JSON: status handling must take precedence.
        return httpx.Response(status_code, text="Not a JSON response")

    with mock_client(handle_request) as client:
        with pytest.raises(ConnectorHTTPError) as caught:
            ServiceNowConnector(client).get_article(ARTICLE_NUMBER)
        assert not client.is_closed

    cause = caught.value.__cause__
    assert isinstance(cause, httpx.HTTPStatusError)
    assert cause.response.status_code == status_code
    assert cause.request.url.path == ARTICLE_PATH
    assert str(status_code) in str(caught.value)


@pytest.mark.parametrize(
    "failure_type",
    [
        httpx.ConnectTimeout,
        httpx.ReadTimeout,
        httpx.WriteTimeout,
        httpx.PoolTimeout,
        httpx.ConnectError,
    ],
)
def test_transport_failure_preserves_original_exception(
    failure_type: type[httpx.RequestError],
) -> None:
    original_error: httpx.RequestError | None = None

    def handle_request(request: httpx.Request) -> httpx.Response:
        nonlocal original_error
        original_error = failure_type("Simulated transport failure", request=request)
        raise original_error

    with mock_client(handle_request) as client:
        with pytest.raises(ConnectorTransportError) as caught:
            ServiceNowConnector(client).get_article(ARTICLE_NUMBER)

    assert caught.value.__cause__ is original_error
    assert isinstance(caught.value.__cause__, failure_type)


@pytest.mark.parametrize(
    ("body", "cause_type"),
    [
        (b"<html>Not JSON</html>", JSONDecodeError),
        (b'{"result":', JSONDecodeError),
        (b"\xff", UnicodeDecodeError),
    ],
)
def test_invalid_json_or_encoding_is_a_response_error(
    body: bytes, cause_type: type[Exception]
) -> None:
    def handle_request(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=body)

    with mock_client(handle_request) as client:
        with pytest.raises(ConnectorResponseError) as caught:
            ServiceNowConnector(client).get_article(ARTICLE_NUMBER)

    assert isinstance(caught.value.__cause__, cause_type)


@pytest.mark.parametrize("payload", [[], None, "Unexpected string", 123])
def test_valid_json_must_be_an_object(payload: object) -> None:
    def handle_request(request: httpx.Request) -> httpx.Response:
        # json=None can mean an absent body in HTTP clients, so encode explicitly.
        return httpx.Response(200, content=json.dumps(payload).encode("utf-8"))

    with mock_client(handle_request) as client:
        with pytest.raises(ConnectorResponseError, match="Expected a JSON object"):
            ServiceNowConnector(client).get_article(ARTICLE_NUMBER)


def test_http_200_source_error_uses_the_saved_audit_payload() -> None:
    payload = load_saved_response("servicenow_not_found.json")

    def handle_request(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    with mock_client(handle_request) as client:
        with pytest.raises(ConnectorApplicationError) as caught:
            ServiceNowConnector(client).get_article(ARTICLE_NUMBER)

    assert payload["result"]["error_msg"] in str(caught.value)
    assert caught.value.__cause__ is None


@pytest.mark.parametrize("payload", [{}, {"result": None}, {"result": []}, {"result": {}}])
def test_invalid_wrapper_is_a_schema_error(payload: dict[str, Any]) -> None:
    def handle_request(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    with mock_client(handle_request) as client:
        with pytest.raises(ConnectorResponseError) as caught:
            ServiceNowConnector(client).get_article(ARTICLE_NUMBER)

    assert isinstance(caught.value.__cause__, ValidationError)


@pytest.mark.parametrize(
    "field", ["number", "sys_id", "short_description", "language", "content"]
)
def test_missing_required_field_retains_validation_details(field: str) -> None:
    payload = load_saved_response(f"{ARTICLE_NUMBER}.json")
    del payload["result"][field]

    def handle_request(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    with mock_client(handle_request) as client:
        with pytest.raises(ConnectorResponseError) as caught:
            ServiceNowConnector(client).get_article(ARTICLE_NUMBER)

    cause = caught.value.__cause__
    assert isinstance(cause, ValidationError)
    assert cause.errors()[0]["loc"] == ("result", field)


@pytest.mark.parametrize("invalid_content", [123, {"unexpected": "object"}])
def test_invalid_content_fails_both_union_options(invalid_content: object) -> None:
    payload = load_saved_response(f"{ARTICLE_NUMBER}.json")
    payload["result"]["content"] = invalid_content

    def handle_request(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    with mock_client(handle_request) as client:
        with pytest.raises(ConnectorResponseError) as caught:
            ServiceNowConnector(client).get_article(ARTICLE_NUMBER)

    cause = caught.value.__cause__
    assert isinstance(cause, ValidationError)
    assert cause.error_count() == 2


@pytest.mark.parametrize("field", ["label", "content", "column", "type"])
def test_structured_sections_are_validated(field: str) -> None:
    payload = load_saved_response("KB0042644.json")
    payload["result"]["content"][0][field] = 123

    def handle_request(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    with mock_client(handle_request) as client:
        with pytest.raises(ConnectorResponseError) as caught:
            ServiceNowConnector(client).get_article("KB0042644")

    assert isinstance(caught.value.__cause__, ValidationError)
