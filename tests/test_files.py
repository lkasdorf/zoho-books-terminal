"""Choosing a file and taking one from the clipboard, first without a screen and then in the forms."""

import base64
import os
import subprocess
from dataclasses import replace
from pathlib import Path

import pytest
from textual.widgets import Input, Label, OptionList

from test_bank import WAYS, from_line
from test_forms import CASES, fixed_day, plan  # noqa: F401, the day of the invented books
from test_i18n import english, left_over  # noqa: F401
from test_ui import Driver, fill_bill, ui, writing  # noqa: F401
from zohoterm import clipboard, files
from zohoterm.api import Upload
from zohoterm.forms import FORMS, build, load
from zohoterm.modules import MODULES
from zohoterm.ui.booking import FormScreen, PreviewScreen
from zohoterm.ui.dialogs import FileDialog, ReceiptDialog
from zohoterm.ui.lists import ReceiptScreen
from zohoterm.values import WINDOWS, InputError
from zohoterm.writes import BOOKED, GateError

run_for_real = clipboard._run  # conftest.py closes it for every test
PNG = b"\x89PNG\r\n\x1a\n picture"


@pytest.fixture
def downloads(tmp_path, monkeypatch) -> Path:
    """A home folder with downloads: two folders and three files, the youngest is neu.pdf."""
    home = tmp_path / "person"
    folder = home / "Downloads"
    (folder / "Quittungen").mkdir(parents=True)
    (folder / "archiv").mkdir()
    for age, name in enumerate(("neu.pdf", "[alt] Rechnung.pdf", "ganz alt.png")):
        (folder / name).write_bytes(b"%PDF-1.4 " + name.encode())
        os.utime(folder / name, (1_780_000_000 - age * 86400,) * 2)
    (folder / "Quittungen" / "maut.jpg").write_bytes(b"jpg")
    (folder / ".versteckt").write_bytes(b"x")
    monkeypatch.setattr(files.Path, "home", lambda: home)
    monkeypatch.setattr(files, "in_wsl", lambda: False)
    return folder


def answer(monkeypatch, *found: tuple[str, bytes], wsl: bool = False):
    """What the PowerShell of Windows says is in the clipboard."""
    asked = []

    def run(*command):
        asked.append(command)
        if command[0] == "wslpath":
            return b"/home/person/beleg.pdf\n" if "wsl.localhost" in command[2] else b""
        return b"\r\n".join(kind.encode() + base64.b64encode(data) for kind, data in found) + b"\r\n"

    monkeypatch.setattr(clipboard, "_run", run)
    monkeypatch.setattr(clipboard, "WINDOWS", not wsl)
    monkeypatch.setattr(clipboard, "in_wsl", lambda: wsl)
    return asked


# --- folders ---


def test_folders_come_first_then_the_newest_file(downloads):
    if not WINDOWS:
        (downloads / "kaputt").symlink_to(downloads / "fehlt")
    names = [found.path.name for found in files.listing(downloads)]
    assert names == ["archiv", "Quittungen", "neu.pdf", "[alt] Rechnung.pdf", "ganz alt.png"]
    with pytest.raises(InputError, match="nicht lesbar"):
        files.listing(downloads / "fehlt")


def test_it_starts_where_the_last_file_came_from(downloads):
    assert files.start_folder() == downloads
    files.remember(downloads / "Quittungen")
    assert files.start_folder() == downloads / "Quittungen"
    (downloads / "Quittungen" / "maut.jpg").unlink()
    (downloads / "Quittungen").rmdir()
    assert files.start_folder() == downloads


def test_wsl_starts_with_the_downloads_of_windows(monkeypatch):
    monkeypatch.setattr(files, "in_wsl", lambda: True)
    monkeypatch.setenv("PATH", "/usr/bin:/mnt/c/Windows:/mnt/c/Users/Erika M/AppData/Local/Microsoft/WindowsApps")
    assert files.home() == Path("/mnt/c/Users/Erika M")
    monkeypatch.setenv("PATH", "/usr/bin:/mnt/c/Windows")
    assert files.home() == Path.home()


