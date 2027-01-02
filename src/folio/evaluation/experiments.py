"""Save sample passages, upload the four experiments, and score them.

Covers FR-028 to FR-031, FR-048, FR-056, FR-062, FR-072 and FR-073, rules V and IX, and plan section 6.
Adapted from the reference project. Changed: uploading and scoring are separate, the samples must be approved first, every
refusal comes before the first call to Pinecone, and the same workflow as `folio run` does the work.

The commands are in cli.py. Only Vijay runs the scoring, because it opens the private questions and evidence. What is
returned for the screen holds counts, file names and question IDs only. The full output stays in data/experiments/.
"""
import hashlib
import json
import statistics
import time
import tomllib
from pathlib import Path

from .. import messages, paths, settings
from ..chunking.tokens import count
from ..labels import facts, passages
from ..parsing.page_text import file_id
from ..parsing.readers import page_count
from ..records import lock
from ..records.store import Records
from ..storage import embed, index
from ..workflow import Workflow, problem_of, wait
from . import evidence, score

CAUSES = ("Parsing", "Chunking", "Labelling", "Search", "Golden answer in doubt")  # contracts/scoring-rules.md
ALL_QUESTIONS, QUICK = 30, 5
SAMPLE_FILINGS, SAMPLES = 3, 5  # for each method, so 45 passages in all
CUT = " (cut: only the part around the passage)"  # a sample says when a reader does not see the whole sub-section
CHECK = "python -m folio.evaluation.evidence check"


class Refused(ValueError):
    """The command was not started, and nothing was sent. The message says why."""


def setup_of(name: str | None) -> dict:
    """Return the settings of an experiment. Raises Refused for an unknown name."""
    setups = settings.experiments()
    if name not in setups:
        raise Refused(f"Give one experiment: {', '.join(setups)}.")
    return setups[name]


def _filings() -> list[Path]:
    """Return the supplied filings, by name. Raises Refused if there are none."""
    found = sorted(paths.FILINGS.glob("*.pdf"))
    if not found:
        raise Refused("There are no filings in data/filings/.")
    return found


def _company(records: Records, identity: str) -> str | None:
    """Return the company of a filing, found by Folio or confirmed by a person. None if there is none, or if they differ."""
    found = next((f["company"] for f in records.all("filing") if f["file_id"] == identity), None)
    confirmed = (records.confirmation(identity) or {}).get("company")
    if found and confirmed and facts._core(found) != facts._core(confirmed):
        return None
    return found or confirmed


# --- Samples --------------------------------------------------------------------------------------------------

class _Place:
    """Stands in for the recorded steps while a filing is only checked. It remembers the step that was reached."""

    def start(self, name: str) -> None:
        """Remember the step."""
        self.name = name

    def progress(self, done: int, total: int) -> None:
        """Do nothing. A check shows no progress."""

    def end(self, **counts) -> None:
        """Do nothing. A check that goes well leaves no record of a run."""


def samples(records: Records, say) -> bool:
    """Check every supplied filing, and save 45 passages for a person to read. Nothing is sent.

    say shows one line. Returns False if a filing needs a person first. Such a filing is recorded as needing review,
    so that `folio confirm` accepts it.
    """
    methods = {setup["default"]["chunking"]["method"]: setup for setup in settings.experiments().values()}
    with lock.hold(records):
        files, ready, whole = _filings(), {}, True
        workflow = Workflow(records, methods["even"], folder=paths.FILINGS, namespace="samples")
        for path in files:
            identity = file_id(path)
            records.add_name(identity, path.name)
            place = _Place()
            try:
                ready[path] = (identity, *workflow.read(path, identity, place)[:2])
            except Exception as error:  # one bad filing must not hide what is wrong with the next
                whole = False
                say(_record_problem(records, workflow, path, identity, place.name, error))
        say(f"Checked {len(files)} filings. Nothing was sent.")
        chosen = three(list(ready.items()))
        saved = sum(_save_samples(path, *ready[path], method, setup, say)
                    for path in chosen for method, setup in methods.items())
    say(f"{saved} sample passages from {len(chosen)} filings are in artifacts/samples/.")
    if not whole:
        say("Next: settle the filings above, then make the samples again.")
        return False
    versions = [settings.version(setup) for setup in settings.experiments().values()]
    say("Read them beside the PDF pages. To approve them, put this in config/settings.json, with your name and the date:")
    say(f'  "samples_approval": {json.dumps({"settings_versions": versions, "approved_by": "", "date": ""})}')
    return True


