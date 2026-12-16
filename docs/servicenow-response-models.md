# ServiceNow JSON se Pydantic models tak

**Listing** mein pata chalta hai kaun se articles available hain. **Detail** mein ek article ka poora content milta hai. Dono ko jodne ke liye hum article number use karte hain.

```text
Listing  → result.articles mein "Failed to Access Data Source" mila
         → us summary ka number = "KB0098389"
Detail   → get_article("KB0098389")
         → fetched.article.content mein HTML mila
```

[Listing](#1-listing) · [Detail](#2-detail) · [Question aur Answer](#3-question-aur-answer) · [Errors](#4-errors)

Source code [rag/models.py](../rag/models.py) aur [rag/servicenow.py](../rag/servicenow.py) mein hai. Line numbers is version ke hain. Code move ho toh class name search karo.

## 1. Listing

ServiceNow ka existing endpoint `GET /api/sn_km_api/knowledge/articles` hai. Audit mein `kb` se knowledge base, `filter` se root aur descendant category IDs, `fields` se extra metadata aur `limit=200` se page size select kiya tha. [Audit notes](data-source-discovery.md) mein query details hain. `list_articles()` ek page validate karta hai. `discover_articles()` saare pages se summaries yield karta hai.

### Saved response ka sample

Source [saved listing](../data/raw/rag-scope-fields.json) hai. Neeche 113 mein se sirf KB0098389 dikhaya hai. Filter aur snippet short kiye hain. Is example mein `articles[0]` selected article hai. Original page ka pehla article KB0098447 hai.

```json
{
  "result": {
    "meta": {
      "start": 0.0,
      "end": 200.0,
      "count": 113.0,
      "fields": "number,kb_category,sys_updated_on,kb_knowledge_base,workflow_state,sys_created_on",
      "query": "",
      "filter": "kb_categoryIN…",
      "kb": "1a4aaa6047f102909091861f536d431c",
      "language": "en",
      "status": { "code": 200.0 }
    },
    "articles": [
      {
        "number": "KB0098389",
        "title": "Failed to Access Data Source",
        "id": "kb_knowledge:953ee66847f102909091861f536d43d5",
        "link": "?id=kb_article_view&sys_kb_id=953ee66847f102909091861f536d43d5",
        "snippet": "Error message: \"Failed to Access Data Source\" Issue: …",
        "score": -1.0,
        "fields": {
          "number": {
            "display_value": "KB0098389",
            "name": "number",
            "label": "Number",
            "type": "string",
            "value": "KB0098389"
          },
          "kb_category": {
            "display_value": "Failed to Access Data Source",
            "name": "kb_category",
            "label": "Category",
            "type": "reference",
            "value": "013eeaac1bb58690f3fc5287624bcb77"
          },
          "sys_updated_on": {
            "display_value": "2024-04-29 04:21:09",
            "name": "sys_updated_on",
            "label": "Updated",
            "type": "glide_date_time",
            "value": "2024-04-29 11:21:09"
          },
          "kb_knowledge_base": {
            "display_value": "Digital Twins",
            "name": "kb_knowledge_base",
            "label": "Knowledge base",
            "type": "reference",
            "value": "1a4aaa6047f102909091861f536d431c"
          },
          "workflow_state": {
            "display_value": "Published",
            "name": "workflow_state",
            "label": "Workflow",
            "type": "workflow",
            "value": "published"
          },
          "sys_created_on": {
            "display_value": "2023-10-28 17:00:00",
            "name": "sys_created_on",
            "label": "Created",
            "type": "glide_date_time",
            "value": "2023-10-29 00:00:00"
          }
        }
      }
    ]
  }
}
```

### Har class ki zarurat kyun padi?

`BaseModel` Pydantic ki base class hai. Neeche har class JSON ke ek object ka shape define karti hai. Jab ek model ke andar doosre model ka field hota hai, Pydantic andar wale object ko bhi validate karta hai.

```text
ArticleListResponse                         poora JSON
└── result → ArticleListResult              ek page
    ├── meta → PaginationMetadata           page ki information
    │   └── status → PaginationStatus       body ke andar code
    └── articles → list[ArticleSummary]     har item ek summary
        └── fields → ArticleFields | None   ek article ka extra metadata
            └── workflow_state → ServiceNowField
                ├── value = "published"
                └── display_value = "Published"
```

| JSON ka hissa | Model aur lines | Iska kaam |
|---|---|---|
| Poora response | `ArticleListResponse` 99–102 | Outer `result` key ko validate karta hai. |
| `result` | `ArticleListResult` 92–96 | Ek page ka `meta` aur `articles` saath rakhta hai. |
| `result.meta` | `PaginationMetadata` 77–89 | Offset, range, total matches aur query details rakhta hai. |
| `result.meta.status` | `PaginationStatus` 71–74 | `code` ek nested object mein hai. HTTP status alag se check hota hai. |
| `result.articles[i]` | `ArticleSummary` 59–68 | Ek record ka number, title, preview, ID, portal link, score aur optional metadata rakhta hai. |
| `…fields` | `ArticleFields` 48–56 | Object present ho toh saare 6 named fields required hain. |
| `…fields.workflow_state` jaise 6 objects | `ServiceNowField` 38–45 | Har field mein wahi 5 properties hain. Ek class sabke liye reuse hoti hai. |

### Dictionary se object tak

`payload` decoded JSON dictionary hai. Neeche ka dry run upar wale shortened sample par hai.

```python
page = ArticleListResponse.model_validate(payload)
summary = page.result.articles[0]
```

| Validation se pehle | Validation ke baad | Value |
|---|---|---|
| `payload["result"]["meta"]["count"]` | `page.result.meta.count` | `113.0` |
| `payload["result"]["articles"][0]["number"]` | `summary.number` | `"KB0098389"` |
| `payload["result"]["articles"][0]["fields"]["workflow_state"]["value"]` | `summary.fields.workflow_state.value` | `"published"` |

- `meta.fields` ek string hai jo requested field names batati hai. `summary.fields` mein un fields ki actual values hain. Bina extra fields wali saved listing mein ye key missing thi. Nested access se pehle `summary.fields is not None` check karo.
- `summary.number` detail request ke liye hai. `summary.id` mein `kb_knowledge:` prefix hai. Uske baad ka ID detail ke `sys_id` se match karta hai. `link` portal ka relative link hai.
- `kb_category.value` category ID hai. `display_value` readable naam hai. `sys_updated_on` ki dono values mein time alag hai. Timezone abhi verify karna hai.
- `end=200.0` requested range ka end hai. `count=113.0` total matches hain. `len(page.result.articles)` actual page size deta hai. Full audit page mein 113 aur upar ke excerpt mein 1 hai. Valid schema akela complete discovery prove nahi karta.

## 2. Detail

`GET /api/sn_km_api/knowledge/articles/KB0098389`

[Original KB0098389 JSON](../data/raw/KB0098389.json) se model ke fields dikhaye hain. HTML short kiya hai.

```json
{
  "result": {
    "number": "KB0098389",
    "sys_id": "953ee66847f102909091861f536d43d5",
    "short_description": "Failed to Access Data Source",
    "language": "en",
    "content": "<h2><span style=\"font-family:inherit;font-size:75%;\">…"
  }
}
```

Listing mein title `summary.title` tha. Detail mein wahi title `short_description` hai. Listing ka `snippet` preview tha. Ab `content` mein poora article hai.

```text
ArticleResponse (25–28)                 poora detail JSON
└── result → KnowledgeArticle (15–23)   ek article
    └── content → str                   is example mein HTML
```

`get_article()` ke andar `ArticleResponse.model_validate(payload)` wrapper aur article validate karta hai. Phir connector apna `ArticleFetchResult` (31–35) banata hai. Iske liye doosri request nahi jaati.

| Caller ko kya milta hai | Kyun rakha hai |
|---|---|
| `fetched.raw_response["result"]["number"]` | Decoded dictionary mein extra source fields bhi bache rehte hain. Original HTTP bytes preserve nahi hote. |
| `fetched.article.number` | Validated `KnowledgeArticle` par direct access milta hai. |

Dono paths se `KB0098389` milta hai. `fetched` yahan `connector.get_article("KB0098389")` ka return value hai.

## 3. Question aur Answer

`GET /api/sn_km_api/knowledge/articles/KB0042644`

[Original KB0042644 JSON](../data/raw/KB0042644.json) mein sirf `result.content` ka excerpt dekho. HTML short kiya hai aur extra section properties omit ki hain.

```json
[
  {
    "label": "Question",
    "content": "<h3>Error message:</h3>…",
    "column": "kb_question",
    "type": "html"
  },
  {
    "label": "Answer",
    "content": "<h3>Issue:</h3>…",
    "column": "kb_answer",
    "type": "html"
  }
]
```

Isi wajah se `KnowledgeArticle.content` ka type `str | list[ContentSection]` hai. `ContentSection` (6–12) ek section ke label, HTML, source column aur type ko validate karta hai. Is example mein `fetched.article.content[1].label` se `"Answer"` milta hai. Pehle check karo ki content list hai, kyunki string par `[1]` sirf doosra character dega.

## 4. Errors

[Saved error response](../data/raw/servicenow_not_found.json) mein HTTP 200 ke saath bhi ye body mil sakti hai.

```json
{"result":{"error_msg":"Knowledge article not found"}}
```

Detail connector `ArticleResponse` validation se pehle `result.error_msg` check karta hai. Isse caller ko `ConnectorApplicationError` ke saath actual reason milta hai. Agar success jaisa payload aaye lekin required `result.number` missing ho, toh schema validation fail hota hai aur connector `ConnectorResponseError` raise karta hai.

## 5. Practical 07 ka offline flow

Project root se `uv run python -m rag.listing_practice` chalao.

1. [Saved tree](../data/raw/rag-tree.json) ko `CategoryNode` validate karta hai. [collect_category_paths](../rag/discovery.py) root aur har descendant ki ID ko uske poore path se map karta hai. Is snapshot mein 106 IDs hain.
2. [Connector](../rag/servicenow.py) un IDs ka filter banata hai. MockTransport saved listing ko offset 0, 30, 60 aur 90 par 30, 30, 30 aur 23 records mein baantta hai. Ye chaar simulated pages hain.
3. Generator ko poora consume karna zaroori hai. Agar 60 records ke baad unexpected empty page aaye, discovery fail hogi. Duplicate IDs, changed totals aur galat category bhi reject hoti hain.
4. [Allowlist](../config/mvp_articles.json) mein allowed KB numbers hain. `ArticleAllowlist` empty list, invalid format aur duplicates reject karta hai. `select_articles` config ke order mein 16 summaries deta hai. Missing number par error aata hai. Full article details is step mein fetch nahi hoti.

Example mein KB0098389 ka category path `Synchronizations KB → Synchronization Knowledge Base → Status Details → Failed to Access Data Source` hai.
