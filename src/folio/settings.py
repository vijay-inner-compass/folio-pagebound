"""Read the settings, and work out their version.

Covers FR-059 (one versioned place for settings), FR-031 (fair experiments) and FR-049 (approval).
The settings are explained in Docs/settings-guide.md.
"""
import copy
import hashlib
import json
from pathlib import Path

from . import paths

CODE = Path(__file__).resolve().parent

# The code that decides what a passage looks like. It is part of the version, because a rule changed in
# code changes the passages just as much as a rule changed in the settings file.
SHARED_RULES = ("parsing/page_text.py", "parsing/readers.py", "parsing/tables.py", "parsing/doubt.py", "parsing/repair.py",
                "parsing/continued.py", "parsing/headings.py", "parsing/assemble.py", "labels/units.py",
                "labels/facts.py", "labels/passages.py", "chunking/tokens.py")
# Only the method in use counts. Otherwise a fix to one method would make the others upload again.
METHOD_RULES = {"even": ("chunking/even.py",),
                "structure": ("chunking/structure.py", "chunking/split.py", "chunking/even.py"),
                "parent_child": ("chunking/parent_child.py", "chunking/split.py", "chunking/even.py")}


def load(path: Path = None) -> dict:
    """Return the settings as a dict. Takes another path in tests. A missing or broken file raises an error."""
    return json.loads((path or paths.SETTINGS).read_text(encoding="utf-8"))


def experiments(settings: dict = None) -> dict[str, dict]:
    """Return the full settings for E1 to E4, by name.

    Each is the normal settings with its own chunking and labels. Differences by filing type are left out,
    because every filing must be treated the same in a comparison (FR-031).
    """
    base = settings or load()
    result = {}
    for name, own in json.loads(paths.EXPERIMENTS.read_text(encoding="utf-8")).items():
        setup = copy.deepcopy(base)
        setup["default"].update(own)
        setup["approval"] = None
        for filing_type in setup["filing_types"].values():
            filing_type["different_settings"] = {}
        result[name] = setup
    return result


def for_type(settings: dict, filing_type: str) -> dict:
    """Return the parser, chunking and label settings for one filing type.

    Takes the settings and a type name. An unknown type raises KeyError, because it must go to a person
    and never be processed with settings that were chosen for something else.
    """
    return {**settings["default"], **settings["filing_types"][filing_type]["different_settings"]}


def rule_files(settings: dict) -> list[str]:
    """Return the code files whose rules affect these settings, as paths inside src/folio."""
    chosen = [settings["default"]] + [t["different_settings"] for t in settings["filing_types"].values()]
    methods = {c["chunking"]["method"] for c in chosen if "chunking" in c}
    return sorted({*SHARED_RULES, *(name for method in methods for name in METHOD_RULES[method])})


def version(settings: dict, code: Path = CODE) -> str:
    """Return the settings version: 10 characters that change when a rule or its code changes.

    The approvals, the limits, the index and the number of results are left out, because they do not change
    any passage. A rule file that does not exist yet is skipped. When it is added, the version changes.
    """
    digest = hashlib.sha256()
    rules = {key: settings[key] for key in ("embedding", "default", "filing_types")}
    digest.update(json.dumps(rules, sort_keys=True).encode())
    for name in rule_files(settings):
        path = code / name
        if path.exists():
            # Git can change line endings on Windows. That is not a changed rule.
            digest.update(name.encode() + path.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()[:10]


def samples_approved(settings: dict) -> bool:
    """Return True if a person read and approved the sample passages for exactly these rules (T089)."""
    approval = settings.get("samples_approval") or {}
    return bool(approval.get("approved_by") and approval.get("date")
                and version(settings) in approval.get("settings_versions", []))


def approved(settings: dict) -> dict | None:
    """Return the approval if it is for exactly these rules. Otherwise return None ("Not approved yet")."""
    approval = settings.get("approval")
    complete = approval and approval.get("approved_by") and approval.get("date")
    return approval if complete and approval.get("settings_version") == version(settings) else None


def namespace(settings: dict) -> str:
    """Return where records are stored and searched: "live" for approved settings, and "trial" for all others (FR-049)."""
    return "live" if approved(settings) else "trial"
