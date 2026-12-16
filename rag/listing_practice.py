import json
from pathlib import Path

import httpx

from rag.discovery import collect_category_paths, select_articles
from rag.models import ArticleAllowlist, CategoryNode
from rag.servicenow import ServiceNowConnector


def main() -> None:
    project = Path(__file__).resolve().parents[1]
    allowlist = ArticleAllowlist.model_validate_json(
        (project / "config/mvp_articles.json").read_bytes()
    )
    file_path = project / "data/raw/rag-scope-fields.json"

    with file_path.open(encoding="utf-8") as file:
        payload = json.load(file)

    meta = payload["result"]["meta"]
    all_articles = payload["result"]["articles"]

    # Load saved category tree
    tree_path = project / "data/raw/rag-tree.json"

    with tree_path.open(encoding="utf-8") as file:
        tree_payload = json.load(file)

    root = CategoryNode.model_validate(tree_payload)
    if root.count != len(all_articles) or meta["count"] != root.count:
        raise ValueError("Tree and saved article listing disagree on the article count.")

    # Discover category IDs and paths
    category_paths: dict[str, list[str]] = {}

    collect_category_paths(root, [], category_paths)

    category_ids = list(category_paths.keys())

    print("Discovered categories:", len(category_ids))
    print("Available articles:", len(all_articles))

    # Simulate a paginated ServiceNow API
    def mock_handler(request: httpx.Request) -> httpx.Response:
        offset = int(request.url.params["offset"])
        limit = int(request.url.params["limit"])

        actual_filter = request.url.params["filter"]
        expected_filter = meta["filter"]

        if actual_filter != expected_filter:
            raise ValueError("Category filter mismatch.")

        page_articles = all_articles[offset:offset + limit]

        page_meta = meta.copy()
        page_meta["start"] = float(offset)
        page_meta["end"] = float(offset + limit)

        page_response = {
            "result": {
                "meta": page_meta,
                "articles": page_articles,
            }
        }

        print(
            f"API Call | Offset: {offset} | "
            f"Limit: {limit} | "
            f"Returned: {len(page_articles)}"
        )

        return httpx.Response(
            status_code=200,
            json=page_response,
        )

    transport = httpx.MockTransport(mock_handler)

    # Execute article discovery
    with httpx.Client(
        base_url="https://servicenow.test",
        transport=transport,
    ) as client:
        connector = ServiceNowConnector(client)

        discovered_articles = []

        print("\nStarting discovery...\n")

        for article in connector.discover_articles(
            knowledge_base_id=meta["kb"],
            category_ids=category_ids,
            page_size=30,
        ):
            discovered_articles.append(article)

    # Verify discovery results
    expected_ids = set()
    discovered_ids = set()

    for article in all_articles:
        expected_ids.add(article["id"])

    for article in discovered_articles:
        discovered_ids.add(article.id)

    if discovered_ids != expected_ids:
        raise ValueError("Discovered article IDs do not match the fixture.")

    if len(discovered_articles) != len(expected_ids):
        raise ValueError("Unexpected duplicate articles.")

    selected = select_articles(discovered_articles, allowlist)
    print("\nDiscovery completed successfully")
    print("Total discovered:", len(discovered_articles))
    print("Unique articles:", len(discovered_ids))
    print("Selected MVP articles:", len(selected))
    for article in selected:
        print(f"{article.number} | {article.title}")


if __name__ == "__main__":
    main()
