# ServiceNow articles ka data kaisa dikhta hai?

Practical 10 · 19 December 2026 ka PostgreSQL inspection · Synchronizations KB

[MVP list](../../config/mvp_articles.json) ke **16/16 articles** database mein mile. Har article ka latest raw snapshot version 1 tha. Inmein `result.content` ke **do JSON types** mile. Tables, images aur links us content ke andar hain. Ek article mein ye sab saath bhi ho sakte hain.

| JSON mein `result.content` | Python mein | Articles | HTML kahan hai? |
|---|---|---:|---|
| String | `str` | 15 | Seedha `result.content` mein |
| Array | Validation ke baad `list[ContentSection]` | 1 | Har item ke apne `content` mein |

## Webpage aur response ko kaise compare karein

Neeche article title par click karne se Bentley ka webpage khulta hai. Uske neeche usi article ke saved response ka chhota hissa hai. Indentation aur kuch whitespace padhne ke liye adjust kiye hain. `…` ka matlab hai ki beech ka text ya markup chhota kiya hai.

```text
Detail API     GET /api/sn_km_api/knowledge/articles/{article_number}
PostgreSQL     raw_documents.raw_payload
                          └── result
                               ├── number
                               ├── short_description
                               └── content
```

Neeche ke examples existing snapshots se hain. [Source audit](../data-source-discovery.md) mein poori 113-article branch ki inventory hai. [Response models](../servicenow-response-models.md) mein JSON fields ka Python mapping hai.

## 1. Simple troubleshooting — Issue, Cause, Solution

[KB0098389 · Failed to Access Data Source](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=953ee66847f102909091861f536d43d5)

Webpage par **Issue** ek section ka title dikhta hai. HTML mein ye paragraph ke andar bold text hai. Uske baad alag bullet list hai.

```html
<p><span><strong>Issue:</strong></span></p>
<ul>
  <li><span>Synchronization was not able to access the datasource to collect files for processing and failed.</span></li>
</ul>
```

Isi string mein error message `<h2>` mein hai. Cause aur Solution bhi Issue jaisi labels hain. Solution mein chaar bullets aur ek Bentley support link hai.

## 2. Structured Q&A — do alag JSON objects

[KB0042644 · Resolving the file is already synchronized using a different connector error](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=784ff1f69709da10afb952800153af1b)

Ye MVP ka eklauta array hai. Neeche sirf selected fields hain. Pehle item ka label Question hai aur doosre ka Answer. Dono ke andar apna HTML hai.

```json
{
  "result": {
    "number": "KB0042644",
    "content": [
      {
        "label": "Question",
        "column": "kb_question",
        "type": "html",
        "content": "<h3>Error message:</h3>\r\n<p><strong>Error: DgnV8Bridge_0003</strong></p>…"
      },
      {
        "label": "Answer",
        "column": "kb_answer",
        "type": "html",
        "content": "<h3>Issue:</h3>\r\n<p>Users attempting to synchronize files across services or platforms may enco…"
      }
    ]
  }
}
```

## 3. Lamba article — table of contents aur internal links

[KB0098314 · Missing Data](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=f84334a347f85f90e3378d53636d430e)

Ek hi HTML string mein **119,865 characters**, 64 hyperlinks aur 11 image tags mile. Response mein 20 attachment metadata entries bhi thi.

```html
<h2>Table of Contents</h2>
<ul>
  <li>Missing Materials
    <ul>
      <li><a href="#DgnV8_0056" rel="nofollow">Warning: DgnV8_0056</a></li>
      <li><a href="#DgnV8_0058">Warning: DgnV8_0058</a></li>
    </ul>
  </li>
</ul>
```

Yahan `href="#DgnV8_0056"` isi page ke ek section ka reference hai. Table of Contents nested list hai. Is article mein HTML `<table>` ki count zero thi.

## 4. Ek section mein multiple error codes

[KB0098331 · Inconsistent Data](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=0f7535c287051f505d587556cebb35c3)

