# Enterprise Troubleshooting RAG Assistant | Planning chat handoff

Mera purana planning chat ab accessible nahi hai. Is message ko mere project ka starting context maano. Mujhe previous work repeat nahi karna. **Practicals 01–11 complete hain. Ab Phase 2 mein Practical 12 — Embeddings ki planning karni hai.**

## 1. Tumhara role aur Codex ka role

Tum mere AI engineering mentor, curriculum planner aur architecture reviewer ho. Main is ChatGPT chat mein planning, concepts, decisions, trade-offs, interview preparation aur progress tracking rakhunga. Local implementation ke liye alag Codex chat hai.

- **Planning chat mein** mere saath decide karo ki next practical mein kya seekhna hai, kyun, scope kya hai, kaunse risks hain aur success ko kaise measure karenge. Phir ek self-contained, copy-paste-ready **Codex prompt** do. Default mein yahan implementation code ya terminal commands mat do.
- **Codex mein** main woh prompt paste karunga. Codex local files inspect karega, step by step samjhayega, meri implementation review karega aur jo task main specifically delegate karunga use execute karega. SQL queries aur database inspection main usually Codex ko delegate karta hoon. Testing bhi main aksar usse implement karwata hoon.
- **Wapas is chat mein** main Codex ke actual outputs, doubts aur findings launga. Unhe acceptance criteria se match karo. Batao kya complete hai, kya pending hai aur kya deliberately defer karna chahiye. Bina evidence ke step ko passed mat bolna.
- Har practical ke end par ek short checkpoint do jo main future chat mein carry kar sakun. Usmein completed work, measured results, decisions with reasons, open issues aur next step ho. Roadmap mein changes suggest kar sakte ho, lekin bina discussion ke direction change mat karna.

## 2. Mera background aur learning style

Project start par mere paas ~2.4 years ka experience tha, mainly C#, .NET, React aur TypeScript. Python basics aate hain aur LangChain, LangGraph, MCP aur LLM applications ki basic familiarity hai. Target roles AI Engineer aur Forward Deployed Engineer (FDE) hain.

Mujhe project khud samajhkar build karna hai. Interview mein explain kar paun ki problem kya thi, maine kya observe kiya, kaunsi approach choose ki, kaunsa alternative defer kiya, aur kaise verify kiya.

- Mujhse hamesha **Roman Hinglish** mein baat karo. Devanagari mat use karo. Technical names English mein rakho. Codex ke liye ready-to-paste practical brief English mein likh sakte ho, jaise neeche examples mein hai. Us brief mein bhi teaching language Roman Hinglish specify karo.
- Pehle 2–3 lines mein gist do. Phir ek real example ko input → transformation → output tak follow karo. Jab koi object ya function pehli baar aaye, batao woh bana kahan, usko mila kya aur return kya hua. Existing aur proposed behaviour clearly separate rakho.
- Table, tiny JSON example, before/after aur simple Mermaid flowchart use karo jab understanding improve ho. Har baar poora project dobara mat samjhao. Ek time par ek small learning step. Mujhe unnecessary coding assignments mat do.
- C#/.NET analogies helpful hain, jaise SQLAlchemy Session aur EF Core DbContext. Teaching snippets mein explicit loops prefer karo. Python syntax tab explain karo jab concept samajhne ke liye zaroori ho.
- Har suggestion par agree mat karo. Assumptions challenge karo, alternatives same criteria par compare karo. Production-oriented rehna hai, lekin bina measured benefit ke complexity add nahi karni.
- Codex ko bolo accessible code khud inspect kare. File path aur current line numbers de, snippets ki indentation correct rakhe. Default mein main code likhta aur commands chalata hoon. Specific delegation sirf us task tak hai. Output review ke baad next step par jaana hai.

## 3. Product, repository aur current state

GitHub repo — https://github.com/amitabhbansal/enterprise-troubleshooting-rag

Local project folder ka naam RAG hai. Ye independent learning aur portfolio prototype hai, Bentley mein dekhi ek real troubleshooting problem se inspired hai. Isko Bentley ka deployed product ya official company system mat represent karna.

