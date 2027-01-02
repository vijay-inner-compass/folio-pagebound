"""Rank the experiments and apply the rules for choosing one. A person makes and approves the choice.

Covers FR-031 to FR-033, rule V and "Choosing" in contracts/scoring-rules.md.
Written new: the reference project's file of this name compares parsers and not chunking methods.

Only Vijay runs this, because it opens data/experiments/. It reads the saved totals, and no question or evidence:
    python -m folio.evaluation.compare
"""
import json

from .. import paths, settings

SIMPLEST_FIRST = ("even", "structure", "parent_child")
TIE = 1  # a lead of one question can be chance


class Unfair(ValueError):
    """The experiments cannot be compared. The message says why."""


def choose(results: dict[str, dict]) -> dict:
    """Return the setup that the rules point to, with the ranking, the rejected options and the filing types.

    Takes the totals of every experiment by name. Raises Unfair if one is missing, or if they were not scored on the
    same questions and evidence. chosen is None if every setup breaks the evidence rules.
    """
    absent = [name for name in settings.experiments() if name not in results]
    if absent:
        raise Unfair(f"{', '.join(absent)} has no score yet.")
    if len({r["evidence"] for r in results.values()}) > 1:
        raise Unfair("The experiments were scored with different marked evidence. Score them all again.")
    if len({r["questions"] for r in results.values()}) > 1:
        raise Unfair("The experiments were scored on different numbers of questions. Score them all again.")
    rejected = {name: f"It breaks the evidence rules in {r['breaks_rules']} of {r['questions']} questions."
                for name, r in results.items() if r["breaks_rules"]}
    ranking = sorted((n for n in results if n not in rejected), key=lambda n: (-results[n]["complete"], _simplicity(results[n])))
    if not ranking:
        return {"chosen": None, "ranking": [], "rejected": rejected, "types": {}}
    best = results[ranking[0]]["complete"]
    tied = [name for name in ranking if best - results[name]["complete"] <= TIE]
    chosen = min(tied, key=lambda n: (_simplicity(results[n])[0], -results[n]["complete"], _simplicity(results[n])))
    for name in ranking:
        if name not in tied:
            rejected[name] = f"{best - results[name]['complete']} fewer complete answers than the best."
        elif name != chosen:
            rejected[name] = f"Within one question of the best, and {chosen} is the simpler or more complete one."
    return {"chosen": chosen, "ranking": ranking, "rejected": rejected, "types": _types(results, ranking, chosen)}


def _simplicity(result: dict) -> tuple[int, bool]:
    """Return a sort key with the simplest setup first. Without embedded labels is simpler than with them."""
    return SIMPLEST_FIRST.index(result["method"]), result["labels_embedded"]


def _types(results: dict, ranking: list[str], chosen: str) -> dict[str, str]:
    """Return {filing type: setup} where another setup leads the chosen one by more than one question."""
    found = {}
    for kind, own in results[chosen]["by_type"].items():
        best = max(ranking, key=lambda n: results[n]["by_type"][kind]["complete"])  # the first of equals ranks higher
        if results[best]["by_type"][kind]["complete"] - own["complete"] > TIE:
            found[kind] = best
    return found


def load() -> dict[str, dict]:
    """Return the saved totals of every experiment that was scored. Raises Unfair if one is for other settings."""
    found = {}
    for name, setup in settings.experiments().items():
        path = paths.EXPERIMENT_RESULTS / f"{name}-totals.json"
        if path.is_file():
            found[name] = json.loads(path.read_text(encoding="utf-8"))
            if found[name]["settings_version"] != settings.version(setup):
                raise Unfair(f"{name} was scored with other settings. Upload and score it again.")
    return found


def main() -> None:
    """Show the ranking and what the rules point to. Nothing is changed or approved."""
    try:
        results = load()
        made = choose(results)
    except Unfair as reason:
        raise SystemExit(str(reason)) from None
    for name in [*made["ranking"], *(n for n in results if n not in made["ranking"])]:
        r = results[name]
        print(f"{name}: complete {r['complete']} of {r['questions']}, hits {r['hits']}, pages right {r['pages_right']}, "
              f"misleading passages {r['misleading']}")
    print(f"By the rules: {made['chosen'] or 'no setup, because all break the evidence rules'}")
    for name, reason in made["rejected"].items():
        print(f"  Not {name}: {reason}")
    for kind, name in made["types"].items():
        print(f"  For {kind}: {name} leads by more than one question.")
    print("Vijay decides, and approves the setup in config/settings.json.")


if __name__ == "__main__":
    main()