Table of contents mein ek link hai. Aage usi page par uska target milta hai.

```html
<a href="#ifc_0020" rel="nofollow">Error: Ifc_0020, Ifc_0021</a>
…
<h3 id="mcetoc_1h8bq89ub1"><a id="ifc_0020"></a>Error: Ifc_0020, Ifc_0021</h3>
```

Anchor ID `ifc_0020` hai. Visible heading mein do codes hain, `Ifc_0020` aur `Ifc_0021`.

## 5. Supported formats — multiple tables

[KB0098377 · Supported File Formats](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=9dbb534497c51b140b8af4f3a253af77)

Is article mein paanch tables hain. Pehli table ki first row mein column names hain. HTML mein inke liye bhi ordinary `<td>` cells use hui hain.

```html
<tr>
  <td style="text-align: center;">Design Applications</td>
  <td style="text-align: center;">File Extensions</td>
  <td style="text-align: center;">Connection Type</td>
  <td style="text-align: center;">iTwin Synchronizer Client</td>
  <td style="text-align: center;">Supported Versions</td>
</tr>
<tr>
  <td>OpenRoads ConceptStation</td>
  …
</tr>
```

### Merged tables ka before aur after

KB0098377 ki table 3 mein pehli row ka `iTwin Synchronizer` do columns cover karta hai. Doosri row ke `Client` aur `Portal` unhi columns ke labels hain. Pehle Markdown mein dono labels ek alag data row ban rahe the.