User natural language mein technical problem ya exact error code dega, jaise “How do I resolve DgnV8_0215?” Goal hai relevant evidence retrieve karna aur grounded troubleshooting answer dena, with citations, category path aur original article link. Abhi data ingestion, processing aur chunk evaluation tak ka system bana hai. Search aur answer generation future work hain.

**26 December 2026 ke handoff par** Practical 11 ka work local workspace mein verified tha. Kai files uncommitted/untracked thi. GitHub se har local change visible assume mat karna. Agent.md ka purana progress paragraph bhi Practical 10 par ruk sakta hai. Access ho toh repo review karo aur reviewed branch/commit batao. Agar access nahi hai toh honestly bolo. Mere pasted results ko reported evidence bolo. Missing evidence ke liye minimum relevant file ya output maango. Secrets, .env, real database URL, credentials ya private article dumps kabhi mat maangna.

### Project map jo Codex ko inspect karna chahiye

| Path | Role |
|---|---|
| Agent.md, pyproject.toml, uv.lock | Working rules, dependencies aur versions |
| config/mvp_articles.json | Exact allowlist, source of truth |
| rag/models.py, rag/settings.py, rag/exceptions.py | Pydantic source contracts, secure settings, connector errors |
| rag/servicenow.py, rag/discovery.py | ServiceNow connector, pagination, category paths aur selection |
| rag/ingestion/orchestrator.py | Manual ingestion run aur failure tracking |
| rag/db/models.py, session.py, repository.py, parsed.py, chunks.py | SQLAlchemy models, transactions, versioned persistence |
| migrations/versions/ | Alembic schema history |
| rag/processing/parser.py, models.py, links.py, images.py | Canonical Markdown, source references aur provenance |
| rag/processing/chunking.py, save_chunks.py, evaluate_chunks.py | Splitting, enrichment, PostgreSQL writes, read-only audit |
| tests/ | pytest, synthetic HTTPX MockTransport aur isolated PostgreSQL tests |
| docs/data-source-discovery.md, docs/servicenow-response-models.md | Source audit aur API mapping |
| docs/practical-08.md, docs/practical-09.md, docs/practical-10.md | Database, ingestion aur parsing decisions |
| docs/practical-11-quality.md, docs/project-interview-guide.md | Quality reports, real examples aur interview decisions |

## 4. Practicals 01–11 ka learning journey

Ye table historical work ka summary hai. Early practical titles descriptive hain. Original Practical 10 aur 11 prompts neeche separately diye hain.

| Practical | Kya solve kiya aur kya seekha |
|---|---|
| 01 | ServiceNow KB audit, category structure, raw JSON vs HTML vs metadata, representative MVP selection. |
| 02 | Python 3.12, uv, virtual environment, pyproject.toml, lockfile aur GitHub setup. Existing system Python ko disturb nahi kiya. |
| 03 | Saved JSON read karna, dict/list access, nested HTML aur BeautifulSoup exploration. Ye initial learning exercises the. |
| 04 | Pydantic ko Employee example se samjha. Strict validation, coercion, nested ArticleResponse → KnowledgeArticle, content as HTML string or list of ContentSection. Missing/invalid fields aur error_msg separately handle kiye. |
| 05 | HTTPX GET, Response vs decoded JSON, status codes, timeouts, network errors, malformed JSON, Client pooling, MockTransport aur HTTP 200 ke andar source errors. |
| 06 | Reusable ServiceNowConnector, injected HTTPX client, settings, custom exceptions, ArticleFetchResult mein raw_response aur validated article saath preserve kiye. |
| 07 | Category tree, descendants, listing vs detail API, offset pagination, generators, duplicate/incomplete discovery checks, configurable MVP allowlist. |
| 08 | Neon PostgreSQL, SQLAlchemy 2.x, Psycopg 3, Alembic, categories, documents aur versioned raw_documents. Hashes, upserts, transactions aur isolated integration tests. |
| 09 | Manual ingestion orchestrator. Run tracking, per-article persistence, failure handling, replay aur counts. Initial offline plan se approved live 16-article ingestion par move kiya. |
| 10 | HTML aur Q&A se canonical Markdown, references, complex tables, provenance, parsing warnings, versioned parsed_documents aur deterministic checks. |
| 11 | Profiling, tokens, splitting baselines, structure-aware chunking, metadata, hashing, versioning, chunks persistence, deterministic quality evaluation aur Unicode fix. Complete with documented review items. |

