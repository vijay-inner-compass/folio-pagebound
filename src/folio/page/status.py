"""The area where a reviewer sees every file, every flag beside its page, and where a result comes from.

Covers FR-005, FR-011, FR-037, FR-038, FR-054, FR-060, FR-071 and FR-073, and "Page design" in the plan.
Adapted from the reference project. Changed: every line comes from records/report.py, as in the command, and a flag is
shown with the readings of both parsers.
"""
import streamlit as st

from .. import messages, paths
from ..records import lock, report
from ..records.store import Records
from ..search import trace
from ..workflow import problem_of
from . import passage_text, status_label, trace_view
from .search import not_approved, original_page


def draw() -> None:
    """Draw the whole area."""
    records = Records(paths.RECORDS)
    lock.in_progress(records)  # this also closes the records of a run that stopped without a word
    st.subheader("Status", anchor=False)
    not_approved()
    _files(records)
    st.subheader("Flags", anchor=False)
    _flags(records)
    st.subheader("Trace a result", anchor=False)
    _trace(records)
    st.subheader("Records", anchor=False)
    parts = report.everything(records)
    if not parts:
        st.info("No records yet.")
    for title, rows in parts.items():
        with st.expander(f"{title} ({len(rows):,})"):
            st.html(passage_text.plain(rows))


def _files(records: Records) -> None:
    """Draw the latest result of every file, and who found its company."""
    latest, companies = report.latest(records), report.companies(records)
    if not latest:
        st.info("No files yet. Add PDFs in the area Add filings.")
    for run in latest:
        with st.container(border=True, key=f"card-file-{run['file_id']}"):
            status_label.show(*report.status(run))
            lines = [] if run["removed"] else messages.ending(run, run["steps"])
            if run["file_id"] in companies:
                lines.append(companies[run["file_id"]])
            if lines:
                st.html(passage_text.plain(lines))


def _flags(records: Records) -> None:
    """Draw one flag beside its original page. The reader chooses the file and the flag."""
    by_file = {}
    for flag in report.flags(records):
        by_file.setdefault(flag["file_id"], []).append(flag)
    if not by_file:
        st.info("No flags.")
        return
    st.markdown("Folio flags what may be wrong. If it rebuilt a table, the flag says so. Compare each flag with the original page.")
    # Two files can have the same name, so the ID is shown where it is needed.
    names = [flags[0]["name"] for flags in by_file.values()]
    files = {name if names.count(name) == 1 else f"{name} ({file})": file for name, file in zip(names, by_file)}
    left, right = st.columns(2)
    chosen = by_file[files[left.selectbox("Filing", list(files), key="flag-file")]]
    lines = {line[:1].upper() + line[1:]: flag for flag in chosen for line in [report.flag_line(flag)]}
    line = right.selectbox(f"Flag ({len(lines)} in this filing)", list(lines), key="flag")
    flag = lines[line]
    status_label.show("Flag", line)
    left, right = st.columns(2)
    with left:
        _readings(records, flag)
    with right:
        original_page(flag["file_id"], flag["name"], [flag["page"]], f"flag-{flag['id']}")


def _readings(records: Records, flag: dict) -> None:
    """Draw what the parsers read for a flagged table. A flag for a whole page has no table."""
    found = records.reading(flag["file_id"], flag["settings_version"], flag["table_id"]) if flag["table_id"] else None
    if not found:
        st.markdown(messages.NO_READING if flag["table_id"] else "This flag is about the whole page.")
        return
    if found["title"]:
        st.html(passage_text.plain([found["title"]]))
    if found.get("changed"):
        st.html(passage_text.plain([f"Rebuilt by Folio: {found['changed']}. Every word comes from the page."]))
    for title, reading in (("What analysts see", found["shown"]), ("The other reading", found["other"])):
        st.markdown(f"**{title}**" + (f", read by {reading['parser']}" if reading else ""))
        st.html(passage_text.html(reading["text"], table=True) if reading else passage_text.plain(
            ["There is none: the other parser was not needed, or found no table here."]))


def _trace(records: Records) -> None:
    """Draw the trace for a record ID that the reader gives."""
    with st.form("trace", border=False):
        record_id = st.text_input("Record ID", key="record", help="It is with every search result, under Labels and trace.")
        st.form_submit_button("Trace")
    if not record_id.strip():
        return
    try:
        found = trace.trace(records, record_id.strip())
    except messages.Failed as error:
        status_label.show("Failed", messages.in_words(problem_of(error)))
        return
    left, right = st.columns(2)
    with left:
        trace_view.show(found)
    with right:
        original_page(found["file_id"], found["file"], found["pages"], f"trace-{found['record_id']}")
