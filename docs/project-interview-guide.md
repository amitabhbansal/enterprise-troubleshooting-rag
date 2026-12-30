# Enterprise Troubleshooting RAG Assistant — Interview Guide

**31 December 2026 · [Phase 2 complete](practical-13.md#phase-2-checkpoint) · [Storage](#7-vector-storage--practical-13) · [Retrieval](#8-basic-vector-retrieval) · [Indexing](#9-vector-indexing)** · [Ingestion](#1-ingestion) · [Database](#2-database-aur-versioning) · [Parsing](#3-parsing) · [Chunking](#4-chunking) · [Verification](#5-verification) · [Embedding interview Q&A](#6-embedding-interview-qa)

## “Apna project explain karo” — 45-second answer

> Bentley mein maine dekha ki ek synchronization error ka fix dhoondhne ke liye users ko kai lambe articles padhne padte the. Isliye main ek assistant bana raha hoon jo error code se relevant fix aur original article ka link de sake.
>
> Apne independent prototype ke liye maine 113 ServiceNow articles mein se 16 representative examples chune. Original JSON aur clean Markdown PostgreSQL mein alag rakhe, taaki parser improve karne par source dobara fetch na karna pade.
>
> Ek article mein warning aur solution same heading level par mile. Maine related sections ko saath rakha. Jab ek warning ko multiple chunks mein baantna pada, toh har tukde ko uska error code aur original article ka link diya.

> Aaj 162 active chunks ke local embeddings pgvector mein stored hain. Same data dobara run kiya toh zero model calls lage. Ek error code par solution pehle rank par aaya, doosre par expected article Top 5 mein nahi tha. Isliye main storage correctness aur search relevance alag check karta hoon.

**Current scope** · [Phase 2 report](practical-13.md) mein exact search, query plan aur limitations hain. Retriever ranked previews deta hai. Answer generation aur formal relevance benchmark pending hain.

## 1. Ingestion

### Sirf category ID se saare articles kyun nahi mile?

ServiceNow ka category filter sirf exact category ke articles deta tha. Isliye pehle maine Synchronizations ki poori category tree se IDs nikali. Phir listing ke chaar pages mile (30 + 30 + 30 + 23).

**Regular run mein 113 summaries se 16 detail calls kaise bani?**

```mermaid
flowchart TD
    T["Category tree · 106 IDs"] -->|Category filter| L["Listing · 113 summaries"]
    L -->|KB numbers| M{"MVP list mein hai?"}
    M -->|Haan · 16| D["Article detail fetch karo"]
    M -->|Nahi · 97| S["Detail call skip karo"]
    D -->|Validation pass| R["PostgreSQL mein raw JSON"]
```

**Ek example** · Listing mein Geospatial Connector ka number `KB0098348` mila. Ye MVP list mein tha, isliye `GET …/articles/KB0098348` call hui aur `result.content` mein HTML mila.

**16 kyun?** Initial audit mein maine sabhi 113 articles inspect kiye. Teen branches se short fixes, multiple errors, Q&A, tables, images aur link-heavy pages chune. Isse ek run mein alag failure cases dekh saka. Selection configuration mein hai, connector badle bina scope badal sakta hoon.

### Successful HTTP response ke baad bhi kya fail ho sakta hai?

```text
HTTP 200   result.number    = "KB0098348"                  → Validate karo
HTTP 200   result.error_msg = "Knowledge article not found" → Failure record karo
```

Status code dono ka same tha. Isliye pehle body mein source error check karta hoon, phir Pydantic validation aur listing se KB number aur record ID ka match.

Adhoori listing par run fail hota hai. Ek detail invalid ho toh baaki articles process ho sakte hain aur run partial report hota hai. Har article ka save aur success count ek hi transaction mein commit hote hain.

[Source audit](data-source-discovery.md) · [Ingestion flow](practical-09.md)

## 2. Database aur versioning

### Ek article ke liye teen tables kyun?

**Geospatial Connector, KB0098348** ka real example yaad rakho.

| Table | Actual example | Kis sawaal ka jawab milta hai? |
|---|---|---|
| `documents` | Local ID 18 | Kaunsa article hai aur uski latest metadata kya hai? |
| `raw_documents` | Document 18, raw version 1 | Us waqt ServiceNow ne kya bheja tha? |
| `parsed_documents` | Parsed ID 14, document 18, raw 1, parser 1.0.0 | Kis source version aur parser se ye 13,421-character Markdown bana? |

`categories` se article ka parent aur path milta hai. `ingestion_runs` se pata chalta hai ki ek run mein kitne articles mile, kitne select hue aur kitne successfully save hue.

**Decision ka fayda** · Local JSON files learning mein useful thi. PostgreSQL mein versioned originals aane ke baad maine application ki local files par dependency hata di. Ab parser experiments ke liye ServiceNow ko dobara call karne ki zarurat nahi padti. Automated tests synthetic examples use karte hain.

### Dobara run karne par kya badalta hai?

**Document 18 ka dry run** · Solid arrows verified data dikhate hain. Dotted arrows do possible future changes dikhate hain.

```mermaid
flowchart TD
    D["Document 18 · KB0098348"] --> R1["Raw v1"]
    R1 --> P1["Parser 1.0.0 · Row 14"]
    R1 -. Parser improve hua .-> P2["Parser 1.1.0 · Nayi row"]
    D -. Article badla .-> R2["Raw v2"]
    R2 -. Dobara processing .-> P3["Parser 1.0.0 · Nayi row"]
```

**Diagram padho** · Raw v1 se do arrows nikalte hain kyunki ek hi saved article ko do parser versions se process kar sakte hain. Agar article khud badle toh Document 18 ke neeche Raw v2 aata hai. Dono cases mein Row 14 safe rehti hai.

| Interviewer ka follow-up | Kya hota hai? |
|---|---|
| Same input aur same parser dobara chalaye? | Row 14 hi rahi. Duplicate insert nahi hua. |
| Sirf listing ka timestamp badla? | Latest metadata refresh hoti hai. Detail JSON, title, category path, workflow ya link badle toh naya raw version banta hai. |
| Content pehle jaisa ho gaya? | `A → B → A` par raw versions `1 → 2 → 3` bante hain. Comparison latest version se hota hai. |

**Teen values ki unique key** · Document ID, raw version aur parser version milkar ek processing result identify karte hain. Same key par output hash alag aaye toh system mismatch report karta hai. Purana result safe rehta hai.

**Trade-off** · Abhi har ingestion run mein 16 details dobara fetch hoti hain. Hash comparison duplicate storage rokta hai. Source timestamps ki reliability verify karne ke baad hi unke basis par fetch skip karna consider karunga.

[Storage decisions](practical-08.md) · [Processing aur version history](practical-10.md)

## 3. Parsing

### HTML ko plain text bana dene mein kya problem thi?

| Input ka chhota example | Risk | Maine kya preserve kiya |
|---|---|---|
| 15 articles mein HTML string, KB0042644 mein `[Question, Answer]` | Sirf string expect karta toh ek article chhoot jaata | Dono HTML sections ko order mein convert kiya, `## Question` aur `## Answer` rakhe |
| `<p><strong>Issue:</strong></p>` | Plain text mein section ki pehchaan kho jaati | `### Issue` banaya. Sentence ke beech ka bold text rehne diya |
| `access the\u00a0datasource` | Screen par normal space jaisa dikha, exact search fail hua | `access the datasource` karne par wahi search pass hua |

### Table mein ek galat column se jawab kaise badal sakta hai?

**Sawaal** · AutoCAD ke liye Portal support ka indicator kis column mein hai? Supported File Formats ki table 3 mein ye problem mili.

```text
Webpage         iTwin Synchronizer
                ├── Client
                └── Portal

Pehla output    Design Applications | File Extensions
                Client              | Portal          ← data row ban gayi

Fix ke baad     iTwin Synchronizer - Client | iTwin Synchronizer - Portal
AutoCAD         •                           | •
```

Maine merged cells expand karke parent aur child headings jodi. Ab har indicator ke upar uska poora column name hai.

**Kya hataya?** Pehle table ke known column names ki list rakhi thi. Har nayi table ke liye code badalna padta, isliye woh list hata di. Simple tables mein header missing ho toh pehli row assume karte hain. Is assumption se genuinely headerless table galat interpret ho sakti hai. Ambiguous merged tables mein HTML aur warning preserve karte hain.

### Link aur image mein kaunsi ID kiski hai?

- **Link** · `KB0098352 → KB0098347`. Pehla article padh raha hoon, doosra uske andar diya reference hai. Pehle ka citation alag rakha.
- **Image** · Geospatial Connector ki pehli image `34dd…iix` thi, pehli attachment ki ID `0ddd…` thi. Position se jodta toh galat filename milta. ID se match kiya toh `34dd… → pastedimage1618237788302v2.png` mila.

27 image references mein 24 match hue. Baaki 3 ke liye original reference aur warning rakhi. Screenshot ke andar ka text abhi extract nahi kiya hai.

[Actual HTML aur Markdown examples](document-processing/servicenow-content-examples.md)

## 4. Chunking

### Ek nazar mein — kaunsa splitter kab?

**Kya test kiya?** 67 sections mein se recursive splitting ne 38 mein code aur solution ka start saath rakha. Pehle H2 par split kiya toh 42 mein saath rahe, lekin 14 pehle sahi cases toot gaye. Isliye ab har section ko dekhkar decide karenge ki kya saath rehna chahiye.

**Proposed flow** · Ek article mein warning, table aur normal text teeno ho sakte hain.

```mermaid
flowchart TD
    A["Parsed Markdown"] --> B{"Poora article budget mein hai?"}
    B -->|Haan| C["Article saath rakho"]
    B -->|Nahi| D{"Is section mein kya hai?"}
    D -->|Warning| E["Code, cause aur fix ka group"]
    D -->|Guide| F["Markdown splitter se heading aur text"]
    D -->|Table| G["Column names aur poori rows"]
    D -->|Q&A| H["Question aur uska answer"]
    E --> I{"Group budget mein hai?"}
    F --> I
    G --> I
    H --> I
    I -->|Haan| J["Ek chunk rakho"]
    I -->|Nahi| K["Lamba text recursively todo<br/>Table ko rows par todo"]
```

**Yaad rakhne ka tareeka** · Markdown splitter chapter pehchaanta hai. Warning ke liye hum code dekhkar group banayenge. Recursive splitter tab kaam aayega jab us group ka text ab bhi bada ho.

### Chunk size decide karne se pehle kya measure kiya?

Latest 16 parsed documents mein **195,693 Markdown characters** aur lagbhag **29,024 whitespace-based words** mile.

```text
Missing Data          ████████████████████  64,669 characters
Inconsistent Data     █████████████████     54,017
Workset Override      ▏                        422
```

Sirf pehle do articles mein 60.65% characters the. Isliye average size ke saath maine sabse chhote aur sabse bade documents ki structure bhi dekhi.

### Kya headings par split karna kaafi hoga?

Markdown mein heading markers count kiye, fenced code blocks ke andar ki lines chhodkar. Missing Data mein 87 aur Inconsistent Data mein 86 headings mili. Missing Data ka actual sequence dekho.

```markdown
## Missing References
### Warning: DgnV8_0122
### Cause
### Solution
### Warning: DgnV8_0132
```

Warning, cause aur solution ek hi level par hain. Agar search mein sirf `Solution` wala hissa mila, toh wo kis warning ka fix hai?

```text
Har ### par split   [DgnV8_0122] [Cause] [Solution] [DgnV8_0132] …
Test karne ka idea  [DgnV8_0122 + Cause + Solution] [DgnV8_0132 + …]
```

Dono groups ke saath parent heading `Missing References` rakhne ka idea bhi test karna hai.

| Doosri finding | Agla sawaal |
|---|---|
| 16 mein 13 documents mein Markdown headings mili. Link index, release notes aur Workset Override Not Found mein ek bhi nahi mili. | Kya index ko related links, release notes ko version rows aur short fix ko poore article ke roop mein rakhna chahiye? |
| Q&A article 965 characters ka hai. Question aur Answer dono alag `##` headings hain. | Agar dono ko saath rakhein toh kya answer ka context behtar bachega? |
| Report Errors mein 63 links aur 8,639 characters hain, phir bhi sirf 371 whitespace-based words mile. | URLs aur Markdown actual token count ko kitna affect karte hain? |

### Ek article mein cut kahan lagaoonga?

KB0098314 ke `Missing References` section mein teen alag problems thi. Maine har warning se agli warning ya section tak ka Markdown measure kiya. Ye proposed groups hain, abhi chunks save nahi kiye.

| Warning | Kya hua → kya karna hai | Characters |
|---|---|---:|
| DgnV8_0122 | Sheet index nahi mila → file aur configured path check karo | 1,928 |
| DgnV8_0132 | Reference file nahi mili → master file par Scan References chalao | 2,204 |
| DgnV8_0133 | Display off tha → reference chahiye toh display enable karke reprocess karo | 1,454 |

Teesri warning mein `**Solution:**` bold text tha. Pehli do mein `### Solution` heading thi. Isliye agla warning code ek useful boundary ho sakta hai. Ek hi heading mein `Ifc_0020, Ifc_0021` bhi mile, toh dono codes ko usi explanation ke saath rakhna chahiye.

### Split ke baad kya kho sakta hai?

| Audit mein kya mila | Kya check karunga |
|---|---|
| 80 unique potential codes mein 7 sirf body mein mile. | Kya Q&A ke text mein likha `DgnV8Bridge_0003` bhi sahi answer se judta hai? |
| 10 tables mein 163 data rows thi. Release notes mein akeli 64 rows thi. | Kya har group mein header aur har fix ke saath version bacha? |
| 58 linked KB articles mein 47 MVP ke bahar the. | Kya index mein mila link aur available solution clearly alag dikhte hain? |
| 27 images mein 26 ka alt text khaali tha. Teen attachment matches par warnings thi. | Kya screenshot ke bina bhi instruction samajh aata hai? Attachment match hone se screenshot ka text nahi milta. |

**Verification baaki** · Markdown mein 192 inline hyperlinks gine, stored metadata mein 203 reference records mile. Paanch articles mein farq hai. Dono counts ko equivalent maanne se pehle unke records compare karne hain.

### Agar warning ke solution mein table bhi ho?

**Proposed example** · Maan lo ek warning ka fix supported formats ki table mein hai. Budget ek chunk ki token limit hai. Poora fix fit ho toh table bhi usi ke saath rahegi.

```mermaid
flowchart TD
    A["Warning aur fix budget se bade hain"] --> B["Explanation"]
    A --> C["Formats ki table"]
    B --> D["Lamba ho toh paragraphs par todo"]
    C --> E["Poori rows rakho<br/>Har part mein column names do"]
    D --> F["Har part ko warning code se jodo"]
    E --> F
    F --> G["Final text ke tokens dobara gino"]
```

**Iski zaroorat kyun padi?** Release Notes mein actual split ke baad chunk 3 seedha data row se shuru hua. Header repeat karne ka proposed result dekho.

```text
Pehle   7/26/2022 | 1.1.331 | Windows 11 Support …

Idea    Date      | Version | Notes
        7/26/2022 | 1.1.331 | Windows 11 Support …
```

Agar ek row akeli bhi badi ho, toh sirf Notes ko todkar har part mein Date aur Version rakhne ka test karenge. Isi tarah lambe Q&A mein answer ke har part ko original question se jodenge.

### Token count kyun measure karna hai?

`tiktoken` ki `cl100k_base` encoding se dono inputs measure kiye. Dono 10 characters aur ek word hain, lekin token count dekho.

```text
connection   [connection]                 1 token
DgnV8_0122   [D][gn][V][8][_][012][2]     7 tokens
```

16 articles ka stored Markdown alag-alag encode karne par **44,668 tokens** mile. Sabse chhota article 96 aur sabse bada 14,356 tokens ka tha. 512 tokens ke example budget mein 6 articles poore fit hue.

**Sirf chaar tokens se decision kaise badla?** KB0098314 ke teen warning sections 491, 512 aur 325 tokens ke the. Doosre section ko parent heading ke saath dobara measure kiya.

```text
DgnV8_0132 ka poora section                          512 tokens  ✓
## Missing References + blank line + wahi section     516 tokens  ✗
```

Isliye budget check usi text par karunga jo model ko bhejna hai. Agar heading sirf database metadata mein rahe, toh woh input mein count nahi hogi. 512 ek experiment hai. Ye counts Llama ki limits decide nahi karte.

| Kab count karna hai | Kis tokenizer se aur kyun |
|---|---|
| Pehla experiment | `cl100k_base` se compare kiya. Ye counts isi encoding ke liye hain. |
| Embedding se pehle | Embedding model ke tokenizer se heading aur context samet final chunk check karenge. |
| Answer banate waqt | Generation model ke tokenizer se chat template, instructions, question aur retrieved chunks ka total check karenge. Answer ke liye bhi jagah chhodenge. |

### 512-token warning, 512 ka budget, phir bhi split kyun hui?

KB0098314 mein `## Missing References` se agle section tak 1,332 tokens the. Maine isi heading se ginna shuru kiya aur bina overlap ke fixed cuts dekhe. Pehle 495 tokens heading aur pehli warning ne le liye. Isliye doosri warning ke liye pehle chunk mein sirf 17 tokens bache.

```text
Chunk 1 ka end     DgnV8_0132 … "Reference
Chunk 2 ka start   attachment (.dgn) is missing …
```

| Budget | Is section ke pieces | DgnV8_0132 ka kya hua? |
|---|---:|---|
| 256 | 6 | Teen pieces mein banti. Solution ka ek URL bhi beech mein kata. |
| 512 | 3 | Code pehle piece mein, cause aur fix doosre mein. |
| 1,024 | 2 | Poora fix saath mila, lekin pehli warning bhi saath aayi aur agli warning ka message kat gaya. |

**Seekh** · Budget batata hai kitna text aa sakta hai. Cut kahan se shuru ho raha hai, usse pata chalta hai ki sawaal aur fix saath rahenge ya nahi. Ye boundary check tha. Retrieval quality abhi test karni hai.

### Kya zyada overlap se poora fix mil gaya?

Maine wahi 1,332 tokens liye aur har chunk ka budget 512 rakha. Overlap 50 ka matlab hai ki agla chunk pichhle 50 tokens dobara leta hai. Isliye har baar 462 naye tokens ke liye jagah bachti hai.

```text
DgnV8_0132 ka poora section      496 ─────────── 1007
Chunk 2, overlap   0                 513 ─────────── 1024
Chunk 2, overlap  50          463 ─────────── 974
Chunk 2, overlap 100      413 ─────────── 924
```

| Overlap | Chunk 2 mein kya mila? | Teen chunks mein total tokens |
|---|---|---:|
| 0 | “Run Scan References” mila, warning code pehle chunk mein tha | 1,332 |
| 50 | Code aur action saath mile, aakhri 33 tokens chhoot gaye, jinmein image reference tha | 1,432 |
| 100 | Code aur action saath mile, aakhri 83 tokens chhoot gaye, jinmein relative path ki instruction thi | 1,532 |

**17 kyun test kiya?** Pehle chunk mein doosri warning ke 17 tokens aa gaye the. Unhi ko repeat kiya toh chunk 2 exactly 496–1007 bana. Ye is example ki boundary thi. Har warning ke liye 17 chunne ka evidence nahi mila. Agla comparison hoga ki warning se chunk shuru karne par kitne fixes poore milte hain.

### Recursive splitter ne kya sudhaara aur kya chhoot gaya?

Fixed cut ne “Reference attachment” ko beech mein tod diya tha. Isliye maine LangChain ka `RecursiveCharacterTextSplitter` test kiya. Ye chhote parts ko budget tak jodta hai. Agar koi part akela hi budget se bada hai, toh uske andar agla separator try karta hai.

```text
Blank line → line break → space → individual characters
```

KB0098314 ke `Missing References` section par dono methods ko wahi 1,332 tokens, 512 ka budget aur zero overlap diya. `langchain-text-splitters` 1.2.0 mein `from_tiktoken_encoder` se `cl100k_base` select kiya.

| Method | Har chunk ke tokens | DgnV8_0132 aur “Run Scan References” | Kitni warnings poori ek chunk mein mili? |
|---|---|---|---|
| Fixed | 512 / 512 / 308 | Code pehle mein, fix doosre mein | 1/3 |
| Recursive | 495 / 507 / 330 | Dono doosre mein | 2/3 |

```text
Chunk 2 ka end     DgnV8_0132 → Run Scan References → image
Chunk 3 ka start   *Image 1* → DgnV8_0133
```

**495 ke baad 17 tokens khaali the, phir 11-token heading kyun nahi aayi?** LangChain ne merge ke waqt alag pieces ke counts jode. Total 505 tha, toh sirf 7 ki jagah thi. Agli heading jodne par 516 hota. Usne heading agle chunk mein rakhi. Final joined text dobara encode karne par 495 tokens mile.

**Line ya word kab todega?** Merge ke waqt bachi jagah bharne ke liye recursion nahi hota. Version 1.2.0 mein koi piece akela 512 ya zyada tokens ka ho toh agla available separator try hota hai. Yahan sabse bada paragraph 300 tokens ka tha, toh blank lines hi kaafi thi.

Doosri warning ki image aur caption alag ho gaye. Chunks ko blank lines ke saath joda toh outer whitespace hata kar original Markdown poora mila. Isliye text preserve hona aur related content saath rehna alag checks hain. Ye ek section ka result hai, retrieval accuracy abhi measure karni hai.

### Kya ek section ka result saare 16 articles mein repeat hua?

Har article ka poora Markdown alag se split kiya. Wahi 512-token budget, zero overlap aur `cl100k_base` rakhe. **109 chunks** bane, smallest 15, median 476 aur largest 507 tokens. Chunk numbers har article mein 1 se shuru hote hain.

```text
KB0098314   Chunk 5   DgnV8_0132 → Run Scan References       ✓
            Chunk 11  DgnV8_0018
            Chunk 12  Add the missing font …                ← fix alag
```

68 code wali H3 headings mein 67 ke neeche explicit Solution label mila. 38 mein heading aur solution ki pehli line ka start ek chunk mein tha. 29 mein ye alag hue, jinmein 31 distinct codes the. Ek heading mein multiple codes ho sakte hain. `Dgn_0199` ke liye label nahi mila, isliye use score se bahar rakha. Ye check poora fix milne ki guarantee nahi deta.

| Doosra check | Actual result |
|---|---|
| Q&A | KB0042644 ka Question aur Answer ek hi 170-token chunk mein rahe. |
| Tables | 10 mein 8 intact rahi. Supported File Formats ki 27-row table do chunks mein bati. Release Notes ki 64-row table chunks 2–6 mein bati, lekin Date / Version / Notes header sirf chunk 2 mein tha. |

**Reusable function kaise verify kiya?** [`split_recursive()`](../rag/processing/chunking.py#L4) ko sirf Markdown diya. Har article ke liye direct LangChain call se poori list compare ki. Saare 16 articles mein 109 chunks ka text aur order match hua. `Missing References` akela diya toh `DgnV8_0132` chunk 2 mein tha, poora article diya toh chunk 5 mein. Dono baar uske 507 tokens mein “Run Scan References” bhi tha.

### Ek hi article se kabhi 1 aur kabhi 3 parts kyun bane?

KB0098389 ka original Markdown 135 tokens ka tha. Maine `MarkdownHeaderTextSplitter` mein `strip_headers=True` rakha aur sirf heading levels badle. Neeche `cl100k_base` se sirf `page_content` gina hai.

```text
Sirf H2     [Issue + Cause + Solution]  125 tokens
H2 aur H3   [Issue 18] [Cause 24] [Solution 72]
```

Dono runs mein error ka naam H2 metadata mein gaya. Pehle run mein `### Cause` text mein tha. Doosre mein `H3 = Cause` metadata mein aa gaya aur text seedha “You are not authorized…” se shuru hua.

**Kya seekha?** Sirf body embed karne par error ka naam input se chhoot jayega. Is chhote article ke liye original title, issue, cause aur fix saath rakhna ek achha candidate hai. Multi-error articles ke liye isi rule ko alag se test karna hai.

### Ek hi “Solution” heading do alag errors ki kaise ho sakti hai?

KB0098314 ke poore 14,356-token Markdown par wahi test repeat kiya. Sirf H2 se 19 parts mile, jinmein 9 ka content 512 tokens se bada tha. H2 + H3 se 73 parts mile, jinmein 3 ab bhi budget se bade the. Ye counts splitting ke baad measure kiye.

```text
Sirf H2    Missing References → ek part, 1,309 tokens
H2 + H3    Missing References
           ├── #3 DgnV8_0122 → #4 Cause → #5 Solution (sheet index)
           ├── #6 DgnV8_0132 → #7 Cause → #8 Solution (Scan References)
           └── #9 DgnV8_0133 (bold Cause aur Solution isi part mein)
```

Arrows original order dikhate hain. Splitter ne #5 aur #8 dono ko bilkul wahi metadata diya — `H2 = Missing References`, `H3 = Solution`. Dono mein warning code missing tha kyunki Warning aur Solution dono H3 the. Agar sirf #8 retrieve hua, toh uske metadata se nahi pata chalega ki fix kis warning ka hai.

### H2 ke baad recursive splitting lagane se kya badla?

16 articles → 66 H2-based parts → 130 chunks. H2 ko metadata mein rakha. Sirf 512 tokens se bade parts ka text dobara split kiya. Dono runs mein `cl100k_base`, zero overlap aur wahi 67 sections use kiye. Count mein metadata shamil nahi hai.

| Check | Recursive | H2 + recursive |
|---|---:|---:|
| Chunks | 109 | 130 |
| Smallest / largest | 15 / 507 | 17 / 500 |
| Code heading aur solution ka start saath | 38/67 | 42/67 |
| Alag | 29/67 | 25/67 |

**Sirf total dekhta toh 14 regressions chhoot jaate.** 18 sections mein pairing sudhri, 14 mein bigdi. 24 dono baar saath rahe aur 11 dono baar alag. KB0098314 mein do examples mile.

```text
                     Recursive        H2 + recursive
DgnV8_0018 + fix     #11 / #12    →   #12 / #12  saath aaye
DgnV8_0132 + fix     #5  / #5     →   #4  / #5   alag hue
```

H2 splitter ne section ke start aur line breaks badle. Isliye wahi 512-token budget hone par bhi cuts badle. KB0042644 ka Question aur Answer bhi alag ho gaye. Is check se poora solution ya retrieval quality verify nahi hoti.

### Cut lagane se pehle kaise pehchaanun ki ek problem kahan khatam hui?

KB0098314 ke saved Markdown mein recursive split ne `### Issue` ko chunk 11 mein aur uski explanation ko chunk 12 mein rakha. Maine usi warning ko line numbers se trace kiya.

```text
357  ### Warning: DgnV8_0018   ← group shuru
363  ### Issue                 ┐
367  ### Cause                 ├ isi warning ke parts
383  ### Solution              │
385  Add the missing font …    ┘
397  ### Warning: DgnV8_0114   ← agla group shuru
```

Lines 357–396 saath ginne par sirf **376 tokens** mile. Proposed rule hai ki nayi code wali troubleshooting heading, parent section badalne ya article khatam hone par group band karo. Body mein code ka zikr ya bold Cause/Solution aaye toh group chalta rahe.

Line 300 par `Revit_0002, Nwd_0001` ek hi heading mein the. Line 318 par `## Missing Fonts` shuru hua. Beech ka poora 277-token group dono codes ka hai. Ye manual boundary check hai. Budget se bade groups ka handling aur dataset-level comparison abhi baaki hai.

### Code dikhte hi naya group kyun nahi banaya?

16 articles par ek rule memory mein test kiya. Pehle H3 ka label dekha (Warning, Error, Fatal Error ya Info), phir us line se codes nikale. 68 headings mein 73 distinct codes mile. Body mein sirf kisi code ka reference aane par cut lagta toh chal raha solution beech mein toot sakta tha.

```text
### Warning: Revit_0002, Nwd_0001  → ek heading, do codes
### Cause                          → current group jaari
See DgnV8_0018                     → current group jaari
```

### Ek group kab band hota hai?

Pehle H1 ya H2 se section ki limit tay ki. Phir ek section ke andar nayi warning heading aate hi pichhla group band kiya. Issue, Cause aur Solution usi group mein rahe. Section khatam hua toh aakhri group bhi rakh liya.

```text
Pehle    Chunk 11 [DgnV8_0018 … Issue] | Chunk 12 [Explanation … Add the missing font]
Dry run  Ek group [DgnV8_0018 … Issue … Explanation … Add the missing font]  376 tokens
```

16 articles ke in-memory dry run mein 68 code wale groups aur 73 distinct codes mile. Har section ke parts ko wapas jodne par uska original text mila. Ye grouping ka check hai. Bade groups ko token budget mein baantna abhi baaki hai.

### Poora article seedha `group_section()` ko kyun nahi diya?

Ye function agli warning pe rukta hai. Isliye naya chapter aur uska intro pichhli warning mein jud sakte the. Dry run mein LangChain ko H1/H2 ki boundary di aur har section ki body alag se group ki. H3 headings body mein rehne se warning code mil gaya.

```text
KB0098314 → Missing References → DgnV8_0122 | DgnV8_0132 | DgnV8_0133
            Missing Materials  → apne alag groups
```

16 articles par 119 temporary groups mile. 68 code wali headings ke groups the, baaki 51 mein intro aur general text bhi tha. H1/H2 metadata mein gaye. LangChain line breaks badal sakta hai, isliye original Markdown ka source ab bhi PostgreSQL hai. Token budget aur Q&A handling baaki hain.

### Pehla experiment — sirf grouping

```mermaid
flowchart TD
    A["group_article ko poora Markdown"] --> B["H1/H2 metadata mein, baaki text section mein"]
    B --> C["group_section har line padhta hai"]
    C --> D["extract_heading_codes se nayi warning pehchaano"]
    D --> E["Related lines jodo aur section ka metadata copy karo"]
    E --> F["Document objects ki list return karo"]
```

KB0098314 → 19 sections → 43 groups. `groups[3]` mein `DgnV8_0132` aur “Run Scan References” saath mile. Code text mein hai, metadata mein sirf H2 hai. KB0042644 mein Question aur Answer alag H2 the, isliye do groups bane.

**Token count dobara kyun kiya?** Original warning 512 tokens ki thi. LangChain ne blank lines ki formatting badli toh wahi group 517 tokens ka ho gaya. Alag se `split_recursive()` chalane par 484 tokens ka text aur 31 tokens ki image + caption mile. Abhi `group_article()` khud ye call nahi karta.

16 articles ke 119 groups mein 96 budget mein the aur 23 bade the (15 code wale, 8 baaki). Counts `cl100k_base` se sirf `page_content` par hain. In 23 ko ek hi tarah split karna abhi decide nahi kiya hai.

### Bade group ko todne par kya chhoot sakta hai?

KB0098331 ke `groups[22]` mein `DgnV8_0215` tha. 512 tokens aur zero overlap ke dry run mein ye mila.

```text
1,222 tokens → [481 · code mila] [468 · code nahi] [271 · code nahi]
```

15 bade troubleshooting groups ko seedha recursive splitter dene par 31 pieces mile. 12 mein original heading ka koi code text mein nahi mila. Isliye agla test hai ki split se pehle codes nikaal kar har piece ke metadata mein rakhein. Agar code ko text mein bhi jodenge toh final tokens dobara ginenge.

**Dry run ka result** · Pehli line se codes ek baar nikaale. Har piece ko parent headings aur codes ki copy di. 68 troubleshooting groups se 84 pieces bane. Sabhi 84 mein original heading ke codes metadata mein mile. Sabse bada text 503 tokens ka tha. Baaki 51 groups is check mein shamil nahi the.

```text
KB0098331 → Level → DgnV8_0215 (1,222 tokens)
                    ├── 481 tokens · metadata mein DgnV8_0215
                    ├── 468 tokens · metadata mein DgnV8_0215
                    └── 271 tokens · metadata mein DgnV8_0215
```

Isse har part ka source error pata hai. Agar sirf text embed karenge toh metadata model ko apne aap nahi milega.

### Markdown se chunks tak

Caller [chunk_article(markdown)](../rag/processing/chunking.py#L176) ko ek string deta hai. Har returned Document mein `page_content` text hai aur `metadata` uska context hai. Neeche 512 ka budget sirf text ke liye hai.

```mermaid
flowchart TD
    A["Markdown string"] --> B{"512 tokens tak?"}
    B -->|Haan| C["Poora article ek Document"]
    B -->|Nahi| D["H1/H2 sections banao"]
    D --> E["Code wali heading se naya group"]
    E --> F{"Group fit hua?"}
    F -->|Haan| G["Text saath rakho"]
    F -->|Nahi| H["Extra spaces hata kar dobara gino"]
    H -->|Fit| G
    H -->|Ab bhi bada| I["Prose recursively todo, table ko rows par"]
    G --> J["Har part ko group ka metadata do"]
    I --> J
    J --> K["Final token check"]
```

**Ek example follow karo** · KB0098331 ke 11,538 tokens se 30 groups bane. Unmein `groups[22]` ki pehli line `### Warning: DgnV8_0215` thi. 1,222 tokens ke is group se `chunks[27:30]` mile. Har part ke saath H1, H2 aur warning code raha. Indices zero se shuru hain, permanent IDs nahi hain.

```text
groups[22] → DgnV8_0215 · 1,222 tokens
             ├── chunks[27] · 481 tokens
             ├── chunks[28] · 468 tokens
             └── chunks[29] · 271 tokens
```

**Doosre examples** · 170-token KB0042644 poora raha. Bade Q&A mein Answer ke metadata mein Question rakha. Release Notes mein ek intro aur paanch table parts mile. Sabhi paanch mein Date, Version aur Notes ke headers the. Header aur ek row bhi budget se badi ho toh code clear error deta hai.

**Purane counts kyun badle?** Ek group mein sirf khaali `###` tha. Use chhodne par grouping-only count 119 se 118 hua. Chhote articles seedhe return hote hain. Bade groups mein Markdown ke extra spaces kam karne se teen splits bach gaye. DgnV8_0132 ke 517 tokens ab 512 mein fit hue, image aur caption ke saath.

**Read-only verification** · 16 articles → 162 chunks, 13–512 tokens. 81 chunks ke metadata mein kul 73 alag heading codes mile. 10 tables ki 163 rows ko unke headers ke saath verify kiya. Ye measurements `cl100k_base` ke hain. Retrieval accuracy abhi measure karni hai.

### Chunk akela mile toh original article kaise dhoondhenge?

KB0098331 ka `chunks[28]` seedha “The job may take longer…” se shuru hota hai. Metadata se warning pata hai, lekin citation ke liye article ka link chahiye. `chunk_article()` ko sirf Markdown milta hai, isliye link ko heading se guess nahi karenge.

```mermaid
flowchart LR
    A["ParsedDocument se 8 fields<br/>KB number, title, URL, language,<br/>category path, document ID aur 2 versions"] --> D["enrich_chunks()"]
    B["Chunk ke 3 labels<br/>H1, H2, error_codes"] --> D
    C["2 values calculate ki<br/>index aur token count"] --> D
    D --> E["Chunk 28 ki copy<br/>wahi text aur 13 labels"]
```

[enrich_chunks()](../rag/processing/chunking.py#L232) ko parsed article aur uske chunks saath diye. Ab agar sirf beech wala tukda mile, tab bhi uska source pata hai. Article ke saare links aur images har tukde par lagane se unrelated references bhi uske lag sakte the.

| Index | Warning | Article | Tokens (cl100k_base) |
|---|---|---|---:|
| 27 | DgnV8_0215 | KB0098331 | 481 |
| 28 | DgnV8_0215 | KB0098331 | 468 |
| 29 | DgnV8_0215 | KB0098331 | 271 |

13 labels is example mein hain. Doosre chunks ke original labels alag ho sakte hain. Sabhi 162 chunks ka text aur pehle ke labels unchanged rahe. PostgreSQL se sirf padha.

### Chunk ka text badla ya sirf title?

Practical 11.8 mein upar ke 13 labels ke saath do aur jude. `chunker_version` abhi `1.0.0` hai. `content_hash` sirf chunk ke exact UTF-8 text ka SHA-256 hai. Test mein article ka title badla toh hash same raha. Text ke end mein ek `!` joda toh hash badal gaya.

Do alag articles mein ek hi instruction ho sakti hai. Dono ka hash same hoga, lekin citations alag honge. Isliye storage mein chunk ki identity ke liye parsed record, chunking version, settings aur position ko account karna hoga.

### Dobara save karne par duplicate kaise roke?

[save_chunks()](../rag/db/chunks.py) ek parsed article ke saare chunks ek saath leta hai. Parsed record, chunker version, token budget, tokenizer aur index milkar ek row ko unique banate hain. Same article ke do workers ek saath save karein toh parent row ka lock unki writes ko baari-baari chalata hai.

Maan lo pehli baar 41 rows save hui. Wahi 41 dobara aayi toh 0 inserts. Agar usi configuration par sirf 40 aayi toh error. Sirf duplicate rows skip karne se missing chunk ka pata nahi chalta. Isliye replay par poori list compare karte hain. Transaction commit ya rollback karna caller ka kaam hai.

**Actual MVP run** · [process_chunks()](../rag/processing/save_chunks.py) ne latest raw version aur current parser se matching Markdown padha. Pehle saare chunks memory mein banaye, phir ek transaction mein save kiye. Kisi article ka current parsed record missing ho toh batch save hone se pehle rukta hai.

| Run | Naye chunks | Unchanged | Total saved |
|---|---:|---:|---:|
| Pehla | 162 | 0 | 162 |
| Wahi input dobara | 0 | 162 | 162 |

Dobara run par splitting aur comparison phir hue. PostgreSQL se 162 rows padhkar har text ka SHA-256 aur parent article verify kiya. KB0098331 ke index 28 par 468 tokens aur warning `DgnV8_0215` mili.

### Chhota chunk kab useful hai?

[11 small chunks ke neighbouring sections](practical-11-quality.md) compare kiye. “Following table” ke do cases mein text jod kar dekha. Supported File Formats mein 439 tokens aaye, release notes mein 523. Budget 512 tha. Ek aur case mein 13-token section intro ko agle error se jodne par woh galat code se associate ho sakta tha. Isliye 50 tokens ko review signal rakha. Chaar pairs further testing ke candidates hain.

## 5. Verification

### Hash sahi tha, phir bhi text kaise badla?

Hash splitting ke baad banta hai. Original Markdown ko saved chunks se independently compare kiya toh 64 jagah special space hat gayi thi. Example mein `Reports DgnV8_0200 as` judkar `ReportsDgnV8_0200as` ho gaya. Isliye source comparison bhi rakha.

Markdown splitter se pehle non-breaking spaces ko ordinary spaces mein convert kiya. Purana output rakha aur v1.0.1 ko alag save karke wahi audit chalaya. 162 mein se 7 chunks badle. KB0098331 ke index 28 par pehle 468 tokens the, ab 470 hain. Missing word boundaries 64 se 0 hui. Repeat run par 0 inserts hue.

10 tables ki 163 rows preserve hui. 5 codes ki solution heading agle chunk mein thi. DgnV8_0215 ka warning index 27 par aur solution 28 par hai. Dono par code tag sahi hai. Retrieval test mein dekhna hoga ki user ko fix bhi milta hai ya sirf warning.

Interview mein “kaise verify kiya?” ka jawab teen examples se de sakta hoon.

- **Repeat run** · Pehli processing mein 16 inserts aur doosri mein 16 unchanged mile. Raw records unchanged rahe.
- **Failure handling** · Isolated PostgreSQL tests mein missing raw version reject hua. Ek article ka write fail karaya aur verify kiya ki doosra save ho saka.
- **Quality** · Practical 10 ke end par 149 tests pass hue. Ye data pipeline ke checks hain. Answer quality aur retrieval accuracy ke liye alag evaluation baaki hai.

## 6. Embedding interview Q&A

**Abhi tak ka evidence** · 16 articles ke 162 active chunks par dono input strategies verify ki. EmbeddingGemma + Ollama initial baseline hai. Token audit complete hai. Local inference aur 5 candidates ka comparison kiya. Full batch verify hua. Corpus-wide retrieval evaluation baaki hai.

### 1. How does a chunk become a vector?

> The tokenizer maps text to token IDs. A transformer builds contextual representations for those tokens. A document encoder combines them into a fixed-size vector using the model’s trained pooling strategy, sometimes followed by projection or normalization.

Yaad rakho · Chunk 28 ke 470 tokens cl100k_base se gine the. Isse embedding dimension ya naye tokenizer ka count pata nahi chalta.

### 2. Can I compare vectors from two models if both have 768 dimensions?

> Equal dimensions let me calculate a dot product. For that score to mean anything, the encoders must produce compatible representations. Independently trained models can learn different coordinate systems.

### 3. What is L2 normalization and why is it useful in RAG?

> I divide a nonzero vector by its Euclidean length. This preserves direction and gives it unit length. If both vectors are normalized, their dot product equals cosine similarity.

Example · [3, 4] aur [6, 8] dono normalize hokar [0.6, 0.8] bante hain. Zero vector ke liye cosine undefined hai.

### 4. How do dot product, cosine similarity and Euclidean distance differ?

> Dot product depends on alignment and magnitude. Cosine measures directional alignment. Euclidean distance measures straight-line separation. On unit vectors, ranking by descending dot product or cosine gives the same order as ascending Euclidean distance. I follow the model’s recommended metric.

### 5. Why plan hybrid retrieval for troubleshooting?

> Users describe symptoms in different words, but a single digit can change the error they mean. I preserved error codes as structured metadata so I can test exact matching alongside semantic retrieval. Of 81 tagged chunks, nine contained none of their assigned codes in the body.

### 6. Does storing metadata automatically make it part of an embedding?

> The encoder sees the input I send it. In KB0098331, chunk 28 contains the solution and carries DgnV8_0215 in metadata only. I compared the saved text with a version that includes the title, section and code, keeping the model fixed.

### 7. Why might queries and documents use different encoding instructions?

> A question expresses an information need. A passage supplies evidence that could answer it. Some retrieval models learn that relationship using different prompts or encoders for each role. I follow the model’s conventions and check whether the library already applies those prompts.

| Role | Project example | Kab encode hoga? |
|---|---|---|
| Document | KB0098331, index 28, Level, solution text | Chunk prepare karte waqt |
| Query | How do I fix DgnV8_0215? | User ke sawaal par |

**Common follow-up** · Agar library role prefix khud jodti hai, toh manually dobara mat lagao. `query:` aur `passage:` examples hain. Ollama experiment mein query ke liye `task: search result | query: …` aur document ke liye `title: … | text: …` use kiya.

### 8. Why use separate embedding and generation models in RAG?

> An embedding model maps queries and passages to vectors for comparison. The retriever uses those vectors to select evidence. A generation model reads the question and the retrieved text to produce an answer. I can evaluate evidence selection separately from how faithfully the answer uses that evidence.

**Example** · KB0098331 mein DgnV8_0215 ki warning index 27 par hai aur solution 28 par. Agar sirf 27 mila, toh pehle retrieval check karunga. Agar 28 prompt mein tha aur answer usse contradict karta hai, toh generation aur prompt check karunga. Ye proposed workflow hai.

**Follow-up** · Sirf generation model badalne par document vectors reuse kar sakte hain agar embedding input aur encoder configuration same hain. Incompatible embedding space par switch karne ke liye document vectors dobara banane padenge.

### 9. Why start with EmbeddingGemma on Ollama?

> The model was already available locally, and its published 2,048-token window gave us room to test extra context. Our original 512-token budget used another tokenizer, so I checked the formatted inputs with the model’s own vocabulary.

### 10. Why hash the embedding input separately?

> A content-only check can skip a necessary update when the template changes. I hash the exact formatted UTF-8 text and keep the original chunk ID. For future reuse I also need a compatible model configuration.

[Input version 1.0.0](../rag/processing/embedding_input.py) · KB0098331 ke indexes 4 aur 9 ka text same tha. Section add karne par dono inputs alag hue. 162 chunks se 161 unique text-only inputs aur 162 unique enriched inputs mile. 9 chunks ko missing code mila. Ye string comparison hai. Similarity experiment Q13 mein hai.

**Future reuse** · Source mapping mein chunk ID aur content hash rakho. Input strategy, template version aur final input hash record karo. Inference ke waqt exact model artifact digest, tokenizer, runtime version, effective options, pooling, precision, dimension aur normalization verify karo. Text ya incompatible model configuration badle toh regenerate karo. Sirf excluded URL badle toh source reference refresh karna kaafi ho sakta hai.

### 11. Why count tokens again after chunking?

> Token counts depend on the tokenizer and the exact text. I measured the final formatted inputs before batching to catch any risk of silent truncation.

KB0098331, chunk 28 · Original tokenizer se 470 tokens → model vocabulary se 497 → text-only format mein 503 → enriched format mein 522. Ollama ne bhi enriched input ke 522 tokens report kiye. Local token audit mein 162 enriched inputs ka maximum 696 tha. Sab 2,048 ki limit mein the.

### 12. How did you check the embedding output?

> I disabled truncation, checked the vector dimension and norm, and repeated the same input locally. This checks output consistency. Relevance needs a separate experiment.

Ek real input par 768 numbers mile, vector norm lagbhag 1 tha. Do runs mein maximum absolute difference 0 tha. Doosre hardware par identical output ki guarantee nahi hai.

### 13. How did you decide which metadata to embed?

> I kept the model and five candidate chunks fixed. The solution omitted the error code, so I checked whether restoring it helped users find the fix. I also tried a symptom-only query to see where the benefit stopped.

**KB0098331** · Warning 27 mein `DgnV8_0215` tha. Solution 28 mein steps the, code sirf metadata mein tha. Neeche solution 28 ki cosine similarity aur paanch candidates mein uski rank hai.

| Sawaal ka focus | Text only | Context enriched |
|---|---|---|
| How do I resolve DgnV8_0215? | 0.379 · #3 | 0.530 · #1 |
| Warning DgnV8_0215 ka cause aur fix | 0.405 · #3 | 0.526 · #1 |
| Some levels cannot be found, bina code ke | 0.616 · #2 | 0.633 · #2 |

Pehle sawaal par sirf title aur section add karne se score 0.362 hua. Missing code bhi jodne par 0.530 mila. Isliye pehle batch ke liye `context_enriched` chuna. Ye chhota experiment tha. Poore corpus par improvement abhi verify karna hai.

### 14. Is metadata enrichment the same as filtering?

> Enrichment gives the encoder context that can influence ranking. A filter limits which records are eligible for retrieval.

**Example** · Solution ke input mein `Error code: DgnV8_0215` jodne se model ko code dikhta hai. Future mein isi code ka filter lagaya toh sirf us tag wale chunks eligible honge. Abhi koi retrieval filter apply nahi kiya.

### 15. How did you verify that each batch vector belonged to the right chunk?

> I kept chunk IDs in input order and checked the response count, dimensions, finite values and norms. A count check alone cannot catch reordered vectors. For a small batch, I embedded each input separately and compared it with all three batch outputs.

KB0098331 · IDs 242, 243, 244 ek request mein bheje. 1.668 seconds mein 3 × 768 values mili. Har individual vector ki highest cosine similarity apni position par 1.0000000 thi (rounded). Example ke liye ID 243 ke scores 0.8773 → **1.0000** → 0.9277 the. Isliye doosra vector uska tha. Ye mapping check tha, search quality ka score nahi. Individual calls sirf is sample ko verify karne ke liye kiye.

### 16. How did you verify the full embedding run?

> I used the same read-only snapshot for the quality audit and input selection. I closed the database connection before local inference, disabled truncation and checked each batch before associating vectors with chunk IDs. A failed batch aborts the run. I also compared the final ID set with the selected IDs.

[Batch runner](../rag/processing/embed_chunks.py) · 16 articles → 162 enriched inputs → 20 batches of 8 + 1 batch of 2 → 162 valid vectors, 0 rejected, 0 failed. Har vector mein 768 numbers the. Float32 mein sirf values ka estimate 486 KiB hai. Python process ka peak RAM measure nahi kiya.

**30 Dec 2026** · Local EmbeddingGemma par embedding requests aur validation mein 39.080 s lage (4.15 chunks/s). Pehla batch 0.993 s tha, jisme Ollama ne 0.003 s load report kiya. Baaki batches 38.087 s (4.04 chunks/s). DB read aur model digest checks timing se bahar hain. Batch size 8 starting choice thi. Optimal size ka benchmark baaki hai.

**Limit** · Ollama ke positional order par mapping depend karti hai. Q15 mein teen examples individually verify kiye. Full run mein vectors memory mein rakhe aur process exit par release ho gaye.

### 17. What happens if a batch fails halfway through?

> I validate each batch before mapping outputs. If any batch fails, the caller receives an error with progress counts. The current in-memory workflow discards partial results and requires a fresh run.

**Test example** · 5 inputs, batch size 2. Pehle 2 valid the. Doosre batch mein 2 ki jagah 1 vector mila. Run ruk gaya. Report mein 2 validated, 2 failed, 1 pending mila. Aakhri input ko galat vector assign nahi hua.

### 18. How did you test reproducibility?

> I tested exact formatting and hashes with synthetic inputs. Separately, I repeated a local embedding and checked cosine similarity. I also verified that oversized input failed explicitly.

[Local smoke test](../tests/smoke_embeddings.py) · Same input ka cosine 1.000000000 tha. Oversized input par HTTP 400 aaya. [Practical 12 report](practical-12.md) mein model identity, tolerance aur run timings hain.

## 7. Vector storage — Practical 13

**Problem** · Practical 12 mein process band hote hi vectors release ho jaate the. Ab pehle database mein compatible row check karte hain. Sirf missing inputs local model ko jaate hain.

```mermaid
flowchart TD
    A[Current audited chunk] --> B[Build input and config hashes]
    B --> C{Exact identity stored?}
    C -->|Yes| D[Validate and reuse]
    C -->|No| E[Generate outside DB transaction]
    E --> F{Source still current?}
    F -->|Yes| G[Insert and verify before commit]
    F -->|No| H[Abort and rerun]
```

### 19. Why pgvector and a separate embeddings table?

> Our chunks already lived in PostgreSQL. A foreign key keeps each vector tied to its source. A separate table lets the same chunk have multiple encoder versions without overwriting the text or older vectors.

Neon mein pgvector 0.8.7 shared schema `rag_vector` mein hai. [Migration](../migrations/versions/c0b943d57e13_chunk_embeddings.py) application table manage karti hai. Rollback par extension safe rehta hai. Chhote MVP mein config JSON har row ke saath rakha hai. Isse ek extra join bachta hai, storage mein repetition hoti hai.

### 20. Why is a content hash insufficient?

> A solution can stay unchanged while its error code or the encoder changes. I identify the source by chunk ID, the exact formatted text by input hash and the encoder contract by configuration hash.

KB0098331 · Actual rows ke hash prefixes. Teeno ka model contract same hai.

| Chunk | Index | Body hash | Input hash | Config hash |
|---|---:|---|---|---|
| 242 | 27 | fa7e2d408b | 86ed4c9f38 | 67a9818961 |
| 243 | 28 | 375f907365 | 6112dcd2ca | 67a9818961 |
| 244 | 29 | 42ffc7f305 | 7c75cc00be | 67a9818961 |

243 ki body mein DgnV8_0215 missing tha. Enriched input mein code aaya. [Config](../rag/db/embeddings.py) mein artifact digest, Ollama version, precision, dimensions, pooling, normalization, options aur input strategy/version hain. Runtime version conservative pin hai. Upgrade se pehle compatibility review karo. Batch size aur keep-alive operational settings hain.

| Kya badla? | Decision |
|---|---|
| Same ID, same input aur config | Stored vector verify karke reuse |
| Sirf batch size ya excluded URL, ID unchanged | Reuse |
| Included metadata se formatted text badla | New input hash, new row |
| Approved model digest ya template version badla | New config hash, old row preserved |
| New chunk ID, identical input bhi ho | Separate row per ID |
| New source abhi parse nahi hua | Run roko, purana data fallback mat banao |
| Model dimensions badle | Pehle schema review. Current column fixed at 768 |

### 21. How do you prevent duplicate writes and stale results?

> I check the active source snapshot again after inference. A composite primary key prevents duplicate rows. If another writer wins, I read back the row and compare its values. A conflict rolls back the batch.

[Manual run](../rag/processing/save_embeddings.py) · `uv run python -m rag.processing.save_embeddings`. Pehla run 162 generated, 162 inserted, 16.008 s. HTTP blocked replay 162 reused, zero generated, zero inserts, 3.831 s. Source checksums unchanged. Float32 values 486 KiB, PostgreSQL total 856 KiB including indexes and auxiliary storage.

**Trade-off** · Final transaction mein source tables par short SHARE locks hain. Writer active ho toh NOWAIT se run fail ho sakta hai. Concurrent workers duplicate inference kar sakte hain, unique key duplicate rows rokta hai. Ye MVP storage check hai. Exact search ka experiment neeche hai.

## 8. Basic vector retrieval

### 22. How did you verify exact cosine search?

> I embedded the question locally and ranked current, compatible chunks by ascending cosine distance. I compared all 162 distances for each of four queries with independent Python calculations. The largest absolute error was below 0.0000002.

[Entry point](../rag/retrieval/__main__.py) → [query prompt](../rag/retrieval/query_embedding.py) → [exact search](../rag/retrieval/vector_search.py). Similarity = 1 − distance. Float32 rounding ke liye 0.000001 tolerance rakhi. Equal distance par smaller chunk ID pehle. Incomplete coverage par search rukti hai. MVP mein har sawaal par current inputs ka audit hota hai, jo bade corpus par costly hoga.

### 23. Does a correct distance calculation guarantee relevant results?

> No. A nearest neighbour always exists in a nonempty corpus. It can still be irrelevant. I tested error codes, symptoms and an unrelated question separately.

| Query | KB0098331 warning 27 | Solution 28 | Guidance 29 |
|---|---:|---:|---:|
| How do I resolve DgnV8_0215? | #31 | #1 | #4 |
| Some levels cannot be found during synchronization. How can I resolve this? | #1 | #2 | #3 |

Code-only query mein first two scores 0.530431 aur 0.530369 the, jabki second result ka code DgnV8_0209 tha. DgnV8_0132 query par KB0098314 top five mein nahi aaya. Cake question par bhi nearest result mila (0.098402). Ye diagnostic examples hain. Inse universal cutoff ya benchmark establish nahi hota.

## 9. Vector indexing

### 24. How do HNSW and IVFFlat find neighbours?

> HNSW follows links between nearby vectors, starting on sparse upper layers and refining the search below. IVFFlat groups vectors around learned centres and scans the lists closest to the query. Both can miss a true neighbour.

```mermaid
flowchart LR
    Q[Query vector] --> E[Exact]
    Q --> H[HNSW]
    Q --> I[IVFFlat]
    E --> A[Compare every eligible vector]
    H --> B[Upper layers] --> C[Explore nearby nodes]
    I --> D[Compare centres] --> F[Scan selected lists]
```

| Index | Build ke waqt | Search ke waqt | Trade-off |
|---|---|---|---|
| HNSW | `m` connections aur `ef_construction` build candidates control karte hain | `ef_search` badhane se zyada candidates explore hote hain | Generally zyada memory aur build time, achha speed–recall trade-off |
| IVFFlat | `lists` groups bante hain. Representative data chahiye | `probes` batata hai kitne groups scan karne hain | Kam build cost, lekin boundary ke paas ka match doosri list mein reh sakta hai |

### 25. Are these indexes specific to OpenAI embeddings?

> The encoder produces vectors. The database chooses how to index them. Both index types can work with compatible OpenAI vectors in pgvector. A model change also requires compatible document and query embeddings.

Model same dimension de tab bhi embedding space alag ho sakta hai. Hamara current column `vector(768)` hai. Cosine ke liye pgvector index operator class `vector_cosine_ops` hai. [pgvector index guide](https://github.com/pgvector/pgvector#indexing) · [OpenAI embeddings guide](https://developers.openai.com/api/docs/guides/embeddings/)

### 26. What did the PostgreSQL query plan show?

> I measured the real Top 5 query before adding an approximate index. PostgreSQL scanned 162 embeddings, used the chunks primary key to fetch matching rows, counted the eligible rows and kept the five lowest distances. Median server execution was 1.448 ms over three runs.

31 Dec 2026 · [Actual search](../rag/retrieval/vector_search.py) · “How do I resolve DgnV8_0215?” · Returned chunk IDs 243, 228, 246, 244, 251.

```text
Seq Scan on chunk_embeddings       162 rows
  → Nested Loop + chunks_pkey      162 primary-key lookups
  → WindowAgg                      162 rows, coverage count
  → Sort (top-N heapsort)          5 best distances
  → Limit                          5 results
```

`EXPLAIN` planner ka estimate dikhata hai. `EXPLAIN ANALYZE` query execute karke actual rows aur timing bhi dikhata hai. Same SQL aur parameters par read-only measurements liye.

| Measurement | Time |
|---|---:|
| Server planning, 3 runs | 1.731 / 1.198 / 1.052 ms |
| Server execution, 3 runs | 1.613 / 1.431 / 1.448 ms |
| Original ranking SQL, client se execute aur response | 211.504 ms |
| Poora similarity_search including connection, audit aur ranking | 3073.264 ms |
| Query embedding including initialization aur checks, alag se | 1401.650 ms |

Client measurements ek run ke hain. Ranking call poore search ke andar hai. Connection, network aur audit ka individual breakdown measure nahi kiya. Server timings alag EXPLAIN runs se hain.

### 27. Why keep exact search, and when would you reconsider?

> At 162 vectors the ranking SQL took under two milliseconds in these samples. I would profile the surrounding work first. For a larger corpus I would compare latency and recall against exact search with identical filters.

B-tree se chunk ID lookup hua. Cosine ranking ke liye vector index abhi bana hi nahi hai. Planner chhoti table ke liye scan choose kar sakta hai. Current query mein `count(*) over()` ko sab eligible rows chahiye. ANN experiment se pehle coverage check, filters aur tie-break ordering ka plan inspect karenge.

**Recall@5 example** · Agar exact Top 5 ke 4 results approximate Top 5 mein bhi hain, recall 4/5 = 80% hai. Ye example hai. MVP par ANN index ya recall experiment abhi nahi chalaya.

### 28. How did you prove that stale vectors cannot win just because they score higher?

> I gave two stale vectors a perfect cosine match in an isolated PostgreSQL schema. One had an old input hash, the other an old model configuration. With a current embedding missing, search stopped. Once coverage was complete, only the two current vectors returned, at distances 0.4 and 1.0.

[Ranking test](../tests/test_parsed_storage.py#L229) · Equal scores par smaller chunk ID pehle aaya. Naya raw snapshot bina current parse ke aaya toh search ruk gayi. [Replay test](../tests/test_embedding_storage.py#L58) mein same input par HTTP aur write dono skip hue.

31 Dec 2026 · Read-only MVP audit mein 162 active IDs ke 162 compatible vectors mile. Missing, duplicate, invalid dimensions/norm aur historical vector rows zero the. Ye storage aur ranking correctness ka check hai. Real users ko useful answers milte hain ya nahi, uske liye alag evaluation chahiye.

### 29. What would you do when upgrading the embedding model?

> I would version the encoder configuration, regenerate document embeddings in the new space and verify full coverage before switching queries. Equal dimensions alone do not guarantee compatibility. I would retain the previous rows for rollback and review the schema if dimensions changed.

### 30. How do cosine distance and similarity differ?

> For nonzero vectors, cosine similarity measures directional alignment. Cosine distance is one minus that similarity. I sort by increasing distance and break ties by chunk ID.

Chunk 243 ka distance 0.469569 tha, similarity 0.530431. Ye correctness percentage nahi hai.

### 31. Why might PostgreSQL choose a sequential scan even with an index?

> The planner estimates the cost of competing plans. For a small table, reading it directly can cost less than following an index. Our measured query scanned all 162 vectors. We had no ANN index, so that observation alone cannot prove which plan would win with one.

### 32. How would you measure ANN recall?

> I would compare approximate and exact Top K IDs for the same query, filters and snapshot. With K eligible results, recall is the overlap divided by K. I would define a tie policy, repeat across representative queries and report latency alongside recall.

### 33. How did you verify persistence beyond a row count?

> I matched each current chunk, configuration and formatted input to a stored vector, checked its dimensions and norm, and compared values after insertion. I blocked HTTP on replay, checked source checksums and tested rollback and stale inputs in isolation.

**Phase 2 takeaway** · 162 stored rows ka count akela kaafi nahi tha. Har active chunk ko uske sahi vector se match karna aur old versions ko exclude karna zaroori tha. [Evidence aur handoff](practical-13.md#phase-2-checkpoint)

---

**Agli update ka rule** · Har naye decision ke paas ek chhota before/after, do table rows ya ek mini diagram rakho. Naye interview questions ka short English answer aur project example relevant section mein rakho. Measured results aur proposed experiments alag dikhao.
