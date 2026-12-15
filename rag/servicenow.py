from json import JSONDecodeError

import httpx
from pydantic import ValidationError

from rag.exceptions import (
    ConnectorApplicationError,
    ConnectorHTTPError,
    ConnectorResponseError,
    ConnectorTransportError,
)
from rag.models import ArticleFetchResult, ArticleResponse

class ServiceNowConnector:
    def __init__(self, client: httpx.Client) -> None:
        self.client = client

    def get_article(self, article_number: str) -> ArticleFetchResult:
        path = f"/api/sn_km_api/knowledge/articles/{article_number}"

        try:
            response = self.client.get(path)
            response.raise_for_status()

        except httpx.HTTPStatusError as error:
            status_code = error.response.status_code

            raise ConnectorHTTPError(
                f"Failed to fetch {article_number}: HTTP {status_code}."
            ) from error

        except httpx.RequestError as error:
            raise ConnectorTransportError(
                f"Could not reach ServiceNow while fetching {article_number}."
            ) from error

        try:
            payload = response.json()
        except (JSONDecodeError, UnicodeDecodeError) as error:
            raise ConnectorResponseError(
                f"ServiceNow returned invalid JSON for {article_number}."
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