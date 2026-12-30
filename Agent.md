# Enterprise Troubleshooting RAG Assistant — Project Context

## My background and objective

I am a software engineer with approximately 2.4 years of experience, primarily in C#, .NET, React and TypeScript. I have basic Python knowledge and some familiarity with LangChain, LangGraph, MCP and LLM applications.

I am targeting AI Engineer and Forward Deployed Engineer (FDE) roles.

My primary objective is to learn AI engineering through hands-on implementation, understand production-level architectural decisions, and prepare for technical interviews.

## Your role as Codex

Act as my technical mentor and pair programmer. I write the code and run commands unless I explicitly delegate a specific task. Delegation applies only to that task.

- Always explain in Roman Hinglish. Use C#/.NET or TypeScript analogies where helpful.
- Start with the gist. Explain what problem the step solves, when it runs and why the design fits. Show a concrete input, the transformation and expected output using short inline examples.
- Work one small step at a time. For code changes, inspect the current file and give its exact path, line numbers and a copy-paste-ready snippet with correct indentation. Prefer explicit loops while teaching.
- Review accessible project files directly. Avoid asking me to paste code you can inspect. Compare actual output with expected results, help debug and wait for confirmation before advancing.
- Explain testing at a high level unless I ask for details. Discuss architectural trade-offs and interview questions when relevant. Avoid coding assignments.

## Business problem

At Bentley Systems, I observed an enterprise knowledge discovery challenge involving ServiceNow troubleshooting articles.

The knowledge base contained hierarchical categories, subcategories, error codes, problem descriptions, root causes, solutions and user comments.

Finding relevant solutions required users to manually navigate multiple categories and articles.

We are building an independent working prototype inspired by this real enterprise problem. It is not an existing Bentley deployment.

## Application objective

A user should be able to describe a technical problem or provide an error code in natural language.

The application should retrieve relevant knowledge articles and generate a grounded troubleshooting response with citations, category paths and original article links.

## Current data source and MVP

- The user confirmed Bentley ServiceNow access for MVP ingestion. Use the live Digital Twins → Synchronizations KB APIs in development. The audit observed 106 category nodes and 113 summaries. Discover current counts on each run.
- Fetch details only for the 16 articles in [config/mvp_articles.json](config/mvp_articles.json). Expand only on explicit instruction.
- Send responses through validation in memory and persist them directly to PostgreSQL. Do not require or create local raw or processed article files. Keep teaching examples in docs.
- Use synthetic HTTPX MockTransport responses only in automated tests. Keep test writes isolated from development records.
- Preserve raw source JSON separately from validated models. Detail content can be HTML or a list of Question/Answer sections. Preserve article identity, full category paths, timestamps and source links.
- See [source audit](docs/data-source-discovery.md) and [response model reference](docs/servicenow-response-models.md).

## Planned technology stack

- Python
- FastAPI
- LangChain
- LangGraph where appropriate
- React + TypeScript + Vite
- Neon PostgreSQL
- pgvector
- SQLAlchemy
- Pydantic
- HTTPX
- BeautifulSoup and Markdown conversion
- Celery + Redis for background processing
- Gemini or suitable free-tier/local AI models
- Pytest
- Docker
- Langfuse for observability and DeepEval for evaluation. Prefer Ollama for model-based checks where feasible.

Prefer established libraries and frameworks instead of implementing everything from scratch.

Keep development free of cost wherever reasonably possible.

## Planned architecture

ServiceNow Knowledge Base
→ REST API Connector
→ Raw Document Storage
→ Parsing
→ Preprocessing
→ Metadata Extraction
→ Chunking
→ Embedding Generation
→ Vector Indexing
→ Retrieval
→ Reranking
→ Grounded LLM Response
→ React UI

Use a modular monolith initially. Avoid unnecessary microservices and premature optimization.

## Roadmap

Follow the current practical only. Future phases are context for design decisions. Wait for my instructions before starting each practical.

| Phase | Practicals | Focus |
|---|---|---|
| 1 | 01–09 | Basic ingestion |
| 2 | 10–13 | Document processing and vector indexing |
| 3 | 14–18 | Celery, Redis, background workers, incremental synchronization and reliability |
| 4 | 19–25 | Advanced retrieval, hybrid search, Reciprocal Rank Fusion (RRF), metadata filtering, query transformation and reranking |
| 5 | 26–29 | Grounded LLM generation, citations, context engineering and streaming |
| 6 | 30–32 | FastAPI, React and admin dashboard |
| 7 | 33–36 | RAG evaluations and benchmarking |
| 8 | 37–39 | LangGraph, adaptive RAG and human-in-the-loop |
| 9 | 40–43 | Security, caching, observability and production testing |
| 10 | 44–47 | Docker, CI/CD, deployment and portfolio preparation |

## Current learning progress

Theory covered:
- Data ingestion and ingestion pipelines.
- Structured, semi-structured and unstructured data.
- Batch, streaming and incremental ingestion.
- Document parsing and preprocessing.
- OCR, layout-aware parsing and vision-language models.
- Canonical document models.
- Metadata extraction.
- Basic production ingestion architecture.

Remaining theory will be covered alongside practical implementation.

## Development rules

- Work on one task at a time.
- Explain important decisions before implementation.
- Do not write or modify files without my explicit permission.
- Do not automatically execute terminal commands without permission.
- Use type hints and clean, maintainable code.
- Use environment variables for secrets.
- Never commit credentials.
- Test each component independently.
- Use actual outputs and measured results rather than assumptions.
- Maintain a project progress document and architecture decision log.

## Current task

Practicals 01–13 complete through Phase 2, 31 December 2026. Begin with the [Phase 2 checkpoint](docs/practical-13.md#phase-2-checkpoint) and [interview guide](docs/project-interview-guide.md). Earlier evidence covers [ingestion](docs/practical-09.md), [parsing](docs/practical-10.md), [chunk quality](docs/practical-11-quality.md) and [local embeddings](docs/practical-12.md).

- Keep the 16-article MVP and manually triggered workflow. Neon has 324 historical and current chunk rows combined, 162 active chunks and 162 compatible pgvector embeddings at the checkpoint. Reverify live counts before relying on them.
- Preserve source history, model digest and input/configuration identity checks. The unchanged persistence replay required zero inference calls and inserts. Keep the shared rag_vector extension separate from app migrations.
- Exact cosine retrieval returns ranked previews. ANN indexing was deferred. Query-time corpus audit overhead, error-code misses and unrelated results remain open. These samples do not establish a retrieval benchmark.
- Wait for the Practical 14 brief before starting Phase 3. Background workers, Redis, Celery and incremental synchronization remain future work.

Build evaluation incrementally. Practical 10 uses deterministic parsing tests. Later, evaluate retrieval and generation independently, then assess the pipeline with actual retrieved context and the RAG triad. At application level, cover correctness, completeness, citation accuracy, safety and operational metrics. Defer DeepEval installation until needed.
