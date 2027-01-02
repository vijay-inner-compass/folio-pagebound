"""Draw the trace of a result. The Search area and the Status area both use it.

Covers FR-037, FR-054 and FR-073. It only shows, and has nothing to press or to fill in.
"""
import streamlit as st

from .. import messages
from . import passage_text


def show(found: dict) -> None:
    """Draw a trace from search/trace.py."""
    st.html(passage_text.facts({
        "Record ID": found["record_id"], "File": found["file"], "Pages": ", ".join(map(str, found["pages"])),
        "Parser": ", ".join(found["parsers"]), "Settings version": found["settings_version"]}))
    if found["confirmation"]:
        st.html(passage_text.plain([messages.confirmation(found["confirmation"])]))
    _part("Added by Folio, not in the filing", "\n".join(filter(None, (found["added_text"], found["added_below"]))))
    _part("Original text that was found", found["original_text"])
    _part("Text that was searched", found["searched_text"])


def _part(title: str, words: str) -> None:
    """Draw one text exactly as it is stored, with every space and sign."""
    st.markdown(f"**{title}**")
    st.code(words or "None", language=None, wrap_lines=True)