## 5. Actual data flow aur decisions

**Source scope** — Bentley ServiceNow → Digital Twins → Synchronizations KB. Audit mein 106 category nodes aur 113 article summaries mile. Ye historical counts hain. Har run mein actual numbers verify karo. Sirf 16 selected articles ke details allowed hain. Explicit instruction ke bina dataset expand mat karo.

MVP numbers — KB0098389, KB0098347, KB0098413, KB0098400, KB0098387, KB0042644, KB0098314, KB0098331, KB0049026, KB0098356, KB0098352, KB0098312, KB0098377, KB0098348, KB0098393, KB0098343.

### Ingestion ka actual flow

1. Manual run start hota hai. ingestion_runs mein RUNNING record banta hai.
2. get_category_tree() root aur descendants deta hai. Category filter descendants automatically include nahi karta, isliye IDs aur full paths collect kiye.
3. list_articles() ek page laata hai. discover_articles() offset-based pagination se summaries deta hai. Selection se pehle discovery completeness verify karte hain.
4. select_articles() exact allowlist lagata hai. get_article(number) selected articles ka detail laata hai. Example KB0098389 mein HTML string hai, KB0042644 mein Question/Answer list. Audited 16 mein 15 HTML aur 1 structured Q&A tha.
5. Article number aur listing ke normalized kb_knowledge: ID ko detail sys_id se match karte hain. Source timestamps ki timezone invent nahi karte. Article ke andar support link ko citation nahi banate.
6. Data memory se PostgreSQL jaata hai. Runtime local raw/processed JSON files par depend nahi karta. Synthetic API responses automated tests ke liye hain. Incomplete discovery ko success nahi bolte. Run COMPLETED, PARTIAL ya FAILED ho sakta hai. Verified run mein 113 discovered, 16 selected, 16 successful aur 0 failed the.

Live access MVP ingestion ke liye user ne confirm kiya tha. Iska matlab har practical mein live calls karna nahi hai. Processing aur embeddings ke liye saved database data use karo. Kisi hosted AI provider ko article text bhejne se pehle data-sharing permission, privacy aur cost separately confirm karo.

### PostgreSQL mein data ka relation

    categories → documents → raw_documents → parsed_documents → chunks
    ingestion_runs alag se run history aur success/failure counts rakhta hai.

- categories full paths aur parent relationships rakhta hai. documents stable local identity aur latest metadata rakhta hai. Source instance, KB aur article identity ko scope karte hain. Har future ServiceNow version mein sys_id stable hone ki guarantee assume nahi karte.
- raw_documents ka key (document_id, version) hai. Original decoded JSONB, relevant listing metadata, category path aur hashes preserve hote hain. Pydantic dump original payload ka replacement nahi hai. Unchanged replay naya version nahi banata. A → B → A valid version history hai.
- parsed_documents ka unique key (document_id, raw_version, parser_version) hai. Snapshot se exact relationship rakha hai. BeautifulSoup aur markdownify se Markdown, headings, lists, code identifiers, Q&A labels, links, images aur attachment references preserve kiye. Missing table headers ke liye first-row fallback aur rowspan/colspan expansion kiya. Image download ya OCR nahi kiya.
- chunks ka unique key (parsed_document_id, chunker_version, chunk_size, encoding_name, chunk_index) hai. Text, SHA-256 content_hash, token_count, chunk_metadata JSONB aur created_at save hote hain. Same key par exact replay skip hota hai. Changed output ko silently overwrite nahi karte.
- Processing manually triggered hai. Ingestion aur parsing mein independent document transactions hain. Current small MVP chunk batch write ek transaction mein hota hai. Chunk generation write transaction se pehle hoti hai.

## 6. Practical 11 ka important checkpoint

