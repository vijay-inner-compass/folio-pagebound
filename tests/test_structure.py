"""Tests for passages that follow the structure of a filing.

Covers FR-009, FR-010, FR-013 and FR-028, and plan section 3 and questions Q4, Q15 and Q16. The heading levels are made
up here, because the heading rule has its own tests. Every name and figure is made up.
"""
import re
from collections import Counter

import pytest
from conftest import table

from folio import settings
from folio.chunking import even
from folio.chunking.tokens import count
from folio.labels import passages, units

FACTS = {"company": "Made-up Inc.", "filing_year": "2022", "filing_date": None, "currency": "USD"}
OPTIONS = {"chunking": {"method": "structure", "size": 60, "very_small": 12, "shown": 2048}, "labels": {"embedded": True}}


class Filing:
    """Makes the blocks of a filing in order, with the sections that assemble.py would give them."""

    def __init__(self):
        """Start with no heading, as at the top of a filing."""
        self.blocks, self.main, self.sub, self.level, self.page = [], None, None, "unclear", 1

    def _add(self, block):
        """Add a block with its number, page, section and level."""
        block.update(id=f"b{len(self.blocks):03d}", page=self.page, parser="docling", reasons=[],
                     section_path=[p for p in (self.main, self.sub) if p],
                     heading_level={"level": self.level, "basis": "font" if self.level != "unclear" else None})
        block.setdefault("pages", [self.page])
        self.blocks.append(block)
        return self

    def heading(self, level, text):
        """Add a heading. level is main, sub or unclear."""
        self.level = level
        self.main = text if level == "main" else None if level == "unclear" else self.main
        self.sub = {"main": None, "sub": text, "unclear": f"{text} (level unclear)"}[level]
        return self._add({"type": "heading", "text": text})

    def text(self, words):
        """Add a paragraph."""
        return self._add({"type": "paragraph", "text": words})

    def table(self, rows, notes=(), title="Made-up sales (in thousands)", columns=(["Item"], ["2022"], ["2021"])):
        """Add a table, with the footnotes printed below it."""
        made = table(list(columns), rows, title=title)
        self._add(made)
        made["table_id"], made["units"] = made["id"], units.find(made)
        for note in notes:
            self.text(note)
            self.blocks[-1]["footnote_of"] = made["id"]
            made["footnotes"].append({"text": note, "page": self.page})
        return self

    def build(self, longest=2048, **chunking):
        """Return the passages."""
        options = {**OPTIONS, "chunking": {**OPTIONS["chunking"], **chunking}}
        return passages.build(self.blocks, FACTS, "abc123", "v1", options, longest)


LONG_ROWS = [[f"Product {n}{' (1)' if n == 2 else ''}", f"({n},100)", f"{n},200"] for n in range(1, 61)]
ENOUGH = "These words are long enough to stand alone as one passage of the filing today."


def test_a_table_is_one_passage_apart_from_the_text_around_it():
    """Catches a figure cut off from its headings, or a table mixed with commentary."""
    made = Filing().heading("main", "Results").text(ENOUGH).table([["Cash", "1,500", "(40)"]]).text(ENOUGH).build()
    assert [p["kind"] for p in made] == ["commentary", "table", "commentary"]
    assert made[1]["original_text"] == "Item | 2022 | 2021\nCash | 1,500 | (40)" and made[1]["part"] is None
    assert "Filing year" not in made[1]["added_text"] and {p["section_path"][0] for p in made} == {"Results"}


def test_every_part_of_a_split_table_repeats_its_headings_periods_and_units():
    """Catches figures in the second half of a table that have lost their year or unit."""
    made = Filing().heading("main", "Results").text(ENOUGH).table(LONG_ROWS).build(longest=900)
    parts = [p for p in made if p["kind"] == "table"]
    assert len(parts) > 1 and [p["part"] for p in parts] == list(range(1, len(parts) + 1))
    for part in parts:
        assert all(w in part["embedded_text"] for w in ("Item | 2022 | 2021", "Table periods: 2022; 2021", "in thousands",
                                                        "Made-up sales"))
        assert part["table_id"] == parts[0]["table_id"] and count(part["embedded_text"]) <= 900
    assert all("Item | 2022" not in p["original_text"] and "Item | 2022" in p["added_text"] for p in parts[1:])


def test_footnotes_stay_with_the_rows_that_use_them():
    """Catches a figure whose qualification is in another passage."""
    notes = ["(1) Before tax.", "(2) Not used by any row."]
    whole, = Filing().table([["Cash (1)", "1,500", "(40)"]], notes[:1]).build()
    assert whole["original_text"].endswith("\n(1) Before tax.") and whole["has_footnotes"] and not whole["added_below"]
    parts = Filing().table(LONG_ROWS, notes).build(longest=900)
    assert [("Before tax" in p["added_below"]) for p in parts] == [True] + [False] * (len(parts) - 1)
    assert all("Not used by any row" in p["added_below"] for p in parts)  # unclear, so every part carries it
    assert all(p["embedded_text"].endswith(p["added_below"]) and "tax" not in p["original_text"] for p in parts)


