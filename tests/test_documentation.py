"""Tests that the code explains itself.

Covers rule XI: another engineer must be able to understand and maintain the code.
"""
import ast
from pathlib import Path

import pytest

from folio.paths import ROOT

FILES = sorted([*(ROOT / "src").rglob("*.py"), *(ROOT / "tests").rglob("*.py")])


def missing_docstrings(source: str) -> list[str]:
    """Return the name of each file part, class or function in the source that has no docstring.

    Takes Python source as text. Functions inside functions count too, because they hold rules as well.
    """
    kinds = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    return [getattr(node, "name", "the file itself") for node in ast.walk(ast.parse(source))
            if isinstance(node, kinds) and not (ast.get_docstring(node) or "").strip()]


@pytest.mark.parametrize("path", FILES, ids=lambda p: Path(p).relative_to(ROOT).as_posix())
def test_everything_is_described(path):
    """Catches a file, class or function that the next engineer would have to guess about."""
    source = path.read_text(encoding="utf-8")
    assert missing_docstrings(source) == []
    if path.name != "__init__.py":
        assert "Covers" in ast.get_docstring(ast.parse(source)), "the first lines must say what the file covers"


def test_the_check_itself_finds_a_missing_docstring():
    """Catches a check that always passes, which would hide every gap."""
    assert missing_docstrings('"""File."""\ndef named():\n    return 1\n') == ["named"]
    assert missing_docstrings("x = 1\n") == ["the file itself"]


def test_every_settings_file_has_its_keys_explained():
    """Catches a setting that was added to a JSON file but not to its guide."""
    import json
    guide = (ROOT / "Docs" / "settings-guide.md").read_text(encoding="utf-8")
    for path in sorted((ROOT / "config").glob("*.json")):
        assert f"`{path.name}`" in guide, f"{path.name} is not in the guide"
        unexplained = [key for key in json.loads(path.read_text(encoding="utf-8")) if f"`{key}`" not in guide]
        assert unexplained == [], f"{path.name}: not explained in the guide"
