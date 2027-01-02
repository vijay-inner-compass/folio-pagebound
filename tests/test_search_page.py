"""Tests for the Search area of the page.

Covers FR-013 to FR-019, FR-021, FR-049, FR-050 and "Page design" in the plan. All filings are made up.
"""
import re

import pytest
from conftest import annual_report, shown

from folio import messages, settings
from folio.page import passage_text

QUESTION = "What was the cash?"


def ask(page, question=QUESTION):
    """Type a question on the page, and press Search."""
    at = page.show("Search")
    at.text_input(key="question").set_value(question)
    next(b for b in at.button if b.label == "Search").click().run()
    assert not at.exception
    return at


def cards(at):
    """Return the words of each result card, without what opens on click."""
    made = []
    for rank in (1, 2, 3):
        try:
            card = at.container(key=f"card-result-{rank}")
        except KeyError:
            break
        inside = {id(item) for box in card.get("expander") for kind in ("html", "markdown", "caption", "code")
                  for item in box.get(kind)}
        made.append([str(item.value) for kind in ("html", "markdown", "caption") for item in card.get(kind)
                     if id(item) not in inside])
    return made


def test_a_card_shows_everything_without_a_click(page):
    """Catches a period, a unit or a flag that is hidden until somebody looks for it (FR-015)."""
    page.add(pages=annual_report())
    page.run()
    at = ask(page)
    assert messages.CLOSEST in shown(at)
    for card in cards(at):
        words = re.sub(r"<[^>]+>", " ", " ".join(card))
        for needed in ("MADE-UP WIDGETS, INC.", "Period", "Page", "widgets.pdf", "Filing date", "Currency", "Unit",
                       "Scope", "not stated"):
            assert needed in words, needed
    assert len(cards(at)) == len(page.pinecone.data["trial"]) >= 1


def test_the_card_has_the_order_of_the_plan(page):
    """Catches a flag below the passage, where it is read too late."""
    from folio.records import store
    page.add()
    run = page.run()["widgets.pdf"]
    page.records().add_flag(run["file_id"], run["settings_version"], 2, store.MISSING_NUMBER)
    card = next(c for c in cards(ask(page)) if store.MISSING_NUMBER in " ".join(c))
    place = [next(i for i, part in enumerate(card) if words in part) for words in
             ("MADE-UP WIDGETS, INC.", "widgets.pdf", store.MISSING_NUMBER, "Currency", "1,500")]
    assert place == sorted(place)


def test_the_original_page_is_beside_every_result(page):
    """Catches a result that an analyst cannot check without an engineer (FR-013)."""
    page.add()
    page.run()
    at = ask(page)
    assert len(at.image) == len(cards(at))


def test_a_missing_original_gives_words_and_not_an_error(page):
    """Catches a page that breaks when the kept PDF is gone."""
    page.add()
    page.run()
    for kept in (page.paths.LIVE / "originals").iterdir():
        kept.unlink()
    assert messages.NO_PAGE in shown(ask(page))


def test_not_approved_yet_is_shown_until_a_setup_is_approved(page, monkeypatch):
    """Catches results that look ready for use before they were scored (FR-049)."""
    assert messages.NOT_APPROVED in shown(page.show("Search"))
    rules = settings.load()
    rules["approval"] = {"settings_version": settings.version(rules), "approved_by": "A. Person", "date": "2027-01-03"}
    monkeypatch.setattr(settings, "load", lambda path=None: rules)
    assert messages.NOT_APPROVED not in shown(page.show("Search"))


def test_the_known_weaknesses_are_on_the_page(page):
    """Catches weaknesses that only engineers can read (FR-050)."""
    assert "Where Folio can be wrong or incomplete" in shown(page.show("Search"))


def test_an_earlier_search_can_be_opened_again(page):
    """Catches a history that is kept but cannot be used (FR-021)."""
    page.add()
    page.run()
    before = cards(ask(page))
    at = page.show("Search")
    assert cards(at) == []
    at.selectbox(key="earlier").select_index(0).run()
    assert not at.exception and cards(at) == before and QUESTION in shown(at)


def test_a_failed_search_says_what_to_do_without_the_key(page, monkeypatch):
    """Catches a code trace, or a key on the screen."""
    from folio.search import search
    page.add()
    page.run()

    def broken(**_):
        """Stand in for a service whose error repeats the key."""
        raise ValueError("bad request with made-up-secret-key")
    monkeypatch.setattr(search, "pause", lambda seconds: None)
    monkeypatch.setattr(page.pinecone, "query", broken)
    words = shown(ask(page))
    assert messages.SERVICE["other"].reason in words and "Next: " in words and "secret" not in words


def test_an_empty_desk_gives_help(page):
    """Catches an empty answer that looks like "not in the filings"."""
    assert messages.NOTHING_TO_SEARCH.reason in shown(ask(page))


# --- The text of a passage ------------------------------------------------------------------------------------

def test_numbers_stand_right_and_keep_their_signs():
    """Catches a bracket, a minus or a dollar sign that is lost or changed on the way to the screen."""
    made = passage_text.html("Loss | $(1,234) | -5% | —\nSales rose by $5 and $6.", table=True)
    assert re.findall(r"<td[^>]*>([^<]*)</td>", made) == ["Loss", "$(1,234)", "-5%", "—"]
    assert made.count("text-align:right") == 3 and "Sales rose by $5 and $6." in made


@pytest.mark.parametrize("words", ["<script>alert(1)</script>", "a | <img src=x onerror=alert(1)>"])
def test_words_of_a_filing_never_act_as_page_code(words):
    """Catches a PDF that changes the page, or shows something that is not in the filing."""
    made = passage_text.html(words, table=True)
    assert "<script" not in made and "<img" not in made and "&lt;" in made


def test_text_with_a_bar_is_not_turned_into_a_table():
    """Catches a sentence that is broken into cells."""
    assert "<td" not in passage_text.html("Yes | no is how the form asks.", table=False)
