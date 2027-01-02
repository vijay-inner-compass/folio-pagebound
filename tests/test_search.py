"""Tests for every line of contracts/search-result.md.

Covers FR-011, FR-012, FR-014 to FR-021, FR-025, FR-049, FR-065 and FR-073. All filings and figures are made up.
"""
import pytest
from conftest import annual_report

from folio import cli, messages, settings
from folio.records import store
from folio.search import history, search

QUESTION = "What was the cash in 2022?"


def first_table(desk, **changes):
    """Process one filing, and return the result for its passage with a table, after changing the stored passage."""
    desk.add()
    run = desk.run()["widgets.pdf"]
    records = desk.records()
    passage = next(p for p in records.passages(run["file_id"], run["settings_version"]) if p["kind"] == "table")
    records.save_passages([{**passage, **changes}])
    return search.describe(records, passage["record_id"], "trial")


def ask(desk, question=QUESTION, rules=None):
    """Search as the page does, and return what it shows."""
    records, rules = desk.records(), rules or settings.load()
    return search.reopen(records, search.search(records, rules, question))


# --- Every search ---------------------------------------------------------------------------------------------

def test_a_search_shows_the_three_closest_passages_in_their_order(small):
    """Catches a wrong number of passages, or an order other than the one Pinecone gave."""
    small.add()
    small.run(small.rules)
    found = ask(small, rules=small.rules)
    vector = small.records().embedding("llama-text-embed-v2", search.embed.options(small.rules, "query"), QUESTION)
    wanted = [m.id for m in small.pinecone.query(vector, 3, "trial").matches]
    assert [r["record_id"] for r in found["results"]] == wanted and len(wanted) == 3
    assert messages.CLOSEST == "These are the closest passages, not an answer."


def test_the_question_is_sent_as_a_question_and_recorded_without_its_words(small):
    """Catches a question embedded as a passage, which finds worse results, and a question in the logs."""
    small.add()
    small.run(small.rules)
    ask(small, rules=small.rules)
    assert small.pinecone.parameters[-1]["input_type"] == "query" and small.pinecone.searched == ["trial"]
    calls = small.records().all("model_call")
    assert calls[-1]["purpose"] == "embedding (query)" and QUESTION not in str(calls)


def test_only_an_approved_setup_searches_live(desk, monkeypatch):
    """Catches analysts who search records that were never approved, without knowing it."""
    rules = settings.load()
    assert settings.namespace(rules) == "trial"
    rules["approval"] = {"settings_version": settings.version(rules), "approved_by": "A. Person", "date": "2027-01-03"}
    assert settings.namespace(rules) == "live"


def test_two_filings_for_the_same_company_and_year_are_both_found(desk):
    """Catches a corrected filing that hides the first one, or the other way round."""
    desk.add("first.pdf")
    desk.add("corrected.pdf", [*annual_report(), ["CORRECTION", "The company corrected its report for the year 2022."]])
    desk.run()
    found = {r["file"] for r in ask(desk)["results"]}
    assert found == {"first.pdf", "corrected.pdf"}


@pytest.mark.parametrize("question", ["", "  \n "])
def test_an_empty_question_is_refused_before_anything_is_sent(desk, question):
    """Catches a search that costs tokens and finds nothing useful."""
    desk.add()
    desk.run()
    sent = len(desk.pinecone.embedded)
    with pytest.raises(messages.Failed) as refused:
        ask(desk, question)
    assert refused.value.problem == messages.NO_QUESTION and len(desk.pinecone.embedded) == sent


def test_a_question_that_is_too_long_is_refused_and_not_cut(desk):
    """Catches a long question that is searched by its first half only."""
    desk.add()
    desk.run()
    with pytest.raises(messages.Failed) as refused:
        ask(desk, "cash and debt " * 3000)
    assert refused.value.problem == messages.QUESTION_TOO_LONG


def test_nothing_stored_yet_gives_help_and_calls_nothing(desk):
    """Catches a search that creates an index, or an empty answer that looks like "not in the filings"."""
    with pytest.raises(messages.Failed) as refused:
        ask(desk)
    assert refused.value.problem == messages.NOTHING_TO_SEARCH and desk.pinecone.made == []


