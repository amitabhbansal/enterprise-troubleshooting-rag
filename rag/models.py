from pydantic import BaseModel, ConfigDict
from typing import Any

class ContentSection(BaseModel):
    model_config = ConfigDict(strict=True)

    label: str
    content: str
    column: str
    type: str


class KnowledgeArticle(BaseModel):
    model_config = ConfigDict(strict=True)

    number: str
    sys_id: str
    short_description: str
    language: str
    content: str | list[ContentSection]


class ArticleResponse(BaseModel):
    model_config = ConfigDict(strict=True)

    result: KnowledgeArticle

class ArticleFetchResult(BaseModel):
    model_config = ConfigDict(strict=True)

    raw_response: dict[str, Any]
    article: KnowledgeArticle