"""The settings screen (8.8), the folder for receipts and the choice of a folder."""

import pytest
from textual.widgets import Input, Label

from test_files import downloads, lit, places  # noqa: F401
from test_i18n import english, left_over  # noqa: F401
from test_ui import Driver, ui, writing  # noqa: F401
from test_writes import bill
from zohoterm import files, i18n
from zohoterm.config import (
    OVERVIEW,
    ConfigError,
    Settings,
    load_settings,
    save_export,
    save_receipts,
    save_settings,
    set_up,
    settings_file,
)
from zohoterm.modules import MODULES
from zohoterm.ui import settings as screen
from zohoterm.ui.app import MenuScreen, ZohoTerminal
from zohoterm.ui.booking import PreviewScreen
from zohoterm.ui.dialogs import FileDialog, FolderDialog, MenuDialog, ReceiptDialog, TextDialog
from zohoterm.ui.settings import SettingsScreen


def values(ui) -> dict[str, str]:  # noqa: F811
    """What stands beside each setting."""
    return {row[1]: row[2] for row in ui.rows()}


# --- the settings file ---


def test_the_folders_are_kept_and_nothing_else_changes(companies):
    save_settings(Settings({"muster": "lesen"}, companies=companies, language="de"))
    before = load_settings()
    save_receipts("C:\\Belege")
    save_receipts('/srv/"neu"', "beispiel")
    save_export("/srv/export")
    after = load_settings()
    assert (after.receipts("muster"), after.receipts("beispiel")) == ("C:\\Belege", '/srv/"neu"')
    assert after.export_dir == "/srv/export"
    for folder in (lambda: save_receipts(""), lambda: save_receipts("", "beispiel"), lambda: save_export("")):
        folder()
    assert load_settings() == before and "belegordner" not in settings_file().read_text(encoding="utf-8")


