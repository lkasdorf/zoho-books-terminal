"""Files of this computer: where receipts are looked for and what lies in a folder."""

from __future__ import annotations

import os
import platform
import re
import stat
import string
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .config import folder_file
from .i18n import t
from .values import WINDOWS, InputError, clean_path

UNSEEN = getattr(stat, "FILE_ATTRIBUTE_HIDDEN", 2) | getattr(stat, "FILE_ATTRIBUTE_SYSTEM", 4)


@dataclass(frozen=True)
class Found:
    path: Path
    is_folder: bool
    size: int = 0
    changed: datetime | None = None


def in_wsl() -> bool:
    """Linux inside Windows. Desktop, downloads and clipboard are then those of Windows."""
    return not WINDOWS and "microsoft" in platform.release().lower()


def home() -> Path:
    """The folder of the person. WSL has two, the files are in that of Windows, which the search path gives away."""
    if in_wsl() and (found := re.search(r"(?:^|:)(/mnt/[a-z]/Users/[^/:]+)/", os.environ.get("PATH", ""))):
        return Path(found[1])
    return Path.home()


def start_folder(standard: str = "") -> Path:
    """The folder from the settings, otherwise where the last file was taken from, otherwise the downloads."""
    try:
        last = folder_file().read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        last = ""
    chosen = [Path(place) for place in (standard and clean_path(standard), last) if place]
    places = [*chosen, home() / "Downloads", home()]
    return next((place for place in places if place.is_dir()), Path.home())


def remember(folder: Path) -> None:
    """Start there next time. Only a convenience, so it never gets in the way."""
    try:
        folder_file().parent.mkdir(parents=True, exist_ok=True)
        folder_file().write_text(str(folder), encoding="utf-8")
    except (OSError, UnicodeEncodeError):
        pass


def above(folder: Path | None) -> Path | None:
    """The folder above. Above a drive of Windows are all drives, which is None."""
    if folder is None:
        return None
    return None if WINDOWS and folder.parent == folder else folder.parent


def drives() -> list[Found]:
    if hasattr(os, "listdrives"):  # Python 3.12
        names = os.listdrives()
    else:
        names = [f"{letter}:\\" for letter in string.ascii_uppercase if os.path.exists(f"{letter}:\\")]
    return [Found(Path(name), True) for name in names]


def listing(folder: Path | None) -> list[Found]:
    """The folders by name, then the files with the newest on top. Hidden ones are left out."""
    if folder is None:
        return drives()
    folders, files = [], []
    try:
        with os.scandir(folder) as items:
            for item in items:
                try:
                    is_folder, about = item.is_dir(), item.stat()
                except OSError:  # a broken link
                    continue
                if item.name.startswith(".") or getattr(about, "st_file_attributes", 0) & UNSEEN:
                    continue
                changed = datetime.fromtimestamp(about.st_mtime)
                (folders if is_folder else files).append(Found(Path(item.path), is_folder, about.st_size, changed))
    except OSError as exc:
        raise InputError(t("Ordner nicht lesbar: {}", folder)) from exc
    folders.sort(key=lambda found: found.path.name.casefold())
    files.sort(key=lambda found: found.changed, reverse=True)
    return folders + files
