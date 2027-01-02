"""The local page of Folio, with three areas. Start it with `folio page`.

Covers FR-044, FR-067 and FR-071, and plan section 7. There are no logins, and nothing here changes a passage or a flag.
Adapted from the reference project: the layout. Changed: three areas in place of four, one place for every status, and the
page refuses to work if other computers could open it.
"""
import streamlit as st

from folio import library_log, paths
from folio.page import add_filings, search, status

AREAS = {"Add filings": add_filings.draw, "Search": search.draw, "Status and flags": status.draw}
# The theme has no setting for the background of a card, so this is the one rule in CSS.
CARDS = '<style>[class*="st-key-card-"]{background:#FFFFFF}</style>'

st.set_page_config(page_title="Folio", layout="wide")
library_log.listen(paths.LIBRARY_LOG)
st.title("Folio", anchor=False)
if st.get_option("server.address") not in ("127.0.0.1", "localhost"):
    st.markdown("This page could be open to other computers, so it shows nothing. Close it, and start it with: folio page")
    st.stop()
st.html(CARDS)
st.caption("Company filings as searchable evidence that leads back to its page.")
chosen = st.segmented_control("Area", list(AREAS), default=next(iter(AREAS)), key="area", required=True,
                              label_visibility="collapsed")
AREAS[chosen]()
