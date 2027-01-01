"""Take every file in the intake folder from PDF to confirmed records, in 8 steps.

Covers FR-001, FR-005, FR-026, FR-034, FR-036, FR-049, FR-060 and FR-073, and plan section 1.
Adapted from the reference project. Changed: 8 named steps that are recorded while they run, files that need a person
are kept apart from failures, private filings stay in a private folder, and a company can be confirmed by a person.
"""
import logging
import shutil
import time
from pathlib import Path

from . import messages, paths, settings
from .intake import check, sort
from .labels import facts, passages
from .parsing import assemble, readers
from .parsing.page_text import file_id
from .records.store import NO_TEXT, Records
from .storage import embed, index

PARSERS = ("docling", "pdfplumber")


def wait(seconds: float) -> None:
    """Wait for Pinecone. A name of its own, so that tests need not wait."""
    time.sleep(seconds)


class _Steps:
    """Records the steps of one run, and tells the screen after each change."""

    def __init__(self, records: Records, run: int, changed):
        """Take the records, the run's number, and what to call after a change."""
        self.records, self.run, self.changed = records, run, changed
        self.number, self.counts, self.begun = 0, {}, 0.0

    def start(self, name: str) -> None:
        """Begin the next step. The steps are in the order of messages.STEPS."""
        self.number, self.counts, self.begun = messages.STEPS.index(name) + 1, {}, time.perf_counter()
        self.records.start_step(self.run, self.number, name)

    def progress(self, done: int, total: int) -> None:
        """Record how far the step is."""
        self.records.set_progress(self.run, self.number, done, total)
        self.changed()

    def end(self, state: str = "done", next_step: str | None = None, **counts) -> None:
        """Record how the step ended, with its counts."""
        seconds = round(time.perf_counter() - self.begun, 2)
        self.records.finish_step(self.run, self.number, state, {**self.counts, **counts}, seconds, next_step)
        if state == "done":  # any other end is shown with its reason, once that is recorded
            self.changed()


