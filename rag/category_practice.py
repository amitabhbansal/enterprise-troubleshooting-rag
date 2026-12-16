from pathlib import Path

from rag.discovery import collect_category_paths
from rag.models import CategoryNode


def main() -> None:
    tree_path = Path(__file__).resolve().parents[1] / "data/raw/rag-tree.json"
    root = CategoryNode.model_validate_json(tree_path.read_bytes())
    category_paths: dict[str, list[str]] = {}
    collect_category_paths(root, [], category_paths)

    print("Root category:", root.label)
    print("Total articles:", root.count)
    print("Immediate children:", len(root.subcategories))
    print("Total categories:", len(category_paths))
    print("Sample category path:", " > ".join(category_paths["013eeaac1bb58690f3fc5287624bcb77"]))


if __name__ == "__main__":
    main()
