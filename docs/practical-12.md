# Practical 12 — Local embeddings

30 December 2026 · 16 articles · 162 active chunks · 162 valid vectors · In-memory run

## Problem aur example

KB0098331 ke chunk 27 mein warning aur error code tha. Chunk 28 mein solution tha, lekin uske text mein code missing tha. Database mein tag hone se encoder ko woh automatically nahi dikhta. Isliye saved Markdown badle bina model ke liye alag input banaya.

```mermaid
flowchart TD
    A[Latest parsed version] --> B[Audit current chunk configuration]
    B --> C[Close DB session]
    C --> D[Build enriched text and hash]
    D --> E[Local Ollama batches]
    E --> F{Count and vectors valid?}
    F -->|Yes| G[Map chunk IDs in input order]
    F -->|No| H[Abort run and report counts]
```

## Evidence aur decision

Paanch candidates par “How do I resolve DgnV8_0215?” ke liye solution chunk ki rank 3 se 1 hui. Sirf title aur section se cosine 0.379 se 0.362 gaya. Missing code jodne se 0.530 mila. Symptom-only query mein rank 2 hi rahi. Isliye pehle batch ke liye `context_enriched` chuna. [Teen sawaalon ka comparison](project-interview-guide.md#13-how-did-you-decide-which-metadata-to-embed) poore corpus ki retrieval quality establish nahi karta.

[Input contract](../rag/processing/embedding_input.py) v1.0.0 ka synthetic example:

```text
title: Inconsistent Data | text: Section: Level
Error code: DgnV8_0215

Check the level.
```

Title missing ho toh `none`. Available category, section, missing codes aur question ko context mein jodte hain. Query experiment mein `task: search result | query: …` use hua. Structured metadata filtering future retrieval ka decision hai.

Chunk content hash original body verify karta hai. Embedding input hash exact formatted UTF-8 string ka SHA-256 hai. Section badalne par same body ka input hash badal sakta hai. Model badalne par input hash same reh sakta hai, isliye artifact identity alag check hoti hai.

## Model aur trade-offs

- Local Ollama, `embeddinggemma:latest`, BF16, 768 dimensions. [Runner](../rag/processing/embed_chunks.py) inference ke pehle aur baad digest `85462619ee721b466c5927d109d4cb765861907d5417b9109caebc4e614679f1` check karta hai. Smoke test par Ollama 0.40.3 tha.
- Chunk 28 ke 470 cl100k tokens enriched model input mein 522 bane. Separate vocabulary audit mein maximum 696/2048 tha. Runtime mein `truncate=false` rakha hai. Oversized request par run fail hota hai.
- Positional mapping ke liye Ollama ke order par dependency hai. IDs 242–244 ka batch individual vectors se compare kiya. Har highest match apni position par tha. Equal-length reordered outputs ko count check akela detect nahi karega.
- Har vector mein 768 finite values aur norm 1 se maximum 0.001 deviation allowed hai. Batch failure par partial dictionary return nahi hoti. Resume ya persistent cache abhi available nahi hai.

## Verification

| Run | Actual result |
|---|---|
| Full corpus, 30 Dec | 20 × 8 + 2 inputs, 21 embed requests, 162 valid, 0 rejected, 0 failed |
| Request aur validation time | 39.080 s, 4.15 chunks/s. DB read aur digest checks excluded |
| First batch | 0.993 s including 0.003 s reported load. Cold start establish nahi hua |
| Remaining 154 inputs | 38.087 s, 4.04 chunks/s |
| Float32 estimate | 162 × 768 × 4 = 497,664 bytes (486 KiB). Peak RAM aur DB overhead alag hain |
| Default pytest | 167 passed, 31 opt-in tests skipped |
| Isolated PostgreSQL storage suite | 8 passed, including old budget exclusion aur missing latest parse |
| Separate local smoke | Repeat cosine 1.000000000, oversized synthetic input HTTP 400 |

Repeat smoke mein cosine ≥ 0.99999 chahiye. Isse rounding ke chhote differences allow hote hain aur same local setup mein direction change pakad sakte hain. Ye threshold retrieval relevance ke liye nahi hai.

### Dobara kaise verify karein

Existing environment aur cached tokenizer use karein. Default tests mein live HTTP blocked hai. PostgreSQL tests ke liye development database aur temporary schema permissions chahiye. Smoke ke liye local model pehle se installed hona chahiye. Full run mein configured MVP ka read-only snapshot chahiye.

```sh
uv run --no-sync python -m pytest -q
RUN_POSTGRES_TESTS=1 uv run --no-sync python -m pytest -q tests/test_parsed_storage.py
uv run --no-sync python -m tests.smoke_embeddings
uv run --no-sync python -m rag.processing.embed_chunks
```

## Practical 13 handoff

Abhi koi vector persist nahi hua. Agle practical mein current selection dobara verify karke vectors regenerate karne honge. Chunk ID, input hash, strategy, template version aur compatible model configuration ke saath reuse aur uniqueness decide karni hai. Same dimensions se model compatibility prove nahi hoti. Storage, idempotent replay aur stale vector exclusion verify karna baaki hai. Batch size 8 aur retrieval quality ki broader evaluation open hai.