def test_above_a_drive_are_all_drives(monkeypatch, tmp_path):
    top = Path(tmp_path.anchor)
    assert files.above(tmp_path) == tmp_path.parent
    monkeypatch.setattr(files, "WINDOWS", False)
    assert files.above(top) == top
    monkeypatch.setattr(files, "WINDOWS", True)
    assert files.above(top) is None and files.above(None) is None
    monkeypatch.setattr(files.os, "listdrives", lambda: ["C:\\", "D:\\"], raising=False)
    assert [str(found.path) for found in files.listing(None)] == ["C:\\", "D:\\"]


# --- the clipboard ---


def test_a_picture_is_saved_and_never_replaces_another(monkeypatch, tmp_path):
    asked = answer(monkeypatch, ("P", PNG))
    first, second = clipboard.take(tmp_path / "neu"), clipboard.take(tmp_path / "neu")
    assert first != second and first.suffix == second.suffix == ".png" and first.name.startswith("Beleg_")
    assert first.read_bytes() == second.read_bytes() == PNG
    assert asked[0][-1] == clipboard.SCRIPT and '"' not in clipboard.SCRIPT and "\n" not in clipboard.SCRIPT


def test_a_copied_file_stays_where_it_is(monkeypatch, tmp_path):
    file = tmp_path / "Gebühr März.pdf"
    file.write_bytes(b"%PDF")
    answer(monkeypatch, ("F", str(file).encode()))
    assert clipboard.take(tmp_path / "neu") == file and not (tmp_path / "neu").exists()


@pytest.mark.parametrize(
    ("found", "message"),
    [
        ([("N", b"")], "weder ein Bild noch eine Datei"),
        ([("F", b"a.pdf"), ("F", b"b.pdf")], "2 Dateien"),
        ([("F", b"C:\\gibt es nicht.pdf")], "Keine lesbare Datei"),
        ([("E", "Zugriff verweigert, später".encode())], "Zugriff verweigert, später"),
        ([], "lässt sich nicht lesen: PowerShell"),
    ],
)
def test_what_cannot_be_taken_is_said(monkeypatch, tmp_path, found, message):
    answer(monkeypatch, *found)
    if not found:
        monkeypatch.setattr(clipboard, "_run", lambda *command: b"")
    with pytest.raises(InputError, match=message):
        clipboard.take(tmp_path / "neu")
    assert not (tmp_path / "neu").exists()


@pytest.mark.skipif(WINDOWS, reason="paths of Linux")
def test_wsl_turns_the_path_of_windows_around(monkeypatch, tmp_path):
    answer(monkeypatch, wsl=True)
    assert str(clipboard._here(r"\\wsl.localhost\Ubuntu\home\person\beleg.pdf")) == "/home/person/beleg.pdf"
    assert str(clipboard._here(r"C:\Users\Erika\beleg.pdf")) == "/mnt/c/Users/Erika/beleg.pdf"  # without wslpath


@pytest.mark.parametrize("tool", ["wl-paste", "xclip"])
def test_linux_asks_its_own_tools(monkeypatch, tmp_path, tool):
    file, there = tmp_path / "Beleg 1.pdf", {"image/png": PNG}
    file.write_bytes(b"%PDF")

    def run(*command):
        if command[-1] in ("--list-types", "TARGETS"):
            return "\n".join(there).encode()
        return there[command[-1]]

    monkeypatch.setattr(clipboard, "WINDOWS", False)
    monkeypatch.setattr(clipboard, "in_wsl", lambda: False)
    monkeypatch.setattr(clipboard, "_run", run)
    monkeypatch.setattr(clipboard.shutil, "which", lambda name: name if name == tool else None)
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    monkeypatch.setenv("DISPLAY", ":0")
    assert clipboard.take(tmp_path / "neu").read_bytes() == PNG
    if not WINDOWS:
        there["text/uri-list"] = f"# copied\r\n{file.as_uri()}\r\n".encode()
        assert clipboard.take(tmp_path / "neu") == file
    there.clear()
    with pytest.raises(InputError, match="weder"):
        clipboard.take(tmp_path / "neu")
    monkeypatch.setattr(clipboard.shutil, "which", lambda name: None)
    with pytest.raises(InputError, match="wl-clipboard"):
        clipboard.take(tmp_path / "neu")


