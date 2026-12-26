# Practical 11.10 · Chunk quality audit

26 December 2026 · **REVIEW** · 16 articles · 162 chunks per version · v1.0.1 mein spacing failures zero.

| Check | v1.0.0 | v1.0.1 |
|---|---:|---:|
| Missing word boundaries | 64 | 0 |
| Affected chunks | 7 | 0 |
| Table rows preserved | 163 | 163 |
| Unique troubleshooting codes | 73 | 73 |
| Solution heading doosre chunk mein | 5 | 5 |
| Status | FAIL | REVIEW |

[group_article()](../rag/processing/chunking.py#L65) mein Markdown split se pehle U+202F aur U+00A0 ko normal space banaya. Jo short articles bina split ke fit hote hain, unka text exactly original hai. Parser v1.0.0 aur 512-token budget same rakhe.

Same parsed record aur index par 155 chunks unchanged rahe. KB0098314 ke 3, 7 aur KB0098331 ke 22, 23, 28, 30, 31 badle. Index 28 par 468 se 470 tokens hue. Index 23 par dono baar 351 tokens the phir bhi text hash badla. Sirf size compare karne se ye change miss ho jaata.

Neon mein dono versions ki 162 + 162 rows hain. Evaluator sirf current version padhta hai. Naye version ke repeat run par 0 inserts aur 162 unchanged mile.

## Ek chunk ko kaise check kiya?

```mermaid
flowchart TD
    A[16 MVP numbers] --> B[Latest raw version ka parsed Markdown]
    B --> C[Original text aur section labels]
    B --> D[Parsed ID se saved chunks padho]
    D --> E[Chunk index ke order mein text aur metadata]
    C --> F{Text, rows aur context match?}
    E --> F
    F -->|Unexpected difference| G[FAIL]
    F -->|Matches| H{Helpful context alag hua?}
    H -->|Possible risk| I[REVIEW]
    H -->|No flag| J[PASS for checked rules]
```

[Evaluator](../rag/processing/evaluate_chunks.py) ko dobara chalane ke liye project root se `uv run python -m rag.processing.evaluate_chunks` run karo. Sirf PostgreSQL read hota hai. Current parser, chunker, tokenizer aur budget match hone chahiye. Purane versions ko mix nahi karte. Missing input failure hai. FAIL par exit code 1, PASS aur REVIEW par 0. Agar audit poora na chale toh “Audit incomplete” aayega.

## 1. Pehle har chunk apne aap mein check karo

Token count dobara gina, SHA-256 text se dobara banaya aur article ID, version, title, language, category, source URL aur index match kiye. Koi mismatch nahi mila. 50 se chhota chunk sirf manual review ka signal hai. Ye threshold ek starting point hai. Token count cl100k_base ka hai.

## 2. Phir original se milao

- **Poora article ek chunk mein** — KB0042644 ka 170-token Question aur Answer original ke saath exactly match hua. Split answers ke liye question metadata bhi test kiya, us case ka example synthetic hai.
- **Multiple chunks** — H1 aur H2 metadata mein ja sakte hain. Body ko order mein jod kar non-whitespace characters aur words ke beech ke gaps alag check kiye. Blank heading markers ko body text mein count nahi kiya. Ye Markdown formatting ka exact comparison nahi hai.
- **Tables** — 10 original tables ke 15 parts bane. Header aur divider ko har row ke saath compare kiya. Saari 163 rows order aur repetitions ke saath mili.
- **Error codes** — 73 unique codes troubleshooting headings mein mile. 81 chunks mein labels hain. Original lines ki position se continuation chunks ke labels bhi check kiye. Code milna aur poora fix milna alag sawaal hain.

## 3. Do actual findings

**Confirmed loss** · KB0098314 mein 24 aur KB0098331 mein 40 gaps gayab hue. Original mein narrow no-break space (U+202F) thi. Installed Markdown splitter ke printable-character filter mein ye hat jaati hai. Mini example mein bhi reproduce hua.

```text
Original    Reports DgnV8_0200 as
v1.0.0      ReportsDgnV8_0200as
v1.0.1      Reports DgnV8_0200 as
```

Saved string aur uska hash match karte hain kyunki hash splitting ke baad bana. Isliye independent Markdown comparison zaroori tha. Purane records preserve kiye.

**Retrieval risk** · KB0098331 ke 27, 28 aur 29 par DgnV8_0215 label hai. Warning 27 mein aur Solution heading 28 mein hai. Sirf 27 milne par solution miss ho sakta hai. Aise 5 code associations mile. Rule sirf explicit Solution ya Resolution H3 headings pakadta hai. Retrieval quality abhi measure nahi hui.

**Review** · Isi article ke indexes 4 aur 9 par 13-token text same hai. Sections alag hain, Alert messages aur Attachment. Dono ko rakha. Teen chunks ka source H2 blank tha. KB0098314 mein Missing Fonts ke turant baad doosra H2 tha, isliye pehla label metadata mein nahi mila.

## 4. Kya 50 tokens se chhote chunks merge karein?

11 chunks ke neighbours dekhe. Neeche har pair ka saved text trim karke beech mein ek blank line lagayi aur cl100k_base se gina. Ye dry run hai. Nayi headings ya extra metadata ka text include nahi kiya. Koi saved chunk change nahi hua.

| Article | Index | Saath padhne par | Decision |
|---|---|---:|---|
| KB0098331 | 0 + 1 | 51 | Intro aur definition ek topic hain. Category heading preserve karke test karo. |
| KB0098356 | 0 + 1 | 61 | Data Access intro aur definition saath test karo. Table of Contents alag rahe. |
| KB0098377 | 2 + 3 | 439 | “following table” ka context agle table ke saath test karo. Header aur rows intact rahein. |
| KB0098348 | 0 + 1 | 501 | Geospatial Connector intro aur Supported Formats ka combined example test karo. |
| KB0098331 | 4, 9, 14 | 483, 468, 252 | Agle error ke saath fit hote hain. Par section intro ko us error ka label dena misleading hoga. Alag rakho. |
| KB0098312 | 6 | 395 ya 141 | Source application ke dono neighbours ka topic alag hai. “Characteristics above” ke liye broader context review karo. |
| KB0098393 | 0 + 1 | 523 | Budget cross hota hai. Abhi alag rakho. Future experiment mein table ko poori rows par dobara baant sakte hain. |

Chaar candidate pairs mein 6 small chunks hain. Chaaron merge hue toh 162 se 158 chunks ka estimate hai. Retrieval benefit abhi measure nahi hua. Heading ya table ki position badalne par evaluator ko bhi original section boundaries verify karni hongi.

## Current console report · v1.0.1

```text
Parser 1.0.0 | chunker 1.0.1 | cl100k_base | budget 512
KB0098389    1 chunks  135–135 tokens
KB0098347    1 chunks  127–127 tokens
KB0098413    1 chunks  164–164 tokens
KB0098400    1 chunks  114–114 tokens
KB0098387    1 chunks   96– 96 tokens
KB0042644    1 chunks  170–170 tokens
KB0098314   46 chunks   79–512 tokens
KB0098331   41 chunks   13–503 tokens
KB0049026    4 chunks   86–434 tokens
KB0098356    6 chunks   17–238 tokens
KB0098352    5 chunks  295–495 tokens
KB0098312   14 chunks   49–451 tokens
KB0098377   13 chunks   46–483 tokens
KB0098348    8 chunks   19–494 tokens
KB0098393    6 chunks   15–510 tokens
KB0098343   13 chunks   80–427 tokens
Articles 16 | chunks 162
Median 267.5 | unique heading codes 73
1-49 tokens: 11
50-99 tokens: 15
100-299 tokens: 63
300-449 tokens: 34
450-512 tokens: 39
duplicate_groups: 1
questions: 1
saved_rows: 163
separate_solution_markers: 5
source_rows: 163
table_parts: 15
tables: 10
tagged_chunks: 81
REVIEW KB0098314 heading absent from metadata: Missing Fonts
REVIEW KB0098314[24] empty H2 in source and metadata
REVIEW KB0098331[0] small (17 tokens)
REVIEW KB0098331[1] small (34 tokens)
REVIEW KB0098331[4] small (13 tokens)
REVIEW KB0098331 Ifc_0020 heading [5] solution [6]
REVIEW KB0098331 Ifc_0021 heading [5] solution [6]
REVIEW KB0098331[9] small (13 tokens)
REVIEW KB0098331[14] small (27 tokens)
REVIEW KB0098331 DgnV8_0200 heading [22] solution [23]
REVIEW KB0098331 DgnV8_0215 heading [27] solution [28]
REVIEW KB0098331 Nwd_0014 heading [39] solution [40]
REVIEW KB0098331[32] empty H2 in source and metadata
REVIEW KB0098331[33] empty H2 in source and metadata
REVIEW KB0098356[0] small (17 tokens)
REVIEW KB0098356[1] small (44 tokens)
REVIEW KB0098312[6] small (49 tokens)
REVIEW KB0098377[2] small (46 tokens)
REVIEW KB0098348[0] small (19 tokens)
REVIEW KB0098393[0] small (15 tokens)
REVIEW Same text: KB0098331[4], KB0098331[9]
Status: REVIEW
```

## Baseline console report · v1.0.0

Square brackets mein zero-based chunk index hai. Ek chunk ek se zyada checks mein aa sakta hai.

```text
Parser 1.0.0 | chunker 1.0.0 | cl100k_base | budget 512
KB0098389    1 chunks  135–135 tokens
KB0098347    1 chunks  127–127 tokens
KB0098413    1 chunks  164–164 tokens
KB0098400    1 chunks  114–114 tokens
KB0098387    1 chunks   96– 96 tokens
KB0042644    1 chunks  170–170 tokens
KB0098314   46 chunks   79–512 tokens
KB0098331   41 chunks   13–503 tokens
KB0049026    4 chunks   86–434 tokens
KB0098356    6 chunks   17–238 tokens
KB0098352    5 chunks  295–495 tokens
KB0098312   14 chunks   49–451 tokens
KB0098377   13 chunks   46–483 tokens
KB0098348    8 chunks   19–494 tokens
KB0098393    6 chunks   15–510 tokens
KB0098343   13 chunks   80–427 tokens
Articles 16 | chunks 162
Median 267.5 | unique heading codes 73
1-49 tokens: 11
50-99 tokens: 15
100-299 tokens: 63
300-449 tokens: 34
450-512 tokens: 39
added_boundaries: 0
duplicate_groups: 1
lost_boundaries: 64
questions: 1
saved_rows: 163
separate_solution_markers: 5
source_rows: 163
spacing_chunks: 7
table_parts: 15
tables: 10
tagged_chunks: 81
FAIL KB0098314 word boundaries lost=24 added=0
FAIL KB0098331 word boundaries lost=40 added=0
REVIEW KB0098314 heading absent from metadata: Missing Fonts
REVIEW KB0098314[3] check word spacing
REVIEW KB0098314[7] check word spacing
REVIEW KB0098314[24] empty H2 in source and metadata
REVIEW KB0098331[0] small (17 tokens)
REVIEW KB0098331[1] small (34 tokens)
REVIEW KB0098331[4] small (13 tokens)
REVIEW KB0098331 Ifc_0020 heading [5] solution [6]
REVIEW KB0098331 Ifc_0021 heading [5] solution [6]
REVIEW KB0098331[9] small (13 tokens)
REVIEW KB0098331[14] small (27 tokens)
REVIEW KB0098331 DgnV8_0200 heading [22] solution [23]
REVIEW KB0098331 DgnV8_0215 heading [27] solution [28]
REVIEW KB0098331 Nwd_0014 heading [39] solution [40]
REVIEW KB0098331[22] check word spacing
REVIEW KB0098331[23] check word spacing
REVIEW KB0098331[28] check word spacing
REVIEW KB0098331[30] check word spacing
REVIEW KB0098331[31] check word spacing
REVIEW KB0098331[32] empty H2 in source and metadata
REVIEW KB0098331[33] empty H2 in source and metadata
REVIEW KB0098356[0] small (17 tokens)
REVIEW KB0098356[1] small (44 tokens)
REVIEW KB0098312[6] small (49 tokens)
REVIEW KB0098377[2] small (46 tokens)
REVIEW KB0098348[0] small (19 tokens)
REVIEW KB0098393[0] small (15 tokens)
REVIEW Same text: KB0098331[4], KB0098331[9]
Status: FAIL
```
