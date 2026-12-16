"""Category traversal and article selection independent of HTTP transport."""

from collections.abc import Iterable

from rag.exceptions import ConnectorResponseError
from rag.models import ArticleAllowlist, ArticleSummary, CategoryNode


def collect_category_paths(
    category: CategoryNode,
    parent_path: list[str],
    category_paths: dict[str, list[str]],
) -> None:
    if category.value in category_paths:
        raise ConnectorResponseError(f"Duplicate category ID: {category.value}")

    current_path = parent_path + [category.label]
    category_paths[category.value] = current_path
    for child in category.subcategories:
        collect_category_paths(child, current_path, category_paths)


def select_articles(
    articles: Iterable[ArticleSummary], allowlist: ArticleAllowlist
) -> list[ArticleSummary]:
    """Consume the full discovery stream before returning matches in config order."""
    requested = set(allowlist.article_numbers)
    matches: dict[str, ArticleSummary] = {}
    for article in articles:
        if article.number in requested:
            if article.number in matches:
                raise ConnectorResponseError(f"Duplicate selection: {article.number}")
            matches[article.number] = article

    missing = requested.difference(matches)
    if missing:
        raise ConnectorResponseError(f"Missing articles: {', '.join(sorted(missing))}")

    selected = []
    for number in allowlist.article_numbers:
        selected.append(matches[number])
    return selected