def test_a_program_that_does_not_run_is_an_error_to_show(tmp_path):
    with pytest.raises(InputError, match="lässt sich nicht lesen"):
        run_for_real(str(tmp_path / "gibt-es-nicht"))


@pytest.mark.skipif(not (WINDOWS and os.environ.get("GITHUB_ACTIONS")), reason="overwrites the real clipboard")
def test_the_real_clipboard_of_windows(monkeypatch, tmp_path):
    def put(command):
        load = "Add-Type -AssemblyName System.Windows.Forms, System.Drawing; $c = [System.Windows.Forms.Clipboard]; "
        subprocess.run(
            [clipboard._powershell(), "-NoProfile", "-Sta", "-Command", load + command], check=True, timeout=60
        )

    monkeypatch.setattr(clipboard, "_run", run_for_real)
    put("$c::SetImage((New-Object System.Drawing.Bitmap 30, 20))")
    picture = clipboard.take(tmp_path / "neu").read_bytes()
    assert picture.startswith(b"\x89PNG") and picture[16:24] == bytes([0, 0, 0, 30, 0, 0, 0, 20])

    file = tmp_path / "Gebühr März 'neu'.pdf"
    file.write_bytes(b"%PDF")
    put(f"Set-Clipboard -LiteralPath (Get-ChildItem -LiteralPath '{tmp_path}' -Filter *.pdf).FullName")
    assert clipboard.take(tmp_path / "neu") == file

    put("$c::SetText('nur Text')")
    with pytest.raises(InputError, match="weder"):
        clipboard.take(tmp_path / "neu")


# --- in the forms ---


@pytest.mark.parametrize("key", ["invoice", "expense", "ze_expense"])
def test_a_receipt_goes_with_every_form_that_has_the_field(writer, zoho, tmp_path, key):
    file = tmp_path / "beleg.pdf"
    file.write_bytes(b"%PDF-1.4")
    values, lines = CASES[key]
    made = plan(writer, key, {**values, "receipt": str(file)}, lines)
    assert "beleg.pdf" in made.preview[-1][1] and "receipt" not in made.request.body
    gate = writer.gate
    booked = gate.execute(made, gate.review(made), "muster")
    assert booked.status == BOOKED and not booked.differences
    done = booked.receipt
    assert done.status == BOOKED and not done.differences and len(zoho.writes()) == 2
    assert [d["file_name"] for d in booked.record["documents"]] == ["beleg.pdf"]
    # each has its own entry in the log, and the booking is known there also without its receipt
    assert len({booked.number, done.number}) == len(gate.log.bookings()) == 2
    assert gate.review(plan(writer, key, values, lines)).earlier


def test_the_confirmation_is_for_this_very_file(writer, zoho, tmp_path):
    file = tmp_path / "beleg.pdf"
    made = []
    for content in (b"%PDF-1.4", b"%PDF-1.5"):
        file.write_bytes(content)
        made.append(plan(writer, "expense", {**CASES["expense"][0], "receipt": str(file)}, CASES["expense"][1]))
    first, other = made
    with pytest.raises(GateError, match="seit der Vorschau"):
        writer.gate.execute(other, writer.gate.review(first), "muster")
    assert zoho.writes() == []


