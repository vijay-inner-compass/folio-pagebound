"""The `folio` command, which Operations uses to run Folio.

Covers FR-001, FR-005, FR-038, FR-039, FR-041 and FR-073, and contracts/operations-workflow.md.
Adapted from the reference project. Changed: every line comes from the records and is worded in messages.py.
"""
import argparse
import logging
from collections import Counter

from . import library_log, messages, paths, settings
from .records.store import Records


def main(words: list[str] | None = None) -> None:
    """Do one command. Takes the words after `folio`, or reads them from the command line.

    A refused or broken command ends with exit code 1. What a library says is held back from the screen.
    """
    choice = _parser().parse_args(words)
    with library_log.hold(paths.LIBRARY_LOG) as screen:
        try:
            complete = choice.do(Records(paths.RECORDS), screen, choice)
        except KeyboardInterrupt:
            screen.line("Stopped. Next: folio run")
            complete = False
        except Exception as error:  # a code trace would tell Operations nothing, and could show filing text
            logging.getLogger("folio").error("unexpected", exc_info=error)
            screen.line(f"{messages.STOPPED.reason} ({type(error).__name__})")
            screen.line(f"Next: {messages.STOPPED.next}")
            complete = False
    if complete is False:
        raise SystemExit(1)


def _parser() -> argparse.ArgumentParser:
    """Return the commands and their help."""
    parser = argparse.ArgumentParser(prog="folio", description="Turn company filings into searchable evidence.")
    commands = parser.add_subparsers(required=True, metavar="command")
    for name, do, what in (("run", run, "process every PDF in the intake folder"),
                           ("status", status, "show each file with its result"),
                           ("flags", flags, "show the pages and tables to check"),
                           ("records", show_records, "show runs, AI model calls and uploads")):
        commands.add_parser(name, help=what).set_defaults(do=do)
    given = commands.add_parser("confirm", help="give the company of a filing in which Folio found none")
    given.add_argument("file", metavar="FILE", help="the name of the PDF")
    # Not required here, so that Folio can say what is missing in its own words.
    given.add_argument("--company", metavar="NAME", help="the company, as printed in the filing")
    given.add_argument("--page", metavar="N", help="the page of the PDF where the name is printed, counted from 1")
    given.add_argument("--by", metavar="PERSON", help="your own name")
    given.set_defaults(do=confirm)
    return parser


def _name(records: Records, file_id: str) -> str:
    """Return the latest name of a file."""
    return records.names(file_id)[-1][0]


def run(records: Records, screen, _) -> None:
    """Process the intake folder, and show each step and then a summary of every file."""
    from .workflow import Workflow  # imported here, because the other commands must start at once
    shown = {}

    def changed(name: str, number: int) -> None:
        """Show what the records say now, without repeating what was shown before."""
        if number not in shown:
            if shown:
                screen.line("")
            screen.line(name)
            shown[number] = name
        now, steps = records.run(number), records.steps(number)
        if now["result"] != "processing":
            for line in messages.ending(now, steps):
                screen.line(line)
        elif steps[-1]["state"] == "done" or steps[-1]["done"]:
            screen.line(messages.step_line(steps[-1]), passing=steps[-1]["state"] == "running")

    Workflow(records, settings.load(), changed).run()
    if not shown:
        screen.line(f"The intake folder is empty. Put PDFs in {paths.INTAKE}, and run again.")
        return
    screen.line("")
    screen.line("Summary")
    for number, name in shown.items():
        screen.line(messages.summary(name, records.run(number), records.steps(number)))


def confirm(records: Records, screen, given) -> bool:
    """Record the company that a person gives for a filing. Return False if it is refused."""
    from .intake import confirm as intake  # imported here, like the workflow, so that the others start at once
    try:
        record, new = intake.confirm(records, given.file, given.company, given.page, given.by)
    except intake.Refused as reason:
        screen.line(f"Refused: {reason}")
        return False
    for line in messages.recorded(record, new):
        screen.line(line)
    return True


def _latest(records: Records) -> list[dict]:
    """Return the latest run of every file that was ever worked on, by file name."""
    files = dict.fromkeys(r["file_id"] for r in records.all("filing_run"))
    return sorted((records.last_run(f) for f in files), key=lambda r: _name(records, r["file_id"]).lower())


def status(records: Records, screen, _) -> None:
    """Show each file with its result, and who found its company."""
    latest = _latest(records)
    if not latest:
        screen.line("No files yet. Put PDFs in the intake folder, then: folio run")
    found = {row["file_id"]: row["company"] for row in records.all("filing")}
    for last in latest:
        name = _name(records, last["file_id"])
        screen.line(messages.summary(name, last, records.steps(last["id"])))
        line = messages.company(found.get(last["file_id"]), records.confirmation(last["file_id"]))
        if line:
            screen.line(f"  {line}")


def flags(records: Records, screen, _) -> None:
    """Show every flag of each file, for the settings it was last processed with."""
    kept, some = records.all("flag"), False
    for last in _latest(records):
        for flag in sorted((f for f in kept if (f["file_id"], f["settings_version"]) == (
                last["file_id"], last["settings_version"])), key=lambda f: (f["page"], f["table_id"])):
            table = f", table {flag['table_id']}" if flag["table_id"] else ""
            screen.line(f"{_name(records, last['file_id'])}, page {flag['page']}{table}: {flag['reason']}")
            some = True
    if not some:
        screen.line("No flags.")


def show_records(records: Records, screen, _) -> None:
    """Show what was done, in plain language: runs, AI model calls, uploads and decisions by people."""
    parts = {
        "Runs": [f"{r['time']}  {messages.summary(_name(records, r['file_id']), r, records.steps(r['id']))}"
                 for r in records.all("filing_run")],
        "AI model calls": _model_calls(records.all("model_call")),
        "Uploads": [f"{u['time']}  {_name(records, u['file_id'])}: {messages.upload(u)}" for u in records.all("upload")],
        "Companies confirmed by a person": [
            f"{c['time']}  {_name(records, c['file_id'])}: {messages.confirmation(c)}"
            + (f" No longer counts since {c['ended']}." if c["ended"] else "")
            for c in records.all("company_confirmation")],
        "Refused uploads": [f"{r['time']}  {r['original_name']}: {r['reason']}" for r in records.all("refused_upload")],
        "Removals": [f"{r['time']}  {_name(records, r['file_id'])}: asked by {r['asked_by']}"
                     for r in records.all("removal")]}
    if not any(parts.values()):
        screen.line("No records yet.")
    for title, rows in parts.items():
        if rows:
            for line in (title, *(f"  {row}" for row in rows), ""):
                screen.line(line)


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


if __name__ == "__main__":
    main()
