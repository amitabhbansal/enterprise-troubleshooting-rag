# Tests

Run `uv run python -m pytest -q`. Tests build synthetic responses in memory and use HTTPX MockTransport. A guard blocks real ServiceNow HTTP calls during tests.

- Connector checks cover HTML, Question/Answer sections and failures.
- Discovery checks cover pagination, category paths and the exact 16-number selection from 113 synthetic summaries.
- [Parsing quality checks](test_parsing_quality.py) compare synthetic source HTML and Q&A sections with expected Markdown. Run just these checks with `uv run python -m pytest tests/test_parsing_quality.py -q`. They need no database, network or language model.
- Table, link, image and parsed document tests cover merged headers, fallback warnings, reference targets, attachment matching and snapshot provenance.
- PostgreSQL checks cover identity, JSONB, versioning, rollback, repeated ingestion and incomplete or failed runs.

Default tests stay offline. To include real PostgreSQL, use a dedicated dev
database with permission to create schemas and run
`RUN_POSTGRES_TESTS=1 uv run python -m pytest tests -q`. The opt-in suite
creates a random schema inside a transaction, restricts the local search path
to that schema and the shared extension-only schema `rag_vector`, applies
Alembic there and rolls back the entire test schema. Keep application
tables out of `rag_vector`. The fixture excludes `public` from name resolution.

On a fresh development database, a database owner provisions pgvector
once before applying migrations or running isolated database tests.

```sql
CREATE SCHEMA rag_vector;
CREATE EXTENSION vector WITH SCHEMA rag_vector;
```

If vector is already installed elsewhere, review that database's extension
placement first. Alembic only owns the application tables. The embedding
migration downgrade preserves the shared extension.
See [the persistence walkthrough](../docs/practical-08.md).
