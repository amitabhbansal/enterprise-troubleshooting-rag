import json
from pathlib import Path
from bs4 import BeautifulSoup

file_path = Path("data/raw/KB0098389.json")

with file_path.open(encoding="utf-8") as file:
    response = json.load(file)

article = response["result"]

print(f"Article: {article['number']}")
print(f"Title: {article['short_description']}")
print(f"Language: {article['language']}")
print(f"Content type: {type(article['content']).__name__}")
print(f"HTML characters: {len(article['content'])}")
print(f"Attachments: {len(article.get('attachments', []))}")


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

for section_name, items in sections.items():
    print(f"\n{section_name}:")
    for index, text in enumerate(items, start=1):
        print(f"{index}. {text}")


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

print("\nParsed article:")
print(json.dumps(parsed_article, indent=2, ensure_ascii=False))

output_path = Path("data/processed/KB0098389.json")
output_path.parent.mkdir(parents=True, exist_ok=True)

if output_path.exists():
    with output_path.open(encoding="utf-8") as file:
        existing_article = json.load(file)

    if existing_article != parsed_article:
        raise FileExistsError(
            f"Existing processed output differs: {output_path}. Nothing was overwritten."
        )

    print("\nProcessed file already matches; no changes made.")
else:
    with output_path.open("x", encoding="utf-8") as file:
        json.dump(parsed_article, file, indent=2, ensure_ascii=False)

    print(f"\nSaved parsed article to: {output_path}")
