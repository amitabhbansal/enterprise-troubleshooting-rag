# ServiceNow connector tests

Run from the project root:

```bash
uv run python -m pytest tests -q
```

## Overview

The connector is given an HTTPX client using MockTransport. Instead of calling
ServiceNow, the transport returns an original saved article response or simulates
a failure. The test compares the result with the expected behavior.

Saved inputs are read from `data/raw/`:

- `KB0098389.json`: HTML-string content.
- `KB0042644.json`: structured Question/Answer sections.
- `servicenow_not_found.json`: original audit application-error response.

Invalid payloads are constructed in memory. Raw files are never modified.

## What is checked?

| Scenario | Expected behavior |
|---|---|
| Either saved article | Correct request path; raw response preserved; validated article returned |
| Connector construction | Stores the supplied client without sending a request |
| Repeated fetches | The same client stays usable; connector does not close it |
| Unsuccessful HTTP status | ConnectorHTTPError; original HTTP status remains in the cause |
| Timeout or connection failure | ConnectorTransportError; original exception remains in the cause |
| HTML, broken JSON or invalid encoding | ConnectorResponseError |
| Valid JSON that is not an object | ConnectorResponseError |
| HTTP 200 with error_msg | ConnectorApplicationError, not missing article-field errors |
| Missing wrapper/required fields | ConnectorResponseError with the original ValidationError |
| Invalid content or Q/A fields | Schema rejection with validation details preserved |

`conftest.py` blocks HTTPX's normal synchronous network transport, so a test
cannot accidentally fall back to a real HTTP request. Timeout tests deliberately
raise HTTPX timeout exceptions; they do not measure real network timing or prove
live server availability, connection pooling performance or rate-limit behavior.

An expected exception means a test passes. For example, simulated HTTP 404 must
produce ConnectorHTTPError; success here means the connector rejected the failure
correctly, not that HTTP 404 became a successful article.

## Discovery and selection

Run `uv run python -m rag.listing_practice` for the offline walkthrough.
The saved category tree and listing in `data/raw/` drive a simulated four-page
HTTPX response. Tests compare 113 unique records and the exact 16 selected
numbers with an independent baseline. If the agreed MVP changes, review both
`config/mvp_articles.json` and the expected set in `tests/test_discovery.py`.

Tests cover partial failures even after all requested articles have appeared.
They do not establish ordering stability on a changing live server.

## Practical 08

Default tests stay offline. To include real PostgreSQL, use a dedicated dev
database with permission to create schemas and run
`RUN_POSTGRES_TESTS=1 uv run python -m pytest tests -q`. The opt-in suite
creates a random schema inside a transaction, restricts the local search path
to it, applies Alembic there and rolls back the entire schema after testing.
See [the persistence walkthrough](../docs/practical-08.md).
