"""Two of the FR-058 tests: a result must name the page that really holds the figure.

Covers FR-010, FR-015, FR-058 and SC-013. Every figure is made up. The page is read again from the kept PDF, so the test
does not trust what Folio stored.
"""
import io

import pypdfium2
import pytest
from conftest import annual_report
from PIL import Image

from folio import paths
from folio.evaluation.evidence import holds
from folio.page.page_image import page_image
from folio.parsing.page_text import text_on_page
from folio.search import search

FIGURES = {"Cash": "(40)", "Stock": "(41)", "Debt": "(42)"}


@pytest.fixture
def results(small):
    """Give a test the result for each figure. The same kind of table stands on three pages, with other figures."""
    first = annual_report()
    pages = [[f"{name.upper()} NOTE", f"The {name.lower()} of the company is in the table below for the year.",
              "Item | 2022 | 2021", f"{name} | 1,500 | {figure}"] for name, figure in FIGURES.items()]
    small.add(pages=[*first[:1], first[1][:5], *pages])
    run = small.run(small.rules)["widgets.pdf"]
    records = small.records()
    found = [search.describe(records, p["record_id"], "trial")
             for p in records.passages(run["file_id"], run["settings_version"])]
    return {name: [r for r in found if figure in r["text"]] for name, figure in FIGURES.items()}


def original(result):
    """Return the path of the PDF that Folio kept for a result."""
    return paths.LIVE / "originals" / f"{result['file_id']}.pdf"


def test_the_named_page_contains_the_figure(results):
    """Catches a page number that is one off, or the printed number in place of the physical one."""
    for number, (name, figure) in enumerate(FIGURES.items(), start=3):
        assert results[name], "the figure must be in a passage at all"
        for result in results[name]:
            # A passage of even size may also touch the heading of the next page. Both are then named.
            assert number in result["pages"] and set(result["pages"]) <= {number, number + 1}
            assert holds(text_on_page(original(result), number), figure)


def test_a_page_without_the_figure_is_not_accepted(results):
    """Catches a check that says yes to every page, also to the next one with the same kind of table."""
    for name, figure in FIGURES.items():
        result = results[name][0]
        others = {1, 2, 3, 4, 5} - set(result["pages"])
        assert not any(holds(text_on_page(original(result), page), figure) for page in others)


def test_the_page_that_is_drawn_is_the_page_that_is_named(results):
    """Catches a picture of the page before or after, because pages are counted from 0 in the PDF library."""
    result = results["Stock"][0]
    drawn = Image.open(io.BytesIO(page_image(result["file_id"], 4))).convert("L")
    document = pypdfium2.PdfDocument(original(result))
    real = [document[i].render(scale=drawn.width / document[i].get_width()).to_pil().convert("L") for i in range(5)]
    document.close()
    assert [drawn.tobytes() == picture.tobytes() for picture in real] == [False, False, False, True, False]


def test_a_page_that_does_not_exist_is_refused(results):
    """Catches page 0, which the PDF library would read as the last page."""
    for page in (0, 99):
        with pytest.raises(ValueError):
            page_image(results["Cash"][0]["file_id"], page)
