"""One Zoho access token per machine and login, kept in a locked file.

Other programs of the same user may share the file (setting token.cache): they hand
each other the same token and count their token requests together, because Zoho allows
ten per refresh token in ten minutes. Format, lock and limits are fixed for that reason.

Failures are ordinary exceptions, because a SystemExit would close the interface.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import requests

from .config import ACCOUNTS_DOMAIN
from .i18n import t
from .secrets import Credentials

REUSE_MARGIN = 300  # seconds a cached token must still be valid
BLOCK_SECONDS = 600  # pause after "too many requests"
WINDOW = 600  # Zoho counts over ten minutes
BUDGET = 8  # own requests per window, two stay for the other machine
LOCK_WAIT = 60
HTTP_TIMEOUT = 30


class TokenError(RuntimeError):
    pass


class TokenThrottled(TokenError):
    """The token endpoint must not be asked now."""


def fingerprint(creds: Credentials) -> str:
    return hashlib.sha256(f"{creds.client_id}|{creds.refresh_token}".encode()).hexdigest()[:16]


@contextmanager
def _locked(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(str(path) + ".lock", "a+b")
    deadline = time.time() + LOCK_WAIT
    try:
        if os.name == "nt":
            import msvcrt

            def take():
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)

            def release():
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            def take():
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)

            def release():
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)

        while True:
            try:
                take()
                break
            except OSError as exc:
                if time.time() > deadline:
                    raise TokenError(t("Token-Cache seit {} s gesperrt: {}.lock", LOCK_WAIT, path)) from exc
                time.sleep(0.1)
        try:
            yield
        finally:
            release()
    finally:
        handle.close()


def _read(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("entries"), dict):
            return data
    except (OSError, ValueError):
        pass
    return {"version": 1, "entries": {}}


def _write(path: Path, data: dict) -> None:
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".zoho_token_", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1, sort_keys=True)
    os.replace(tmp, path)


def _clock(ts: float) -> str:
    return time.strftime("%H:%M", time.localtime(ts))


class TokenSource:
    """Hands out the access token for one set of credentials."""

    def __init__(self, creds: Credentials, path: Path, accounts_domain: str = ACCOUNTS_DOMAIN):
        self._creds = creds
        self._url = f"{accounts_domain}/oauth/v2/token"
        self._path = path
        self._fp = fingerprint(creds)
        self._thread_lock = threading.Lock()

    def current(self) -> str:
        """The cached token if it is still good for five minutes, else a new one."""
        return self._hand_out(stale=None)

    def renew(self, stale: str) -> str:
        """A new token after Zoho refused `stale`, unless another process has renewed already."""
        return self._hand_out(stale=stale)

    def _hand_out(self, stale: str | None) -> str:
        with self._thread_lock, _locked(self._path):
            now = time.time()
            data = _read(self._path)
            entry = data["entries"].get(self._fp, {})
            token = entry.get("access_token")
            if token and entry.get("expires_at", 0) - now > REUSE_MARGIN and token != stale:
                return token
            return self._fresh(data, now)

    def _fresh(self, data: dict, now: float) -> str:
        entry = data["entries"].setdefault(self._fp, {})
        if entry.get("blocked_until", 0) > now:
            raise TokenThrottled(
                t(
                    "Zoho hat zu viele Token-Anfragen gemeldet. Es ging keine Anfrage hinaus, wieder ab {}.",
                    _clock(entry["blocked_until"]),
                )
            )
        recent = [t for t in entry.get("requests", []) if now - t < WINDOW]
        if len(recent) >= BUDGET:
            raise TokenThrottled(
                t(
                    "{} Token-Anfragen von diesem Rechner in zehn Minuten. Es ging keine weitere hinaus, wieder ab {}.",
                    len(recent),
                    _clock(min(recent) + WINDOW),
                )
            )
        recent.append(now)
        entry["requests"] = recent
        try:
            status, body = self._post()
        except requests.RequestException as exc:
            _write(self._path, data)
            raise TokenError(t("Zoho-Anmeldung nicht erreichbar: {}", type(exc).__name__)) from exc
        if body.get("access_token"):
            entry.update(
                access_token=body["access_token"],
                obtained_at=now,
                expires_at=now + int(body.get("expires_in", 3600)),
                blocked_until=0,
            )
            _write(self._path, data)
            return body["access_token"]
        text = f"{body.get('error', '')} {body.get('error_description', '')}".strip()
        if status == 400 and ("too many requests" in text.lower() or "access denied" in text.lower()):
            entry["blocked_until"] = now + BLOCK_SECONDS
            _write(self._path, data)
            raise TokenThrottled(
                t("Zoho lehnt die Token-Anfrage ab ({}). Pause bis {}.", text, _clock(entry["blocked_until"]))
            )
        _write(self._path, data)
        raise TokenError(t("Zoho-Anmeldung fehlgeschlagen: HTTP {} {}", status, text))

    def _post(self) -> tuple[int, dict]:
        resp = requests.post(
            self._url,
            timeout=HTTP_TIMEOUT,
            data={
                "refresh_token": self._creds.refresh_token,
                "client_id": self._creds.client_id,
                "client_secret": self._creds.client_secret,
                "grant_type": "refresh_token",
            },
        )
        try:
            body = resp.json()
        except ValueError:
            body = {}
        return resp.status_code, body if isinstance(body, dict) else {}

    def state(self) -> dict:
        """What the cache says about this entry, without the token itself."""
        entry = _read(self._path)["entries"].get(self._fp, {})
        now = time.time()
        return {
            "minutes": max(0, round((entry.get("expires_at", 0) - now) / 60)),
            "requests": len([t for t in entry.get("requests", []) if now - t < WINDOW]),
            "blocked": _clock(entry["blocked_until"]) if entry.get("blocked_until", 0) > now else "",
        }