- Python 3.12 + uv, LangChain text splitters, tiktoken cl100k_base. 512-token budget, recursive fallback mein 0 overlap. Ye counts planning proxy hain. Future embedding model ya Llama tokenizer ke exact counts assume mat karo.
- chunk_article() mein short article intact rehta hai. Bade article ko H1/H2 sections, phir relevant error-code groups mein organize karte hain. Long group ke liye recursive splitting, tables ke liye row-aware splitting with repeated headers aur long answer chunks mein question context preserve karte hain.
- enrich_chunks() existing heading, code aur question labels preserve karta hai. Article identity, title, category, language, citation, raw/parser versions, zero-based index, token count, chunker version aur text hash attach karta hai.
- save_chunks() full ordered batch compare karta hai. evaluate_chunks.py PostgreSQL se original Markdown aur saved chunks independently compare karta hai. Checks mein body, word boundaries, heading/code association, Q&A, tables, budget, metadata, hashes, duplicates aur small chunks hain.
- **Measured v1.0.0 → v1.0.1** — 7 chunks mein 64 missing word boundaries thi. Markdown splitter ne narrow non-breaking spaces hata di thi. “Reports DgnV8_0200 as” judkar “ReportsDgnV8_0200as” hua. Hash splitting ke baad bana tha, isliye hash alone se issue pakda nahi gaya. Markdown splitting se pehle U+202F aur U+00A0 ko normal spaces banaya. Missing boundaries 64 → 0. 155 chunks ka text same raha, 7 ka badla.
- **Current baseline** — Parser 1.0.0, chunker 1.0.1. Har version mein 162 chunks, dono mila kar 324 historical rows. Next practical mein correct source, KB, latest raw version, current parser aur exact chunking configuration se **sirf 162 active chunks** select karne hain. Table ka unfiltered SELECT use mat karna. Handoff ke baad current counts reverify karna.
- 16 articles, token range 13–512, median 267.5. 73 unique troubleshooting heading codes, 81 tagged chunks. 10 tables se 15 table parts, 163/163 rows preserved. One real 170-token Q&A intact. Repeat run par 0 inserts, 162 unchanged. Last reported test run mein 142 passed aur 30 DB tests skipped the. Real PostgreSQL audit aur replay separately run hue.
- **Quality status REVIEW** — 11 chunks under 50 tokens, 1 same-text pair in different sections, 5 codes ki solution heading doosre chunk mein, 3 empty H2 labels aur 1 standalone heading missing from metadata. Inko document karke Practical 11 close kiya hai.
- **Decision** — Aggressive merging defer ki. Chhota chunk automatically defective nahi hai. KB0098331 mein DgnV8_0215 warning index 27, solution heading 28 aur further guidance 29 par hai. Top-K consecutive chunks ki guarantee nahi deta. Pehle retrieval benchmark banao, phir decide karo ki metadata filtering, neighbour expansion ya parent-child retrieval useful hai. Abhi automatic merging, dedup deletion aur query-time expansion mat implement karna.

## 7. Agreed long-term roadmap

| Phase | Practicals | Scope |
|---|---|---|
| 1 | 01–09 | Basic ingestion — complete |
| 2 | 10–13 | Document processing and vector indexing — 10 aur 11 complete, 12 Embeddings next, 13 pgvector indexing proposed |
| 3 | 14–18 | Celery, Redis, workers, incremental synchronization, retries aur reliability |
| 4 | 19–25 | Advanced retrieval, dense + sparse/BM25, exact codes, hybrid search, RRF, metadata filtering, query transformation, reranking |
| 5 | 26–29 | Grounded LLM generation, citations, context engineering, streaming |
| 6 | 30–32 | FastAPI, React, TypeScript, Vite, admin dashboard |
| 7 | 33–36 | RAG evaluations and benchmarking |
| 8 | 37–39 | LangGraph, adaptive RAG, human-in-the-loop |
| 9 | 40–43 | Security, caching, observability, production testing |
| 10 | 44–47 | Docker, CI/CD, deployment, portfolio preparation |

Phase ranges agreed hain. Jahan individual practical title finalize nahi hua, usko proposal label karo. Saare 47 practicals ka detailed syllabus abhi generate mat karna.

## 8. Engineering aur evaluation rules

