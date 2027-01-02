"""The area where an analyst searches, and checks each result on its page.

Covers FR-013 to FR-021, FR-025, FR-037, FR-049, FR-050 and FR-073, contracts/search-result.md, and "Page design" in the plan.
Adapted from the reference project. Changed: the original page stands beside every result, flags come before the passage, and
an earlier search is opened by the same code as a new one, so both look the same.
"""
import streamlit as st

from .. import messages, paths, settings
from ..records.store import Records
from ..search import search, trace
from ..search.history import History
from ..workflow import problem_of
from . import passage_text, status_label, trace_view
from .page_image import page_image


@st.cache_data(max_entries=40, show_spinner=False)
def _picture(file_id: str, page: int) -> bytes:
    """Return a page as a picture, drawn only once."""
    return page_image(file_id, page)


def draw() -> None:
    """Draw the whole area."""
    st.subheader("Search", anchor=False)
    not_approved()
    with st.form("search", border=False):
        question = st.text_input("Question", key="question", help="Name the company and the year.")
        if st.form_submit_button("Search", type="primary"):
            _search(question)
    _earlier()
    if "search_problem" in st.session_state:
        status_label.show("Failed", st.session_state.search_problem)
    elif "search_number" in st.session_state:
        _results(search.reopen(Records(paths.RECORDS), st.session_state.search_number))
    with st.expander("Known weaknesses"):
        # A "$" in Markdown could start a formula.
        st.markdown((paths.ROOT / "Docs" / "known-weaknesses.md").read_text(encoding="utf-8").replace("$", r"\$"))


def not_approved() -> None:
    """Draw the warning that holds until a setup is approved."""
    if not settings.approved(settings.load()):
        status_label.show("Warning", messages.NOT_APPROVED)


def _search(question: str) -> None:
    """Search, and remember the number of the search or the problem."""
    _forget()
    try:
        with st.spinner("Searching"):
            st.session_state.search_number = search.search(Records(paths.RECORDS), settings.load(), question)
    except Exception as error:  # whatever happens, only Folio's own words are shown
        st.session_state.search_problem = messages.in_words(problem_of(error))


def _forget() -> None:
    """Forget the search that is shown now."""
    for name in ("search_number", "search_problem"):
        st.session_state.pop(name, None)


def _earlier() -> None:
    """Draw the list of earlier searches. Choosing one opens it."""
    kept = {}
    for found in History().latest():
        kept.setdefault(f"{found['time'].replace('T', ' ')}  {found['question']}", found["id"])
    if not kept:
        return

    def opened() -> None:
        """Show the chosen search in place of the one that is shown now."""
        if st.session_state.earlier is not None:
            _forget()
            st.session_state.search_number = kept[st.session_state.earlier]
    st.selectbox("Earlier searches", list(kept), index=None, key="earlier", on_change=opened,
                 placeholder="Open an earlier search")


def _results(found: dict) -> None:
    """Draw the question, the notice and a card for each result."""
    st.html(passage_text.facts({"Question": found["question"], "Searched": found["time"].replace("T", " ")}))
    st.markdown(f"**{messages.CLOSEST}**")
    for rank, result in enumerate(found["results"], start=1):
        with st.container(border=True, key=f"card-result-{rank}"):
            if result["missing"]:
                status_label.show("Warning", f"{messages.NOT_HERE} ({result['record_id']})")
            else:
                _card(result, f"{found['id']}-{rank}", rank)


def _card(result: dict, key: str, rank: int) -> None:
    """Draw one result, in the order of the plan: what it is, any doubt, the passage, and the details on click."""
    pages = ", ".join(map(str, result["pages"]))
    company = result["company"] + (" (Confirmed by a person)" if result["confirmed"] else "")
    st.html(passage_text.facts({"Result": str(rank), "Company": company, "Period": result["period"],
                                "Page" if len(result["pages"]) == 1 else "Pages": pages}))
    st.html(passage_text.facts({"File": result["file"], "Filing date": result["filing_date"], "Kind": result["kind"]}))
    for warning in result["warnings"]:
        status_label.show("Warning", warning)
    for flag in result["flags"]:
        status_label.show("Flag", flag)
    left, right = st.columns(2)
    with left:
        if result["figure"]:
            st.html(passage_text.facts({"Currency": result["currency"], "Unit": result["unit"], "Scope": result["scope"]}))
            if result["other_units"]:
                st.html(passage_text.plain(["Figures with a unit of their own:", *result["other_units"]]))
        st.html(passage_text.html(result["text"], result["kind"] == "Table"))
        if result["cut_short"]:
            status_label.show("Warning", messages.CUT_SHORT)
        if result["kind"] == "Table":
            st.caption(messages.NO_REASON)
    with right:
        original_page(result["file_id"], result["file"], result["pages"], key)
    with st.expander("Labels and trace"):
        trace_view.show(trace.trace(Records(paths.RECORDS), result["record_id"]))


def original_page(file_id: str, file: str, pages: list[int], key: str) -> None:
    """Draw the original page. If there are several, the reader chooses."""
    page = pages[0]
    if len(pages) > 1:
        page = st.segmented_control("Page of the PDF", pages, default=pages[0], key=f"page-{key}", required=True)
    try:
        picture = _picture(file_id, page)
    except Exception as error:  # a missing or damaged original must not take the result away
        problem_of(error)  # notes the kind of error in the library log
        status_label.show("Warning", messages.NO_PAGE)
        return
    st.image(picture, caption=f"The original: page {page} of the PDF", alt=f"Page {page} of {file}", width="stretch")