@pytest.mark.parametrize("why", ["another file", "another record", "a warning", "it differs"])
def test_only_what_was_shown_goes_without_a_word_of_its_own(writer, zoho, tmp_path, why):
    file = tmp_path / "beleg.pdf"
    file.write_bytes(b"%PDF-1.4")
    made = plan(writer, "expense", {**CASES["expense"][0], "receipt": str(file)}, CASES["expense"][1])

    def step(record):
        usual = made.receipt.plan(record)
        return {
            "another file": replace(usual, request=replace(usual.request, upload=Upload("receipt", "x.pdf", b"x"))),
            "another record": replace(usual, record_id="4711"),
            "a warning": replace(usual, notes=("Der vorhandene Beleg wird ersetzt",)),
        }.get(why, usual)

    odd = replace(made, receipt=replace(made.receipt, plan=step))
    if why == "it differs":
        odd = replace(odd, expect={**odd.expect, "reference_number": "anders"})
    booked = writer.gate.execute(odd, writer.gate.review(odd), "muster")
    assert booked.status == BOOKED and booked.receipt is None and len(zoho.writes()) == 1


def test_a_change_says_before_that_the_receipt_is_replaced(writer, tmp_path):
    for name in ("alt.pdf", "neu.pdf"):
        (tmp_path / name).write_bytes(name.encode())
    values, lines = CASES["expense"]
    made = plan(writer, "expense", {**values, "receipt": str(tmp_path / "alt.pdf")}, lines)
    old = writer.gate.execute(made, writer.gate.review(made), "muster").record
    values, lines = load(FORMS["expense"], old, writer.masters)
    values |= {"reference_number": "NEU", "receipt": str(tmp_path / "neu.pdf")}
    change = build(FORMS["expense"], values, lines, writer.masters, writer.company, old)
    assert any("alt.pdf" in note for note in change.notes)
    done = writer.gate.execute(change, writer.gate.review(change), "muster")
    assert done.receipt.status == BOOKED and [d["file_name"] for d in done.record["documents"]] == ["neu.pdf"]


def test_a_receipt_goes_with_a_booking_from_a_line_of_the_bank(writer, zoho, tmp_path):
    file = tmp_path / "beleg.pdf"
    file.write_bytes(b"%PDF-1.4")
    made = from_line(writer, "9007", WAYS["expense"], {"receipt": str(file)}, [{"account": "2090"}])
    booked = writer.gate.execute(made, writer.gate.review(made), "muster")
    done = booked.receipt
    assert booked.status == done.status == BOOKED and not done.differences
    assert [d["file_name"] for d in booked.record["documents"]] == ["beleg.pdf"]


def places(ui) -> list[str]:  # noqa: F811
    return [Path(choice.id).name or choice.id for choice in ui.screen.shown]


def lit(ui) -> str:  # noqa: F811
    return places(ui)[ui.screen.query_one("#choices", OptionList).highlighted]


async def test_f4_chooses_a_file_for_the_field(writing, zoho, downloads):  # noqa: F811
    ui = writing  # noqa: F811
    await fill_bill(ui)
    field = ui.screen.query_one("#f-receipt", Input)
    field.focus()
    await ui.keys("f4")
    assert isinstance(ui.screen, FileDialog) and str(downloads) in str(ui.screen.query_one(Label).content)
    assert places(ui) == ["..", "archiv", "Quittungen", "neu.pdf", "[alt] Rechnung.pdf", "ganz alt.png"]
    assert lit(ui) == "neu.pdf"
    await ui.type("rechnung")
    assert lit(ui) == "[alt] Rechnung.pdf" and len(places(ui)) == 1
    await ui.keys(*["backspace"] * 8)
    assert ui.screen.folder == downloads and len(places(ui)) == 6  # it took away letters, nothing more
    await ui.keys("up", "enter")
    assert ui.screen.folder == downloads / "Quittungen" and lit(ui) == "maut.jpg"
    await ui.keys("backspace")
    assert ui.screen.folder == downloads
    await ui.type("Quittungen/maut", "enter")
    assert "nicht gefunden" in ui.shown(".hint")
    ui.screen.query_one("#needle", Input).value = f'"{downloads / "Quittungen"}"'
    await ui.keys("enter", "enter")
    assert isinstance(ui.screen, FormScreen) and field.value == str(downloads / "Quittungen" / "maut.jpg")

    await ui.keys("f4")
    assert ui.screen.folder == downloads / "Quittungen"
    await ui.keys("f12")
    assert isinstance(ui.screen, FormScreen) and field.value.endswith("maut.jpg")
    await ui.keys("f2")
    assert "maut.jpg" in ui.shown("#fields-view")
    await ui.type("muster", "enter")
    assert "GEBUCHT" in ui.shown("#warnings") and len(zoho.writes()) == 2