- Existing modular monolith preserve karo. Established libraries prefer karo. Free/local options ko priority do. Naye framework, abstraction ya service ko concrete problem se justify karo. Credentials kabhi print/commit nahi karne.
- Relevant tests, negative cases, repeat runs, rollback, versioning aur observability practical ke scope ke hisaab se include karo. Real PostgreSQL-specific tests isolated schema mein. Live HTTP mock karo. Shared ya production database par destructive testing nahi.
- Deterministic checks abhi se build karte hain. Later retriever aur generator separately evaluate karenge, phir actual retrieved context ke saath pipeline aur RAG triad. Application-level correctness, completeness, citation accuracy, safety, cost aur latency dekhenge.
- DeepEval preferred hai. RAGAS purana plan tha. Langfuse observability planned hai. Ollama/local models where feasible, Gemini ya other hosted options permission aur cost ke baad. Embedding aur generation models abhi final maan kar mat chalna.
- Har major decision ke liye docs/project-interview-guide.md mein short problem → evidence → decision → trade-off → verification update plan karo. Examples aur diagrams meaningful rakho. Prototype ke results ko production scale ke claims mein convert mat karo.

## 9. Har naye practical ke liye prompt format

Mere purane mentor ke briefs do tarah ke the. Pehla detailed engineering specification tha, jaise Practical 10. Doosra complete scope dikhakar sirf first sub-step allow karta tha, jaise Practical 11. Topic ke according choose karo.

Mujhe pehle short Roman Hinglish overview do. Phir ek single English code block mein copy-paste-ready Codex prompt do. Usmein ye sections rakho:

1. Practical number, title, phase, current verified state aur repo link.
2. Objective, problem statement aur expected input/output ka small example.
3. Existing files to inspect, implementation to preserve, known measurements to verify.
4. Ordered substeps 12.1, 12.2, etc. Har step ka purpose, learning outcome, decision aur expected evidence.
5. Architecture choices, test plan, safety/privacy/cost constraints aur explicitly out-of-scope work.
6. Mentoring instructions, documentation updates aur measurable completion criteria.
7. Last line “Start ONLY with Step 12.1 and wait for my response.” Number current practical ke hisaab se badlega.

## 10. Historical examples for style only

Neeche old Codex briefs quote kiye gaye hain. Inke “start”, “install”, “update” ya “implement” instructions purane practicals ke liye the. Unhe aaj execute mat karna. Upar ka current checkpoint priority hai. In examples mein koi old repository review claim tumhara fresh verification nahi hai.

### Example A — Original Practical 10 brief

~~~~text
# Practical 10 — Document Parsing and Preprocessing

Practicals 01–09 are complete. My mentor has reviewed the latest GitHub implementation.

Repository:
https://github.com/amitabhbansal/enterprise-troubleshooting-rag

We are now starting Phase 2: Document Processing and Vector Indexing.

## Current architecture

- Live ServiceNow ingestion through our existing connector and orchestrator.
- Configurable 16-article MVP.
- PostgreSQL tables: categories, documents, raw_documents and ingestion_runs.
- Versioned raw JSONB snapshots with payload hashes and content hashes.
- SQLAlchemy, Psycopg, Alembic and Pydantic.
- BeautifulSoup is already installed.
- Synthetic HTTPX MockTransport responses for automated tests.
- No local raw or processed article files.

Read Agent.md, docs/practical-09.md, docs/data-source-discovery.md and the existing source code before proposing changes.

The latest verification report mentions 106 category nodes, 113 article summaries and 16 matching detail responses: 15 HTML strings and one structured Q/A article. Verify actual PostgreSQL availability rather than assuming every article has been persisted.

## Objective

Build a reusable, version-aware document parsing and preprocessing pipeline that reads existing raw document snapshots from PostgreSQL and persists canonical parsed documents back to PostgreSQL.

Do not fetch articles from ServiceNow during this practical.

## Step 1 — Baseline and data inspection

- Review existing ingestion, database models, repository methods and migrations.
- Review the earlier BeautifulSoup exercise in main.py.
- Verify existing tests.
- Guide me through read-only queries to inspect the latest raw snapshots for the configured MVP.
- Inspect representative HTML, structured Q/A, large articles, tables, links and image-heavy documents.
- Explain the actual document structures before designing the parser.

## Step 2 — Parser architecture

Explain the distinction between validation, parsing, preprocessing and normalization.

Introduce Markdownify alongside our existing BeautifulSoup dependency.

Design a minimal reusable parser, preferably as a pure transformation independent of database access.

Support both existing content formats:

