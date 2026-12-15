import httpx

from rag.servicenow import ServiceNowConnector
from rag.settings import Settings


def main() -> None:
    settings = Settings()

    with httpx.Client(
        base_url=str(settings.base_url),
        timeout=settings.timeout_seconds,
        headers={"Accept": "application/json"},
    ) as client:
        connector = ServiceNowConnector(client)

        result = connector.get_article("KB0098389")

        print(f"Returned type: {type(result).__name__}")
        print(f"Raw article: {result.raw_response['result']['number']}")
        print(f"Validated article: {result.article.number}")
        print(f"Validated type: {type(result.article).__name__}")


if __name__ == "__main__":
    main()