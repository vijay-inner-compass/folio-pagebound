"""Tests for the scoring rules.

Covers FR-030, FR-032, FR-056 and FR-065, and contracts/scoring-rules.md. The passages are made by the real label code,
so that a change there cannot quietly change a score. Every question, name and figure is made up.
"""
import pytest
from conftest import table

from folio.evaluation import score
from folio.labels import passages, units

COMPANY = "Made-up Inc."
OPTIONS = {"chunking": {"method": "even", "size": 512, "overlap": 0}, "labels": {"embedded": True}}
ROWS = [["Net loss", "(1,234)", "(56)"], ["Margin", "14.2%", "9.1%"]]


def made(*blocks, company=COMPANY, file="f1", options=OPTIONS, **facts):
    """Return the passages of a made-up filing. Each block is one table or one paragraph, in order."""
    for number, block in enumerate(blocks):
        block.update(id=f"b{number}", reasons=[], parser="docling", position=number)
        block.setdefault("section_path", [])
        block.setdefault("pages", [1])
        if block["type"] == "table":
            block["table_id"], block["units"] = block["id"], units.find(block)
    about = {"company": company, "filing_year": "2022", "filing_date": None, "currency": "USD", **facts}
    return passages.build(list(blocks), about, file, "v1", options)


def losses(title="Consolidated results (in thousands)", rows=ROWS, columns=(["Item"], ["2022"], ["2021"]), **more):
    """Return a made-up table of losses."""
    return table([list(c) for c in columns], [list(r) for r in rows], title=title, before=[title], **more)


def titled(text="Consolidated results (in thousands)", pages=(1,)):
    """Return the title of the table as its own paragraph, as it stands in a filing."""
    return paragraph(text, pages)


def paragraph(text, pages=(1,)):
    """Return a paragraph of ordinary text."""
    return {"type": "paragraph", "text": text, "pages": list(pages)}


def marked(**changes):
    """Return one marked piece of evidence."""
    return {"file_id": "f1", "company": COMPANY, "pages": [1], "values": ["(1,234)"], "period": "2022",
            "unit": "in thousands", "scope": "Consolidated", "context": ["Net loss"], **changes}


def scored(shown, *pieces, method="even"):
    """Return the score of one question for the passages shown."""
    return score.score({"id": "Q1", "evidence": list(pieces) or [marked()]}, shown, method)


def test_evidence_with_every_item_is_complete():
    """Catches a rule so strict that a right result scores as a miss."""
    found = scored(made(titled(), losses()))
    assert found == {"id": "Q1", "hit": True, "complete": True, "missing": [], "pages_right": True,
                     "misleading": [], "breaks_rules": False}


@pytest.mark.parametrize("value", ["1,234", "-1,234", "(1,23)", "1,234)"])
def test_signs_and_brackets_must_match(value):
    """Catches a loss that is scored as a profit."""
    found = scored(made(titled(), losses()), marked(values=[value]))
    assert not found["hit"] and not found["complete"] and found["missing"] == ["evidence 1: values, unit"]


def test_a_currency_sign_in_a_cell_of_its_own_is_no_difference():
    """Catches a right figure missed because the parser put its currency sign beside it."""
    shown = made(titled(), losses(rows=[["Net loss", "$ (1,234)", "(56)"]]))
    assert scored(shown, marked(values=["(1,234)"]))["complete"] and scored(shown, marked(values=["$(1,234)"]))["complete"]
    assert scored(made(titled(), losses()), marked(values=["$(1,234)"]))["complete"]


def test_the_right_words_from_another_filing_are_no_evidence():
    """Catches a figure credited from a filing that the question is not about."""
    found = scored(made(titled(), losses(), file="f2", company="Other Made-up Ltd"))
    assert not found["hit"] and not found["complete"] and not found["pages_right"]


def test_values_count_only_in_the_original_text():
    """Catches a figure that only stands in text which Folio added."""
    shown = made(paragraph("The results are in the table."))
    shown[0]["added_text"] += "\nHeadings repeated from the first part: (1,234)"
    shown[0]["added_below"] = "(1,234)"
    assert "values" in scored(shown)["missing"][0] and not scored(shown)["hit"]