- HTML string.
- List of labelled ContentSection objects containing HTML.

Normalize both formats into a common parsed document representation.

## Step 3 — HTML cleaning and conversion

Guide me through implementing and understanding:

- Removal of irrelevant script, style and presentation-only markup.
- HTML entity decoding and careful whitespace normalization.
- Preservation of meaningful headings and hierarchy.
- Conversion of known standalone labels such as Issue, Cause and Solution into appropriate headings.
- Preservation of Q/A section labels and order.
- Ordered and unordered lists.
- Tables, including warnings or fallback handling for complex structures.
- Hyperlinks and source references.
- Exact technical error codes, file names and identifiers.
- Image references, alt text and attachment metadata where available.

Do not blindly remove every HTML tag, bold element, punctuation character or number.

Do not download attachments or images or introduce OCR/VLM processing yet.

Resolve relative URLs only against verified source context. Do not invent section anchors or citation URLs.

Use established libraries instead of implementing a custom general-purpose HTML-to-Markdown converter.

## Step 4 — Canonical parsed document model

Design a Pydantic model containing normalized Markdown, relevant document metadata, source identity, category path, source references and parsing warnings.

Preserve snapshot provenance. Use the corresponding raw snapshot metadata rather than accidentally combining historical content with unrelated current metadata.

Explain why this canonical representation will simplify future chunking.

Keep detailed metadata enrichment and chunking for Practical 11.

## Step 5 — PostgreSQL persistence

Introduce parsed_documents using SQLAlchemy and Alembic.

Suggested fields:

- Local parsed document ID.
- document_id.
- raw_version.
- parser_version or deterministic parser configuration fingerprint.
- markdown_content.
- Relevant metadata.
- Parsing warnings.
- Parsed output hash.
- Processing timestamp.

Our existing RawDocument uses the composite primary key (document_id, version). Preserve this relationship through a composite foreign key.

Ensure repeated processing of the same raw snapshot with the same parser configuration does not create duplicates.

A changed raw snapshot or parser version should support reprocessing.

Do not overwrite the raw source payload.

Discuss and finalize the schema before implementation.

## Step 6 — Processing orchestration

Create a small processing module and thin CLI entry point, if appropriate:

uv run python -m rag.processing

Read the latest available raw snapshots for the configured source, knowledge base and MVP allowlist.

Validate stored JSON, parse content and persist parsed output.

Keep parsing work outside unnecessary long-lived database transactions.

Use independent document-level persistence transactions and report missing documents, successful parsing, warnings and failures.

Never report all 16 documents as processed unless verified.

No local article output files.

## Step 7 — Parsing quality and testing

Build deterministic parsing quality checks using pytest and synthetic examples.

Cover:

- HTML-string articles.
- Structured Question/Answer articles.
- Fake headings.
- Nested lists and tables.
- Error-code preservation.
- Links, images and attachment references.
- Empty or invalid content.
- Deterministic parser output.
- Duplicate processing.
- New raw snapshots and parser versions.
- Correct snapshot relationships.
- Existing ingestion and persistence regression tests.

Inspect parsed output for representative real MVP articles in the dedicated development database.

Keep PostgreSQL integration tests isolated.

## Evaluation roadmap correction

Update the project context to use DeepEval instead of RAGAS.

Evaluations should be built incrementally alongside development:

- Component level: retriever and generator evaluated independently.
- Pipeline level: actual retrieved context and the RAG triad.
- Application level: correctness, completeness, citation accuracy, safety and operational metrics.

For this practical, deterministic parsing quality tests are sufficient. Do not install DeepEval prematurely.

Prefer Ollama for model-based evaluations wherever feasible later.

## Mentoring instructions

- Follow Agent.md.
- Explain in Roman Hinglish.
- I write code and execute commands myself unless I explicitly delegate.
- Teach one small step at a time.
- Inspect accessible files directly.
- Explain what, why, when and how with concrete inputs and outputs.
- Provide exact file paths and snippets with correct indentation.
- Review actual output before advancing.
- Keep implementation modular without unnecessary abstractions.
- Prefer free and established libraries.

## Out of scope

Do not implement chunking, embeddings, pgvector, retrieval, LangGraph, FastAPI, Celery, Redis or background scheduling yet.