async def test_f10_takes_a_picture_into_the_form(writing, zoho, monkeypatch, tmp_path):  # noqa: F811
    ui = writing  # noqa: F811
    await fill_bill(ui)
    answer(monkeypatch, ("N", b""))
    await ui.keys("f10")
    assert "weder ein Bild" in ui.message() and ui.screen.query_one("#f-receipt", Input).value == ""
    answer(monkeypatch, ("P", PNG))
    await ui.keys("f10")
    (saved,) = (tmp_path / "demo" / "export").iterdir()
    assert ui.screen.query_one("#f-receipt", Input).value == str(saved) and saved.name in ui.message()
    await ui.keys("f2")
    assert saved.name in ui.shown("#fields-view")


async def test_f10_twice_attaches_a_picture_after_booking(writing, zoho, monkeypatch):  # noqa: F811
    ui = writing  # noqa: F811
    answer(monkeypatch, ("P", PNG))
    await ui.go("2.2")
    await ui.keys("f10")
    assert isinstance(ui.screen, ReceiptScreen)
    await ui.keys("f6")
    assert isinstance(ui.screen, ReceiptDialog)
    await ui.keys("f10")
    assert isinstance(ui.screen, PreviewScreen) and ".png" in ui.shown("#fields-view")
    await ui.type("muster", "enter")
    assert "GEBUCHT" in ui.shown("#warnings") and zoho.writes()[0].path.endswith("/receipt")
    await ui.keys("f12")
    assert "1 Beleg" in ui.message()


async def test_the_list_of_files_closes_the_question_for_a_path(writing, zoho, downloads, monkeypatch):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("2.1")
    await ui.keys("f10", "f6", "f4")
    assert isinstance(ui.screen, FileDialog)
    await ui.keys("f12")
    assert isinstance(ui.screen, ReceiptDialog)
    answer(monkeypatch, ("N", b""))
    await ui.keys("f10")
    assert isinstance(ui.screen, ReceiptDialog) and "weder ein Bild" in ui.shown(".hint")
    await ui.keys("f4", "enter")
    assert isinstance(ui.screen, PreviewScreen) and "neu.pdf" in ui.shown("#fields-view")


async def test_a_form_without_a_receipt_has_no_key_for_it(ui):  # noqa: F811
    await ui.go("2.4+")
    assert "f10" not in ui.screen.active_bindings
    await ui.keys("f12")
    await ui.go("2.2+")
    assert "f10" in ui.screen.active_bindings


async def test_both_boxes_in_english(english, downloads):  # noqa: F811
    ui = english  # noqa: F811
    await ui.go("2.1")
    await ui.keys("f10", "f6")
    assert isinstance(ui.screen, ReceiptDialog) and left_over(ui.screen) == []
    await ui.keys("f4")
    assert isinstance(ui.screen, FileDialog) and left_over(ui.screen) == []
    assert "Folder" in ui.screen.shown[1].label


def test_modules_with_the_field_take_files():
    from zohoterm.forms import FORMS, RECEIPT

    with_field = {form.module for form in FORMS.values() if RECEIPT in form.fields}
    assert with_field == {
        "bills",
        "expenses",
        "invoices",
        "purchaseorders",
        "salesorders",
        "ze_advances",
        "ze_expenses",
    }
    assert all(MODULES[name].attachment for name in with_field)
