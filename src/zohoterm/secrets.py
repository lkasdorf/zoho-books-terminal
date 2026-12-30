"""Zoho credentials: from the password store of this computer, or from Proton Pass through pass-cli.

The guided setup keeps them in the store of the system (Windows Credential Manager, macOS keychain,
Secret Service on Linux). Where there is none, a file only this user may read takes its place, but
only after the person has agreed. They never go into the settings file, the log or a message.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import threading
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from .config import OWN, Company, settings_file
from .i18n import t

FIELDS = {"client_id": "Client ID", "client_secret": "Secret", "refresh_token": "Refresh Token"}
TIMEOUT = 60
SERVICE = "zoho-terminal"  # the name in the store of the system
_one = threading.Lock()  # two companies may be opened at the same time, pass-cli is asked one after the other


class SecretsError(RuntimeError):
    pass


@dataclass(frozen=True)
class Credentials:
    client_id: str = field(repr=False)
    client_secret: str = field(repr=False)
    refresh_token: str = field(repr=False)


# --- the store of this computer ---


def login_file() -> Path:
    return settings_file().with_name("zugang.json")


def _parse(text: str | None) -> Credentials | None:
    try:
        found = json.loads(text or "")
        values = {key: found[key] for key in FIELDS}
    except (ValueError, KeyError, TypeError):
        return None
    return Credentials(**values) if all(isinstance(v, str) and v for v in values.values()) else None


def _file() -> dict:
    try:
        found = json.loads(login_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def _write_file(entries: dict) -> None:
    path = login_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".zugang_", suffix=".tmp")  # made for this user only
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(entries, handle, indent=1)
    os.replace(tmp, path)


def keep_in_store(key: str, creds: Credentials) -> bool:
    """Put the login of a company into the store of the system. False if this computer has none that works."""
    import keyring
    from keyring.errors import KeyringError

    text = json.dumps({name: getattr(creds, name) for name in FIELDS})
    try:
        keyring.set_password(SERVICE, key, text)
        kept = keyring.get_password(SERVICE, key) == text
    except (KeyringError, OSError, RuntimeError):
        return False
    if kept and key in (entries := _file()):  # an older login must not stay behind in the file
        del entries[key]
        _write_file(entries)
    return kept


def keep_in_file(key: str, creds: Credentials) -> Path:
    _write_file({**_file(), key: json.dumps({name: getattr(creds, name) for name in FIELDS})})
    return login_file()


def _own(company: Company) -> Credentials:
    import keyring
    from keyring.errors import KeyringError

    # the file first: it only has an entry if the store did not work when the login was saved
    found = _parse(_file().get(company.key))
    if not found:
        try:
            found = _parse(keyring.get_password(SERVICE, company.key))
        except (KeyringError, OSError, RuntimeError) as exc:
            raise SecretsError(
                t("Der Passwortspeicher dieses Rechners antwortet nicht: {}", type(exc).__name__)
            ) from exc
    if not found:
        raise SecretsError(
            t("Auf diesem Rechner ist kein Zugang für {} gespeichert: zoho-terminal einrichten", company.name)
        )
    return found


# --- Proton Pass ---


def find_pass_cli() -> str:
    """pass-cli in its usual places (the installer has moved once), then on the PATH."""
    override = os.environ.get("ZOHOTERM_PASS_CLI")
    if override:
        return override
    places = []
    if os.name == "nt":
        local = Path(os.environ.get("LOCALAPPDATA", ""))
        places = [local / "ProtonPassCLI" / "pass-cli.exe", local / "Programs" / "ProtonPass" / "pass-cli.exe"]
    else:
        places = [Path.home() / ".local/bin/pass-cli"]
    for place in places:
        if place.is_file():
            return str(place)
    found = shutil.which("pass-cli")
    if found:
        return found
    raise SecretsError(t("pass-cli nicht gefunden. Gesucht: ") + ", ".join(map(str, places)) + t(" und PATH."))


def _command(exe: str) -> list[str]:
    # the tests put a small Python script in place of pass-cli
    if exe.endswith(".py"):
        import sys

        return [sys.executable, exe]
    return [exe]


def _view(company: Company, *options: str) -> subprocess.CompletedProcess:
    place = ["item", "view", "--vault-name", company.vault, "--item-title", company.item]
    try:
        return subprocess.run(
            [*_command(find_pass_cli()), *place, *options],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=TIMEOUT,
            env=dict(os.environ, PROTON_PASS_AGENT_REASON=f"zoho-terminal: Zoho-Zugang {company.name}"),
            stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise SecretsError(t("pass-cli lässt sich nicht ausführen: {}", type(exc).__name__)) from exc


def _named(node) -> Iterator[tuple[str, str]]:
    """The fields a person has added to an item: {"name": ..., "content": {"Text" or "Hidden": ...}}."""
    if isinstance(node, dict):
        name, content = node.get("name"), node.get("content")
        if isinstance(name, str) and isinstance(content, dict):
            yield from ((name.lower(), v) for k, v in content.items() if k in ("Text", "Hidden") and isinstance(v, str))
    if isinstance(node, (dict, list)):
        for part in node.values() if isinstance(node, dict) else node:
            yield from _named(part)


def _at_once(company: Company) -> dict[str, str]:
    """All fields with one call, each call takes one or two seconds. Empty if pass-cli answers in another way."""
    done = _view(company, "--output", "json")
    try:
        found = list(_named(json.loads(done.stdout))) if done.returncode == 0 else []
    except ValueError:
        return {}
    values = {key: {v.strip() for n, v in found if n == name.lower()} - {""} for key, name in FIELDS.items()}
    return {key: v.pop() for key, v in values.items()} if all(len(v) == 1 for v in values.values()) else {}


def read_credentials(company: Company) -> Credentials:
    if company.login == OWN:
        return _own(company)
    with _one:
        return _read_credentials(company)


def _read_credentials(company: Company) -> Credentials:
    values = _at_once(company)
    for key, name in FIELDS.items():
        if key in values:
            continue
        done = _view(company, "--field", name)
        value = done.stdout.strip()
        if done.returncode != 0 or not value:
            # stdout may hold a secret and stays out of the message
            hint = done.stderr.strip().splitlines()[-1][:200] if done.stderr.strip() else t("leere Antwort")
            raise SecretsError(
                t(
                    "pass-cli konnte '{}' aus '{}' (Tresor '{}') nicht lesen: {}. Angemeldet? Sonst: pass-cli login",
                    name,
                    company.item,
                    company.vault,
                    hint,
                )
            )
        values[key] = value
    return Credentials(**values)
