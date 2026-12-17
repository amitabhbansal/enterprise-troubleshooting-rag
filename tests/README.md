# Tests

Run `uv run python -m pytest -q`. Tests build synthetic responses in memory and use HTTPX MockTransport. A guard blocks real ServiceNow HTTP calls during tests.

- Connector checks cover HTML, Question/Answer sections and failures.
- Discovery checks cover pagination, category paths and the exact 16-number selection from 113 synthetic summaries.
- PostgreSQL checks cover identity, JSONB, versioning, rollback, repeated ingestion and incomplete or failed runs.

Default tests stay offline. To include real PostgreSQL, use a dedicated dev
database with permission to create schemas and run
`RUN_POSTGRES_TESTS=1 uv run python -m pytest tests -q`. The opt-in suite
creates a random schema inside a transaction, restricts the local search path
to it, applies Alembic there and rolls back the entire schema after testing.
See [the persistence walkthrough](../docs/practical-08.md).