[expand_table()](../../rag/processing/tables.py#L10) har occupied position par original HTML cell ka reference rakhta hai. [flatten_table()](../../rag/processing/tables.py#L90) header levels ko column-wise jodta hai. Ek hi cell poori height mein repeat ho toh heading ek baar aati hai. Table 2 mein do adjacent columns har row mein wahi cell share karte hain, isliye output mein ek column hai.

Table 3 ka verified output excerpt

| 3rd Party Design Applications | File Extensions | Connection Type | iTwin Synchronizer - Client | iTwin Synchronizer - Portal | Application | Supported Versions |
|---|---|---|---|---|---|---|
| AutoCAD | dwg, dxf | AutoCAD Dwg | • | • | | 2015 - 2026 |

20 December 2026 ke read-only check mein 16 snapshots se 10 tables mili. Sabhi tables mein output rows ki width consistent thi. Simple tables mein explicit heading missing ho toh pehli row ko header maana hai. Ambiguous merged layouts, nested tables ya invalid spans par converter warning deta hai aur HTML ko fenced code block mein rakhta hai. Original JSONB snapshot unchanged rehta hai.

## 6. Screenshots aur attachment references

[KB0098348 · Geospatial Connector](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=e0dd2a2847f102909091861f536d43a3)

HTML mein saat image tags mile. Response mein saat attachment metadata entries bhi thi. Neeche ek image ka relative reference hai. `alt` mein sirf ek space hai.

```html
<img alt=" " src="34dd22ac1bb58690f3fc5287624bcbd4.iix" />
```

[Missing Data](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=f84334a347f85f90e3378d53636d430e) mein doosra format mila.

```html
<img src="/sys_attachment.do?sys_id=4943b4a347f85f90e3378d53636d430f" width="310" height="74">
```

Dono snippets mein image ka address hai. Inspection ke dauraan image ya attachment download nahi kiya gaya.

### Image aur attachment ka match

[extract_images()](../../rag/processing/images.py) ko validated article content aur **usi snapshot** ka `raw_payload["result"].get("attachments")` milta hai. Ek image ki list position aur uski attachment ki position alag ho sakti hain. Isliye matching exact `sys_id` par hoti hai. Q&A mein section label aur har image ka source order bhi rehta hai.

Geospatial Connector ki pehli image ka actual preview

```json
{
  "src": "34dd22ac1bb58690f3fc5287624bcbd4.iix",
  "alt_text": null,
  "attachment_id": "34dd22ac1bb58690f3fc5287624bcbd4",
  "matched": true,
  "file_name": "pastedimage1618237788302v2.png",
  "size_bytes": 14935,
  "section": null
}
```

Missing Data mein upar wale `/sys_attachment.do` URL se ID mili, lekin us ID ki entry attachment list mein nahi mili. Isliye `matched=false`, filename aur size null hain. Original reference aur warning dono output mein hain. Missing match se image ki actual availability confirm nahi hoti.

21 December 2026 ke read-only check mein 16 articles ke 27 image references Markdown mein mile. 24 match hue aur 3 warnings aayi (KB0098314 mein 1, KB0098331 mein 2). 36 attachment entries mein se 12 kisi inline image se match nahi hui. Saari entries `media.attachments` mein rehti hain. Preview memory mein banta hai. Image files download nahi hoti.

## 7. Doosre KB articles ke links

[KB0098352 · Bentley Infrastructure Cloud iTwin Synchronization Report Errors](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=16674631470b47507798d4fe536d43b1)

Is article mein 63 hyperlinks hain. Neeche do links alag KB numbers ko point karte hain.

```html
<li><a href="https://bentleysystems.service-now.com/community?id=kb_article&amp;sysparm_article=KB0098347">Access To Data Source Denied</a></li>
<li><a href="https://bentleysystems.service-now.com/community?id=kb_article&amp;sysparm_article=KB0098417">All Files Have Failed</a></li>
```

`KB0098347` MVP mein hai. `KB0098417` ka link yahan hai, lekin woh 16-article list ke bahar hai.

### Link extraction ka actual output

[extract_links()](../../rag/processing/links.py) original HTML ke har non-empty `a[href]` ko source order mein padhta hai. Q&A mein pehle Question aur phir Answer ke links aate hain. Repeated links alag occurrences hain. Anchor targets jaise `<a id="section">` mein href nahi hai, isliye woh count mein nahi aate.

```json
{
  "text": "Access To Data Source Denied",
  "url": "https://bentleysystems.service-now.com/community?id=kb_article&sysparm_article=KB0098347",
  "kind": "article",
  "article_number": "KB0098347"
}
```

HTML ka `&amp;` URL mein `&` ban gaya. Number linked article ka hai. Current article ki citation alag hai. Sirf record ID mile toh number null rehta hai. Parser links ko open nahi karta.

20 December 2026 ke read-only check mein KB0098352 ke 63 article references Markdown mein bhi mile. Saare 16 snapshots mein 203 occurrences the — 90 article, 85 anchor, 19 external, 8 support aur 1 other (path `/csp)`). Preview pehle teen references print karta hai. Ye metadata abhi memory mein hai.

## 8. Release history — dates, versions aur notes

[KB0098393 · iTwin Synchronizer - Latest Version and Notes Listing](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=36008b161b95e69074968730604bcb26)

```html
<table width="1046">
  <tbody>
    <tr>
      <td>Date</td>
      <td>Version</td>
      <td><p>Notes</p></td>
    </tr>
    …
  </tbody>
</table>
```

Ek observed row mein date `5/5/2025`, version `1.1.647` aur notes ka shuruati text `Security fixes.` tha.

## 9. Q&A ek HTML heading ke roop mein

[KB0098343 · Synchronization best practice](https://bentleysystems.service-now.com/community?id=kb_article_view&sys_kb_id=fe95590c87ddd350012199383cbb35ad)

Is KB number ke liye purane source audit aur PostgreSQL snapshot mein alag `sys_id` mile. Upar wala link inspected snapshot ke `sys_id` se match karta hai. ID alag hone ka reason verify nahi hua hai.

```html
<h2>Q&amp;A</h2>
<ul style="list-style-position: inside;">
  <li><a href="#IfcGuids">What are my options …</a></li>
</ul>
```

Example 2 aur is article ko saath kholkar dekho. Dono mein Q&A dikhta hai. Example 2 mein JSON ke do labelled objects hain. Yahan `Q&amp;A` poori HTML string ke andar ek heading hai. Isi string mein ek table aur do image tags bhi hain.
