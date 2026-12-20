# Practical 10 — Raw snapshot se parsed document tak

[Examples](document-processing/servicenow-content-examples.md) · [Parser](../rag/processing/parser.py) · [Database model](../rag/db/models.py) · [Migration](../migrations/versions/3995adce3c7d_store_parsed_document_versions.py) · [Save logic](../rag/db/parsed.py)

## Kaunsi command kya karti hai?

- `uv run python -m rag.processing.parser` ek saved article ka memory preview dikhati hai.
- `uv run python -m rag.processing` configured instance, KB aur MVP list ke liye latest available raw versions padhti hai. Parsing read transaction ke baad hoti hai. Har article ka save apni transaction mein hota hai. Missing snapshot ya failure par command nonzero exit deti hai. Warnings ke saath valid document save ho sakta hai.
- Naye development database mein pehle Alembic migrations apply karo. Processing existing snapshots use karti hai. ServiceNow, local JSON files aur image downloads ki zarurat nahi hai.

## Geospatial Connector ka real example

21 December 2026 ko Neon development database se verify kiya gaya. Generated IDs doosre database mein alag ho sakte hain.

| Table | Example |
|---|---|
| categories | Synchronizations KB → Supported File Formats → Geospatial Connector |
| documents | Local ID 18, KB0098348, published, en |
| raw_documents | (18, 1) original JSON, us version ki listing aur category path |
| parsed_documents | ID 14, (18, 1, 1.0.0), Markdown 13,421 characters, 7 images, 7 attachments |
| ingestion_runs | Runs 1 aur 2 mein 113 discovered, 16 selected aur 16 successful. Ye ingestion ki history hai. |

`parsed_documents.id` ek output row ki primary key hai. Foreign key `(document_id, raw_version)` ko existing raw snapshot se match hona chahiye. Unique constraint `(document_id, raw_version, parser_version)` ek snapshot aur parser release ke liye sirf ek result allow karta hai.

| Event | Raw effect | Processing ke baad |
|---|---|---|
| Unchanged replay | Wahi version | Same key aur hash par UNCHANGED |
| Sirf listing timestamp change | Latest document metadata refresh | Wahi snapshot aur output |
| Detail payload ya relevant listing metadata change | Next raw version | New parsed row |
| Source A → B → A | Raw 1 → 2 → 3 | Har snapshot process hua toh teen historical rows |
| Parser rules change | Raw unchanged | PARSER_VERSION manually bump karke rerun par new row |
| Same key, different parsed hash | Raw unchanged | Failure, previous result safe |

Source comparison latest raw version ke dono hashes par hota hai. `parsed_hash` Markdown, metadata aur warnings ka SHA-256 hai. Generated IDs, version keys aur processing time hash mein include nahi hote. Hash unique nahi hai. Ek jaise outputs alag versions mein valid ho sakte hain. Latest-only command intermediate versions ka automatic backfill nahi karti. Same article number ka external ID badle toh ingestion manual identity review maangti hai.

## Verification

Migration `3995adce3c7d` apply hui. Alembic check clean tha. Pehli processing mein 16 inserted, doosri mein 16 unchanged. Dono mein missing 0 aur failed 0. Teen image warnings KB0098314 aur KB0098331 mein hain. Saari 16 saved rows ka Markdown, metadata, warnings, hash aur snapshot keys fresh parser output se match hue. Raw data unchanged raha.

21 December 2026 ko [15 parsing quality checks](../tests/test_parsing_quality.py) pass hue. Inmein exact error codes aur filenames, heading detection, ordered aur nested lists, code indentation, whitespace, Q&A order, link targets aur image references verify kiye. Ye synthetic examples bina live API ya model ke run hote hain.

Offline suite mein 122 passed, 27 PostgreSQL tests skipped. PostgreSQL enable karke complete suite mein 149 passed, 0 skipped (97.41 seconds). Is total mein 15 parsing checks included hain. Database tests temporary schema aur rollback use karte hain.

### Read-only inspection

```sql
SELECT d.article_number, d.id AS document_id, r.version AS raw_version,
       p.id AS parsed_id, p.parser_version, length(p.markdown_content) AS characters,
       p.document_metadata -> 'category_path' AS snapshot_path,
       p.warnings, p.processed_at
FROM documents d
JOIN raw_documents r ON r.document_id = d.id
LEFT JOIN parsed_documents p
  ON p.document_id = r.document_id AND p.raw_version = r.version
WHERE d.article_number = 'KB0098348'
ORDER BY r.version, p.processed_at;
```
