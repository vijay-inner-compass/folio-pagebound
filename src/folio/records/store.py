"""Keep a record of every important action, in one SQLite file.

Covers FR-026, FR-034 to FR-036, FR-039, FR-040, FR-057 and FR-073, and data-model.md: Filing, Passage, Flag
and Records.
Adapted from the reference project: the run history and the saved embeddings. Changed: state is kept for each
namespace, status changes are checked, and there are separate records for steps, model calls, flags, uploads,
refused uploads, removals and companies confirmed by a person.
"""
import array
import hashlib
import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path

# The only reasons a flag may have. A fixed list keeps every flag clear enough to act on.
TWO_AMOUNTS = "two or more amounts in one cell"
MIXED_HEADING = "heading mixes years or amounts"
MISSING_NUMBER = "number missing from the extracted text"
NO_HEADING = "column headings or period missing"
UNIT_CONFLICT = "two units claim the same figure"
UNCLEAR_LINK = "unclear link between pages"
NO_TEXT = "page without text"
REBUILT = "table rebuilt by Folio from the words on the page"
UNIT_UNCLEAR = "unit in the headings is not clear"
REASONS = (TWO_AMOUNTS, MIXED_HEADING, MISSING_NUMBER, NO_HEADING, UNIT_CONFLICT, UNCLEAR_LINK, NO_TEXT, REBUILT,
           UNIT_UNCLEAR)

# Which status may follow which. A failed file can only succeed by being processed again.
# A finished file may be processed again, because its settings version or namespace data can need repair.
ALLOWED = {"new": {"processing", "needs review"}, "processing": {"succeeded", "failed", "needs review"},
           "failed": {"processing"}, "succeeded": {"processing"}, "needs review": {"processing"}}

# Long enough for a useful reason, too short for a page of a filing (FR-039).
LONGEST_NOTE = 300

TABLES = """
CREATE TABLE IF NOT EXISTS filing (file_id TEXT PRIMARY KEY, company TEXT, filing_year TEXT, filing_date TEXT, type TEXT);
CREATE TABLE IF NOT EXISTS file_name (file_id TEXT, name TEXT, original_name TEXT, time TEXT, UNIQUE (file_id, name));
CREATE TABLE IF NOT EXISTS state (file_id TEXT, settings_version TEXT, namespace TEXT, status TEXT, attempt INTEGER,
    PRIMARY KEY (file_id, settings_version, namespace));
CREATE TABLE IF NOT EXISTS active (file_id TEXT, namespace TEXT, settings_version TEXT, PRIMARY KEY (file_id, namespace));
CREATE TABLE IF NOT EXISTS filing_run (id INTEGER PRIMARY KEY, file_id TEXT, settings_version TEXT, namespace TEXT,
    time TEXT, seconds REAL, result TEXT, reason TEXT);
CREATE TABLE IF NOT EXISTS run_file (run INTEGER PRIMARY KEY, batch INTEGER, name TEXT);
CREATE TABLE IF NOT EXISTS step (run INTEGER, number INTEGER, name TEXT, state TEXT, done INTEGER, total INTEGER,
    counts TEXT, next_step TEXT, time TEXT, seconds REAL, PRIMARY KEY (run, number));
CREATE TABLE IF NOT EXISTS passage (record_id TEXT PRIMARY KEY, file_id TEXT, settings_version TEXT, position INTEGER,
    fields TEXT);
CREATE TABLE IF NOT EXISTS sub_section (sub_section_id TEXT PRIMARY KEY, file_id TEXT, settings_version TEXT, fields TEXT);
CREATE TABLE IF NOT EXISTS reading (file_id TEXT, settings_version TEXT, table_id TEXT, fields TEXT,
    PRIMARY KEY (file_id, settings_version, table_id));
CREATE TABLE IF NOT EXISTS company_confirmation (id INTEGER PRIMARY KEY, file_id TEXT, company TEXT, page INTEGER,
    confirmed_by TEXT, time TEXT, ended TEXT);
CREATE TABLE IF NOT EXISTS refused_upload (id INTEGER PRIMARY KEY, original_name TEXT, time TEXT, reason TEXT);
CREATE TABLE IF NOT EXISTS model_call (id INTEGER PRIMARY KEY, model TEXT, purpose TEXT, time TEXT, tokens TEXT,
    success INTEGER, seconds REAL);
CREATE TABLE IF NOT EXISTS upload (id INTEGER PRIMARY KEY, file_id TEXT, settings_version TEXT, namespace TEXT,
    attempt INTEGER, sent INTEGER, confirmed INTEGER, time TEXT);
CREATE TABLE IF NOT EXISTS removal (id INTEGER PRIMARY KEY, file_id TEXT, time TEXT, asked_by TEXT);
CREATE TABLE IF NOT EXISTS flag (id INTEGER PRIMARY KEY, file_id TEXT, settings_version TEXT, page INTEGER,
    table_id TEXT, reason TEXT, time TEXT, UNIQUE (file_id, settings_version, page, table_id, reason));
CREATE TABLE IF NOT EXISTS saved_embedding (key TEXT PRIMARY KEY, vector BLOB);
"""
# The passages, sub-sections and readings are left out, because they hold filing text and these records are shown on screen (FR-039).
READABLE = ("filing", "file_name", "state", "filing_run", "step", "refused_upload", "model_call", "upload", "removal",
            "flag", "company_confirmation")


