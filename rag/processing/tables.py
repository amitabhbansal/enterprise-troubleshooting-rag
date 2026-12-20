"""Expand merged HTML cells before handing ordinary tables to Markdownify."""
import re
import warnings
from copy import deepcopy

from bs4 import BeautifulSoup, Tag
from markdownify import MarkdownConverter


def expand_table(table: Tag) -> list[list[Tag]]:
    """Each occupied position points to its original cell, including spans."""
    if table.find("table"):
        raise ValueError("nested table")

    rows = table.find_all("tr")
    grid: list[dict[int, Tag]] = []
    for _ in rows:
        grid.append({})

    # Bound expansion even for malformed or extremely large source spans.
    remaining = 50_000
    for r, row in enumerate(rows):
        col = 0
        for cell in row.find_all(["td", "th"], recursive=False):
            while col in grid[r]:
                col += 1

            height = int(cell.get("rowspan", "1"))
            width = int(cell.get("colspan", "1"))
            remaining -= height * width
            if height < 1 or width < 1 or r + height > len(rows) or remaining < 0:
                raise ValueError("invalid or oversized span")
            for y in range(r, r + height):
                if rows[y].parent is not row.parent:
                    raise ValueError("rowspan crosses a row group")
                for x in range(col, col + width):
                    if x in grid[y]:
                        raise ValueError("overlapping spans")
                    grid[y][x] = cell
            col += width

    result = []
    for row_cells in grid:
        if not row_cells or len(row_cells) != len(grid[0]) or max(row_cells) != len(row_cells) - 1:
            raise ValueError("incomplete table row")
        cells = []
        for i in range(len(row_cells)):
            cells.append(row_cells[i])
        result.append(cells)
    if not result:
        raise ValueError("empty table")
    return result


def _header_depth(table: Tag, grid: list[list[Tag]]) -> int:
    # Explicit header groups take priority over inferred headers.
    if table.thead:
        depth = len(table.thead.find_all("tr"))
        if not depth or table.find("tr").parent is not table.thead:
            raise ValueError("ambiguous header group")
        return depth

    depth = 0
    for row in grid:
        if not all(cell.name == "th" for cell in row):
            break
        depth += 1
    if depth:
        return depth

    # An unmarked second header row is only inferred when it splits a
    # first-row group and all other headings continue through rowspans.
    first = grid[0]
    if not any(cell.has_attr("rowspan") and int(cell["rowspan"]) > 1 for cell in first):
        return 1

    split = False
    for col, cell in enumerate(first):
        child = grid[1][col]
        if cell is child:
            continue
        if int(cell.get("colspan", "1")) == 1 or int(child.get("colspan", "1")) != 1:
            raise ValueError("ambiguous second header row")
        split = True
    if not split:
        raise ValueError("no distinct child headers")
    return 2


def flatten_table(table: Tag) -> Tag:
    grid = expand_table(table)
    depth = _header_depth(table, grid)
    if depth >= len(grid) or table.find(["caption", "tfoot"]):
        raise ValueError("unsupported table structure")

    columns = []
    for col in range(len(grid[0])):
        if grid[depth - 1][col] is grid[depth][col]:
            raise ValueError("header spans into data")
        # Collapse a redundant layout column only if every row shares the
        # exact same cell. Equal text in different cells must stay separate.
        if col and all(row[col] is row[col - 1] for row in grid):
            continue
        if col and grid[depth - 1][col] is grid[depth - 1][col - 1]:
            raise ValueError("missing child column labels")
        columns.append(col)

    soup = BeautifulSoup("", "html.parser")
    flat = soup.new_tag("table")
    header = soup.new_tag("tr")
    flat.append(header)
    for col in columns:
        heading = soup.new_tag("th")
        previous = None
        for row in grid[:depth]:
            cell = row[col]
            if cell is previous:
                continue
            if previous is not None:
                heading.append(" - ")
            for node in cell.contents:
                heading.append(deepcopy(node))
            previous = cell
        header.append(heading)

    for row in grid[depth:]:
        tr = soup.new_tag("tr")
        flat.append(tr)
        for col in columns:
            cell = deepcopy(row[col])
            cell.name = "td"
            cell.attrs.pop("rowspan", None)
            cell.attrs.pop("colspan", None)
            tr.append(cell)
    return flat


class ArticleMarkdownConverter(MarkdownConverter):
    """Keep Markdownify's standard conversion for ordinary HTML."""

    def __init__(self, *, warning_log: list[str] | None = None, **options):
        super().__init__(**options)
        self.warning_log = warning_log

    def convert_th(self, el, text, parent_tags):
        text = re.sub(r"\s+", " ", text)
        return super().convert_th(el, text, parent_tags)

    def process_tag(self, node: Tag, parent_tags=None) -> str:
        if node.name == "table" and node.select_one("table, [rowspan], [colspan]"):
            try:
                if "|" in str(node):
                    raise ValueError("literal pipe in table")
                node = flatten_table(node)
            except ValueError as error:
                message = f"Preserved table as HTML: {error}"
                if self.warning_log is None:
                    warnings.warn(message, stacklevel=2)
                else:
                    self.warning_log.append(message)
                html = str(node)
                fence = "```"
                while fence in html:
                    fence += "`"
                return f"\n\n{fence}html\n{html}\n{fence}\n\n"
        return super().process_tag(node, parent_tags)
