"""Tests for the one place that draws a status, a warning or a flag.

Covers FR-044, FR-071 and "Page design" in the plan.
"""
import re
import tomllib

import pytest

from folio import cli, paths
from folio.page import run_process, status_label

PAIRS = {"Succeeded": ("#1E6B4A", "#E6F3EC"), "Warning": ("#7A4F00", "#FFF3D6"), "Flag": ("#7A4F00", "#FFF3D6"),
         "Failed": ("#9B2C22", "#FCEBE9"), "Needs review": ("#4B4A8F", "#ECECF8"), "Skipped": ("#4B5563", "#EDF0F3")}
OTHERS = [p for p in (paths.ROOT / "src/folio/page").glob("*.py") if p.name != "status_label.py"]


@pytest.mark.parametrize("word", PAIRS)
def test_the_status_word_always_appears_with_its_colour(word):
    """Catches a status shown by colour alone, or in the colour of another status."""
    made = status_label.html(word, "made-up <b>reason</b>")
    text, background = PAIRS[word]
    assert re.search(rf'color:{text};background:{background}[^>]*>{word}<', made)
    assert "made-up &lt;b&gt;reason" in made, "words from a file must never act as page code"


def test_a_status_without_a_colour_of_its_own_still_shows_its_word():
    """Catches a page that breaks, or says nothing, while a file is waiting."""
    assert ">Waiting<" in status_label.html("Waiting")


@pytest.mark.parametrize("path", OTHERS, ids=lambda p: p.name)
def test_no_other_page_file_draws_a_status(path):
    """Catches a second place with its own colours, which could show a colour without its word."""
    source = path.read_text(encoding="utf-8")
    used = [colour for pair in PAIRS.values() for colour in pair if colour.lower() in source.lower()]
    assert used == [] and not re.search(r"st\.(error|warning|success|exception|badge|toast)\(", source)


def test_the_page_is_for_this_computer_only():
    """Catches a page that others on the network can open, or that reports its use to another company."""
    config = tomllib.loads((paths.ROOT / ".streamlit/config.toml").read_text(encoding="utf-8"))
    assert config["server"]["address"] == "127.0.0.1" and config["browser"]["gatherUsageStats"] is False
    assert config["server"]["maxUploadSize"] > 50, "Folio itself must refuse and record a file over 50 MB"
    assert config["client"]["showErrorDetails"] == "none", "a code trace could show filing text"
    assert "--server.address=127.0.0.1" in run_process.PAGE


def test_the_page_refuses_to_show_anything_when_it_is_open_to_the_network(page, monkeypatch):
    """Catches a page started in another way, without Folio's settings."""
    from conftest import shown
    import streamlit
    real = streamlit.get_option
    monkeypatch.setattr(streamlit, "get_option", lambda key: "0.0.0.0" if key == "server.address" else real(key))
    at = page.show()
    assert "folio page" in shown(at) and not at.get("segmented_control")


def test_folio_page_starts_the_page_from_the_project_folder(desk, capfd, monkeypatch):
    """Catches a start from another folder, where the settings of the page would not be read."""
    asked = {}

    class Done:
        """Stand in for the finished page."""
        returncode = 0

    def started(command, **given):
        """Remember what would be started."""
        asked.update(given, command=command)
        return Done()
    monkeypatch.setattr(run_process.subprocess, "run", started)
    cli.main(["page"])
    assert asked["command"] == run_process.PAGE and asked["cwd"] == paths.ROOT
    assert "http://127.0.0.1:8501" in capfd.readouterr().out


def test_a_page_that_cannot_start_says_what_to_do(desk, capfd, monkeypatch):
    """Catches a window that closes without a word, for example because the page is already open."""
    monkeypatch.setattr(run_process.subprocess, "run", lambda *_, **__: type("Done", (), {"returncode": 1}))
    with pytest.raises(SystemExit):
        cli.main(["page"])
    assert "Next:" in capfd.readouterr().out
