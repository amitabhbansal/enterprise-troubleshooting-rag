# Practical 09 — Live ingestion

Ek manual run ka flow hai **ServiceNow → Python memory → PostgreSQL**.
[Config](../config/mvp_articles.json) mein sirf 16 KB numbers hain. Article ka content ServiceNow se aata hai.

## Ek article ka safar

| Step | Request ya function | Output aur uska use |
|---|---|---|
| 1 | [run_ingestion()](../rag/ingestion/orchestrator.py) | `ingestion_runs` mein ek RUNNING row banti hai. |
| 2 | `get_category_tree()` → GET `/api/now/sp/page` | Portal, KB aur root category ID se Synchronizations KB milta hai. Root aur children ki IDs listing mein use hoti hain. |
| 3 | `discover_articles()` → GET `/api/sn_km_api/knowledge/articles` | `kb`, `filter=kb_categoryIN...`, `fields`, `limit=30` aur `offset` se summaries milti hain. Saare pages aur shortlist verify hone par hierarchy `categories` mein jaati hai. |
| 4 | `get_article("KB0098389")` → GET `/api/sn_km_api/knowledge/articles/KB0098389` | Listing ka number URL mein gaya. Detail mein `result.content` HTML hai. KB0042644 mein isi field mein Question/Answer list hai. |
| 5 | [save_article()](../rag/db/repository.py) | Number aur record ID match hone par `documents` mein latest metadata aur `raw_documents.raw_payload` mein poora decoded JSONB save hota hai. Article aur success counter ek saath commit hote hain. |
| 6 | `finish_run()` | Har selected article ka result count hota hai. Same article dobara successfully check hone par bhi hashes same hain toh naya snapshot nahi banta. |

Discovery incomplete ho ya selected number missing ho toh run FAILED hota hai. Ek detail invalid ho ya 404 aaye toh uski failure record karke agla article try hota hai. Kuch successful aur kuch failed ho toh PARTIAL. Sab successful ho toh COMPLETED. Network, HTTP 403/429/5xx ya database error par run rukta hai. Pehle se committed articles safe rehte hain.

## Manual run

Project root mein approved Bentley URL aur dedicated development DATABASE_URL configure karo. Schema update ke baad doosri command live reads aur database writes karti hai.

```bash
uv run alembic upgrade head
uv run python -m rag.ingestion
```

2026-12-17 ke read-only check mein 106 category nodes, 113 summaries aur 16 matching details mili. Inmein 15 HTML strings aur ek Question/Answer list thi. Live counts badal sakte hain. [Response examples](servicenow-response-models.md) docs mein hain. Koi local article download ya background schedule zaroori nahi hai.
