import pytest
from bs4 import BeautifulSoup

from rag.processing.parser import convert_html_to_markdown
from rag.processing.tables import expand_table


def test_two_level_implicit_headers_and_links():
    html = """<table><tbody>
    <tr><td rowspan="2">Product</td><td colspan="2">Platform</td></tr>
    <tr><td>&nbsp;Client</td><td>Portal</td></tr>
    <tr><td><a href="/kb">Tool_1</a></td><td>•</td><td></td></tr>
    </tbody></table>"""
    table = BeautifulSoup(html, "html.parser").table
    grid = expand_table(table)
    assert grid[0][0] is grid[1][0]
    assert grid[0][1] is grid[0][2]
    assert grid[1][1].text.strip() == "Client"
    assert convert_html_to_markdown(html).splitlines() == [
        "| Product | Platform - Client | Platform - Portal |",
        "| --- | --- | --- |",
        "| [Tool_1](/kb) | • |  |",
    ]


def test_body_rowspan_and_colspan():
    html = """<table>
    <tr><th>App</th><th>Format</th><th>Version</th></tr>
    <tr><td rowspan="2">CAD</td><td>dwg</td><td>1.2</td></tr>
    <tr><td colspan="2">N/A</td></tr></table>"""
    assert convert_html_to_markdown(html).splitlines()[2:] == [
        "| CAD | dwg | 1.2 |", "| CAD | N/A | N/A |"
    ]


def test_layout_columns_collapsed_only_when_shared_in_every_row():
    html = """<table><tr><td colspan="2">Client</td><td>Portal</td></tr>
    <tr><td colspan="2">•</td><td>•</td></tr></table>"""
    assert convert_html_to_markdown(html).splitlines() == [
        "| Client | Portal |", "| --- | --- |", "| • | • |"
    ]


def test_explicit_thead_with_multiple_children():
    html = """<table><thead><tr><th colspan="2">Group</th></tr>
    <tr><th>A</th><th>B</th></tr></thead>
    <tbody><tr><td>1</td><td>2</td></tr></tbody></table>"""
    assert convert_html_to_markdown(html).splitlines()[0] == "| Group - A | Group - B |"


@pytest.mark.parametrize("tag", ["td", "th"])
def test_simple_table(tag):
    html = f"<table><tr><{tag}>Label</{tag}></tr><tr><td>Data</td></tr></table>"
    assert convert_html_to_markdown(html) == "| Label |\n| --- |\n| Data |"


@pytest.mark.parametrize("body", [
    '<tr><td colspan="2">Unclear</td></tr><tr><td>A</td><td>B</td></tr>',
    '<tr><td rowspan="3">A</td></tr>',
    '<tr><td colspan="999999999">A</td></tr>',
    '<tr><td rowspan="0">A</td></tr>',
    '<tr><td>A</td><td rowspan="2">B</td></tr><tr><td colspan="2">C</td></tr>',
    '<tr><td><table><tr><td>inner</td></tr></table></td></tr>',
])
def test_warning_and_preserved_table_on_ambiguous_input(body):
    html = f"<table>{body}</table>"
    with pytest.warns(UserWarning, match="Preserved table as HTML"):
        result = convert_html_to_markdown("<p>Before</p>" + html + "<p>After</p>")
    assert html in result and "```html" in result
    assert result.startswith("Before") and result.endswith("After")
