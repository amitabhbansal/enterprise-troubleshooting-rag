"""Synthetic API shapes for tests only. No downloaded content."""
from datetime import UTC, datetime
from pathlib import Path

from rag.discovery import collect_category_paths
from rag.ingestion.orchestrator import KB_ID, ROOT_ID
from rag.models import ArticleAllowlist, ArticleFetchResult, ArticleResponse, ArticleSummary, CategoryNode

PROJECT = Path(__file__).resolve().parents[1]
PAIR = ["KB0098389", "KB0042644"]


def detail(number):
    content = "<p>Example</p>"
    if number == PAIR[1]:
        content = [
            dict(label="Question", content="<p>Why?</p>", column="kb_question", type="html"),
            dict(label="Answer", content="<p>Example</p>", column="kb_answer", type="html"),
        ]
    return {"result": dict(number=number, sys_id="test-" + number, language="en",
                           short_description="Sample", content=content, extra_field="retain")}


def category_tree():
    leaf = CategoryNode(label="Leaf", value="leaf", level=2, count=113, subcategories=[])
    branch = CategoryNode(label="Branch", value="branch", level=1, count=113, subcategories=[leaf])
    return CategoryNode(label="Root", value=ROOT_ID, level=0, count=113, subcategories=[branch])


def listing_data():
    paths = {}
    collect_category_paths(category_tree(), [], paths)
    numbers = ArticleAllowlist.model_validate_json(
        (PROJECT / "config/mvp_articles.json").read_bytes()
    ).article_numbers
    numbers.extend(f"KB{9000000+i}" for i in range(97))
    articles = []
    for number in numbers:
        values = dict(number=number, kb_category="leaf", sys_updated_on="2025-01-01 12:00:00",
                      kb_knowledge_base=KB_ID, workflow_state="published", sys_created_on="2024-01-01")
        fields = {}
        for key, value in values.items():
            fields[key] = dict(value=value, display_value=value, name=key, label=key, type="string")
        articles.append(dict(number=number, id="kb_knowledge:test-" + number, title="Sample",
                             link="?id=kb_article_view&sys_kb_id=test-" + number, snippet="",
                             score=-1, fields=fields))
    meta = dict(start=0, end=113, count=113, fields=",".join(values), query="", language="en",
                filter="kb_categoryIN" + ",".join(paths), kb=KB_ID, status={"code": 200})
    return dict(meta=meta, articles=articles)


def sample_records():
    rows = listing_data()["articles"]
    records = []
    for number in PAIR:
        row = next(row for row in rows if row["number"] == number)
        payload = detail(number)
        result = ArticleFetchResult(raw_response=payload, article=ArticleResponse.model_validate(payload).result)
        records.append((ArticleSummary.model_validate(row), result, datetime.now(UTC)))
    return category_tree(), KB_ID, records
