"""Draw a status, a warning or a flag. This is the only place that does, so that the word is never missing.

Covers FR-071, FR-019, FR-025 and "Page design" in the plan: never colour alone.
"""
from html import escape

import streamlit as st

# (text, background). The word is always shown with them.
COLOURS = {"Succeeded": ("#1E6B4A", "#E6F3EC"), "Warning": ("#7A4F00", "#FFF3D6"), "Flag": ("#7A4F00", "#FFF3D6"),
           "Failed": ("#9B2C22", "#FCEBE9"), "Needs review": ("#4B4A8F", "#ECECF8"), "Skipped": ("#4B5563", "#EDF0F3")}


def html(word: str, text: str = "") -> str:
    """Return the status word with its colours, and words beside it. Everything is escaped.

    A word without colours of its own, such as "Waiting", gets the neutral ones of "Skipped".
    """
    colour, background = COLOURS.get(word, COLOURS["Skipped"])
    return (f'<div style="margin:2px 0;overflow-wrap:anywhere"><span style="color:{colour};background:{background};'
            f'font-weight:600;border-radius:6px;padding:2px 10px;margin-right:10px;white-space:nowrap">{escape(word)}</span>'
            f"{escape(text)}</div>")


def show(word: str, text: str = "") -> None:
    """Draw a status, a warning or a flag on the page."""
    st.html(html(word, text))