def test_a_busy_service_does_not_keep_an_analyst_waiting_for_minutes(desk, monkeypatch):
    """Catches a page that looks frozen. An upload may wait for minutes, but a person should be told soon."""
    desk.add()
    desk.run()
    waited = []
    monkeypatch.setattr(search, "pause", waited.append)
    desk.pinecone.failures, desk.pinecone.code = 99, 503
    with pytest.raises(search.embed.ServiceFailed):
        ask(desk)
    assert 0 < sum(waited) <= 30


# --- Every passage --------------------------------------------------------------------------------------------

def test_a_result_shows_company_file_page_period_and_filing_date(desk):
    """Catches a result that cannot be checked."""
    result = first_table(desk)
    assert result["company"] == "MADE-UP WIDGETS, INC." and result["file"] == "widgets.pdf" and 2 in result["pages"]
    assert result["period"].startswith("2022; 2021") and result["filing_date"] == "not stated"


def test_a_table_never_gets_the_filing_year_as_its_period(desk):
    """Catches figures of an older year shown under the year of the filing."""
    tables = [{"table_id": "t", "title": "", "periods": [], "main_unit": None, "own_units": [], "carried": None}]
    result = first_table(desk, periods=[], tables=tables, added_text="Company: X\nTable periods: not stated")
    assert result["period"] == "not stated"


def test_text_shows_its_year_as_filing_year(desk):
    """Catches a year that is read as the period of every figure in the text."""
    result = first_table(desk, kind="commentary", tables=[], periods=[])
    assert result["period"] == "Filing year 2022"
    records = desk.records()
    records.save_passages([{**records.passage(result["record_id"]), "filing_year": None}])
    assert search.describe(records, result["record_id"], "trial")["period"] == "Filing year not stated"


def test_a_passage_with_a_figure_shows_currency_unit_and_scope_or_not_stated(desk):
    """Catches a missing unit that nobody notices, or a guess in its place."""
    result = first_table(desk)
    assert (result["currency"], result["unit"], result["scope"]) == ("not stated",) * 3 and result["figure"]
    assert not any("unit" in flag or "scope" in flag or "currency" in flag for flag in result["flags"])


def test_each_figure_has_the_unit_of_its_own_row_or_column(desk):
    """Catches one unit for a whole table that also holds percentages (SC-014)."""
    own = [{"row": "Ratio", "column": "2022", "unit": "%"}, {"row": "Ratio", "column": "2021", "unit": "%"},
           {"row": "Mixed", "column": "2021", "unit": "not stated"}]
    table = {"table_id": "t", "title": "", "periods": ["2022"], "main_unit": "in thousands", "own_units": own, "carried": None}
    result = first_table(desk, tables=[table], units=["in thousands", "%"], scope=["Consolidated"])
    assert result["unit"] == "in thousands" and result["scope"] == "Consolidated"
    assert result["other_units"] == ["%: Ratio (2022), Ratio (2021)", "not stated: Mixed (2021)"]


def test_the_original_text_is_shown_in_full(desk):
    """Catches a passage that ends early without a word."""
    text = "Sales rose. " * 1000
    result = first_table(desk, original_text=text)
    assert result["text"] == text and not result["cut_short"]


def test_a_passage_that_is_cut_short_says_so(desk):
    """Catches a very long sub-section that seems to be complete."""
    text = "\n".join(f"Row {n} | 1,500 | (40)" for n in range(3000))
    result = first_table(desk, original_text=text)
    assert result["cut_short"] and len(result["text"]) <= search.LONGEST_SHOWN and text.startswith(result["text"] + "\n")
    assert messages.CUT_SHORT == "This passage has been cut short."


def test_labels_are_kept_apart_from_the_original_text(desk):
    """Catches words of Folio that look like words of the filing."""
    result = first_table(desk)
    assert "Company: " in result["added"] and "Company: " not in result["text"]


def test_a_table_says_that_it_gives_no_reason(desk):
    """Catches a table that is used to explain a change (FR-018)."""
    assert first_table(desk)["kind"] == "Table" and messages.NO_REASON == "A table can show a change, not the reason."
    assert first_table(desk, kind="commentary", tables=[])["kind"] == "Commentary"


def flagged(desk, page, table_id, **changes):
    """Return the flags shown with a passage after one more flag was recorded."""
    result = first_table(desk, **changes)
    desk.records().add_flag(result["file_id"], result["settings_version"], page, store.MIXED_HEADING, table_id)
    return search.describe(desk.records(), result["record_id"], "trial")["flags"]


