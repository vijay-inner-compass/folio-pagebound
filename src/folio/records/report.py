"""What the records say, in plain language. The command and the page both use it, so they cannot tell different stories.

Covers FR-005, FR-036, FR-038, FR-057 and FR-073. Nothing here holds filing text, a key or a typed question.
Adapted from the reference project: the grouping of model calls. Changed: it was part of the command, and is now shared.
"""
from collections import Counter

from .. import messages
from .store import Records


def name(records: Records, file_id: str) -> str:
    """Return the latest name of a file."""
    return records.names(file_id)[-1][0]


def latest(records: Records) -> list[dict]:
    """Return the latest run of every file that was ever worked on, by file name.

    Each has its name, its steps, and "removed": the removal if the filing was removed since. Otherwise None.
    """
    files = dict.fromkeys(r["file_id"] for r in records.all("filing_run"))
    runs = [{**run, "name": name(records, file), "steps": records.steps(run["id"]), "removed": records.removed(file)}
            for file in files for run in [records.last_run(file)] if run]
    return sorted(runs, key=lambda run: run["name"].lower())


def status(run: dict) -> tuple[str, str]:
    """Return (the status word, the line to show) for a run from latest()."""
    if run["removed"]:
        return "Removed", messages.removed(run["name"], run["removed"])
    return run["result"].capitalize(), messages.summary(run["name"], run, run["steps"])


def companies(records: Records) -> dict[str, str]:
    """Return {file ID: the line that names its company, and who found it}. Files without a company are left out."""
    lines = {row["file_id"]: messages.company(row["company"], records.confirmation(row["file_id"]))
             for row in records.all("filing")}
    return {file: line for file, line in lines.items() if line}


def flags(records: Records) -> list[dict]:
    """Return every flag of each file, for the settings it was last processed with. Each has the file's name."""
    return [{**flag, "name": run["name"]} for run in latest(records)
            for flag in records.flags(run["file_id"], run["settings_version"])]


def flag_line(flag: dict) -> str:
    """Return where a flag is and its reason, without the name of the file."""
    table = f", table {flag['table_id']}" if flag["table_id"] else ""
    return f"page {flag['page']}{table}: {flag['reason']}"


def everything(records: Records) -> dict[str, list[str]]:
    """Return what was done, by kind: runs, AI model calls, uploads and decisions by people. Empty kinds are left out."""
    parts = {
        "Runs": [f"{r['time']}  {messages.summary(name(records, r['file_id']), r, records.steps(r['id']))}"
                 for r in records.all("filing_run")],
        "AI model calls": _model_calls(records.all("model_call")),
        "Uploads": [f"{u['time']}  {name(records, u['file_id'])}: {messages.upload(u)}" for u in records.all("upload")],
        "Companies confirmed by a person": [
            f"{c['time']}  {name(records, c['file_id'])}: {messages.confirmation(c)}"
            + (f" No longer counts since {c['ended']}." if c["ended"] else "")
            for c in records.all("company_confirmation")],
        "Refused uploads": [f"{r['time']}  {r['original_name']}: {r['reason']}" for r in records.all("refused_upload")],
        "Removals": [f"{r['time']}  {name(records, r['file_id'])}: asked by {r['asked_by']}"
                     for r in records.all("removal")]}
    return {title: rows for title, rows in parts.items() if rows}


def _model_calls(calls: list[dict]) -> list[str]:
    """Return one line for each day, model and purpose. One line for each call would be hundreds for one filing."""
    groups, failed, tokens = Counter(), Counter(), Counter()
    for call in calls:
        key = (call["time"][:10], call["model"], call["purpose"])
        groups[key] += 1
        failed[key] += not call["success"]
        tokens[key] += int(call["tokens"]) if call["tokens"].isdigit() else 0
    return [f"{day}  {model}, {purpose}: {number} {'call' if number == 1 else 'calls'}, {failed[key]} failed"
            + (f", {tokens[key]:,} tokens" if tokens[key] else "")
            for key, number in groups.items() for day, model, purpose in [key]]