def now() -> str:
    """Return the local time as text, to the second."""
    return datetime.now().isoformat(timespec="seconds")


def safe(text: str | None) -> str | None:
    """Return text that is safe to keep: without the key, and cut to a short note. None stays None.

    Error messages from a service can repeat what was sent to it, including the key or filing text.
    """
    if text is None:
        return None
    key = os.environ.get("PINECONE_API_KEY", "").strip()
    if key:
        text = text.replace(key, "[key removed]")
    return text if len(text) <= LONGEST_NOTE else text[:LONGEST_NOTE - 3] + "..."


class Records:
    """All records, in one file on this computer. Nothing here is deleted without approval (FR-040)."""

    def __init__(self, path: Path):
        """Open the record file at this path, and create it with its tables the first time."""
        path.parent.mkdir(parents=True, exist_ok=True)
        # The page reads while a run writes, so wait a little for the other instead of failing at once.
        self.db = sqlite3.connect(path, timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(TABLES)

    def _write(self, statement: str, *values) -> int:
        """Run one statement that changes something, save it at once, and return the new row's number."""
        with self.db:
            return self.db.execute(statement, values).lastrowid

    def all(self, name: str) -> list[dict]:
        """Return every record of one kind, oldest first. An unknown kind raises ValueError."""
        if name not in READABLE:
            raise ValueError(f"There is no record called {name}")
        return [dict(row) for row in self.db.execute(f"SELECT * FROM {name} ORDER BY rowid")]

    # --- Filings ---------------------------------------------------------

    def add_name(self, file_id: str, name: str, original: str | None = None) -> None:
        """Remember a name this file was added under, and the original name if it was cleaned."""
        self._write("INSERT OR IGNORE INTO file_name VALUES (?, ?, ?, ?)", file_id, name, original or name, now())

    def names(self, file_id: str) -> list[tuple[str, str]]:
        """Return (name, original name) for a file, in the order they were added. Empty if unknown."""
        return [tuple(row) for row in self.db.execute(
            "SELECT name, original_name FROM file_name WHERE file_id = ? ORDER BY rowid", (file_id,))]

    def set_facts(self, file_id: str, company: str | None, filing_year: str | None, filing_date: str | None,
                  filing_type: str | None) -> None:
        """Save what was found about a filing. A fact that was not found is given as None, and never guessed."""
        self._write("INSERT OR REPLACE INTO filing VALUES (?, ?, ?, ?, ?)",
                    file_id, company, filing_year, filing_date, filing_type)

    def status(self, file_id: str, settings_version: str, namespace: str) -> str:
        """Return the status of a file for one settings version and namespace. "new" if never seen."""
        row = self._state(file_id, settings_version, namespace)
        return row["status"] if row else "new"

    def _state(self, file_id, settings_version, namespace):
        """Return the saved state row, or None."""
        return self.db.execute("SELECT * FROM state WHERE file_id = ? AND settings_version = ? AND namespace = ?",
                               (file_id, settings_version, namespace)).fetchone()

    def set_status(self, file_id: str, settings_version: str, namespace: str, status: str) -> None:
        """Change a status. Raises ValueError if the change is not allowed.

        "succeeded" also needs an upload in this attempt where sent equals confirmed (FR-026). An upload from
        an earlier attempt does not count, because its records may have been lost or replaced since.
        """
        place = (file_id, settings_version, namespace)
        row = self._state(*place)
        before, attempt = (row["status"], row["attempt"]) if row else ("new", 0)
        if status not in ALLOWED.get(before, ()):
            raise ValueError(f"A file that is {before} cannot become {status}")
        if status == "processing":
            attempt += 1
        if status == "succeeded":
            last = self.db.execute("SELECT sent, confirmed FROM upload WHERE file_id = ? AND settings_version = ? "
                                   "AND namespace = ? AND attempt = ? ORDER BY id DESC", (*place, attempt)).fetchone()
            if not last or not last["sent"] or last["sent"] != last["confirmed"]:
                raise ValueError("A file cannot succeed until every passage record is confirmed")
        self._write("INSERT OR REPLACE INTO state VALUES (?, ?, ?, ?, ?)", *place, status, attempt)

    def active_version(self, file_id: str, namespace: str) -> str | None:
        """Return the settings version that analysts search for this file, or None if there is none yet."""
        row = self.db.execute("SELECT settings_version FROM active WHERE file_id = ? AND namespace = ?",
                              (file_id, namespace)).fetchone()
        return row[0] if row else None

    def set_active_version(self, file_id: str, namespace: str, settings_version: str) -> None:
        """Set the settings version that analysts search. It replaces the earlier one."""
        self._write("INSERT OR REPLACE INTO active VALUES (?, ?, ?)", file_id, namespace, settings_version)

    def incomplete(self, file_id: str, settings_version: str, namespace: str) -> bool:
        """Return True if results from this file need the warning that its upload is not complete (FR-025).

        It is asked for the version of the result itself, so older records that are still whole get no warning.
        """
        return self.status(file_id, settings_version, namespace) != "succeeded"

    def other_versions(self, file_id: str, settings_version: str, namespace: str) -> list[str]:
        """Return the other settings versions that this file was ever processed with in a namespace."""
        return [row[0] for row in self.db.execute(
            "SELECT settings_version FROM state WHERE file_id = ? AND namespace = ? AND settings_version != ?",
            (file_id, namespace, settings_version))]

    def places(self, file_id: str) -> list[tuple[str, str]]:
        """Return every (settings version, namespace) that a file was processed with since it was last removed."""
        return [tuple(row) for row in self.db.execute(
            "SELECT settings_version, namespace FROM state WHERE file_id = ?", (file_id,))]

    def end_unfinished(self, first_step: str, reason: str, next_step: str) -> None:
        """Record every run that is still "processing" as failed. Call it only while no run can be in progress.

        The last step that was recorded is the one that failed. A run that reached no step gets the first one.
        """
        for row in self.db.execute("SELECT id FROM filing_run WHERE result = 'processing'").fetchall():
            if not self.steps(row["id"]):
                self.start_step(row["id"], 1, first_step)
            self._write("UPDATE step SET state = 'failed', next_step = ? WHERE run = ? AND number = ?",
                        next_step, row["id"], self.steps(row["id"])[-1]["number"])
            self.finish_run(row["id"], "failed", reason)
        self._write("UPDATE state SET status = 'failed' WHERE status = 'processing'")

    # --- Actions ---------------------------------------------------------

    def start_run(self, file_id: str, settings_version: str, namespace: str, name: str | None = None,
                  batch: int | None = None) -> int:
        """Record that work on a file began, and return the run's number for finish_run.

        name is the file's name in this run, because two files with the same content share one ID. batch is the number
        from new_batch. Both are in a table of their own, so that record files made earlier still work.
        """
        run = self._write("INSERT INTO filing_run (file_id, settings_version, namespace, time, result) "
                          "VALUES (?, ?, ?, ?, 'processing')", file_id, settings_version, namespace, now())
        if batch is not None:
            self._write("INSERT INTO run_file VALUES (?, ?, ?)", run, batch, name)
        return run

    def last_batch(self) -> int:
        """Return the number of the latest start of Folio that reached a file. 0 if there was none."""
        return self.db.execute("SELECT COALESCE(MAX(batch), 0) FROM run_file").fetchone()[0]

    def new_batch(self) -> int:
        """Return the number for a new start of Folio, which its files then share."""
        return self.last_batch() + 1

    def latest_batch(self, namespaces: tuple[str, ...]) -> list[dict]:
        """Return the runs of the latest start that worked in one of these namespaces, in order, each with its name."""
        marks = ", ".join("?" * len(namespaces))
        return [dict(row) for row in self.db.execute(
            "SELECT filing_run.*, name FROM run_file JOIN filing_run ON id = run WHERE batch = (SELECT MAX(batch) "
            f"FROM run_file JOIN filing_run ON id = run WHERE namespace IN ({marks})) ORDER BY run", namespaces)]

    def finish_run(self, run: int, result: str, reason: str | None = None, seconds: float | None = None) -> None:
        """Record how a run ended, with the reason for a failure or review."""
        self._write("UPDATE filing_run SET result = ?, reason = ?, seconds = ? WHERE id = ?",
                    result, safe(reason), seconds, run)

    def run(self, run: int) -> dict:
        """Return one run by its number. An unknown number raises TypeError."""
        return dict(self.db.execute("SELECT * FROM filing_run WHERE id = ?", (run,)).fetchone())

    def last_run(self, file_id: str) -> dict | None:
        """Return the latest run that worked on a file. Skipped runs do not count, because they changed nothing."""
        row = self.db.execute("SELECT * FROM filing_run WHERE file_id = ? AND result != 'skipped' ORDER BY id DESC",
                              (file_id,)).fetchone()
        return dict(row) if row else None

    def start_step(self, run: int, number: int, name: str) -> None:
        """Record that a run reached a step."""
        self._write("INSERT INTO step (run, number, name, state, counts, time) VALUES (?, ?, ?, 'running', '{}', ?)",
                    run, number, name, now())

    def set_progress(self, run: int, number: int, done: int, total: int) -> None:
        """Record how many pages or passages of a step are done."""
        self._write("UPDATE step SET done = ?, total = ? WHERE run = ? AND number = ?", done, total, run, number)

    def finish_step(self, run: int, number: int, state: str, counts: dict, seconds: float,
                    next_step: str | None = None) -> None:
        """Record how a step ended: "done", "skipped", "failed" or "needs review", with its counts."""
        self._write("UPDATE step SET state = ?, counts = ?, seconds = ?, next_step = ? WHERE run = ? AND number = ?",
                    state, json.dumps(counts), seconds, next_step, run, number)

    def steps(self, run: int) -> list[dict]:
        """Return the steps that a run reached, in order."""
        return [dict(row) for row in self.db.execute("SELECT * FROM step WHERE run = ? ORDER BY number", (run,))]

    def save_passages(self, passages: list[dict]) -> None:
        """Keep the full passages on this computer. Pinecone holds only their IDs, pages and markers."""
        with self.db:
            self.db.executemany("INSERT OR REPLACE INTO passage VALUES (?, ?, ?, ?, ?)", [
                (p["record_id"], p["file_id"], p["settings_version"], p["position"], json.dumps(p, ensure_ascii=False))
                for p in passages])

    def passages(self, file_id: str, settings_version: str) -> list[dict]:
        """Return the kept passages of a file for one settings version, in order."""
        return [json.loads(row[0]) for row in self.db.execute(
            "SELECT fields FROM passage WHERE file_id = ? AND settings_version = ? ORDER BY position",
            (file_id, settings_version))]

    def passage(self, record_id: str) -> dict | None:
        """Return one kept passage as it was searched, or None if there is none with this ID."""
        row = self.db.execute("SELECT fields FROM passage WHERE record_id = ?", (record_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def save_sub_sections(self, sub_sections: list[dict]) -> None:
        """Keep the sub-sections of parent-child on this computer. They are shown, and never searched."""
        with self.db:
            self.db.executemany("INSERT OR REPLACE INTO sub_section VALUES (?, ?, ?, ?)", [
                (s["sub_section_id"], s["file_id"], s["settings_version"], json.dumps(s, ensure_ascii=False))
                for s in sub_sections])

    def shown(self, record_id: str) -> dict | None:
        """Return what a reader sees for a search result: the passage, or the sub-section around it (FR-028).

        The record ID stays that of the passage that was found. None if there is no such passage. cut is True if only
        a part of the sub-section is shown.
        """
        found = self.passage(record_id)
        # Passages made before the limit have no shown_id. Their reader sees the whole sub-section.
        around = found and found["parent_id"] and found.get("shown_id", found["parent_id"])
        if not around:
            return found
        row = self.db.execute("SELECT fields FROM sub_section WHERE sub_section_id = ?", (around,)).fetchone()
        return {**found, **json.loads(row[0])}

    def save_reading(self, file_id: str, settings_version: str, table_id: str, fields: dict) -> None:
        """Keep what both parsers read for a flagged table, so that a reviewer can compare them (FR-060)."""
        self._write("INSERT OR REPLACE INTO reading VALUES (?, ?, ?, ?)", file_id, settings_version, table_id,
                    json.dumps(fields, ensure_ascii=False))

    def reading(self, file_id: str, settings_version: str, table_id: str) -> dict | None:
        """Return what both parsers read for a flagged table, or None if it was not kept."""
        row = self.db.execute("SELECT fields FROM reading WHERE file_id = ? AND settings_version = ? AND table_id = ?",
                              (file_id, settings_version, table_id)).fetchone()
        return json.loads(row[0]) if row else None

    def add_refused_upload(self, original_name: str, reason: str) -> None:
        """Record an upload that was refused. The file itself is not kept."""
        self._write("INSERT INTO refused_upload (original_name, time, reason) VALUES (?, ?, ?)",
                    safe(original_name), now(), safe(reason))

    def add_model_call(self, model: str, purpose: str, tokens: int | None, success: bool,
                       seconds: float | None = None) -> None:
        """Record one use of an AI model. Give tokens as None for a model that does not count them."""
        self._write("INSERT INTO model_call (model, purpose, time, tokens, success, seconds) VALUES (?, ?, ?, ?, ?, ?)",
                    model, purpose, now(), "not applicable" if tokens is None else str(tokens), int(success), seconds)

    def add_upload(self, file_id: str, settings_version: str, namespace: str, sent: int,
                   confirmed: int | None) -> None:
        """Record how many passage records were sent and confirmed in the current attempt.

        Give confirmed as None if Pinecone could not be asked. Unknown must not look like zero.
        """
        row = self._state(file_id, settings_version, namespace)
        self._write("INSERT INTO upload (file_id, settings_version, namespace, attempt, sent, confirmed, time) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)", file_id, settings_version, namespace,
                    row["attempt"] if row else 0, sent, confirmed, now())

    def add_removal(self, file_id: str, asked_by: str) -> None:
        """Record that a filing was removed, and who asked for it. A confirmed company stops counting, but is kept.

        The filing has no status after this, so that it can be added again. Its runs, flags and passages are kept.
        """
        with self.db:  # all or nothing, so that a filing is never half removed
            self.db.execute("UPDATE company_confirmation SET ended = ? WHERE file_id = ? AND ended IS NULL", (now(), file_id))
            self.db.execute("DELETE FROM state WHERE file_id = ?", (file_id,))
            self.db.execute("DELETE FROM active WHERE file_id = ?", (file_id,))
            self.db.execute("INSERT INTO removal (file_id, time, asked_by) VALUES (?, ?, ?)", (file_id, now(), safe(asked_by)))

    def removed(self, file_id: str) -> dict | None:
        """Return the latest removal of a filing, or None if it was never removed or was added again since."""
        row = self.db.execute("SELECT * FROM removal WHERE file_id = ? AND file_id NOT IN (SELECT file_id FROM state) "
                              "ORDER BY id DESC", (file_id,)).fetchone()
        return dict(row) if row else None

    def add_confirmation(self, file_id: str, company: str, page: int, confirmed_by: str) -> None:
        """Record the company that a person confirmed, as printed on the page. Earlier confirmations are kept."""
        self._write("INSERT INTO company_confirmation (file_id, company, page, confirmed_by, time) "
                    "VALUES (?, ?, ?, ?, ?)", file_id, company, page, safe(confirmed_by), now())

    def confirmation(self, file_id: str) -> dict | None:
        """Return the confirmation that counts: the latest one since the filing was last removed. None if none."""
        row = self.db.execute("SELECT * FROM company_confirmation WHERE file_id = ? AND ended IS NULL "
                              "ORDER BY id DESC", (file_id,)).fetchone()
        return dict(row) if row else None

    def add_flag(self, file_id: str, settings_version: str, page: int, reason: str, table_id: str = "") -> None:
        """Record a flag with its page and reason. Raises ValueError for a reason that is not in the fixed list.

        The same flag is kept once, however often the filing is run.
        """
        if reason not in REASONS:
            raise ValueError(f"Not a known reason for a flag: {reason}")
        self._write("INSERT OR IGNORE INTO flag (file_id, settings_version, page, table_id, reason, time) "
                    "VALUES (?, ?, ?, ?, ?, ?)", file_id, settings_version, page, table_id, reason, now())

    def flags(self, file_id: str, settings_version: str) -> list[dict]:
        """Return the flags of a filing for one settings version, by page."""
        return [dict(row) for row in self.db.execute(
            "SELECT * FROM flag WHERE file_id = ? AND settings_version = ? ORDER BY page, table_id, id",
            (file_id, settings_version))]

    # --- Saved embeddings --------------------------------------------------

    @staticmethod
    def _key(model: str, options: dict, text: str) -> str:
        """Return the key of a saved embedding: model, embedding options and exact text.

        The settings version is left out on purpose, so that two setups with the same passage pay for it once.
        """
        return hashlib.sha256(json.dumps([model, options, text], sort_keys=True).encode()).hexdigest()

    def embedding(self, model: str, options: dict, text: str) -> list[float] | None:
        """Return the saved numbers for a text, or None if it was never embedded this way."""
        row = self.db.execute("SELECT vector FROM saved_embedding WHERE key = ?",
                              (self._key(model, options, text),)).fetchone()
        return list(array.array("f", row[0])) if row else None

    def save_embeddings(self, model: str, options: dict, found: dict[str, list[float]]) -> None:
        """Save the numbers for each text at once, so that a stopped run does not pay for them again."""
        with self.db:
            self.db.executemany("INSERT OR REPLACE INTO saved_embedding VALUES (?, ?)", [
                (self._key(model, options, text), array.array("f", vector).tobytes()) for text, vector in found.items()])