def test_a_doubtful_table_is_shown_with_its_flag_and_page(desk):
    """Catches a doubtful table that looks as good as any other (FR-019)."""
    table = first_table(desk)["table_ids"][0]
    assert flagged(desk, 2, table) == [f"Page 2: {store.MIXED_HEADING}"]


def test_a_flag_for_the_whole_page_is_shown(desk):
    """Catches a lost number on the page that no result mentions."""
    assert flagged(desk, 2, "") == [f"Page 2: {store.MIXED_HEADING}"]


def test_the_flag_of_another_table_is_not_shown(desk):
    """Catches warnings everywhere, which nobody reads any more."""
    assert flagged(desk, 2, "p002-b099") == [] and flagged(desk, 9, "") == []


def test_the_second_part_of_a_continued_table_shows_its_own_flag(desk):
    """Catches a flag that is lost, because the second part carries the number of the first part's table."""
    table = {"table_id": "p001-b001", "title": "", "periods": ["2022"], "main_unit": None, "own_units": [],
             "carried": {"page": 1, "title": "Made-up", "columns": True}}
    assert flagged(desk, 2, "p002-b001", tables=[table], pages=[1, 2]) == [f"Page 2: {store.MIXED_HEADING}"]


def test_results_of_an_incomplete_upload_carry_a_warning_until_the_retry(small):
    """Catches half a filing that looks whole (FR-025)."""
    small.add()
    cli.main(["run", "--practice-stop", "3"])
    found = ask(small, rules=small.rules)["results"]
    assert len(found) == 3 and all(r["warnings"] == [messages.INCOMPLETE_UPLOAD] for r in found)
    cli.main(["run"])
    assert all(r["warnings"] == [] for r in ask(small, rules=small.rules)["results"])


def test_confirmed_by_a_person_is_shown_only_for_a_confirmed_company(desk):
    """Catches a name given by a person that looks as if Folio had found it, or the other way round."""
    desk.add("nameless.pdf", annual_report(registrant=False, company="the writer"))
    desk.run()
    cli.main(["confirm", "nameless.pdf", "--company", "made-up report", "--page", "1", "--by", "A. Person"])
    result = desk.run()["nameless.pdf"]
    assert result["result"] == "succeeded"
    assert all(r["confirmed"] for r in ask(desk)["results"])
    assert first_table(desk)["confirmed"] is False


def test_parent_child_shows_the_sub_section_of_each_child(desk, monkeypatch):
    """Catches a small piece shown without the text around it (FR-028)."""
    rules = settings.load()
    rules["default"]["chunking"] = {"method": "parent_child", "size": 512, "shown": 2048}
    desk.add()
    run = desk.run(rules)["widgets.pdf"]
    records = desk.records()
    child = next(p for p in records.passages(run["file_id"], run["settings_version"]) if p["kind"] == "table")
    result = search.describe(records, child["record_id"], "trial")
    assert result["record_id"] == child["record_id"] and len(result["text"]) > len(child["original_text"])


def test_a_cut_sub_section_says_so(desk):
    """Catches a reader who takes a part of a section for the whole."""
    rules = settings.load()
    rules["default"]["chunking"] = {"method": "parent_child", "size": 512, "shown": 20}
    desk.add()
    run = desk.run(rules)["widgets.pdf"]
    records = desk.records()
    results = [search.describe(records, p["record_id"], "trial")
               for p in records.passages(run["file_id"], run["settings_version"])]
    assert any(r["cut_short"] for r in results)


def test_a_result_that_is_not_on_this_computer_is_not_hidden(desk):
    """Catches two results in place of three, without a word about the third."""
    desk.add()
    desk.run()
    extra = dict(next(iter(desk.pinecone.data["trial"].values())), id="unknown-record-00001")
    desk.pinecone.data["trial"]["unknown-record-00001"] = extra
    found = {r["record_id"]: r for r in ask(desk)["results"]}
    assert found["unknown-record-00001"]["missing"]


# --- Earlier searches -----------------------------------------------------------------------------------------

def test_a_failed_search_is_not_kept_as_an_empty_result(desk, monkeypatch):
    """Catches an earlier search that seems to say "nothing was found"."""
    desk.add()
    desk.run()
    monkeypatch.setattr(search, "pause", lambda seconds: None)
    desk.pinecone.failures = 99
    with pytest.raises(search.embed.ServiceFailed):
        ask(desk)
    assert history.History().latest() == []