def test_labels_count_as_context():
    """Catches a period, scope or title that a reader sees in the label but the score ignores."""
    shown = made(losses())
    assert "Consolidated" not in shown[0]["original_text"]
    assert scored(shown, marked(context=["Consolidated results"]))["complete"]


def test_evidence_may_be_spread_over_the_passages_shown():
    """Catches a complete answer that counts as incomplete because it took two passages."""
    shown = made(titled(), losses()) + made(paragraph("Staff numbers fell to 88 in 2021.", [7]))
    pieces = [marked(), marked(values=["88"], period="2021", unit="not stated", scope="not stated", context=[], pages=[7])]
    assert scored(shown, *pieces)["complete"]
    half = scored(shown[:1], *pieces)
    assert half["hit"] and not half["complete"] and half["missing"] == ["evidence 2: values"]


def test_not_stated_needs_nothing():
    """Catches a miss for a unit or scope that the filing itself does not give."""
    shown = made(paragraph("Net loss was (1,234) in 2022."))
    assert scored(shown, marked(unit="not stated", scope="not stated"))["complete"]


def test_the_filing_year_is_not_the_period_of_a_figure():
    """Catches a period credited from the filing's own year, although the text gives none."""
    shown = made(paragraph("Net loss was (1,234)."))
    assert "Filing year: 2022" in shown[0]["added_text"]
    assert scored(shown, marked(unit="not stated", scope="not stated"))["missing"] == ["evidence 1: period"]


def test_the_word_company_in_a_label_is_not_the_scope():
    """Catches the scope "Company" credited from the line that only names the company."""
    shown = made(losses(title="Results (in thousands)"))
    assert scored(shown, marked(scope="Company"))["missing"] == ["evidence 1: scope"]


def test_a_unit_counts_only_as_the_figures_own_unit():
    """Catches credit for a label that lists several units without saying which one is meant."""
    shown = made(titled(), losses())
    assert set(shown[0]["units"]) == {"in thousands", "%"}
    assert scored(shown, marked(values=["14.2%"], unit="%", context=[]))["complete"]
    assert scored(shown, marked(unit="%"))["missing"] == ["evidence 1: unit"]


def test_the_same_value_with_two_units_earns_no_credit_for_its_unit():
    """Catches a guess about which of two equal figures was meant."""
    shown = made(titled(), losses(rows=[["Loss per share", "12", "13"], ["Cash", "12", "15"]]))
    assert scored(shown, marked(values=["12"], context=[]))["missing"] == ["evidence 1: unit"]
    assert scored(shown, marked(values=["15"], period="2021", context=[]))["complete"]


@pytest.mark.parametrize("printed", ["In thousands", "$ in thousands", "$000s", "in thousands, except per share data"])
def test_one_unit_may_be_written_in_several_ways(printed):
    """Catches a right unit missed because the page and the label word it differently."""
    assert scored(made(titled(), losses()), marked(unit=printed))["complete"]
    assert not scored(made(titled(), losses()), marked(unit="in millions"))["complete"]


def test_in_text_the_unit_must_stand_in_the_same_sentence():
    """Catches a unit credited from another figure in the same paragraph."""
    shown = made(paragraph("Sales were $5.2 million in 2022. Costs were 310 in 2022, and the margin was strong."))
    loose = {"scope": "not stated", "context": []}
    assert scored(shown, marked(values=["5.2"], unit="million", **loose))["complete"]
    assert scored(shown, marked(values=["310"], unit="million", **loose))["missing"] == ["evidence 1: unit"]


def test_a_currency_alone_is_the_unit_of_figures_without_a_scale():
    """Catches whole dollars that can never be complete, because no scale is printed."""
    shown = made(titled("Consolidated results"), losses(title="Consolidated results", rows=[["Net loss", "$ (1,234)", "$ 5"]]))
    assert scored(shown, marked(unit="$"))["complete"]
    assert not scored(made(titled(), losses(rows=[["Net loss", "$ (1,234)", "$ 5"]])), marked(unit="$"))["complete"]


