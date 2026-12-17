"""Earlier HTML exercise. No disk I/O or dependency on the ingestion path."""
from bs4 import BeautifulSoup


def parse_issue_example(article: dict) -> dict:
    soup = BeautifulSoup(article["content"], "html.parser")

    sections = {}

    for section_name in ["Issue", "Cause", "Solution"]:
        label = soup.find("strong", string=f"{section_name}:")

        if label is None:
            raise ValueError(f"Missing section label: {section_name}")

        paragraph = label.find_parent("p")
        bullet_list = paragraph.find_next_sibling()

        if bullet_list is None or bullet_list.name != "ul":
            raise ValueError(f"Expected a bullet list after: {section_name}")

        section_items = []
        for item in bullet_list.find_all("li", recursive=False):
            text = item.get_text(" ", strip=True)
            section_items.append(text)

        sections[section_name] = section_items

    links = []
    for link in soup.find_all("a", href=True):
        link_details = {
            "text": link.get_text(" ", strip=True),
            "url": link.get("href"),
        }
        links.append(link_details)

    parsed_article = {
        "number": article["number"],
        "title": article["short_description"],
        "language": article["language"],
        "sections": sections,
        "links": links,
    }
    return parsed_article
