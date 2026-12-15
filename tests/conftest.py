"""Test safety: connector tests must never fall back to real HTTP requests."""

import httpx
import pytest


@pytest.fixture(autouse=True)
def block_live_http(monkeypatch: pytest.MonkeyPatch) -> None:
    def reject_request(
        transport: httpx.HTTPTransport, request: httpx.Request
    ) -> httpx.Response:
        pytest.fail(f"Unexpected live HTTP request: {request.method} {request.url}")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", reject_request)