def test_every_marked_page_must_be_covered():
    """Catches a result that sends the reader to the wrong page, or to only one of two."""
    shown = made(titled(), losses())
    assert not scored(shown, marked(pages=[9]))["pages_right"]
    assert not scored(shown, marked(pages=[1, 2]))["pages_right"]
    assert scored(made(titled(pages=[1, 2]), losses(pages=[2])), marked(pages=[1, 2]))["pages_right"]


def test_one_supplying_passage_with_a_wrong_page_or_company_is_enough_to_fail():
    """Catches one right passage that hides a wrong one."""
    right, wrong = made(titled(), losses()), made(titled(pages=[5]), losses(pages=[5]))
    assert not scored(right + wrong)["pages_right"]
    renamed = [{**right[0], "company": "Other Made-up Ltd"}]
    assert not scored(renamed)["pages_right"]


def test_without_a_hit_no_page_is_right():
    """Catches page accuracy given to a result that supplied nothing."""
    assert not scored(made(paragraph("Nothing of use.")))["pages_right"]


def test_a_wrong_company_period_or_scope_is_misleading():
    """Catches a passage on the right topic that would make an analyst quote the wrong figure."""
    company = made(titled(), losses(), file="f2", company="Other Made-up Ltd")
    period = made(losses(columns=(["Item"], ["2019"], ["2018"])))
    scope = made(losses(title="Parent company only results (in thousands)"))
    found = scored(company + period + scope)
    assert found["misleading"] == [{"result": 1, "reasons": ["company"]}, {"result": 2, "reasons": ["period"]},
                                   {"result": 3, "reasons": ["scope"]}]


def test_what_is_not_stated_is_not_called_misleading():
    """Catches a passage blamed for a period or scope that it does not give. A person marks those."""
    shown = made(paragraph("Net loss grew.")) + made(losses(title="Results", columns=(["Item"], ["A"], ["B"])))
    assert scored(shown)["misleading"] == []
    assert scored(made(losses(title="Parent company only results")), marked(scope="not stated"))["misleading"] == []


def test_a_period_may_be_written_longer_or_shorter():
    """Catches a right period called misleading because it is worded differently, and the reverse."""
    shown = made(losses(columns=(["Item"], ["December 31, 2022"], ["December 31, 2021"])))
    for period in ("2022", "fiscal 2022", "year ended December 31, 2022"):
        assert scored(shown, marked(period=period))["misleading"] == [], period
    assert scored(shown, marked(period="June 30, 2022"))["misleading"] == [{"result": 1, "reasons": ["period"]}]


def test_an_even_sized_passage_without_the_headings_breaks_the_rules():
    """Catches a method that wins although it gives figures without their columns (plan Q7)."""
    long = [[f"Made-up item number {n}", f"{n},111", f"{n},222"] for n in range(1, 40)] + ROWS
    options = {"chunking": {"method": "even", "size": 120, "overlap": 0}, "labels": {"embedded": True}}
    parts = made(losses(rows=long), options=options)
    assert len(parts) > 2 and "(1,234)" in parts[-1]["original_text"] and "2022" not in parts[-1]["original_text"]
    assert scored(parts[-1:])["breaks_rules"]
    assert not scored(parts[-1:], method="structure")["breaks_rules"]
    assert not scored(parts[:1])["breaks_rules"]
    assert not scored(made(titled(), losses()))["breaks_rules"]


def test_totals_hold_counts_and_no_ids_of_complete_questions():
    """Catches a summary that cannot be shared, or that counts a question twice."""
    good, bad = scored(made(titled(), losses())), scored(made(paragraph("Nothing.")))
    total = score.totals([{**good, "type": "annual report"}, {**bad, "id": "Q2", "type": "annual report"}])
    assert total == {"questions": 2, "hits": 1, "complete": 1, "pages_right": 1, "misleading": 0, "breaks_rules": 0,
                     "by_type": {"annual report": {"questions": 2, "complete": 1}}}
