import httpx

from rag.models import ArticleFetchResult, ArticleResponse


class ServiceNowConnector:
    def __init__(self, client: httpx.Client) -> None:
        self.client = client

    def get_article(self, article_number: str) -> ArticleFetchResult:
        path = f"/api/sn_km_api/knowledge/articles/{article_number}"

        response = self.client.get(path)
        response.raise_for_status()

        payload = response.json()

        if not isinstance(payload, dict):
            raise ValueError("Expected a JSON object in the article response.")

        source_result = payload.get("result")

        if isinstance(source_result, dict) and "error_msg" in source_result:
            raise ValueError(
                f"ServiceNow reported an error: {source_result['error_msg']}"
            )

        validated_response = ArticleResponse.model_validate(payload)

        return ArticleFetchResult(
            raw_response=payload,
            article=validated_response.result,
        )