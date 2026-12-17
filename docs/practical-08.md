# Practical 08 — ServiceNow se PostgreSQL tak

16 selected summaries mein se do ke paas poora detail JSON hai. Isi liye is practical mein 106 categories, 2 documents aur 2 snapshots save hue. Baaki 14 ke liye placeholder nahi banaya.

## Code kahan se padhna hai

1. [db_practice.py, lines 22–47](../rag/db_practice.py) mein `load_fixtures()` tree, listing aur allowlist read karta hai. `select_articles()` pehle poori shortlist check karta hai. Phir sirf KB0098389 aur KB0042644 ke liye `get_article()` call hota hai. HTTPX MockTransport saved JSON deta hai. Live ServiceNow access ki zarurat nahi hai.
2. [db_practice.py, lines 50–63](../rag/db_practice.py) mein input ready hone ke baad database transaction shuru hoti hai. [save_categories()](../rag/db/repository.py) tree walk karke paths aur parent IDs store karta hai.
3. [save_article(), line 51](../rag/db/repository.py) listing aur detail match karta hai. Document upsert se local ID milti hai. Latest snapshot compare karke zarurat par naya version insert hota hai. Repository commit nahi karti. Caller ka session block success par commit aur failure par rollback karta hai.
4. [db_practice.py, line 64](../rag/db_practice.py) nayi session se records read karke original input se compare karta hai. Isse database round trip verify hoti hai.

## Ek real article ki journey

| Input | Saved value | Destination |
|---|---|---|
| Listing number aur detail number | KB0098389 | documents.article_number |
| Listing ID ka kb_knowledge: prefix hatane par aur detail sys_id | 953ee66847f102909091861f536d43d5 | documents.external_id |
| Listing fields.kb_category.value | 013eeaac1bb58690f3fc5287624bcb77 | documents.category_id → categories.category_id |
| Category tree labels | Synchronizations KB → Synchronization Knowledge Base → Status Details → Failed to Access Data Source | categories.path aur raw_documents.category_path |
| Listing fields.sys_updated_on.value | 2024-04-29 11:21:09 | listing_metadata JSONB |
| Listing fields.sys_updated_on.display_value | 2024-04-29 04:21:09 | listing_metadata JSONB |
| Listing link | ?id=kb_article_view&sys_kb_id=953ee66847f102909091861f536d43d5 | documents.original_link |
| Complete decoded detail response | result ke andar HTML, attachments aur extra fields | raw_documents.raw_payload |

Timestamps ke timezone ki confirmation nahi hai. Dono representations strings mein rakhi hain. `fetched_at` mock fixture read ka UTC time hai. Original ServiceNow download ka time unknown hai. `stored_at` PostgreSQL transaction ka time hai.

Citation ko [verified portal](data-source-discovery.md) ke /community route aur matching listing link se resolve kiya hai. Unknown source ya unverified link par citation_url NULL rahega. HTML ke andar ka support link citation ka source nahi hai.

## Schema aur decisions

[SQLAlchemy tables](../rag/db/models.py) aur [Alembic revision](../migrations/versions/63befa9fdbc1_store_scoped_categories_documents_and_.py) dekho. Pydantic response models external data validate karte hain. ORM models database rows define karte hain.

- **categories** — Primary key (source_instance, kb_id, category_id). Parent foreign key same instance aur KB mein hi valid hai. Root ka parent_id NULL hai. Parent index se children lookup hota hai. Saari 106 categories rakhne se 16-article selection change hone par hierarchy available rahegi. Path PostgreSQL text array hai.
- **documents** — Generated local id primary key hai. (source_instance, kb_id, article_number) unique hai. (source_instance, external_id) bhi unique hai. Category lookup ke liye scoped foreign key aur index hai. Upsert latest listing metadata refresh karta hai. Same number ke saath different sys_id mile ya existing sys_id doosre number se aaye toh write reject hoti hai. Source versioning ke across permanent identity verify nahi hui hai. Record merge se pehle manual review chahiye.
- **raw_documents** — Primary key (document_id, version) duplicate version rokti hai aur latest lookup support karti hai. Document foreign key orphan snapshots rokta hai. Snapshot mein original decoded JSONB aur us waqt ki listing metadata aur path hain. JSONB object order, formatting aur exact HTTP bytes preserve nahi karta.
- **alembic_version** — Alembic ki internal migration tracking table hai.

### Hash aur version ka difference

Canonical JSON ke liye keys sort hoti hain, whitespace normalize hota hai aur array order preserve hota hai. UTF-8 bytes ka SHA-256 hash banta hai.

- payload_hash poore decoded detail JSON ko cover karta hai, including fields jo Pydantic ignore karta hai.
- content_hash validated article, attachments, embedded content, title, category ID aur path, workflow aur relative link cover karta hai. Listing score ya source timestamps akele change hone par latest metadata refresh hoti hai.
- Document upsert same record ke concurrent writers ko serialize karta hai. Latest snapshot ke dono hashes same hon toh wahi version return hota hai. Kisi bhi hash ke change par history mein next version insert hota hai. Sirf raw extra field change ho toh bhi source history bachegi. Hash globally unique nahi hai.

| Input | Document | Version |
|---|---|---|
| A pehli baar | same | 1 |
| A dobara | same | 1 |
| B update | same | 2 |
| A wapas | same | 3 |

## Verification

2026-12-16 ko development Neon par revision 63befa9fdbc1 apply hui. Alembic check mein schema drift nahi mila. Do runs ke baad 106 categories, 2 documents aur 2 snapshots mile. KB0098389 ka content string tha aur KB0042644 ka array. Original 58 tests ke saath 8 naye checks mila kar 66 passed. Integration tests random PostgreSQL schema aur outer rollback use karte hain.

### Read-only query

Neon SQL Editor mein is query se dono articles ka path aur version dekh sakte ho.

```sql
SELECT d.article_number, d.title, c.path, r.version,
       jsonb_typeof(r.raw_payload #> '{result,content}') AS content_type,
       left(r.content_hash, 12) AS hash_prefix
FROM documents AS d
JOIN categories AS c USING (source_instance, kb_id, category_id)
JOIN raw_documents AS r ON r.document_id = d.id
ORDER BY d.id, r.version;
```

### Local commands

Project root se sirf dedicated development database ke saath run karo. DATABASE_URL local .env mein rakho. Direct Neon URL aur TLS parameters preserve karo.

```bash
uv run alembic upgrade head
uv run alembic check
uv run python -m rag.db_practice
RUN_POSTGRES_TESTS=1 uv run python -m pytest tests -q
```

Fixture runner saved audit replay karta hai. Live ya newer data wale database par replay karna purana content nayi version bana sakta hai. Ye scheduled sync nahi hai.
