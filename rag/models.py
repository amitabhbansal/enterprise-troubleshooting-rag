from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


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


class ServiceNowField(BaseModel):
    model_config = ConfigDict(strict=True)

    display_value: str
    name: str
    label: str
    type: str
    value: str


class ArticleFields(BaseModel):
    model_config = ConfigDict(strict=True)

    number: ServiceNowField
    kb_category: ServiceNowField
    sys_updated_on: ServiceNowField
    kb_knowledge_base: ServiceNowField
    workflow_state: ServiceNowField
    sys_created_on: ServiceNowField


class ArticleSummary(BaseModel):
    model_config = ConfigDict(strict=True)

    number: str
    title: str
    id: str = Field(min_length=1)
    link: str
    snippet: str
    score: float
    fields: ArticleFields | None = None


class PaginationStatus(BaseModel):
    model_config = ConfigDict(strict=True)

    code: float = Field(multiple_of=1)


class PaginationMetadata(BaseModel):
    model_config = ConfigDict(strict=True)

    start: float = Field(ge=0, multiple_of=1)
    end: float = Field(ge=0, multiple_of=1)
    count: float = Field(ge=0, multiple_of=1)

    fields: str
    query: str
    filter: str
    kb: str
    language: str
    status: PaginationStatus


class ArticleListResult(BaseModel):
    model_config = ConfigDict(strict=True)

    meta: PaginationMetadata
    articles: list[ArticleSummary]


class ArticleListResponse(BaseModel):
    model_config = ConfigDict(strict=True)

    result: ArticleListResult


class CategoryNode(BaseModel):
    model_config = ConfigDict(strict=True)

    label: str = Field(min_length=1)
    value: str = Field(min_length=1)
    level: int = Field(ge=0)
    count: int = Field(ge=0)
    subcategories: list["CategoryNode"]


ArticleNumber = Annotated[str, Field(pattern=r"^KB[0-9]{7}$")]


class ArticleAllowlist(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    article_numbers: list[ArticleNumber] = Field(min_length=1)

    @field_validator("article_numbers")
    @classmethod
    def validate_unique_articles(cls, article_numbers: list[str]) -> list[str]:
        if len(article_numbers) != len(set(article_numbers)):
            raise ValueError("Duplicate article numbers are not allowed.")
        return article_numbers