def test_small_pieces_join_only_under_the_same_main_heading():
    """Catches a line of one section read as part of another."""
    made = (Filing().heading("main", "Risks").text("Few.").heading("sub", "Markets").text("Prices fell.")
            .heading("main", "Results").text("Sales rose.")).build()
    assert [p["original_text"] for p in made] == ["Risks\n\nFew.\n\nMarkets\n\nPrices fell.", "Results\n\nSales rose."]
    assert [p["section_path"] for p in made] == [["Risks"], ["Results"]]


def test_a_sub_heading_starts_a_new_passage_when_the_pieces_are_not_small():
    """Catches two subjects in one passage."""
    made = Filing().heading("main", "Risks").text(ENOUGH).heading("sub", "Markets").text(ENOUGH).build()
    assert [p["section_path"] for p in made] == [["Risks"], ["Risks", "Markets"]]


def test_nothing_joins_across_an_unclear_level():
    """Catches a guess about where a section ends."""
    made = (Filing().heading("main", "Risks").text("Few.").heading("unclear", "Other").text("Some.")
            .heading("unclear", "More").text("None.").heading("sub", "Last").text("End.")).build()
    assert len(made) == 4 and made[1]["section_path"] == ["Other (level unclear)"]
    assert "level unclear" in made[1]["added_text"]


def test_a_long_section_splits_between_paragraphs_and_a_long_paragraph_between_sentences():
    """Catches a sentence cut in two, or a part that no longer says which section it is from."""
    sentences = [f"Sentence number {n} says that the made-up sales went up again." for n in range(12)]
    filing = Filing().heading("main", "Risks").text(ENOUGH).text(" ".join(sentences)).text(ENOUGH)
    made = filing.build()
    assert len(made) > 2 and [p["part"] for p in made] == list(range(1, len(made) + 1))
    assert all(p["original_text"].endswith(".") and "Section: Risks" in p["added_text"] for p in made)
    assert all(count(p["original_text"]) <= 60 for p in made)
    assert all(sum(s in p["original_text"] for p in made) == 1 for s in sentences)


@pytest.mark.parametrize("method", ["structure", "parent_child"])
@pytest.mark.parametrize("longest", [2048, 900])
def test_no_text_is_lost_or_doubled(method, longest):
    """Catches words or figures that reach no passage, so that no search can find them."""
    filing = (Filing().text("Before any heading.").heading("main", "Part I").heading("main", "Results").table(LONG_ROWS, ["(1) Before tax."])
              .text(" ".join(f"Sentence {n} is here." for n in range(60))).heading("sub", "Cash")
              .heading("unclear", "Other").table([["Cash", "1,500", "(40)"]]).text("End."))

    def words(texts):
        """Count each word and figure, with its signs."""
        return Counter(w for text in texts for w in re.findall(r"[^\s|]+", text))
    made = filing.build(longest, method=method)
    original = words(p["original_text"] for p in made)
    moved = words(note for p in made for note in {n["text"] for n in filing.blocks[3]["footnotes"]} if note in p["added_below"])
    assert original + moved == words(even.as_text(b) for b in even.content(filing.blocks))


def test_both_methods_give_the_same_table_passages():
    """Catches the same table embedded twice, which would be paid for twice."""
    filing = Filing().heading("main", "Results").text(ENOUGH).table(LONG_ROWS, ["(1) Before tax."]).text(ENOUGH)
    tables = [[p["embedded_text"] for p in filing.build(900, method=m) if p["kind"] == "table"]
              for m in ("structure", "parent_child")]
    assert tables[0] == tables[1] != []


def test_the_rows_of_a_part_keep_only_their_own_units():
    """Catches a unit from another part of the table given to a figure."""
    rows = [*LONG_ROWS, ["Margin", "5.5%", "4.5%"]]
    parts = Filing().table(rows).build(longest=900)
    own = [[(u["row"], u["unit"]) for u in p["tables"][0]["own_units"]] for p in parts]
    assert own[-1] == [("Margin", "%"), ("Margin", "%")] and not any(own[:-1])


def test_every_figure_keeps_the_unit_that_applies_to_it():
    """Catches a figure scored with the unit of the whole table, although its row has another one."""
    made = Filing().table([["Cash", "1,500", "(40)"], ["Margin", "5.5%", "-"]]).build()[0]["tables"][0]
    assert made["figures"] == [{"value": "1,500", "unit": "in thousands"}, {"value": "(40)", "unit": "in thousands"},
                               {"value": "5.5%", "unit": "%"}]


def test_shared_code_is_part_of_the_version_of_each_method():
    """Catches a changed rule in shared code that leaves the settings version as it was."""
    setups = settings.experiments()
    for name in ("E3", "E4"):
        files = settings.rule_files(setups[name])
        assert {"chunking/split.py", "chunking/even.py"} <= set(files) and all((settings.CODE / f).exists() for f in files)
