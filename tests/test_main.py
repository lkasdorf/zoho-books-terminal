import os
import tomllib
from pathlib import Path

import pytest

from zohoterm import __main__ as cli
from zohoterm import __version__
from zohoterm.config import load_settings


@pytest.fixture
def keyboard(monkeypatch):
    """Answers for input(), on something that looks like a console."""

    def answer(text):
        monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: True, raising=False)
        monkeypatch.setattr("builtins.input", lambda prompt: text)

    return answer


def test_everything_is_locked_at_first(companies, capsys):
    assert cli.main(["freigabe"]) == 0
    assert capsys.readouterr().out.count("gesperrt") == 2


def test_release_needs_the_word(companies, keyboard):
    keyboard("ja")
    assert cli.main(["freigabe", "muster", "lesen"]) == 1
    assert load_settings().level("muster") == "gesperrt"
    keyboard("muster")
    assert cli.main(["freigabe", "muster", "schreiben"]) == 0
    assert (load_settings().level("muster"), load_settings().level("beispiel")) == ("schreiben", "gesperrt")
    assert cli.main(["freigabe", "muster", "gesperrt"]) == 0
    assert load_settings().level("muster") == "gesperrt"


def test_release_only_by_hand(companies, monkeypatch):
    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: False, raising=False)
    assert cli.main(["freigabe", "beispiel", "lesen"]) == 2
    assert load_settings().level("beispiel") == "gesperrt"


@pytest.mark.parametrize(
    "args", [["freigabe", "muster"], ["einrichten", "a", "b"], ["muster", "x"], ["a", "b", "c", "d"]]
)
def test_wrong_number_of_words(companies, args):
    with pytest.raises(SystemExit):
        cli.main(args)


@pytest.mark.parametrize("args", [["freigabe", "odoo", "lesen"], ["freigabe", "beispiel", "alles"], ["odoo"]])
def test_unknown_words(companies, capsys, args):
    assert cli.main(args) == 2 and capsys.readouterr().err


@pytest.mark.parametrize(
    "window, before, after", [("x", None, "truecolor"), (None, None, None), ("x", "24bit", "24bit")]
)
def test_windows_terminal_gets_all_colours_inside_wsl(monkeypatch, window, before, after):
    for name, value in (("WT_SESSION", window), ("COLORTERM", before)):
        monkeypatch.setenv(name, value or "")
        if value is None:
            monkeypatch.delenv(name)
    monkeypatch.setattr("zohoterm.ui.app.ZohoTerminal.run", lambda self: None)
    assert cli.main([]) == 0
    assert os.environ.get("COLORTERM") == after


def test_broken_settings_are_explained(tmp_path, capsys):
    folder = tmp_path / "home"
    folder.mkdir()
    from zohoterm.config import settings_file

    settings_file().parent.mkdir(parents=True, exist_ok=True)
    settings_file().write_text("[zugriff\nkaputt", encoding="utf-8")
    assert cli.main([]) == 2 and capsys.readouterr().err


def test_set_up_from_the_template(capsys):
    template = Path(__file__).parent.parent / "firmen.beispiel.toml"
    assert cli.main(["freigabe"]) == 0 and "No company set up yet" in capsys.readouterr().out  # nobody chose German
    assert cli.main(["einrichten", str(template)]) == 0
    assert "Muster GmbH" in capsys.readouterr().out
    assert load_settings().level("muster") == "gesperrt"
    assert cli.main(["einrichten", "gibt-es-nicht.toml"]) == 2


def test_one_version_everywhere():
    root = Path(__file__).parents[1]
    assert tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"] == __version__
    changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    assert f"\n## [{__version__}] - " in changelog
    for name in ("README.md", "README.de.md"):
        assert f"/archive/refs/tags/v{__version__}.zip" in (root / name).read_text(encoding="utf-8")
