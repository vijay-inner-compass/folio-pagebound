"""Keep every search, so that an analyst can open it again.

Covers FR-021, FR-022 and SC-010, and data-model.md Search.
It is a file of its own, because a typed question is private and must not be in the records or logs that others read.
"""
import json
import sqlite3
from pathlib import Path

from .. import paths
from ..records.store import now


class History:
    """All searches, in one file on this computer."""

    def __init__(self, path: Path | None = None):
        """Open the file, and create it the first time. Without a path, it is the one for real use."""
        path = path or paths.SEARCHES
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.execute("CREATE TABLE IF NOT EXISTS search (id INTEGER PRIMARY KEY, time TEXT, question TEXT, "
                        "record_ids TEXT, settings_version TEXT, namespace TEXT)")

    def add(self, question: str, record_ids: list[str], settings_version: str, namespace: str) -> int:
        """Keep one search with its results in their order, and return its number."""
        with self.db:
            return self.db.execute(
                "INSERT INTO search (time, question, record_ids, settings_version, namespace) VALUES (?, ?, ?, ?, ?)",
                (now(), question, json.dumps(record_ids), settings_version, namespace)).lastrowid

    def one(self, number: int) -> dict | None:
        """Return one search by its number, or None if there is none."""
        row = self.db.execute("SELECT * FROM search WHERE id = ?", (number,)).fetchone()
        return self._whole(row) if row else None

    def latest(self, most: int = 100) -> list[dict]:
        """Return the latest searches, newest first."""
        return [self._whole(row) for row in self.db.execute("SELECT * FROM search ORDER BY id DESC LIMIT ?", (most,))]

    @staticmethod
    def _whole(row: sqlite3.Row) -> dict:
        """Return a saved row with its record IDs as a list."""
        return {**dict(row), "record_ids": json.loads(row["record_ids"])}
