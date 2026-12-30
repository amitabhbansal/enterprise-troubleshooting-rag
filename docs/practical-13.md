# Practical 13 · Vector storage aur exact search

**31 December 2026 · Phase 2 complete** · [Interview guide](project-interview-guide.md#7-vector-storage--practical-13) · [Phase 2 checkpoint](#phase-2-checkpoint)

**Problem** · Practical 12 mein 162 vectors ban gaye the. Process band hone par woh memory se release ho gaye. Agli baar kaise pata chale ki kaunsa vector reuse karna safe hai?

**Result** · Neon mein 162 active chunks ke 162 compatible vectors store hue. Unchanged replay par zero inference calls aur zero inserts hue. Ab sawal poochhne par ranked chunk previews milte hain. Answer generation baad ki phase mein aayegi.

## Ek solution ki journey

KB0098331 mein warning index 27 par thi aur solution 28 par. Solution ke text mein `DgnV8_0215` missing tha. Chunk metadata se code model ke input mein add kiya. Stored Markdown unchanged raha.

```mermaid
flowchart TD
    A[Raw JSON] --> B[Parsed Markdown]
    B --> C[Chunk 243 · index 28]
    C --> D[Enriched text with error code]
    D --> E{Compatible row exists?}
    E -->|Yes| F[Validate and reuse]
    E -->|No| G[Local EmbeddingGemma]
    G --> H[Recheck source and save vector]
    Q[User question] --> V[Local query vector]
    V --> R[Exact cosine ranking]
    F --> R
    H --> R
    R --> T[Top 5 chunk previews]
```

## Storage decision

PostgreSQL mein source aur chunk history pehle se thi. pgvector se foreign keys, transactions aur vector comparison ek hi database mein mile. Is size par alag vector service ka operational cost justify nahi hua. Ek chunk ki multiple embedding versions ho sakti hain, isliye alag table banaya.

```mermaid
erDiagram
    DOCUMENTS ||--o{ RAW_DOCUMENTS : versions
    RAW_DOCUMENTS ||--o{ PARSED_DOCUMENTS : parses
    PARSED_DOCUMENTS ||--o{ CHUNKS : splits
    CHUNKS ||--o{ CHUNK_EMBEDDINGS : encodes
    CHUNK_EMBEDDINGS {
        bigint chunk_id PK,FK
        varchar config_hash PK
        varchar input_hash PK
        jsonb config
        vector embedding
        timestamptz created_at
    }
```

[Table definition](../rag/db/models.py#L236) · [Migration](../migrations/versions/c0b943d57e13_chunk_embeddings.py) · [Version checks](../rag/db/embeddings.py)

| Chunk 243 ka example | Kya identify hota hai |
|---|---|
| `chunks.content_hash` → `375f907365…` | Original body |
| `input_hash` → `6112dcd2ca…` | Model ko bheja exact UTF-8 text |
| `config_hash` → `67a9818961…` | Sorted, compact JSON configuration ka SHA-256 |
| `embedding` | 768 float32 values. Unit norm tolerance 0.001 |

Printed hashes prefixes hain. Composite primary key mein chunk ID aur dono full embedding hashes use hote hain. Foreign key deletion restrict karti hai. Application rows overwrite nahi karti. Configuration JSON repeat hota hai, lekin har vector ka contract directly inspect kar sakte hain.

## Kab regenerate karna hai?

| Change | Action |
|---|---|
| Same chunk, same input, same configuration | Validate aur reuse |
| Sirf batch size, keep-alive ya excluded URL badla, ID same | Reuse |
| Included title, section, error code ya body se formatted input badla | New input hash par insert |
| Template version, strategy ya approved encoder configuration badli | New config hash, old row preserved |
| Naya chunk ID, body identical bhi ho | Apni independent row |
| New raw version ka parse ya embedding missing | Search roko. Old version par fallback mat karo |

[Encoder contract](../rag/db/embeddings.py#L15) mein model tag, artifact digest, bundled tokenizer, runtime version, BF16 precision, pooling, dimensions, normalization, options, truncation policy aur input strategy/version ka context hai. Tokenizer artifact ka hissa hai. Ollama 0.40.3 pin conservative hai. Version mismatch par pehle compatibility review karo.

Upgrade ke waqt same dimensions bhi compatible embedding space ki guarantee nahi deti. Naye model ke saath document aur query dono verify karo. Dimension badle toh fixed `vector(768)` ke liye naya storage design chahiye. Timestamp se latest row chunna unsafe hai.

## Write aur replay

[Manual persistence](../rag/processing/save_embeddings.py#L25) · `uv run python -m rag.processing.save_embeddings`

1. Read-only snapshot mein latest raw version, current parser aur chunk settings verify karo. Compatible vectors validate karo.
2. Transaction close karke sirf missing inputs ko local Ollama bhejo.
3. Short write transaction mein source tables par SHARE locks NOWAIT ke saath lo. Inputs badal gaye toh abort karo. Active writer hone par run fail ho sakta hai.
4. Composite key aur `ON CONFLICT DO NOTHING` duplicate rows rokte hain. Read-back mein values aur complete coverage verify karke commit karo. Conflicting output par rollback hota hai. Parallel runs mein duplicate inference phir bhi possible hai.

| Measured run | Generated | Inserted | Reused | Duration |
|---|---:|---:|---:|---:|
| First persistence | 162 | 162 | 0 | 16.008 s |
| Replay, HTTP blocked | 0 | 0 | 162 | 3.831 s |

**Extension lifecycle** · Neon PostgreSQL 18.7 par pgvector 0.8.7 dedicated `rag_vector` schema mein hai. Python pgvector 0.5.1 SQLAlchemy mapping handle karta hai. Fresh DB ke liye [one-time setup](../tests/README.md) pehle karo. Alembic `130b8ac6b4be` → `c0b943d57e13` table manage karta hai. Downgrade table aur uske vectors hata deta hai, shared extension preserve hoti hai. Downgrade sirf isolated schema mein test hua.

## Exact search

[Retriever](../rag/retrieval/retriever.py) → [Query embedding](../rag/retrieval/query_embedding.py) → [SQL ranking](../rag/retrieval/vector_search.py)

```sh
uv run python -m rag.retrieval "How do I resolve DgnV8_0215?" --top-k 5
```

LangChain Ollama wrapper question ko `task: search result | query: …` format mein encode karta hai. Adapter silent truncation rokta hai. Model verification cached initialization par hoti hai. Local model change karne par process restart aur configuration recheck karo.

PostgreSQL eligible vectors par cosine distance ascending sort karta hai. Equal distance par smaller chunk ID pehle. Similarity = 1 − distance. Ye answer ki probability nahi hai.

| Sawal | Warning 27 | Solution 28 | Guidance 29 |
|---|---:|---:|---:|
| How do I resolve DgnV8_0215? | #31 | #1 | #4 |
| Some levels cannot be found during synchronization. How can I resolve this? | #1 | #2 | #3 |

Pehli query par chunk 243 ki similarity 0.530431 thi. Doosre code ka result sirf 0.000062 peeche tha. DgnV8_0132 query mein expected KB0098314 Top 5 se bahar tha. Unrelated cake question ko bhi result mila. Chaar examples se search quality ka benchmark ya rejection threshold decide nahi kiya.

## Query plan aur indexing decision

Same Top 5 SQL ke teen read-only `EXPLAIN ANALYZE` runs mein execution 1.613, 1.431 aur 1.448 ms tha. Median **1.448 ms**.

```text
Seq Scan chunk_embeddings (162)
  → Nested Loop + chunks_pkey (162 lookups)
  → WindowAgg (coverage count)
  → top-N heapsort → Limit 5
```

Ek client run mein query embedding aur initialization 1.402 s, complete similarity search 3.073 s. Ranking SQL ka 211.504 ms client call search time mein included hai. Individual network aur audit costs isolate nahi hue.

**Decision** · Exact ranking rakhi. HNSW graph build mein extra memory lagti hai. IVFFlat ko representative clusters chahiye. Dono exact neighbours miss kar sakte hain. Current corpus par ANN index create nahi hua. Pehle per-query audit, input hashing aur connection cost profile karo. Larger corpus par same filters ke saath exact baseline se recall@K aur latency compare karo. Coverage count aur secondary sort ka query plan bhi inspect karo. [Interview examples](project-interview-guide.md#9-vector-indexing)

## Verification

- 31 Dec read-only audit mein 162/162 compatible rows, zero missing, duplicate, malformed aur historical vector rows. Raw, parsed aur chunk checksums unchanged. 486 KiB raw float32 estimate aur 856 KiB total PostgreSQL relation size, including 48 KiB indexes.
- Chaar questions × 162 vectors par independent Python calculation se maximum absolute distance difference 0.000000187 tha. Float32 rounding ke liye tolerance 0.000001 rakhi.
- Latest default run mein 176 passed, 35 opt-in skipped. Alag se 12 isolated PostgreSQL migration aur storage tests pass hue. Ye sabhi 35 opt-in tests ka rerun nahi tha.
- [Synthetic ranking test](../tests/test_parsed_storage.py#L229) mein outdated perfect matches exclude hue. Current distances 0.4 aur 1.0 correct order mein aaye. Missing coverage aur stale parse par search ruki. [Migration checks](../tests/test_embedding_migration.py) mein invalid dimensions, zero vector aur invalid FK reject hue.

## Phase 2 checkpoint

| Practical | Verified handoff |
|---|---|
| [10 · Parsing](practical-10.md) | 16 raw snapshots → 16 parsed documents. Parser 1.0.0 handles HTML aur structured Q&A. |
| [11 · Chunking](practical-11-quality.md) | 324 rows mein 162 active. Chunker 1.0.1, 512 cl100k tokens. 64 spacing errors fixed, 21 review notes remain. |
| [12 · Embeddings](practical-12.md) | Context-enriched template 1.0.0, EmbeddingGemma BF16, 768 dimensions. Largest measured input 696/2048 tokens. |
| 13 · Storage aur retrieval | 162 persisted vectors, unchanged replay verified, exact search available. No ANN index. |

**Agli phase ke liye** · Manual workflow abhi baseline hai. Future workers mein retry boundaries, concurrent runs, source changes aur incremental synchronization handle karne honge. Existing hashes, historical versions, snapshot checks aur idempotency preserve karo. Live dataset 16 articles tak hi rakho. Phase 3 implementation shuru nahi hui.
