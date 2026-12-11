# Synchronizations KB — Data Source Discovery

Status: discovery completed; implementation not started  
Inspection date: 12 December 2026 (Asia/Kolkata)  
Project: independent enterprise troubleshooting RAG learning prototype

## 1. Purpose and scope

Record observed source behavior before designing the ingestion pipeline. This is a point-in-time discovery record, not an API contract or a final architecture decision.

Target: **Digital Twins → Synchronizations KB and all descendant categories**.

- Knowledge base ID: `1a4aaa6047f102909091861f536d431c`
- Root category ID: `19a4ba64477502909091861f536d4379`
- [Category page](https://bentleysystems.service-now.com/community?id=kb_category&kb_id=1a4aaa6047f102909091861f536d431c&kb_category=19a4ba64477502909091861f536d4379)
- Knowledge API base: `https://bentleysystems.service-now.com/api/sn_km_api/knowledge/articles`

The existing company implementation was inspected read-only at `OneCDECopilotBackend/CopilotBackend/src/tools/synchronization-reports/utils/kbArticles.ts` and `kbArticlesTool.ts`. No company source code was copied into this project. Technical accessibility alone does not establish permission to redistribute source content.

## 2. Inspection method and evidence limits

- Inspected the category page through Chrome; browser access later became unreliable.
- Used direct, read-only HTTP GET requests with `Accept: application/json` to verify API behavior.
- Retrieved all 113 scoped article detail responses and audited their content types and HTML structures.
- Inspected representative short troubleshooting, multi-issue, index, release-note and templated articles in more detail.
- Retrieved the category tree through the portal page-data API and mapped all 113 articles to that tree.
- Did not manually validate the technical accuracy of every troubleshooting solution.
- Did not download attachment binaries or validate every image, link or section target.
- No credentials or session cookies were supplied in the successful direct API requests.

Temporary inspection payloads were stored under `/tmp`; they are not durable project dependencies. The inventories below preserve the discovery results without copying full article bodies into this document.

## 3. Verified dataset

| Scope | Article count |
|---|---:|
| Entire Digital Twins knowledge base | 127 |
| Synchronizations root and descendants | 113 unique articles |
| Knowledge base | 4 |
| Supported File Formats | 3 |
| Synchronization Knowledge Base | 53 |
| Synchronizations Wiki | 1 |
| Ways to export your data from an iTwin | 10 |
| Ways to sync your data to an iTwin | 42 |

The six child-category counts sum to 113. The scope contains 106 category nodes, including the root, with a maximum of five category levels counted from Synchronizations KB. All retrieved articles have language `en` and workflow state `published`.

## 4. Verified API operations

All paths below are relative to the Knowledge API base unless stated otherwise. Query values must be URL encoded by the HTTP client.

| Operation | Request | Observed result |
|---|---|---|
| Article by number | `GET /KB0098395` | Full article response |
| Article by system ID | `GET /953ee66847f102909091861f536d43d5` | KB0098389, Failed to Access Data Source |
| Issue search | `GET ?query=DgnV8_0132` | One result: KB0098314, Missing Data |
| Knowledge base listing | `GET ?kb={knowledge_base_id}` | Count 127; default page contains 30 results |
| Pagination | `GET ?kb={knowledge_base_id}&offset=30&limit=100` | Start 30, end 130; 97 remaining results |
| Exact category filter | `GET ?filter=kb_category={category_id}` | Missing Data category returned one article |
| Category set filter | `GET ?kb={knowledge_base_id}&filter=kb_categoryIN{id1,id2,...}&limit=200` | All root/descendant IDs returned 113 unique articles |
| Extra fields | `GET ?...&fields=number,kb_category,sys_updated_on,kb_knowledge_base,workflow_state,sys_created_on` | Requested metadata present on all 113 articles |

**Category filtering is not recursive in the tested requests.** Filtering only the Synchronizations root returned zero articles. Expand the category tree and include descendant IDs to select the intended dataset. A `kb_category` query parameter on its own did not narrow the knowledge base listing in the tested request; use the verified `filter` parameter.

The successful 200-item limit does not establish the server's maximum supported page size. Ordering stability, rate limits and behavior during concurrent source updates remain unverified.

### Category tree discovery

The following read-only portal request returned widget data containing the complete category tree:

```text
GET https://bentleysystems.service-now.com/api/now/sp/page
    ?id=kb_category
    &sysparm_portal=5b49418bdb4aa200b1f6f78eaf96195f
    &kb_id=1a4aaa6047f102909091861f536d431c
    &kb_category=19a4ba64477502909091861f536d4379
```

The `KB Categories - KBv3` widget contained `data.categories`. Nodes expose `label`, `value` (category ID), `count` and `subcategories`. This is an observed portal implementation route, coupled to the site's widgets; its long-term stability is not established.

## 5. Response formats and validation

With `Accept: application/json`, the tested endpoints returned HTTP 200 and JSON. A browser navigation returned XML. The attempted `sysparm_accept=application/json` URL parameter did not change that browser representation. Use an explicit HTTP Accept header.

### Listing response

```json
{
  "result": {
    "meta": {
      "start": 0,
      "end": 30,
      "count": 127,
      "status": {"code": 200}
    },
    "articles": [
      {
        "number": "KB0098314",
        "id": "kb_knowledge:f84334a347f85f90e3378d53636d430e",
        "title": "Missing Data",
        "snippet": "...",
        "link": "?id=kb_article_view&sys_kb_id=f84334a347f85f90e3378d53636d430e",
        "score": -1
      }
    ]
  }
}
```

This example shows selected fields; numeric metadata appeared as JSON floating-point numbers in actual responses. Listing snippets are previews, not full article content. Search ranking behavior has not been evaluated.

### Detail response

Common fields: `number`, `sys_id`, `short_description`, `content`, `template`, `language`, `languages`, `display_attachments`, `embedded_content`. `attachments` is optional and was absent on 18 responses. Do not assume it always exists.

- 112 responses: `content` is an HTML string.
- One response, **KB0042644**: `content` is a list of labelled Question/Answer sections; each section contains HTML in its own `content` field. It also includes `template_table`.
- Section objects include fields such as `label`, `column`, `type`, `collapsible`, `collapsed`, `heading_style` and `field_style`.

The existing company's `content?: string` assumption therefore does not cover the entire discovered dataset.

### Metadata fields

Requested listing fields are nested under `articles[].fields`. Each field carries `value`, `display_value`, `name`, `label` and `type`.

- Preserve category IDs and knowledge base IDs from `value`; display names are not stable identifiers.
- Preserve raw timestamps. Observed timestamp `value` and `display_value` differ; timezone interpretation must be verified before converting or comparing dates.
- All 113 articles supplied category, creation/update timestamps and publication state.
- Observed raw update values ranged from `2024-04-29 11:21:08` to `2026-12-10 18:56:40`.
- Comments, author and version history were not verified in this inspection.

### Error behavior

A request for nonexistent `KB000000000000` returned HTTP 200 with:

```json
{"result": {"error_msg": "Knowledge article not found"}}
```

Validate both transport status and application-level errors before treating an article as successfully fetched.

## 6. Content audit

| Feature | Articles containing feature | Total occurrences/entries |
|---|---:|---:|
| HTML images | 53 | 194 image tags |
| HTML tables | 7 | 13 tables |
| Nonempty HTML IDs | 65 | 628 ID occurrences |
| Attachment metadata | 52 | 217 entries |
| Links containing `kb_article` | 44 | 197 links |
| Repeated nonempty IDs within an article | 19 | 198 repetitions beyond first occurrences |

There were no empty parsed article bodies. HTML length after joining templated sections: minimum 70, median 2,074, maximum 119,865 characters. These are character counts, not token counts.

A heuristic regex found 190 distinct code-like patterns across 20 articles; 11 patterns occurred in multiple articles. This is exploratory measurement, not a complete or validated error-code inventory.

Representative articles:

| Article | Type and relevant observation |
|---|---|
| KB0098389 — Failed to Access Data Source | Short Error / Issue / Cause / Solution article |
| KB0098314 — Missing Data | 119,865 HTML characters; many issue sections, links and screenshots |
| KB0098331 — Inconsistent Data | Large multi-issue article |
| KB0098393 — iTwin Synchronizer - Latest Version and Notes Listing | Release-history table |
| KB0098352 — Bentley Infrastructure Cloud iTwin Synchronization Report Errors | Index linking to other troubleshooting articles |
| KB0098395 — Knowledge base | Multiple troubleshooting anchors; styled spans also act as headings |
| KB0042644 — Resolving the file is already synchronized using a different connector error | List-based Question/Answer template |

### Parsing and citation implications

- Preserve original full responses and HTML before transforming content.
- Preserve headings, list order, tables, links, image references and template section labels.
- Heading detection must account for styled spans as well as heading tags.
- One article can cover many issues; one issue can appear in multiple articles.
- Visible error text and anchors can differ: `Revit_0002` uses an observed `Revit0002` anchor in Missing Data.
- Duplicate HTML IDs and table-of-contents anchors make naive anchor splitting unreliable.
- Derive category paths by joining article `kb_category.value` with the category tree.
- Preserve source article URLs. Add section fragments only when target anchors have been verified.
- Attachment entries expose `sys_id`, `file_name`, `size_bytes` and `state`; do not equate attachment count with image count. `size_bytes` appeared as a string.

## 7. Open questions before production use

1. Source-content reuse and redistribution scope for the independent prototype.
2. Portal category discovery stability and a supported alternative if required.
3. Timestamp timezone semantics and server-side incremental update filters.
4. Stable pagination/order and consistency while articles change.
5. Rate limits, timeout policy and retry behavior.
6. Attachment download access, broken image/link behavior and image-only instructions.
7. Comment availability, relevance and access rules.
8. Unpublished, removed, replaced and inaccessible article handling.
9. Retrieval quality, error-code normalization and verified section boundaries.

Anonymous access worked for tested requests at inspection time. This does not establish future availability or unrestricted access to other content.

## 8. Project progress and next learning checkpoint

- Completed: source discovery, scope selection, category inventory, 113 article detail fetches, metadata inspection, pagination and error-shape checks.
- Not started: application implementation, persistent ingestion storage, parsing pipeline, embeddings, retrieval or UI.
- Proposed next checkpoint: understand and reproduce **one article GET request**, then inspect JSON fields and HTML content locally.
- Subsequent work, after the learner verifies each checkpoint: define the canonical document model; build discovery and ingestion; then parsing, indexing and retrieval.
- Architecture choices remain proposals until discussed. No final architecture is recorded by this discovery document.

## 9. Snapshot inventories

The following appendices are generated from the inspected responses. Counts and metadata reflect the inspection snapshot, not live guarantees.

### A. Category tree

Format: category label | subtree article count | category ID.

```text
Synchronizations KB | 113 | 19a4ba64477502909091861f536d4379
  Knowledge base | 4 | 804e2eac1bb58690f3fc5287624bcbf8
    Duplicated information in the iModel | 2 | c92e6aac1bb58690f3fc5287624bcb24
      Moving files to the different folder in Project Share | 1 | 192e666847f102909091861f536d4365
    New materials are not added to an existing iModel | 1 | e12e666847f102909091861f536d43ab
  Supported File Formats | 3 | 882e2aac1bb58690f3fc5287624bcb78
    Geospatial Connector | 2 | 28dd22ac1bb58690f3fc5287624bcbd0
      Geospatial Connector ArcGIS OAuth2 support | 1 | 8f5e6e6847f102909091861f536d43bc
  Synchronization Knowledge Base | 53 | 473e6a6847f102909091861f536d4312
    Filtering | 1 | 3cf73c5a1bdabed0dc6db99f034bcb06
    Known Limitations | 1 | 935da26c1bb58690f3fc5287624bcb5f
    Synchronization Report | 20 | 1add22ac1bb58690f3fc5287624bcb6e
      Performance | 1 | d22f2a1e4703ba10e3378d53636d4390
      Compatibility | 1 | 12be7b31877e7a10e25dbb35dabb351d
      Toolkit Error | 1 | 5ee5ef48977a3a1081d373b0f053aff1
      Briefcase to iModel | 1 | cb55a9831b1ffe547171ff7e034bcb87
      Missing Data | 1 | 4c6d6ae447f102909091861f536d43fb
      Unsupported | 1 | 528deee447f102909091861f536d43e0
      Configuration | 1 | 8ba729c097becb9036d5f33ef053af7b
      Synchronization category | 1 | 98eda2ac1bb58690f3fc5287624bcb6e
      Business Properties | 1 | 559d6a6c1bb58690f3fc5287624bcb6f
      iModel Access | 1 | 75633c2f47c04350d5d91098c26d4340
      Inconsistent Data | 1 | 279d222847f102909091861f536d43f3
      Visual Fidelity | 2 | 299d6a6c1bb58690f3fc5287624bcb75
      Data Access | 1 | b4ed22ac1bb58690f3fc5287624bcb82
      Unexpected Data | 1 | 6e7d666c1bb58690f3fc5287624bcb1f
      Disk IO | 1 | ec86fa9687fe8f905bea87380cbb352c
      Corrupt Data | 1 | 75dd62ac1bb58690f3fc5287624bcb5c
    Status Details | 29 | a32eaaac1bb58690f3fc5287624bcbca
      Failed to Access Data Source | 1 | 013eeaac1bb58690f3fc5287624bcb77
      Source file pre-authenticated URL is expired | 1 | c14e6a6847f102909091861f536d43c4
      Access to Data Source Denied | 1 | 40dd2a2847f102909091861f536d4353
      Geodetic coordinate system not supported | 1 | 474e6eac1bb58690f3fc5287624bcbf1
      Schema Upgrade Failure | 1 | 4a4e6eac1bb58690f3fc5287624bcbca
      Essential iModel Connection Information | 1 | 4bddaa2847f102909091861f536d43da
      Failed to process the file | 1 | 8d5eaeac1bb58690f3fc5287624bcb32
      File is Protected | 1 | d25eaeac1bb58690f3fc5287624bcbde
      Workset Override Not Found | 1 | 103eeaac1bb58690f3fc5287624bcb2a
      Document Not Found | 1 | 4e5eaeac1bb58690f3fc5287624bcbe5
      Source file not found at location | 1 | 954e6a6847f102909091861f536d43c7
      Unrecognized Format | 1 | 515eaeac1bb58690f3fc5287624bcb36
      User is not authenticated | 1 | 1a4e6eac1bb58690f3fc5287624bcbd8
      File processing was canceled | 1 | e45e2eac1bb58690f3fc5287624bcb3f
      iModel Access was Forbidden | 1 | a85e2e6847f102909091861f536d433d
      Another User is Pushing | 1 | 255eaeac1bb58690f3fc5287624bcbc5
      iModel Not Found | 1 | a93ee66847f102909091861f536d43e2
      Unmap Input File | 1 | aa4e6eac1bb58690f3fc5287624bcbf9
      Datasource Authentication Type Is Not Supported | 1 | 2b4e6eac1bb58690f3fc5287624bcbf4
      Failed to orchestrate file processing retry | 1 | ae5eeeac1bb58690f3fc5287624bcb25
      Inconsistent URL | 1 | 2e2e6aac1bb58690f3fc5287624bcbe6
      Source file is not accessible | 1 | b54e6eac1bb58690f3fc5287624bcbc7
      Drawing File With Wrong Config | 1 | 713e2a6847f102909091861f536d4389
      Connector Lock Error | 1 | 383e2a6847f102909091861f536d4300
      All files have failed | 1 | 3e5e6e6847f102909091861f536d4348
      Unsupported IFC File | 1 | 2229610e9700f25436d5f33ef053af7c
  Synchronizations Wiki | 1 | 147e22a847f102909091861f536d4363
  Ways to export your data from an iTwin | 10 | 697e22a847f102909091861f536d43ba
    Export to IFC | 9 | 4dfde2ac1bb58690f3fc5287624bcbf8
      Exporting to IFC from the Connect Portal | 1 | e7ed6e2847f102909091861f536d4377
      Modifying Default Mapping for IFC Exports | 4 | 636de26c1bb58690f3fc5287624bcbf9
        Schema mapping functionality | 1 | e99e66ec1bb58690f3fc5287624bcbe7
        Schema mapping ProjectConfiguration properties | 1 | 2a1ee6ac1bb58690f3fc5287624bcb6c
        Schema mapping Global Variables | 1 | fd8ee2a847f102909091861f536d4313
      iTwin Portal IFC Exports | 1 | e9ed2e2847f102909091861f536d4342
  Ways to sync your data to an iTwin | 42 | 726de26c1bb58690f3fc5287624bcb05
    Hosted ProjectWise Automation Service | 1 | c7aee6a847f102909091861f536d4384
    Synchronization best practice | 11 | 0ccde62847f102909091861f536d432a
      Synchronizing RVM data | 1 | 4e6fabec47d7e650d5d91098c26d4389
      Synchronizing Plant Application Data | 1 | 739daa6c1bb58690f3fc5287624bcbad
      Synchronizing SmartPlant Instrumentation data | 4 | 89bd6e6c1bb58690f3fc5287624bcb9a
        How the iModel Connector for Smart Instrumentation Reads the Registry to find the Oracle Driver | 1 | 4fbdae6c1bb58690f3fc5287624bcb95
        How the iModel Connector for Smart Instrumentation reads the initools.ini to make an Oracle connecti | 1 | 16bda62847f102909091861f536d4312
        Connecting to an Oracle Database for Smart Instrumentation hosted on a different machine | 1 | 75bd6e6c1bb58690f3fc5287624bcbfe
      Synchronizing DGN data | 3 | 9f9daa6c1bb58690f3fc5287624bcba9
        Solid objects show as wireframe after conversion into an iModel | 1 | 971e266847f102909091861f536d4367
        Calculated Property missing in Design Review | 1 | 582e2aac1bb58690f3fc5287624bcbd8
      Synchronizing ProStructures data | 1 | f0edea2847f102909091861f536d4398
    Reality Data | 5 | 0f9e66a847f102909091861f536d43a4
      Attaching geolocated reality data from Context Capture (3MX, 3SM) | 1 | 850fa6e847f102909091861f536d4399
      Attaching a Geolocated Point Cloud | 1 | c6ee22e847f102909091861f536d43b7
      Attaching Non-Geolocated Reality data | 1 | 0e0fe2201bf58690f3fc5287624bcb1d
      Attaching local Geolocated Reality Mesh | 1 | b4ee22e847f102909091861f536d4367
    iTwin Synchronizer Client | 12 | e69e66ec1bb58690f3fc5287624bcbee
      Delete a connection in the iTwin Synchronizer Client | 1 | 81ce6aa847f102909091861f536d4347
      iTwin Synchronizer - Latest Version and Notes Listing | 1 | 063e2a6847f102909091861f536d438c
      Synchronize local changes | 3 | 44aee6ec1bb58690f3fc5287624bcb8b
        Create a named version | 1 | 5afe26e847f102909091861f536d43ec
        Settings | 1 | b1fe26e847f102909091861f536d438a
      Frequently Asked Questions (iTS) | 3 | 988e62a847f102909091861f536d43c7
        iTwin Synchronizer Job run Logs | 1 | 38de6ea847f102909091861f536d433d
        iTwin Synchronizer Install and Launch Logs | 1 | fb8ee2a847f102909091861f536d43a5
      Define local synchronization | 2 | a9aee6ec1bb58690f3fc5287624bcb1e
        Prerequisite for local sync | 1 | 85aea6a847f102909091861f536d4399
      Edit a connection in iTwin Synchronizer Client | 1 | 7bbeeaec1bb58690f3fc5287624bcb2a
    How to build your own synchronizer | 1 | ba2ea66847f102909091861f536d430a
    iTwin Synchronizer Portal | 11 | 77fea2201bf58690f3fc5287624bcb67
      Edit a connection | 1 | c0ee6eec1bb58690f3fc5287624bcbcc
      Delete a connection | 1 | 938ee2a847f102909091861f536d4330
      Synchronize your connection | 2 | 980f22201bf58690f3fc5287624bcbe5
        Transfer the ownership | 1 | 928ee2a847f102909091861f536d4317
      Integrations | 2 | a89e26a847f102909091861f536d4333
        Migrate PW Legacy connections | 1 | 6c0f22201bf58690f3fc5287624bcbe8
      Creating a connection | 3 | f2ce2eec1bb58690f3fc5287624bcbb2
        Specify a connector | 1 | 57fe66e847f102909091861f536d43c2
        Match files based on name pattern | 1 | 5ede6ea847f102909091861f536d4341
      Technical requirements | 1 | b97ea2ec1bb58690f3fc5287624bcbe1
```

### B. Article inventory

HTML characters count normalized HTML; list-based content sections are joined for this measurement. Updated values below are raw source values with timezone semantics still unverified.

| Article | Title | Category path below Synchronizations KB | Updated (raw) | HTML characters |
|---|---|---|---|---:|
| [KB0037633](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=9fbebad71b23ee14c864a683604bcbb2) | Default Mapping File for IFC Exports | Ways to export your data from an iTwin → Export to IFC | 2025-08-29 12:48:00 | 2710 |
| [KB0041665](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=c656f7741b545e50039521fcbc4bcb9f) | Visual Fidelity | Synchronization Knowledge Base → Synchronization Report → Visual Fidelity | 2024-08-26 12:46:16 | 6871 |
| [KB0041879](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=d6188a749790579036d5f33ef053af9e) | Knowledge Base for Exports | Ways to export your data from an iTwin → Export to IFC | 2026-10-30 13:29:39 | 6599 |
| [KB0042644](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=784ff1f69709da10afb952800153af1b) | Resolving the file is already synchronized using a different connector error | Synchronization Knowledge Base → Status Details | 2025-12-16 15:18:59 | 1103 |
| [KB0046974](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=3c22438d476e0f147798d4fe536d4357) | How to Synchronize PDMS/E3D data using RVM files | Ways to sync your data to an iTwin → Synchronization best practice → Synchronizing RVM data | 2026-08-05 12:32:12 | 10808 |
| [KB0047521](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=0fb82d8a9700f25436d5f33ef053affc) | Unsupported IFC File | Synchronization Knowledge Base → Status Details → Unsupported IFC File | 2025-09-19 05:54:22 | 1108 |
| [KB0048493](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=7b7a41e24775fe10e3378d53636d4323) | Revit Link Issues | Synchronization Knowledge Base → Synchronization Report | 2025-12-16 17:42:40 | 2168 |
| [KB0048507](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=f51082ae47313250e3378d53636d436e) | Connection Has No Input Files | Synchronization Knowledge Base | 2025-12-16 20:48:11 | 531 |
| [KB0048736](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=d7e56f1d9745db500b8af4f3a253afd1) | Filtering issues in Synchronization | Synchronization Knowledge Base → Filtering | 2026-12-08 16:30:06 | 6821 |
| [KB0048955](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=8919de0687455f505d587556cebb356a) | Synchronization errors due to an issue in the Toolkit | Synchronization Knowledge Base → Synchronization Report → Toolkit Error | 2026-12-10 18:44:25 | 1365 |
| [KB0049012](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=bf3d569b47538f90557fd8de536d4345) | Spatial Alignment Issues | Synchronization Knowledge Base → Synchronization Report | 2026-09-18 17:21:33 | 35436 |
| [KB0049026](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=7750bb559749db500b8af4f3a253af81) | Compatibility | Synchronization Knowledge Base → Synchronization Report → Compatibility | 2026-12-08 17:19:45 | 8499 |
| [KB0049155](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=6c7d6e124703ba10e3378d53636d4334) | Performance | Synchronization Knowledge Base → Synchronization Report → Performance | 2026-02-16 08:54:31 | 2176 |
| [KB0049392](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=aefda39d97c5db500b8af4f3a253af17) | Briefcase to iModel | Synchronization Knowledge Base → Synchronization Report → Briefcase to iModel | 2026-12-08 16:58:32 | 5344 |
| [KB0049731](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=ad9f88cf87bf76545bea87380cbb35cd) | Unsupported OpenTower File | Synchronization Knowledge Base → Status Details | 2026-03-28 12:46:53 | 1078 |
| [KB0049900](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=797a21dc87188f50416dcbb7dabb355f) | iModel Access | Synchronization Knowledge Base → Synchronization Report → iModel Access | 2026-04-13 03:12:16 | 840 |
| [KB0051450](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=f08e442d87ae8f545bea87380cbb350e) | Schema Configuration Issue (dynamicSchemaImportError) | Ways to sync your data to an iTwin → Hosted ProjectWise Automation Service | 2026-08-06 12:45:00 | 4664 |
| [KB0051795](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=f87b046997011f500b8af4f3a253afae) | Disk IO | Synchronization Knowledge Base → Synchronization Report → Disk IO | 2026-12-08 19:10:44 | 41640 |
| [KB0051806](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=1d4426fb1bb6c350c864a683604bcb85) | Configuration | Synchronization Knowledge Base → Synchronization Report → Configuration | 2026-08-26 09:41:14 | 975 |
| [KB0098312](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=3821a62d47a30fd066e9cd9bd36d4343) | Known Limitations | Synchronization Knowledge Base → Known Limitations | 2026-09-25 19:20:27 | 17004 |
| [KB0098314](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=f84334a347f85f90e3378d53636d430e) | Missing Data | Synchronization Knowledge Base → Synchronization Report → Missing Data | 2026-12-02 19:40:19 | 119865 |
| [KB0098316](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=216893e797695ad081d373b0f053af0d) | Ways to sync your data to an iTwin | Ways to sync your data to an iTwin | 2024-11-05 02:59:12 | 3834 |
| [KB0098317](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=488811e987dd4750012199383cbb352a) | Modifying Default Mapping for IFC Exports | Ways to export your data from an iTwin → Export to IFC → Modifying Default Mapping for IFC Exports | 2026-10-30 13:34:20 | 17636 |
| [KB0098320](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=f2234e42874d1f505d587556cebb35e5) | Unexpected Data | Synchronization Knowledge Base → Synchronization Report → Unexpected Data | 2026-12-10 17:13:23 | 10880 |
| [KB0098325](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=b1c0928e87815f505d587556cebb3510) | Unsupported | Synchronization Knowledge Base → Synchronization Report → Unsupported | 2026-12-10 18:42:02 | 39673 |
| [KB0098327](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=9d5ea3dd97c5db500b8af4f3a253afab) | Business Properties | Synchronization Knowledge Base → Synchronization Report → Business Properties | 2026-12-08 17:07:06 | 77502 |
| [KB0098329](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=0cb6ca0687cd1f505d587556cebb355c) | Visual Fidelity | Synchronization Knowledge Base → Synchronization Report → Visual Fidelity | 2026-12-10 17:31:50 | 21639 |
| [KB0098330](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=6812bf64471be650d5d91098c26d4394) | Synchronizing DGN data | Ways to sync your data to an iTwin → Synchronization best practice → Synchronizing DGN data | 2025-08-08 17:09:10 | 6002 |
| [KB0098331](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=0f7535c287051f505d587556cebb35c3) | Inconsistent Data | Synchronization Knowledge Base → Synchronization Report → Inconsistent Data | 2026-12-10 17:02:29 | 100763 |
| [KB0098332](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=c180f3a0471be650d5d91098c26d43af) | Synchronizing Plant Application Data | Ways to sync your data to an iTwin → Synchronization best practice → Synchronizing Plant Application Data | 2025-08-08 17:03:14 | 3740 |
| [KB0098337](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=67217324471be650d5d91098c26d431e) | Synchronizing SmartPlant Instrumentation data | Ways to sync your data to an iTwin → Synchronization best practice → Synchronizing SmartPlant Instrumentation data | 2025-08-08 17:05:02 | 1195 |
| [KB0098339](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=cebd662847f102909091861f536d438a) | Connecting to an Oracle Database for Smart Instrumentation hosted on a different machine | Ways to sync your data to an iTwin → Synchronization best practice → Synchronizing SmartPlant Instrumentation data → Connecting to an Oracle Database for Smart Instrumentation hosted on a different machine | 2024-04-29 11:21:10 | 5699 |
| [KB0098340](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=2ebda62847f102909091861f536d4300) | How the iModel Connector for Smart Instrumentation reads the initools.ini to make an Oracle connecti | Ways to sync your data to an iTwin → Synchronization best practice → Synchronizing SmartPlant Instrumentation data → How the iModel Connector for Smart Instrumentation reads the initools.ini to make an Oracle connecti | 2024-04-29 11:21:09 | 4087 |
| [KB0098342](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=5bbdae6c1bb58690f3fc5287624bcba1) | How the iModel Connector for Smart Instrumentation Reads the Registry to find the Oracle Driver | Ways to sync your data to an iTwin → Synchronization best practice → Synchronizing SmartPlant Instrumentation data → How the iModel Connector for Smart Instrumentation Reads the Registry to find the Oracle Driver | 2024-04-29 11:21:09 | 1854 |
| [KB0098343](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=4f1e4f8287b7cb50abaf2fc6cebb356d) | Synchronization best practice | Ways to sync your data to an iTwin → Synchronization best practice | 2026-10-09 20:03:40 | 13003 |
| [KB0098347](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=94dd2a2847f102909091861f536d439c) | Access to Data Source Denied | Synchronization Knowledge Base → Status Details → Access to Data Source Denied | 2024-04-29 11:21:09 | 1021 |
| [KB0098348](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=e0dd2a2847f102909091861f536d43a3) | Geospatial Connector | Supported File Formats → Geospatial Connector | 2024-04-29 11:21:10 | 21470 |
| [KB0098350](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=5c420c25978ddb500b8af4f3a253afbb) | Corrupt Data | Synchronization Knowledge Base → Synchronization Report → Corrupt Data | 2026-12-08 18:36:08 | 29067 |
| [KB0098352](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=16674631470b47507798d4fe536d43b1) | Bentley Infrastructure Cloud iTwin Synchronization Report Errors | Synchronization Knowledge Base → Synchronization Report | 2026-09-02 10:45:21 | 10862 |
| [KB0098353](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=83ddaa2847f102909091861f536d43de) | Essential iModel Connection Information | Synchronization Knowledge Base → Status Details → Essential iModel Connection Information | 2024-04-29 11:21:09 | 1308 |
| [KB0098355](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=7aaad6ca87455f505d587556cebb35ff) | Synchronization category | Synchronization Knowledge Base → Synchronization Report → Synchronization category | 2026-12-10 18:56:40 | 29395 |
| [KB0098356](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=1dd6002997cddb500b8af4f3a253af92) | Data Access | Synchronization Knowledge Base → Synchronization Report → Data Access | 2026-12-08 19:02:17 | 3922 |
| [KB0098357](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=34a13364471be650d5d91098c26d43b8) | Synchronizing ProStructures data | Ways to sync your data to an iTwin → Synchronization best practice → Synchronizing ProStructures data | 2025-08-08 17:07:01 | 2248 |
| [KB0098359](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=b222fa6347e84f18557fd8de536d4300) | iTwin Portal IFC Exports | Ways to export your data from an iTwin → Export to IFC → iTwin Portal IFC Exports | 2026-05-05 19:44:22 | 3020 |
| [KB0098360](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=ab22fe6347e84f18557fd8de536d431c) | Exporting to IFC from the Connect Portal | Ways to export your data from an iTwin → Export to IFC → Exporting to IFC from the Connect Portal | 2026-05-05 19:44:30 | 2896 |
| [KB0098362](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=ac7c372f97d68614afb952800153afb5) | Export to IFC | Ways to export your data from an iTwin → Export to IFC | 2024-08-23 17:09:25 | 556 |
| [KB0098374](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=7a1e626847f102909091861f536d4381) | Schema mapping ProjectConfiguration properties | Ways to export your data from an iTwin → Export to IFC → Modifying Default Mapping for IFC Exports → Schema mapping ProjectConfiguration properties | 2024-04-29 11:21:09 | 7860 |
| [KB0098375](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=6f1e266847f102909091861f536d4382) | Solid objects show as wireframe after conversion into an iModel | Ways to sync your data to an iTwin → Synchronization best practice → Synchronizing DGN data → Solid objects show as wireframe after conversion into an iModel | 2024-04-29 11:21:09 | 1873 |
| [KB0098377](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=9dbb534497c51b140b8af4f3a253af77) | Supported File Formats | Supported File Formats | 2026-12-04 18:26:38 | 53075 |
| [KB0098378](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=a02e2aac1bb58690f3fc5287624bcb87) | Calculated Property missing in Design Review | Ways to sync your data to an iTwin → Synchronization best practice → Synchronizing DGN data → Calculated Property missing in Design Review | 2024-04-29 11:21:09 | 542 |
| [KB0098379](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=192e6aac1bb58690f3fc5287624bcb28) | Duplicated information in the iModel | Knowledge base → Duplicated information in the iModel | 2024-04-29 11:21:08 | 492 |
| [KB0098380](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=a12e266847f102909091861f536d430e) | Moving files to the different folder in Project Share | Knowledge base → Duplicated information in the iModel → Moving files to the different folder in Project Share | 2024-04-29 11:21:09 | 650 |
| [KB0098382](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=312e666847f102909091861f536d43a1) | New materials are not added to an existing iModel | Knowledge base → New materials are not added to an existing iModel | 2024-04-29 11:21:09 | 985 |
| [KB0098383](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=6a2e6aac1bb58690f3fc5287624bcbea) | Inconsistent URL | Synchronization Knowledge Base → Status Details → Inconsistent URL | 2024-04-29 11:21:09 | 839 |
| [KB0098384](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=c72eaaac1bb58690f3fc5287624bcb22) | How to build your own synchronizer | Ways to sync your data to an iTwin → How to build your own synchronizer | 2024-04-29 11:21:10 | 5861 |
| [KB0098385](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=fb2ee66847f102909091861f536d43e7) | Status Details | Synchronization Knowledge Base → Status Details | 2024-04-29 11:21:10 | 11628 |
| [KB0098387](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=5c3eeaac1bb58690f3fc5287624bcb2d) | Workset Override Not Found | Synchronization Knowledge Base → Status Details → Workset Override Not Found | 2024-04-29 11:21:09 | 901 |
| [KB0098388](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=cfbdcb7e87fd72545d587556cebb35da) | Connector Lock Error | Synchronization Knowledge Base → Status Details → Connector Lock Error | 2025-12-17 21:00:37 | 1696 |
| [KB0098389](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=953ee66847f102909091861f536d43d5) | Failed to Access Data Source | Synchronization Knowledge Base → Status Details → Failed to Access Data Source | 2024-04-29 11:21:09 | 1113 |
| [KB0098390](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=e13ee66847f102909091861f536d43e6) | iModel Not Found | Synchronization Knowledge Base → Status Details → iModel Not Found | 2024-04-29 11:21:10 | 668 |
| [KB0098392](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=4a3eeaac1bb58690f3fc5287624bcbfa) | Drawing File With Wrong Config | Synchronization Knowledge Base → Status Details → Drawing File With Wrong Config | 2024-04-29 11:21:09 | 1191 |
| [KB0098393](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=36008b161b95e69074968730604bcb26) | iTwin Synchronizer - Latest Version and Notes Listing | Ways to sync your data to an iTwin → iTwin Synchronizer Client → iTwin Synchronizer - Latest Version and Notes Listing | 2025-05-06 13:54:12 | 9910 |
| [KB0098394](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=9f3e6a6847f102909091861f536d4315) | Synchronization Knowledge Base | Synchronization Knowledge Base | 2024-04-29 11:21:09 | 2562 |
| [KB0098395](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=87d304ae875fa690abaf2fc6cebb35a0) | Knowledge base | Knowledge base | 2025-08-14 04:59:51 | 18678 |
| [KB0098397](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=dd4e6a6847f102909091861f536d43d1) | Source file pre-authenticated URL is expired | Synchronization Knowledge Base → Status Details → Source file pre-authenticated URL is expired | 2024-04-29 11:21:10 | 767 |
| [KB0098398](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=ed4e6a6847f102909091861f536d43d6) | Source file not found at location | Synchronization Knowledge Base → Status Details → Source file not found at location | 2024-04-29 11:21:10 | 836 |
| [KB0098399](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=f94e6a6847f102909091861f536d4360) | Source file is not accessible | Synchronization Knowledge Base → Status Details → Source file is not accessible | 2024-04-29 11:21:10 | 619 |
| [KB0098400](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=024eaa6847f102909091861f536d4388) | Schema Upgrade Failure | Synchronization Knowledge Base → Status Details → Schema Upgrade Failure | 2024-04-29 11:21:08 | 985 |
| [KB0098401](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=624e6eac1bb58690f3fc5287624bcbdc) | User is not authenticated | Synchronization Knowledge Base → Status Details → User is not authenticated | 2024-04-29 11:21:09 | 1459 |
| [KB0098403](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=ba4eaa6847f102909091861f536d436f) | Unmap Input File | Synchronization Knowledge Base → Status Details → Unmap Input File | 2024-04-29 11:21:10 | 1290 |
| [KB0098404](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=d34eaa6847f102909091861f536d4377) | Geodetic coordinate system not supported | Synchronization Knowledge Base → Status Details → Geodetic coordinate system not supported | 2024-04-29 11:21:10 | 1204 |
| [KB0098405](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=734e6eac1bb58690f3fc5287624bcbf8) | Datasource Authentication Type Is Not Supported | Synchronization Knowledge Base → Status Details → Datasource Authentication Type Is Not Supported | 2024-04-29 11:21:09 | 1520 |
| [KB0098407](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=a05e2e6847f102909091861f536d4330) | File processing was canceled | Synchronization Knowledge Base → Status Details → File processing was canceled | 2024-04-29 11:21:09 | 862 |
| [KB0098408](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=305e2eac1bb58690f3fc5287624bcb43) | iModel Access was Forbidden | Synchronization Knowledge Base → Status Details → iModel Access was Forbidden | 2024-04-29 11:21:09 | 661 |
| [KB0098409](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=8d5eaeac1bb58690f3fc5287624bcbb5) | Failed to process the file | Synchronization Knowledge Base → Status Details → Failed to process the file | 2024-04-29 11:21:09 | 1267 |
| [KB0098410](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=9a30b70f9743fe50afb952800153af9b) | Unrecognized Format | Synchronization Knowledge Base → Status Details → Unrecognized Format | 2026-02-20 16:53:31 | 11302 |
| [KB0098412](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=715eaeac1bb58690f3fc5287624bcbcd) | Another User is Pushing | Synchronization Knowledge Base → Status Details → Another User is Pushing | 2024-04-29 11:21:09 | 1496 |
| [KB0098413](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=c25e6e6847f102909091861f536d4303) | Document Not Found | Synchronization Knowledge Base → Status Details → Document Not Found | 2024-04-29 11:21:10 | 1239 |
| [KB0098414](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=d00879e7475c7618d5d91098c26d43ea) | File is Protected | Synchronization Knowledge Base → Status Details → File is Protected | 2025-10-07 07:39:49 | 1034 |
| [KB0098415](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=b25e6e6847f102909091861f536d4344) | Failed to orchestrate file processing retry | Synchronization Knowledge Base → Status Details → Failed to orchestrate file processing retry | 2024-04-29 11:21:09 | 1120 |
| [KB0098417](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=0b5e6e6847f102909091861f536d43ae) | All files have failed | Synchronization Knowledge Base → Status Details → All files have failed | 2024-04-29 11:21:08 | 704 |
| [KB0098418](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=df5eeeac1bb58690f3fc5287624bcb2e) | Geospatial Connector ArcGIS OAuth2 support | Supported File Formats → Geospatial Connector → Geospatial Connector ArcGIS OAuth2 support | 2024-04-29 11:21:10 | 2989 |
| [KB0098422](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=6c7ea2ec1bb58690f3fc5287624bcb39) | Synchronizations Wiki | Synchronizations Wiki | 2024-04-29 11:21:09 | 5846 |
| [KB0098424](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=e57e22a847f102909091861f536d43e6) | Ways to export your data from an iTwin | Ways to export your data from an iTwin | 2024-04-29 11:21:10 | 81 |
| [KB0098425](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=827ea2ec1bb58690f3fc5287624bcbdd) | Technical requirements | Ways to sync your data to an iTwin → iTwin Synchronizer Portal → Technical requirements | 2024-04-29 11:21:09 | 1324 |
| [KB0098428](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=688ee2ec1bb58690f3fc5287624bcbf8) | Frequently Asked Questions (iTS) | Ways to sync your data to an iTwin → iTwin Synchronizer Client → Frequently Asked Questions (iTS) | 2024-04-29 11:21:09 | 7394 |
| [KB0098429](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=068ea2a847f102909091861f536d43ce) | Schema mapping Global Variables | Ways to export your data from an iTwin → Export to IFC → Modifying Default Mapping for IFC Exports → Schema mapping Global Variables | 2024-04-29 11:21:08 | 1767 |
| [KB0098430](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=228e66ec1bb58690f3fc5287624bcb3d) | Transfer the ownership | Ways to sync your data to an iTwin → iTwin Synchronizer Portal → Synchronize your connection → Transfer the ownership | 2024-04-29 11:21:09 | 1854 |
| [KB0098433](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=278e66ec1bb58690f3fc5287624bcb91) | Delete a connection | Ways to sync your data to an iTwin → iTwin Synchronizer Portal → Delete a connection | 2024-04-29 11:21:09 | 1358 |
| [KB0098434](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=109e66ec1bb58690f3fc5287624bcb8b) | iTwin Synchronizer Install and Launch Logs | Ways to sync your data to an iTwin → iTwin Synchronizer Client → Frequently Asked Questions (iTS) → iTwin Synchronizer Install and Launch Logs | 2024-04-29 11:21:08 | 1048 |
| [KB0098436](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=f49ee2a847f102909091861f536d43b1) | Integrations | Ways to sync your data to an iTwin → iTwin Synchronizer Portal → Integrations | 2024-04-29 11:21:10 | 4506 |
| [KB0098437](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=659e26a847f102909091861f536d43ef) | Schema mapping functionality | Ways to export your data from an iTwin → Export to IFC → Modifying Default Mapping for IFC Exports → Schema mapping functionality | 2024-04-29 11:21:09 | 4739 |
| [KB0098438](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=1849d652972aa29081d373b0f053aff4) | iTwin Synchronizer Client | Ways to sync your data to an iTwin → iTwin Synchronizer Client | 2025-07-07 14:29:02 | 4947 |
| [KB0098439](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=db9e66a847f102909091861f536d43c3) | Reality Data | Ways to sync your data to an iTwin → Reality Data | 2024-04-29 11:21:10 | 4063 |
| [KB0098440](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=44aea6a847f102909091861f536d432f) | Synchronize local changes | Ways to sync your data to an iTwin → iTwin Synchronizer Client → Synchronize local changes | 2024-04-29 11:21:09 | 3554 |
| [KB0098442](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=ddaea6a847f102909091861f536d439c) | Prerequisite for local sync | Ways to sync your data to an iTwin → iTwin Synchronizer Client → Define local synchronization → Prerequisite for local sync | 2024-04-29 11:21:10 | 3322 |
| [KB0098443](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=7daee6ec1bb58690f3fc5287624bcba3) | Define local synchronization | Ways to sync your data to an iTwin → iTwin Synchronizer Client → Define local synchronization | 2024-04-29 11:21:09 | 4794 |
| [KB0098447](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=00ceaaa847f102909091861f536d4376) | Edit a connection in iTwin Synchronizer Client | Ways to sync your data to an iTwin → iTwin Synchronizer Client → Edit a connection in iTwin Synchronizer Client | 2024-04-29 11:21:08 | 9224 |
| [KB0098449](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=19ceaaa847f102909091861f536d437d) | Delete a connection in the iTwin Synchronizer Client | Ways to sync your data to an iTwin → iTwin Synchronizer Client → Delete a connection in the iTwin Synchronizer Client | 2024-04-29 11:21:08 | 3296 |
| [KB0098451](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=8bceeaa847f102909091861f536d43cf) | Creating a connection | Ways to sync your data to an iTwin → iTwin Synchronizer Portal → Creating a connection | 2024-04-29 11:21:09 | 5541 |
| [KB0098453](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=81de6eec1bb58690f3fc5287624bcbc3) | iTwin Synchronizer Job run Logs | Ways to sync your data to an iTwin → iTwin Synchronizer Client → Frequently Asked Questions (iTS) → iTwin Synchronizer Job run Logs | 2024-04-29 11:21:09 | 813 |
| [KB0098454](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=aede6ea847f102909091861f536d4389) | Match files based on name pattern | Ways to sync your data to an iTwin → iTwin Synchronizer Portal → Creating a connection → Match files based on name pattern | 2024-04-29 11:21:09 | 6124 |
| [KB0098456](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=00eeeea847f102909091861f536d43c3) | Edit a connection | Ways to sync your data to an iTwin → iTwin Synchronizer Portal → Edit a connection | 2024-04-29 11:21:08 | 2074 |
| [KB0098457](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=85eeeeec1bb58690f3fc5287624bcb70) | Attaching local Geolocated Reality Mesh | Ways to sync your data to an iTwin → Reality Data → Attaching local Geolocated Reality Mesh | 2024-04-29 11:21:09 | 1829 |
| [KB0098459](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=d6ee22201bf58690f3fc5287624bcb7b) | Attaching a Geolocated Point Cloud | Ways to sync your data to an iTwin → Reality Data → Attaching a Geolocated Point Cloud | 2024-04-29 11:21:10 | 1391 |
| [KB0098461](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=0afe26e847f102909091861f536d4306) | Settings | Ways to sync your data to an iTwin → iTwin Synchronizer Client → Synchronize local changes → Settings | 2024-04-29 11:21:08 | 1089 |
| [KB0098463](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=a2fe26e847f102909091861f536d43f0) | Create a named version | Ways to sync your data to an iTwin → iTwin Synchronizer Client → Synchronize local changes → Create a named version | 2024-04-29 11:21:09 | 1325 |
| [KB0098465](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=6bfe66e847f102909091861f536d435e) | Specify a connector | Ways to sync your data to an iTwin → iTwin Synchronizer Portal → Creating a connection → Specify a connector | 2024-04-29 11:21:09 | 70 |
| [KB0098466](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=3ffee2e847f102909091861f536d43c8) | iTwin Synchronizer Portal | Ways to sync your data to an iTwin → iTwin Synchronizer Portal | 2024-04-29 11:21:09 | 1488 |
| [KB0098467](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=a80fa6e847f102909091861f536d43c2) | Synchronize your connection | Ways to sync your data to an iTwin → iTwin Synchronizer Portal → Synchronize your connection | 2024-04-29 11:21:09 | 70 |
| [KB0098468](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=b80fa6e847f102909091861f536d43c7) | Migrate PW Legacy connections | Ways to sync your data to an iTwin → iTwin Synchronizer Portal → Integrations → Migrate PW Legacy connections | 2024-04-29 11:21:09 | 917 |
| [KB0098469](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=950fa2201bf58690f3fc5287624bcbd5) | Attaching geolocated reality data from Context Capture (3MX, 3SM) | Ways to sync your data to an iTwin → Reality Data → Attaching geolocated reality data from Context Capture (3MX, 3SM) | 2024-04-29 11:21:09 | 1418 |
| [KB0098470](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=de0fa2201bf58690f3fc5287624bcbe3) | Attaching Non-Geolocated Reality data | Ways to sync your data to an iTwin → Reality Data → Attaching Non-Geolocated Reality data | 2024-04-29 11:21:10 | 1889 |