def test_a_folder_of_an_unknown_company_is_explained(companies):
    path = settings_file()
    text = path.read_text(encoding="utf-8")
    path.write_text(text + '\n[belegordner]\nmustre = "/srv"\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="mustre"):
        load_settings()
    path.write_text('belegordner = "/srv"\n' + text, encoding="utf-8")
    with pytest.raises(ConfigError, match="kein Abschnitt"):
        load_settings()


def test_a_file_with_companies_keeps_the_folders_it_does_not_name(companies, tmp_path):
    save_receipts("/srv/alle")
    save_receipts("/srv/beispiel", "beispiel")
    source = tmp_path / "firmen.toml"
    text = settings_file().read_text(encoding="utf-8").replace("/srv/alle", "")
    source.write_text(text.replace("[belegordner]\nbeispiel", "[belegordner]\nmuster"), "utf-8")
    merged, _ = set_up(source)
    assert merged.receipt_dir == "/srv/alle"
    assert merged.receipt_dirs == {"beispiel": "/srv/beispiel", "muster": "/srv/beispiel"}


def test_the_chosen_folder_comes_before_the_last_one(downloads):  # noqa: F811
    files.remember(downloads / "archiv")
    assert files.start_folder(str(downloads / "Quittungen")) == downloads / "Quittungen"
    assert files.start_folder(str(downloads / "fehlt")) == files.start_folder() == downloads / "archiv"


# --- the screen ---


@pytest.fixture
async def real(world, companies, monkeypatch):
    """The settings of a company that is not the demo, still against the rebuilt Zoho."""
    app = ZohoTerminal(load_settings(), world, "muster")
    world.settings = app.settings
    opened = world.open

    def without_demo(*args):
        session = opened(*args)
        session.demo = False
        return session

    monkeypatch.setattr(world, "open", without_demo)
    async with app.run_test(size=(140, 40)) as pilot:
        driver = Driver(pilot)
        await driver.settle()
        await driver.go("8.8")
        assert isinstance(driver.screen, SettingsScreen)
        yield driver


async def test_a_folder_for_all_and_one_for_a_company(real, downloads):  # noqa: F811
    ui = real  # noqa: F811
    assert list(values(ui).values())[:3] == ["zuletzt benutzter Ordner", "wie für alle Firmen", "wie für alle Firmen"]
    await ui.keys("enter")
    assert isinstance(ui.screen, FolderDialog) and str(downloads) in str(ui.screen.query_one(Label).content)
    assert places(ui) == ["..", "archiv", "Quittungen"]  # no files, they cannot be chosen
    await ui.keys("f2")
    assert values(ui)["Ordner für Belege"] == str(downloads) == load_settings().receipt_dir
    assert str(settings_file()) in ui.message()
    await ui.keys("3")
    assert ui.screen.folder == downloads
    await ui.type("quitt", "enter", "f2")
    chosen = str(downloads / "Quittungen")
    assert ui.rows()[2][2] == chosen == load_settings().receipts("beispiel")
    assert load_settings().receipts("muster") == str(downloads) == ui.app.session.receipts
    await ui.keys("delete")
    assert ui.rows()[2][2] == "wie für alle Firmen" and not load_settings().receipt_dirs


async def test_f2_takes_a_folder_only_if_it_is_clear_which(real, downloads):  # noqa: F811
    ui = real  # noqa: F811
    await ui.keys("1")
    await ui.type("quitt", "f2")
    assert isinstance(ui.screen, FolderDialog) and "Erst mit Enter" in ui.shown(".hint")
    needle = ui.screen.query_one("#needle", Input)
    for wrong in (downloads / "fehlt", downloads / "neu.pdf"):
        for press in ("f2", "enter"):
            needle.value = str(wrong)
            await ui.keys(press)
            assert isinstance(ui.screen, FolderDialog) and "Ordner nicht gefunden" in ui.shown(".hint")
    needle.value = f'"{downloads / "archiv"}"'
    await ui.keys("f2")
    assert load_settings().receipt_dir == str(downloads / "archiv")
    await ui.keys("1", "f12")
    assert load_settings().receipt_dir == str(downloads / "archiv")


async def test_exports_go_to_the_chosen_folder(real, downloads):  # noqa: F811
    ui = real  # noqa: F811
    await ui.keys("4")
    await ui.type("archiv", "enter", "f2")
    assert values(ui)["Ordner für Exporte"] == load_settings().export_dir == str(downloads / "archiv")
    await ui.keys("f12")
    await ui.go("2.4")
    await ui.keys("ctrl+e", "2")
    assert len(list((downloads / "archiv").glob("*.csv"))) == 1
    await ui.keys("f3")
    await ui.go("8.8")
    await ui.keys("down", "down", "down", "delete")
    assert values(ui)["Ordner für Exporte"].startswith("Standard: ") and load_settings().export_dir == ""


async def test_language_and_view(real):
    ui = real  # noqa: F811
    await ui.keys("5")
    assert isinstance(ui.screen, MenuDialog)
    await ui.keys("1")
    assert i18n.language() == load_settings().language == "en" and "Settings" in ui.top()
    assert values(ui)["Language"] == "English" and left_over(ui.screen) == []
    await ui.keys("6", "2")
    assert values(ui)["View of the main menu"] == "Overview with large figures" and load_settings().view == OVERVIEW
    assert "larger window" in ui.message()
    await ui.keys("delete")
    assert "Nothing to take back" in ui.message()
    await ui.keys("f12")
    assert isinstance(ui.screen, MenuScreen) and "Main menu" in ui.top()


async def test_the_view_changes_in_a_large_window(world, companies):
    async with ZohoTerminal(Settings(), world, "muster").run_test(size=(290, 84)) as pilot:
        ui = Driver(pilot)  # noqa: F811
        await ui.settle()
        menu = ui.screen
        await ui.go("8.8")
        await ui.keys("6", "2")
        assert menu.layout_.view == OVERVIEW == load_settings().view and ui.message() == ""


async def test_a_choice_that_cannot_be_saved_still_counts(real, downloads, monkeypatch):  # noqa: F811
    ui = real  # noqa: F811

    def broken(*_):
        raise OSError("voll")

    monkeypatch.setattr(screen, "save_receipts", broken)
    await ui.keys("1", "f2")
    assert "nur für diesen Lauf" in ui.message() and ui.app.session.receipts == str(downloads)


async def test_a_word_of_ones_own_confirms_bookings(real):
    ui = real  # noqa: F811
    title = next(name for name in values(ui) if name.startswith("Bestätigungswort: Muster"))
    assert values(ui)[title] == "Standard: MUSTER"
    await ui.keys("7")
    for wrong in ("g", "los jetzt", "grün"):
        ui.screen.query_one(Input).value = wrong
        await ui.keys("enter")
        assert isinstance(ui.screen, TextDialog) and "Nur 2 bis 20" in ui.shown(".hint")
    ui.screen.query_one(Input).value = ""
    await ui.type("go", "enter")
    assert values(ui)[title] == "GO" and load_settings().words == {"muster": "GO"} and "Gespeichert" in ui.message()

    session = ui.app.session
    await ui.keys("f12")
    await ui.go("8.2")
    ui.app.push_screen(PreviewScreen(bill(session), MODULES["bills"]))
    await ui.settle()
    asks = str(ui.screen.query_one("#ask", Label).content)
    assert asks.startswith(f"{session.company.name}: ") and "GO" in asks and "MUSTER" not in asks
    await ui.type("muster", "enter")
    assert "GO" in ui.message() and ui.screen.outcome is None
    ui.screen.query_one("#word", Input).value = ""
    await ui.type("go", "enter")
    assert ui.screen.outcome.status == "gebucht"


async def test_the_same_word_for_two_companies_is_pointed_out(real):
    ui = real  # noqa: F811
    await ui.keys("7")
    await ui.type("go", "enter")
    assert "gilt auch" not in ui.message()
    await ui.keys("8")
    await ui.type("go", "enter")
    assert "GO gilt auch für Muster" in ui.message() and load_settings().words == {"muster": "GO", "beispiel": "GO"}
    await ui.keys("delete")
    assert load_settings().words == {"muster": "GO"} and "gilt auch" not in ui.message()
    await ui.keys("7")
    ui.screen.query_one(Input).value = ""
    await ui.keys("enter")
    assert load_settings().words == {} and ui.rows()[6][2] == "Standard: MUSTER"


async def test_the_demo_saves_no_folder(ui, downloads, companies):  # noqa: F811
    await ui.go("8.8")
    await ui.keys("1", "f2")
    assert "nur für diese Vorführung" in ui.message() and load_settings().receipt_dir == ""
    await ui.keys("f12", "f12", "2")  # the other company still has it
    assert ui.app.session.company.key == "beispiel" and ui.app.session.receipts == str(downloads)


# --- where the list of files starts ---


async def test_the_list_of_files_always_starts_in_the_chosen_folder(writing, downloads):  # noqa: F811
    ui = writing  # noqa: F811
    ui.app.session.settings.set_receipts(str(downloads / "Quittungen"), "muster")
    files.remember(downloads)
    await ui.go("2.1+")
    ui.screen.query_one("#f-receipt", Input).focus()
    await ui.keys("f4")
    assert isinstance(ui.screen, FileDialog) and ui.screen.folder == downloads / "Quittungen" and lit(ui) == "maut.jpg"
    await ui.keys("f12", "f12")
    await ui.go("2.1")
    await ui.keys("f10", "f6")
    assert isinstance(ui.screen, ReceiptDialog)
    await ui.keys("f4")
    assert ui.screen.folder == downloads / "Quittungen"


async def test_a_chosen_folder_that_is_gone_is_named(writing, downloads):  # noqa: F811
    ui = writing  # noqa: F811
    ui.app.session.settings.set_receipts(str(downloads / "weg"))
    await ui.go("2.1")
    await ui.keys("f10", "f6", "f4")
    assert ui.screen.folder == downloads and "weg" in ui.shown(".hint") and "nicht gefunden" in ui.shown(".hint")
    await ui.keys("backspace")
    assert "weg" not in ui.shown(".hint")


async def test_the_screen_and_the_folders_in_english(english, downloads):  # noqa: F811
    ui = english  # noqa: F811
    await ui.go("8.8")
    assert left_over(ui.screen) == []
    for _ in ui.rows():
        await ui.keys("down")
        assert left_over(ui.screen) == []
    await ui.keys("1")
    assert isinstance(ui.screen, FolderDialog) and left_over(ui.screen) == []