def three(found: list[tuple[Path, tuple]]) -> list[Path]:
    """Return the shortest, the middle and the longest filing among those with a footnote below a table.

    Takes (path, (file ID, blocks, facts)) for each filing. It is a fixed rule, so that no question plays a part. If
    fewer than three have a footnote, the shortest of the others fill the places.
    """
    ordered = sorted(found, key=lambda pair: (page_count(pair[0]), pair[0].name))
    noted = [path for path, (_, blocks, _) in ordered if any(b.get("footnotes") for b in blocks)]
    if len(noted) >= SAMPLE_FILINGS:
        return [noted[0], noted[len(noted) // 2], noted[-1]]
    return (noted + [path for path, _ in ordered if path not in noted])[:SAMPLE_FILINGS]


def _record_problem(records: Records, workflow: Workflow, path: Path, identity: str, step: str, error: Exception) -> str:
    """Record that a filing needs review or failed, as a run would, and return the line to show for it."""
    problem = problem_of(error)
    result = "needs review" if isinstance(error, messages.NeedsReview) else "failed"
    run, number = records.start_run(identity, workflow.version, workflow.namespace), messages.STEPS.index(step) + 1
    records.start_step(run, number, step)
    records.finish_step(run, number, result, {}, 0, problem.next)
    records.finish_run(run, result, problem.reason, 0)
    return messages.summary(path.name, records.run(run), records.steps(run))


def _save_samples(path: Path, identity: str, blocks: list[dict], about: dict, method: str, setup: dict, say) -> int:
    """Save the samples of one filing and method in one file, and return how many there are."""
    given = (blocks, about, identity, settings.version(setup), setup["default"], setup["embedding"]["max_input_tokens"])
    parents = {s["sub_section_id"]: s for s in passages.sub_sections(*given)}
    picked, absent = _pick(passages.build(*given), parents)
    notes = [f"{path.name}, {method}: no passage {what}." for what in absent]
    for note in notes:
        say(note)
    text = [f"{path.name}, {method}, settings version {given[3]}", *notes]
    for passage, reasons in picked:
        parent = parents.get(passage["shown_id"])
        text += ["", f"=== Passage {passage['record_id']} ({', '.join(reasons)})",
                 f"Kind: {passage['kind']}. Pages: {', '.join(map(str, passage['pages']))}. "
                 f"Tokens: {count(passage['original_text'])}", "--- Added by Folio", passage["added_text"],
                 "--- Original text", passage["original_text"]]
        if passage["added_below"]:
            text += ["--- Added by Folio, below the text", passage["added_below"]]
        if parent:
            text += [f"--- Shown to the reader: the sub-section{CUT if parent['cut'] else ''}, pages "
                     f"{', '.join(map(str, parent['pages']))}. Tokens: {count(parent['original_text'])}", parent["original_text"]]
        elif passage["cut"]:
            text += [f"--- Shown to the reader: only the passage above{CUT}"]
    folder = paths.ARTIFACTS / "samples"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{path.stem}-{method}.txt").write_text("\n".join(text) + "\n", encoding="utf-8")
    return len(picked)


def _pick(made: list[dict], parents: dict) -> tuple[list[tuple[dict, list[str]]], list[str]]:
    """Return five passages with the reason for each, in order, and what the filing does not have.

    For a table, a footnote and two pages it is the middle one of its kind, because the first is often on the cover.
    The others are spread evenly over the rest.
    """
    kinds = {"with a table": lambda p: p["kind"] == "table", "with a footnote": lambda p: p["has_footnotes"],
             "over two pages": lambda p: len(parents.get(p["shown_id"], p)["pages"]) > 1}
    picked, absent = {}, []
    for what, fits in kinds.items():
        found = [p for p in made if fits(p)]
        if not found:
            absent.append(what)
            continue
        new = [p for p in found if p["record_id"] not in picked] or found
        picked.setdefault(new[len(new) // 2]["record_id"], []).append(what)
    rest = [p for p in made if p["record_id"] not in picked]
    need = min(SAMPLES - len(picked), len(rest))
    for number in range(need):
        picked[rest[(2 * number + 1) * len(rest) // (2 * need)]["record_id"]] = ["spread over the filing"]
    return [(p, picked[p["record_id"]]) for p in made if p["record_id"] in picked], absent


# --- Upload ---------------------------------------------------------------------------------------------------

def _incomplete(records: Records, version: str, namespace: str) -> list[str]:
    """Return the names of the supplied filings that are not completely stored for an experiment."""
    return [path.name for path in _filings() for identity in [file_id(path)]
            if records.incomplete(identity, version, namespace)
            or records.active_version(identity, namespace) != version]


def upload(records: Records, name: str, changed) -> dict:
    """Upload one experiment to its own namespace, and return what was stored. Nothing is searched.

    changed is called as in Workflow. A second call continues where the first one stopped. Raises Refused before
    anything is sent if a company is missing or the samples are not approved for these settings.
    """
    rules = setup_of(name)
    with lock.hold(records):
        unknown = [path.name for path in _filings() if not _company(records, file_id(path))]
        if unknown:
            raise Refused(f"No company yet for: {', '.join(unknown)}. Run folio experiment --samples, and see what it says.")
        if not settings.samples_approved(rules):
            raise Refused("The samples are not approved for these settings. Run folio experiment --samples, and read them.")
        workflow, begun = Workflow(records, rules, changed, folder=paths.FILINGS, namespace=name), time.perf_counter()
        try:
            workflow.all_files()
        finally:  # also after Ctrl+C, because the tokens are used
            made = _record_upload(records, name, rules, workflow.budget.used, time.perf_counter() - begun)
    return made


def _record_upload(records: Records, name: str, rules: dict, tokens: int, seconds: float) -> dict:
    """Save what an experiment holds and what it cost over all its runs, and return it.

    tokens_paid is what Pinecone counted. It is lower for a later experiment, because equal passages are paid for once.
    tokens_in_passages is the estimate for everything, so that the experiments can be compared.
    """
    version, path = settings.version(rules), paths.EXPERIMENT_RESULTS / f"{name}-upload.json"
    before = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if before.get("settings_version") != version:
        before = {"tokens_paid": 0, "seconds": 0}
    missing, filings, sizes, total = _incomplete(records, version, name), {}, [], 0
    for filing in _filings():
        kept = records.passages(file_id(filing), version)
        filings[filing.name] = {"passages": len(kept), "complete": filing.name not in missing}
        sizes += [count(p["original_text"]) for p in kept]
        total += sum(count(p["embedded_text"]) for p in kept)
    made = {"experiment": name, "settings_version": version, "chunking": rules["default"]["chunking"],
            "labels_embedded": rules["default"]["labels"]["embedded"], "filings": filings, "passages": len(sizes),
            "smallest": min(sizes, default=0), "middle": round(statistics.median(sizes)) if sizes else 0,
            "largest": max(sizes, default=0), "cut_off": 0,  # a text that is too long is an error, and never cut
            "tokens_in_passages": total, "tokens_paid": before["tokens_paid"] + tokens,
            "seconds": round(before["seconds"] + seconds, 1)}
    _save(path, made)
    return {**made, "missing": missing}


def _save(path: Path, content: dict) -> None:
    """Save a result in the private folder."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=1, ensure_ascii=False), encoding="utf-8")


# --- Score ----------------------------------------------------------------------------------------------------

def _marked(quick: bool) -> list[dict]:
    """Return the marked questions. Raises Refused unless all 25 are checked and ready, also for the quick check."""
    if not paths.EVIDENCE_FILE.exists():
        raise Refused("There is no form with marked evidence yet.")
    report = evidence.check(paths.EVIDENCE_FILE, paths.FILINGS)
    if report["ready"] != evidence.QUESTIONS or report["marked"] != evidence.QUESTIONS:
        raise Refused(f"{report['ready']} of {evidence.QUESTIONS} questions are checked and ready. See: {CHECK}")
    if quick and report["quick_check"] != QUICK:
        raise Refused(f"{report['quick_check']} of {QUICK} questions are marked for the quick check.")
    return [q for q in evidence.load(paths.EVIDENCE_FILE) if q.get("checked") is True and str(q.get("id", "")).strip()]


def _asked(marked: list[dict]) -> dict[str, str]:
    """Return {question ID: question} for all 30. Raises Refused if the file does not fit the marked evidence."""
    if not paths.QUESTIONS_FILE.exists():
        raise Refused("There is no file with questions in data/questions/.")
    try:
        rows = evidence.rows_of(paths.QUESTIONS_FILE, ("question_id", "question"))
    except evidence.MissingColumn:
        raise Refused("The file with questions must have the columns question_id, question.") from None
    asked = {row["question_id"]: row["question"] for row in rows if row["question_id"] and row["question"]}
    absent = [str(q["id"]).strip() for q in marked if str(q["id"]).strip() not in asked]
    if absent:
        raise Refused(f"Not in the file with questions: {', '.join(absent)}.")
    if len(asked) != ALL_QUESTIONS:
        raise Refused(f"The file with questions holds {len(asked)} different questions, not {ALL_QUESTIONS}.")
    return asked


def score_experiment(records: Records, name: str, quick: bool = False) -> dict:
    """Search all 30 questions in one experiment, score the 25 marked ones, and return the totals for the screen.

    The quick check takes only its five questions, and is saved apart. Raises Refused before the first search if a
    question is not marked or a filing is not complete.
    """
    rules = setup_of(name)
    version, method = settings.version(rules), rules["default"]["chunking"]["method"]
    with lock.hold(records):  # an upload in between would change what is searched
        missing = _incomplete(records, version, name)
        if missing:
            raise Refused(f"Not complete in {name}: {', '.join(missing)}. Run: folio experiment {name}")
        marked = _marked(quick)
        asked = _asked(marked)
        pieces = {str(q["id"]).strip(): _known(records, q["evidence"]) for q in marked
                  if not quick or q.get("quick_check")}
        if quick:
            asked = {key: words for key, words in asked.items() if key in pieces}
        begun = time.perf_counter()
        found = _search(records, rules, name, list(asked.values()))
        seconds = round(time.perf_counter() - begun, 1)
        rows = [_question(records, key, asked[key], pieces.get(key), found[asked[key]], method) for key in asked]
    scored = [row for row in rows if row["score"]]
    result = {"experiment": name, "settings_version": version, "method": method,
              "labels_embedded": rules["default"]["labels"]["embedded"], "evidence": _fingerprint(marked),
              "search_seconds": seconds, **score.totals([{**r["score"], "type": r["type"]} for r in scored])}
    if method == "parent_child":
        child = score.totals([{**r["child_score"], "type": r["type"]} for r in scored])
        result["child"] = {key: child[key] for key in ("questions", "hits", "complete", "pages_right")}
        result["shared_sub_sections"] = sum(len({x["sub_section"] for x in r["results"]}) < len(r["results"]) for r in rows)
    _save(paths.EXPERIMENT_RESULTS / f"{name}{'-quick-check' if quick else ''}.json", {"totals": result, "questions": rows})
    if not quick:
        _save(paths.EXPERIMENT_RESULTS / f"{name}-totals.json", result)
    causes, note = _causes(name)
    return {**result, "note": note, "incomplete": {r["id"]: causes.get(r["id"], "no cause recorded")
                                                   for r in scored if not r["score"]["complete"]}}


def _known(records: Records, pieces: list[dict]) -> list[dict]:
    """Return the pieces of evidence with the file ID and company of the filing that each one names."""
    known = []
    for piece in pieces:
        identity = file_id(paths.FILINGS / piece["file"])
        known.append({**piece, "file_id": identity, "company": _company(records, identity)})
    return known


def _search(records: Records, rules: dict, namespace: str, questions: list[str]) -> dict[str, list]:
    """Return the closest records for each question. Each question is paid for once, over all experiments."""
    client = embed.connect()
    embed.embed(client, records, rules, questions, embed.Budget(rules["limits"]["tokens_per_run"]), use="query", sleep=wait)
    target, model, choice = index.open_index(client, rules, wait), rules["embedding"]["model"], embed.options(rules, "query")
    return {words: index.closest(target, namespace, records.embedding(model, choice, words), rules["search"]["results"], wait)
            for words in questions}


def _question(records: Records, key: str, words: str, pieces: list[dict] | None, found: list, method: str) -> dict:
    """Return the full record of one question: what was shown and, if it was marked, how it scored."""
    shown, alone = [records.shown(r) for r, _ in found], [records.passage(r) for r, _ in found]
    if None in alone:
        raise Refused("A search result is not in the records on this computer. Upload the experiment again.")
    question = {"id": key, "evidence": pieces}
    types = {f["file_id"]: f["type"] for f in records.all("filing")}
    return {"id": key, "question": words, "type": types.get(pieces[0]["file_id"]) if pieces else None,
            "score": score.score(question, shown, method) if pieces else None,
            "child_score": score.score(question, alone, method) if pieces and method == "parent_child" else None,
            "results": [{"result": place, "record_id": record, "similarity": round(float(likeness), 4),
                         "sub_section": p["parent_id"], "file": records.names(p["file_id"])[-1][0], "pages": p["pages"],
                         "kind": p["kind"], "added_by_folio": p["added_text"].split("\n"),
                         "original_text": p["original_text"].split("\n"),  # by line, so that a person can read it
                         "added_below": p["added_below"].split("\n") if p["added_below"] else []}
                        for place, ((record, likeness), p) in enumerate(zip(found, shown), start=1)]}


def _fingerprint(marked: list[dict]) -> str:
    """Return a short code for the marked evidence. It changes when the evidence does, and not with a comment."""
    return hashlib.sha256(json.dumps(marked, sort_keys=True, default=str).encode()).hexdigest()[:10]


def _causes(name: str) -> tuple[dict[str, str], str | None]:
    """Return the causes that Vijay recorded for an experiment, and a note if the file cannot be read.

    Only the five causes are shown. Anything else could hold words of a filing or a question.
    """
    path = paths.EXPERIMENT_RESULTS / "causes.toml"
    if not path.exists():
        return {}, None
    try:
        given = tomllib.loads(path.read_text(encoding="utf-8")).get(name, {})
    except (tomllib.TOMLDecodeError, UnicodeDecodeError):
        return {}, "causes.toml cannot be read."
    return {key: cause if cause in CAUSES else "cause not recognised" for key, cause in given.items()}, None
