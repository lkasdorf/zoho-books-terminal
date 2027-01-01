"""No test reaches further than this machine, and none sees the real cache, settings, clipboard or books."""

import socket
from datetime import date

import keyring
import pytest
from keyring.backend import KeyringBackend

from zohoterm import clipboard, values
from zohoterm.config import Company, Settings, save_settings
from zohoterm.demo.server import FakeZoho
from zohoterm.i18n import use
from zohoterm.session import DemoWorld
from zohoterm.ui import app

TODAY = date(2026, 6, 15)
COMPANIES = {
    "muster": Company("muster", "Muster GmbH", "MUSTER", "1111", "EUR", "Tresor A", "Zoho A", ("books", "expense")),
    "beispiel": Company("beispiel", "Beispiel AG", "BEISPIEL", "2222", "USD", "Tresor B", "Zoho B", ("books",)),
}
_connect = socket.socket.connect


class Store(KeyringBackend):
    """The password store of the system, only for one test."""

    priority = 1

    def __init__(self):
        super().__init__()
        self.found, self.broken = {}, False

    def _check(self) -> None:
        if self.broken:
            raise keyring.errors.NoKeyringError("no store here")

    def get_password(self, service, username):
        self._check()
        return self.found.get((service, username))

    def set_password(self, service, username, password):
        self._check()
        self.found[service, username] = password

    def delete_password(self, service, username):
        del self.found[service, username]


def _only_local(self, address):
    if isinstance(address, tuple) and address[0] not in ("127.0.0.1", "::1", "localhost"):
        raise AssertionError(f"Test wollte ins Netz: {address}")
    return _connect(self, address)


def _no_clipboard(*command):
    raise AssertionError(f"Test wollte an die Zwischenablage: {command[0]}")


@pytest.fixture(autouse=True)
def sealed(monkeypatch, tmp_path):
    monkeypatch.setattr(socket.socket, "connect", _only_local)
    monkeypatch.setenv("ZOHOTERM_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("ZOHOTERM_PASS_CLI", str(tmp_path / "kein-pass-cli.exe"))
    monkeypatch.setattr(clipboard, "_run", _no_clipboard)
    keyring.set_keyring(Store())
    use("de")  # most tests read the German texts, test_i18n.py is about the English ones


@pytest.fixture
def store(sealed) -> Store:
    return keyring.get_keyring()


@pytest.fixture
def companies(sealed):
    """Two companies in the settings file of this test, both locked."""
    save_settings(Settings(companies=COMPANIES, language="de"))
    return COMPANIES


@pytest.fixture
def world(tmp_path):
    demo = DemoWorld(FakeZoho(TODAY).start(), tmp_path / "demo")
    yield demo
    demo.close()


@pytest.fixture
def zoho(world):
    return world.server


@pytest.fixture
def june(monkeypatch, zoho):
    """What is typed and the periods of the reports count from the day of the server, in whatever year this runs."""

    class Day(date):
        @classmethod
        def today(cls):
            return cls(TODAY.year, TODAY.month, TODAY.day)

    for module in (values, app):
        monkeypatch.setattr(module, "date", Day)
    return zoho


@pytest.fixture
def muster(world):
    return world.open("muster")


@pytest.fixture
def writer(muster):
    muster.gate.switch_on()
    return muster