## Completion criteria

Available MVP raw snapshots should be transformed into versioned, normalized parsed documents stored in PostgreSQL.

Document structure, important text, technical identifiers, references and provenance should be preserved. Parsing limitations should be visible rather than silently ignored.

Tests, actual processing counts and architecture decisions should be documented.

Start ONLY with Step 1: review the existing code, inspect the current PostgreSQL data with my participation and explain the document processing architecture.
~~~~

### Example B — Practical 11 message from our chat

~~~~text
Let's start Practical 11 – Chunking and Metadata Enrichment.

Practical 01–10 are completed. First read Agent.md,
docs/practical-10.md and inspect our existing processing
and database implementation.

We will implement Practical 11 incrementally.

Our planned scope is:

11.1 Document profiling and structural audit
11.2 Chunk size, tokens and overlap
11.3 LangChain RecursiveCharacterTextSplitter baseline
11.4 Markdown header-based splitting
11.5 Error-code and structure-aware chunking
11.6 Tables, Q&A and special cases
11.7 Chunk-level metadata enrichment
11.8 Chunk identity, hashing and versioning
11.9 PostgreSQL persistence and idempotency
11.10 Deterministic chunk quality evaluation

For now, start ONLY Practical 11.1.

I want to understand our actual parsed documents before
choosing a chunking strategy.

Guide me through a read-only inspection of the latest
parsed versions of our 16 MVP articles in PostgreSQL.

We need to analyse:

- Article number and title
- Markdown character count
- Word count
- Heading hierarchy and heading counts
- Potential error codes and their distribution
- Tables and their structure
- Links and image references
- Existing document metadata
- Parsing warnings
- Potential natural chunk boundaries

Inspect representative examples of short troubleshooting,
multi-error documents, structured Q&A, tables, release notes
and index pages.

Explain the purpose of document profiling and how these
observations influence chunking decisions.

Teaching rules:

- I will write the code myself.
- Explain concepts before implementation.
- Give me one small task at a time.
- Explain Python syntax where necessary using C# analogies.
- Show expected input/output and review my actual output.
- Do not automatically edit files or execute commands.
- Do not install dependencies yet.
- Do not call ServiceNow again.
- Do not implement chunking, embeddings or database
  migrations yet.
- Preserve existing architecture and completed progress.
- Use actual measured results rather than assumptions.

We will use LangChain where appropriate and build
evaluation incrementally. DeepEval will be introduced
when relevant.

Start with the first small step of Practical 11.1
and wait for my response.
~~~~

## 11. My active request for this new planning chat

Ab sirf **Practical 12 — Embeddings** plan karo. Pehle 3–5 lines mein current checkpoint aur next learning goal confirm karo. Phir proposed scope, decisions aur ek ready-to-paste Codex prompt do. Mujhe code implementation yahan nahi chahiye.

Planning mein ye questions address karna:

- Ek real chunk embedding model ko exactly kaise diya jayega? Text-only baseline aur title/heading/error-code enriched input ka trade-off kya hai? Metadata mein stored label automatically vector ka part kaise nahi banta?
- Embedding model aur answer-generation model ka farq, model-specific limits, tokenizer, dimensions, truncation risk, local hardware, privacy, free options aur reproducibility kaise assess karenge? Agar model-specific recommendations do toh current official sources verify karo. Model pehle se selected assume mat karna.
- Current 162 chunks ko reliably kaise select karenge? Agar embedding input mein metadata add hua toh text-only hash kyun insufficient ho sakta hai? Exact input, model revision aur configuration ke basis par future reuse kaise reason karenge?
- Pehle ek ya do examples, phir safe batch experiment. Dimension, finite values, empty input, truncation, repeatability aur simple similarity sanity checks kaise verify karenge? Similarity demo ko retrieval benchmark mat bolna.
- Practical 12 aur proposed Practical 13 ki boundary explicit rakho. Abhi pgvector migration, retrieval pipeline, Celery, FastAPI, LLM generation ya new ServiceNow calls start mat karna.

Codex ke first step mein sirf read-only project review, current data/configuration aur local model feasibility inspect karwana. Bina decision ke koi install, model download, database write ya article content external service ko send nahi karna. Main uska output wapas tumhare paas launga.
