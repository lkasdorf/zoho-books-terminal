"""The log of everything that was sent to be booked: one JSON line per step.

The line "gesendet" is on the disk before the request leaves the machine. If it cannot be
written, nothing is sent.
"""

from __future__ import annotations

import getpass
import json
import os
import socket
from datetime import datetime
from pathlib import Path

from .i18n import t


class LogError(RuntimeError):
    pass


class BookingLog:
    def __init__(self, folder: Path):
        self.folder = Path(folder)

    def _file(self, year: int) -> Path:
        return self.folder / f"buchungen-{year}.jsonl"

    def write(self, step: str, **fields) -> dict:
        now = datetime.now().astimezone()
        entry = {
            "zeit": now.isoformat(timespec="seconds"),
            "schritt": step,
            "benutzer": getpass.getuser(),
            "rechner": socket.gethostname(),
            **fields,
        }
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            line = json.dumps(entry, ensure_ascii=False, default=str) + "\n"
            with self._file(now.year).open("a", encoding="utf-8", newline="\n") as fh:
                fh.write(line)
                fh.flush()
                os.fsync(fh.fileno())
        except OSError as exc:
            raise LogError(t("Protokoll nicht schreibbar: {}: {}", self.folder, exc)) from exc
        return entry

    def entries(self) -> list[dict]:
        """All readable lines, oldest first."""
        out = []
        for path in sorted(self.folder.glob("buchungen-*.jsonl")):
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if isinstance(entry, dict):
                    out.append(entry)
        return out

    def bookings(self) -> list[dict]:
        """One row per booking, newest first: the steps with the same number belong together."""
        rows: dict[str, dict] = {}
        for entry in self.entries():
            row = rows.setdefault(entry.get("vorgang", ""), {"schritte": []})
            row["schritte"].append(entry)
            for key in ("vorgang", "firma", "aktion", "benutzer", "rechner", "fingerabdruck"):
                row.setdefault(key, entry.get(key, ""))
            row.setdefault("zeit", entry["zeit"])
            if entry["schritt"] == "ergebnis":
                row["ergebnis"] = entry.get("status", "")
                row["id"] = entry.get("id", "")
                row["meldung"] = entry.get("meldung", "")
            if entry["schritt"] == "zurückgelesen":
                row["kontrolle"] = "; ".join(entry.get("abweichungen") or []) or entry.get("kontrolle", "")
        for row in rows.values():
            # sent, but the program ended before the answer was written down
            row.setdefault("ergebnis", "unklar")
        return sorted(rows.values(), key=lambda r: r["zeit"], reverse=True)

    def earlier(self, digest: str) -> list[dict]:
        """Earlier bookings with the same content that were booked or are unclear."""
        return [r for r in self.bookings() if r.get("fingerabdruck") == digest and r["ergebnis"] != "abgelehnt"]
