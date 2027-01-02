"""The area where Operations adds filings, and sees the progress and the result of each.

Covers FR-005, FR-067 to FR-072 and SC-016, and "Adding filings on the local page" in contracts/operations-workflow.md.
Every message comes from messages.py and the run records, as in the command. There is no second wording here.
"""
from html import escape

import streamlit as st

from .. import messages, paths, settings
from ..intake import upload
from ..records import lock
from ..records.store import Records
from . import run_process, status_label

NAMESPACES = ("live", "trial")  # the experiments are Engineering's work, and are not shown here


@st.cache_resource
def runner() -> run_process.Runner:
    """Return the one starter of runs, shared by every open page."""
    return run_process.Runner()


def draw() -> None:
    """Draw the whole area."""
    st.subheader("Add filings", anchor=False)
    st.markdown("Choose one or more PDFs, then press Process. Files that failed or are still waiting are processed too.")
    with st.form("add", clear_on_submit=True):
        # No filter on the kind of file, so that Folio itself refuses a wrong one and records it.
        chosen = st.file_uploader("Filings (PDF)", accept_multiple_files=True)
        if st.form_submit_button("Process", type="primary"):
            st.session_state.notices = _process(chosen)
    for word, text in st.session_state.get("notices", []):
        status_label.show(word, text)
    working = runner().working(Records(paths.RECORDS))
    st.fragment(_progress, run_every=1 if working else None)(working)


def _process(chosen: list) -> list[tuple[str, str]]:
    """Save the chosen files and start a run. Return (status word, words) for everything that the reader must know."""
    records, limit = Records(paths.RECORDS), settings.load()["limits"]["upload_megabytes"]
    notices, kept = [], 0
    for file in chosen:
        name, problem = upload.save(records, file.name, file.getvalue(), limit)
        kept += not problem
        notices.append(("Failed", messages.refused(file.name, problem)) if problem else
                       ("Saved", messages.saved(file.name, name)))
    if not chosen and not upload.files(paths.INTAKE):
        return [("Nothing to do", "Choose one or more PDFs first.")]
    if chosen and not kept:
        return notices  # a run would only add a list of skipped files
    try:
        runner().start(records)
    except lock.Busy:
        notices.append(("Warning", messages.BUSY))
    except run_process.CannotStart:
        notices.append(("Failed", messages.in_words(messages.CANNOT_START)))
    return notices


def _progress(was_working: bool) -> None:
    """Draw the latest run. While one is in progress, this part is drawn again every second."""
    records = Records(paths.RECORDS)  # its own, because every drawing may be in another thread
    working = runner().working(records)
    if was_working and not working:
        st.rerun()  # the whole page once more, which also ends the drawing every second
    if runner().broke(records):
        status_label.show("Failed", messages.in_words(messages.CANNOT_START))
    runs = [] if runner().starting(records) else records.latest_batch(NAMESPACES)
    waiting = [p.name for p in upload.files(paths.INTAKE)] if working or not runs else []
    if working:
        status_label.show("Processing", "A run is in progress. You can close this page, and the run continues.")
    elif not runs and not waiting:
        st.info("No filings yet. Choose a PDF above, and press Process.")
    if runs:
        st.subheader("Latest run", anchor=False)
    for run in runs:
        _card(records, run)
    for name in waiting:
        if name not in {run["name"] for run in runs}:
            status_label.show("Waiting", name)


def _card(records: Records, run: dict) -> None:
    """Draw one file of a run: its result, and the steps it reached."""
    steps = records.steps(run["id"])
    with st.container(border=True, key=f"card-run-{run['id']}"):
        status_label.show(run["result"].capitalize(), messages.summary(run["name"], run, steps))
        lines = messages.lines(run["name"], run, steps)[1:]
        if run["result"] in ("succeeded", "skipped"):
            with st.expander("Steps"):
                _plain(lines)
        else:  # where it is, or what to do next, must be seen without a click
            _plain(lines)


def _plain(lines: list[str]) -> None:
    """Draw lines of words as they are. A sign in a file name must not turn into formatting."""
    st.html("<br>".join(map(escape, lines)))
