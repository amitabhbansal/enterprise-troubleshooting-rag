from collections.abc import Iterator
from json import JSONDecodeError
from typing import Any

import httpx
from pydantic import ValidationError

from rag.exceptions import (
    ConnectorApplicationError,
    ConnectorHTTPError,
    ConnectorResponseError,
    ConnectorTransportError,
)
from rag.models import (
    ArticleFetchResult,
    ArticleListResponse,
    ArticleResponse,
    ArticleSummary,
    CategoryNode,
)


class ServiceNowConnector:
    def __init__(self, client: httpx.Client) -> None:
        self.client = client

    def _request_json(
        self,
        path: str,
        *,
        resource: str,
        params: dict[str, str | int] | None = None,
    ) -> dict[str, Any]:

        try:
            response = self.client.get(path, params=params)
            response.raise_for_status()

        except httpx.HTTPStatusError as error:
            status_code = error.response.status_code

            raise ConnectorHTTPError(
                f"Failed to fetch {resource}: HTTP {status_code}."
            ) from error

        except httpx.RequestError as error:
            raise ConnectorTransportError(
                f"Could not reach ServiceNow while fetching {resource}."
            ) from error

        try:
            payload = response.json()

        except (JSONDecodeError, UnicodeDecodeError) as error:
            raise ConnectorResponseError(
                f"ServiceNow returned invalid JSON for {resource}."
            ) from error

        if not isinstance(payload, dict):
            raise ConnectorResponseError(
                "Expected a JSON object in the article response."
            )

        source_result = payload.get("result")

        if isinstance(source_result, dict) and "error_msg" in source_result:
            raise ConnectorApplicationError(
                f"ServiceNow reported an error: {source_result['error_msg']}"
            )

        return payload

    def get_category_tree(
        self, *, portal_id: str, knowledge_base_id: str, category_id: str
    ) -> CategoryNode:
        payload = self._request_json(
            "/api/now/sp/page",
            resource="category tree",
            params={
                "id": "kb_category",
                "sysparm_portal": portal_id,
                "kb_id": knowledge_base_id,
                "kb_category": category_id,
            },
        )
        # Portal layout can change. Select by ID, never by widget position.
        try:
            nodes = payload["result"]["containers"]
            for key in ("rows", "columns", "widgets"):
                children = []
                for node in nodes:
                    children.extend(node.get(key, []))
                nodes = children

            for item in nodes:
                widget = item.get("widget") or {}
                data = widget.get("data") or {}
                categories = data.get("categories")
                if not isinstance(categories, list):
                    continue
                for category in categories:
                    if isinstance(category, dict) and category.get("value") == category_id:
                        return CategoryNode.model_validate(category)
        except (KeyError, AttributeError, TypeError, ValidationError) as error:
            raise ConnectorResponseError("Invalid portal category tree.") from error
        raise ConnectorResponseError("Requested category missing from portal.")

    def get_article(self, article_number: str) -> ArticleFetchResult:
        path = f"/api/sn_km_api/knowledge/articles/{article_number}"

        payload = self._request_json(
            path,
            resource=article_number,
        )

        try:
            validated_response = ArticleResponse.model_validate(payload)

        except ValidationError as error:
            raise ConnectorResponseError(
                f"Article {article_number} does not match the expected schema."
            ) from error

        return ArticleFetchResult(
            raw_response=payload,
            article=validated_response.result,
        )

    def list_articles(
        self,
        *,
        knowledge_base_id: str,
        category_ids: list[str],
        limit: int = 30,
        offset: int = 0,
    ) -> ArticleListResponse:

        if not knowledge_base_id.strip():
            raise ValueError("A knowledge base ID is required.")
        if not category_ids or any(not item.strip() or "," in item or "^" in item for item in category_ids):
            raise ValueError("Provide at least one valid category ID.")

        if limit <= 0:
            raise ValueError("Limit must be greater than zero.")

        if offset < 0:
            raise ValueError("Offset cannot be negative.")

        path = "/api/sn_km_api/knowledge/articles"

        category_filter = "kb_categoryIN" + ",".join(category_ids)

        params = {
            "kb": knowledge_base_id,
            "filter": category_filter,
            "limit": limit,
            "offset": offset,
            "fields": (
                "number,kb_category,sys_updated_on,"
                "kb_knowledge_base,workflow_state,sys_created_on"
            ),
        }

        payload = self._request_json(
            path,
            resource="article list",
            params=params,
        )

        try:
            response = ArticleListResponse.model_validate(payload)

        except ValidationError as error:
            raise ConnectorResponseError(
                "Article list does not match the expected schema."
            ) from error

        if response.result.meta.status.code != 200:
            raise ConnectorApplicationError(
                f"Listing failed with status "
                f"{response.result.meta.status.code}."
            )

        result = response.result
        if result.meta.kb != knowledge_base_id or result.meta.filter != category_filter:
            raise ConnectorResponseError("Listing does not match the requested scope.")
        if result.meta.start != offset or len(result.articles) > limit:
            raise ConnectorResponseError("Unexpected listing offset or page size.")
        for article in result.articles:
            fields = article.fields
            if fields is None:
                raise ConnectorResponseError(f"Missing metadata for {article.number}.")
            if (
                fields.kb_category.value not in category_ids
                or fields.kb_knowledge_base.value != knowledge_base_id
                or fields.number.value != article.number
            ):
                raise ConnectorResponseError(f"Inconsistent metadata for {article.number}.")
        return response

    def discover_articles(
        self,
        *,
        knowledge_base_id: str,
        category_ids: list[str],
        page_size: int = 30,
    ) -> Iterator[ArticleSummary]:
        """Yield one page at a time. Only normal exhaustion completes discovery."""

        offset = 0
        expected_count: int | None = None
        seen_ids: set[str] = set()
        seen_numbers: set[str] = set()

        while True:
            response = self.list_articles(
                knowledge_base_id=knowledge_base_id,
                category_ids=category_ids,
                limit=page_size,
                offset=offset,
            )

            articles = response.result.articles
            meta = response.result.meta

            if expected_count is None:
                expected_count = int(meta.count)

            elif meta.count != expected_count:
                raise ConnectorResponseError(
                    "Article count changed during discovery."
                )

            if not articles and offset < expected_count:
                raise ConnectorResponseError(
                    f"Unexpected empty page at offset {offset}."
                )

            if offset + len(articles) > expected_count:
                raise ConnectorResponseError(
                    "Received more articles than expected."
                )

            for article in articles:
                if article.id in seen_ids or article.number in seen_numbers:
                    raise ConnectorResponseError(
                        f"Duplicate article detected: {article.number}."
                    )

                seen_ids.add(article.id)
                seen_numbers.add(article.number)

                yield article

            offset += len(articles)

            if offset == expected_count:
                break
