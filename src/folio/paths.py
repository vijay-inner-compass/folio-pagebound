"""Every folder and file Folio uses, in one place.

Covers FR-041, FR-042 and rule IX: public filings and private files are kept apart.
Adapted from the reference project. Changed: new folder names, and private folders listed on their own, so that it
is easy to see what an assistant must not open.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config"
SETTINGS = CONFIG / "settings.json"
EXPERIMENTS = CONFIG / "experiments.json"

# The 10 supplied filings and what is made from them. AI assistants may read these.
FILINGS = ROOT / "data" / "filings"
EXPECTED = ROOT / "data" / "expected"
ARTIFACTS = ROOT / "artifacts"
PARSED = ARTIFACTS / "parsed"
PAGE_IMAGES = ARTIFACTS / "page_images"
DEVELOPMENT_RECORDS = ARTIFACTS / "development.sqlite"

# Private. AI assistants must not open these, or run a script that does.
INTAKE = ROOT / "data" / "intake"
LIVE = ROOT / "data" / "live"
RECORDS = LIVE / "folio.sqlite"
SEARCHES = LIVE / "searches.sqlite"  # apart from the records, because a typed question is private (FR-022)
LIBRARY_LOG = LIVE / "logs" / "library.log"
GOLDEN = ROOT / "data" / "golden"
QUESTIONS_FILE = ROOT / "data" / "questions" / "Folio_Student_Questions.csv"
EVIDENCE = ROOT / "data" / "evidence"
EVIDENCE_FILE = EVIDENCE / "evidence.toml"
EXPERIMENT_RESULTS = ROOT / "data" / "experiments"