class Workflow:
    """One run over the intake folder. All its filings share one token limit and one connection."""

    def __init__(self, records: Records, rules: dict, changed=lambda name, run: None):
        """Take the records, the settings, and what to call with (file name, run number) after each change."""
        self.records, self.rules, self.changed = records, rules, changed
        self.version = settings.version(rules)
        # Analysts rely on "live", so only approved settings may write there (FR-049).
        self.namespace = "live" if settings.approved(rules) else "trial"
        self.budget = embed.Budget(rules["limits"]["tokens_per_run"])
        self.client, self.readers = None, {}

    def run(self) -> list[int]:
        """Process every file in the intake folder, and return the number of each run. One bad file stops no other."""
        paths.INTAKE.mkdir(parents=True, exist_ok=True)
        files = sorted(p for p in paths.INTAKE.iterdir()
                       if p.is_file() and not p.name.startswith(".") and p.suffix != ".part")  # still being saved
        return [self._one(path) for path in files]

    def _one(self, path: Path) -> int:
        """Process one file, record how it ended, and return the number of its run."""
        begun = time.perf_counter()
        try:
            identity = file_id(path)
        except OSError:  # open in another program, for example
            identity = None
        known = identity or f"not opened: {path.name}"
        place = (known, self.version, self.namespace)
        self.records.add_name(known, path.name)
        run = self.records.start_run(*place)
        steps = _Steps(self.records, run, lambda: self.changed(path.name, run))
        steps.start("Identify")
        status = self.records.status(*place)
        if status == "succeeded":
            steps.end("skipped")
            return self._finish(path, run, "skipped", messages.ALREADY_DONE, begun)
        if status == "processing":  # an earlier run stopped without a word
            self.records.set_status(*place, "failed")
        self.records.set_status(*place, "processing")
        result, problem = "succeeded", None
        try:
            if not identity:
                raise messages.Failed(messages.NOT_OPENED)
            steps.end(kind="new file" if status == "new" else "a retry")
            self._process(path, place, steps, begun)
        except messages.NeedsReview as ended:
            result, problem = "needs review", ended.problem
        except Exception as error:  # whatever happens to one file, the next one must still be processed
            result, problem = "failed", _problem(error)
        except BaseException:  # Ctrl+C: leave a true record, and then stop
            self.records.set_status(*place, "failed")
            steps.end("failed", messages.STOPPED.next)
            self._finish(path, run, "failed", messages.STOPPED, begun)
            raise
        if problem:
            self.records.set_status(*place, result)
            steps.end(result, problem.next)
        return self._finish(path, run, result, problem, begun)

    def _finish(self, path: Path, run: int, result: str, problem, begun: float) -> int:
        """Record the result of a run, tell the screen, and return the run's number."""
        self.records.finish_run(run, result, problem and problem.reason, round(time.perf_counter() - begun, 1))
        self.changed(path.name, run)
        return run

    def _process(self, path: Path, place: tuple, steps: _Steps, begun: float) -> None:
        """Do steps 2 to 8. Raises NeedsReview for a person, or any other error for a failure."""
        identity = place[0]
        steps.start("Check")
        found = check.check(path)
        kept = _keep(path, identity)  # from here on, the filing no longer depends on the intake folder
        steps.end(pages=found["pages"], with_text=found["pages"] - len(found["blank"]))

        steps.start("Sort")
        self.records.set_facts(identity, None, None, None, "unknown")
        filing_type = sort.sort(found["texts"], self.rules)
        self.records.set_facts(identity, None, None, None, filing_type)
        steps.end(type=filing_type)

        steps.start("Parse")
        choice = settings.for_type(self.rules, filing_type)
        built, fallback = self._parse(kept, found, choice, steps)
        flags = {(f["page"], f["table_id"], f["reason"]) for f in built["flags"]}
        flags |= {(page, "", NO_TEXT) for page in found["blank"]}
        for page, table, reason in sorted(flags):
            self.records.add_flag(identity, self.version, page, reason, table)
        steps.end(pages=found["pages"], tables=sum(b["type"] == "table" for b in built["blocks"]), flags=len(flags),
                  **({"fallback": fallback} if fallback else {}))

        steps.start("Chunk and label")
        about = self._facts(identity, filing_type, built["blocks"])
        rows = passages.build(built["blocks"], about, identity, self.version, choice)
        self.records.save_passages(rows)
        steps.end(passages=len(rows))

        steps.start("Embed")
        self.client = self.client or embed.connect()
        used = embed.embed(self.client, self.records, self.rules, [r["embedded_text"] for r in rows], self.budget,
                           sleep=wait, progress=steps.progress)
        steps.end(embedded=used["new"], reused=len(rows) - used["new"])

        steps.start("Upload")
        self._upload(rows, place, steps)

        steps.start("Finish")
        self.records.set_status(*place, "succeeded")  # refused unless every passage sent is confirmed
        self.records.set_active_version(identity, self.namespace, self.version)
        steps.end(result="Succeeded", time=messages.duration(time.perf_counter() - begun))

    def _reader(self, parser: str):
        """Return a parser that is made at its first use, and only once, because loading Docling is slow."""
        def read(path: Path, page: int) -> dict:
            """Read one page."""
            if parser not in self.readers:
                self.readers[parser] = readers.READERS[parser]()
            return self.readers[parser](path, page)
        return read

    def _parse(self, path: Path, found: dict, choice: dict, steps: _Steps) -> tuple[dict, int]:
        """Read every page with both parsers. Return the assembled filing, and how many pages only the fallback read.

        The supplied filings were read during development, and that is used again. Every other filing is the client's,
        and stays in the private folder (rule IX). Nothing is written to the development folder here.
        """
        total = found["pages"]
        pages = range(1, total + 1)
        ready = all(readers.load(path, parser, page, paths.PARSED) for page in pages for parser in PARSERS)
        folder = paths.PARSED if ready else paths.LIVE / "parsed"
        fallback = 0
        for page in pages:
            failed = {parser for parser in PARSERS if not ready and readers.save_pages(
                path, parser, folder, self.records, self._reader(parser), [page])["failed"]}
            # Without pdfplumber's words the tables cannot be checked, so nothing could be flagged.
            if page not in found["blank"] and "pdfplumber" in failed:
                raise messages.Failed(messages.PAGE_UNREADABLE)
            fallback += choice["parser"] in failed
            steps.progress(page, total)
        return assemble.build(lambda parser, page: readers.load(path, parser, page, folder), total, choice), fallback

    def _facts(self, identity: str, filing_type: str, blocks: list[dict]) -> dict:
        """Return the facts of a filing, with the company that a person confirmed if Folio finds none.

        Raises NeedsReview without a company, or if Folio finds another one than the person. The record of the filing
        holds only what Folio found itself.
        """
        found, confirmed = facts.filing_facts(blocks), self.records.confirmation(identity)
        self.records.set_facts(identity, found["company"], found["filing_year"], found["filing_date"], filing_type)
        if found["company"]:
            if confirmed and facts._core(found["company"]) != facts._core(confirmed["company"]):
                raise messages.NeedsReview(messages.DIFFERENT_COMPANY)
            return {**found, "company_source": passages.FOUND_BY_FOLIO}
        if not confirmed:
            raise messages.NeedsReview(messages.NO_COMPANY)
        return {**found, "company": confirmed["company"], "company_source": passages.CONFIRMED_BY_A_PERSON}

    def _upload(self, rows: list[dict], place: tuple, steps: _Steps) -> None:
        """Send the passages and confirm each one. Raises Failed if one is missing. Records the counts either way."""
        ids, sent, target = [row["record_id"] for row in rows], 0, None

        def progress(done: int, total: int) -> None:
            """Remember how many were sent, in case the next batch fails."""
            nonlocal sent
            sent = done
            steps.progress(done, total)

        progress(0, len(ids))
        try:
            target = index.open_index(self.client, self.rules, wait)
            index.upload(target, self.namespace, rows, self.records, self.rules, wait, progress)
            confirmed = len(ids) - len(index.missing(target, self.namespace, ids, wait))
        except BaseException:
            confirmed = index.confirmed_now(target, self.namespace, ids) if target else 0
            self.records.add_upload(*place, sent, confirmed)
            steps.counts = {"sent": sent, "confirmed": confirmed}
            raise
        self.records.add_upload(*place, sent, confirmed)
        steps.counts = {"sent": sent, "confirmed": confirmed}
        if confirmed < sent:
            raise messages.Failed(messages.NOT_CONFIRMED)
        steps.end()


def _keep(path: Path, identity: str) -> Path:
    """Copy the original to the private folder, so that its pages can always be shown. Return the copy."""
    kept = paths.LIVE / "originals" / f"{identity}.pdf"
    if not kept.exists():
        kept.parent.mkdir(parents=True, exist_ok=True)
        part = kept.with_suffix(".part")  # a stopped copy must never look whole
        shutil.copyfile(path, part)
        part.replace(kept)
    return kept


def _problem(error: Exception) -> messages.Problem:
    """Return the fixed words for an error. An error without words of its own is noted in the library log."""
    if isinstance(error, messages.Ended):
        return error.problem
    if isinstance(error, embed.ServiceFailed):
        return messages.SERVICE[error.kind]
    if isinstance(error, embed.LimitReached):
        return messages.SERVICE["run limit"]
    if isinstance(error, embed.TooLong):
        return messages.TOO_LONG
    logging.getLogger("folio").error("unexpected", exc_info=error)
    return messages.STOPPED
