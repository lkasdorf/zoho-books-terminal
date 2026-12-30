"""A receipt from the clipboard: a file that was copied there, or a picture such as a screenshot.

Windows is asked through its own PowerShell, from inside WSL as well. This needs no further package.
"""

from __future__ import annotations

import base64
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .export import free_path
from .files import in_wsl
from .i18n import t
from .values import WINDOWS, InputError, clean_path

TIMEOUT = 30
SHELL = r"System32\WindowsPowerShell\v1.0\powershell.exe"
# Without double quotes, so it passes the command line of Windows and that of WSL as it stands. The answer
# is Base64, because the code page of a console would spoil umlauts in a name. F is a file,
# P a picture, N nothing of both, E an error.
SCRIPT = " ".join(
    """
$ErrorActionPreference = 'Stop';
function say($kind, $bytes) { [Console]::Out.WriteLine($kind + [Convert]::ToBase64String($bytes)) };
try {
  Add-Type -AssemblyName System.Windows.Forms, System.Drawing;
  $board = [System.Windows.Forms.Clipboard];
  $files = @($board::GetFileDropList());
  $png = $board::GetData('PNG');
  if ($files.Count) { foreach ($file in $files) { say 'F' ([Text.Encoding]::UTF8.GetBytes($file)) } }
  elseif ($png -is [IO.MemoryStream]) { say 'P' $png.ToArray() }
  elseif ($board::ContainsImage()) {
    $out = New-Object IO.MemoryStream;
    $board::GetImage().Save($out, [System.Drawing.Imaging.ImageFormat]::Png);
    say 'P' $out.ToArray()
  }
  else { [Console]::Out.WriteLine('N') }
} catch { say 'E' ([Text.Encoding]::UTF8.GetBytes($_.Exception.Message)) }
""".split()
)


def _run(*command: str) -> bytes:
    try:
        done = subprocess.run(
            command,
            capture_output=True,
            timeout=TIMEOUT,
            stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise InputError(t("Die Zwischenablage lässt sich nicht lesen: {}", type(exc).__name__)) from exc
    return done.stdout if done.returncode == 0 else b""


def _text(answer: bytes) -> str:
    return answer.decode("utf-8", "replace")


def _powershell() -> str:
    """With its full path: a program of the same name in the current folder must not run instead."""
    if WINDOWS:
        return os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), SHELL)
    return shutil.which("powershell.exe") or "/mnt/c/Windows/" + SHELL.replace("\\", "/")


def _windows() -> tuple[list[str], bytes]:
    answer = _run(_powershell(), "-NoProfile", "-NonInteractive", "-Sta", "-Command", SCRIPT)
    parts = [(line[:1], base64.b64decode(line[1:])) for line in answer.split()]
    if not parts or parts[0][0] == b"E":
        raise InputError(
            t("Die Zwischenablage lässt sich nicht lesen: {}", _text(parts[0][1]) if parts else "PowerShell")
        )
    names = [_text(found) for kind, found in parts if kind == b"F"]
    return names, next((found for kind, found in parts if kind == b"P"), b"")


def _linux() -> tuple[list[str], bytes]:
    if os.environ.get("WAYLAND_DISPLAY") and (tool := shutil.which("wl-paste")):
        kinds, one = (tool, "--list-types"), (tool, "--no-newline", "--type")
    elif os.environ.get("DISPLAY") and (tool := shutil.which("xclip")):
        one = (tool, "-selection", "clipboard", "-o", "-t")
        kinds = (*one, "TARGETS")
    else:
        raise InputError(t("Dafür braucht es unter Linux wl-clipboard (Wayland) oder xclip (X11)"))
    there = _text(_run(*kinds)).split()
    if "text/uri-list" in there:
        links = _text(_run(*one, "text/uri-list")).splitlines()
        if names := [unquote(urlsplit(link).path) for link in links if link.startswith("file:")]:
            return names, b""
    return [], _run(*one, "image/png") if "image/png" in there else b""


def _here(name: str) -> Path:
    """The path as this system writes it. A file inside WSL has one of Windows too, which only wslpath can turn back."""
    if in_wsl() and (found := _text(_run("wslpath", "-u", name)).strip()):
        return Path(found)
    return Path(clean_path(name))


def take(folder: Path) -> Path:
    """The file to attach. A picture has none yet, so it is saved in this folder."""
    names, picture = _windows() if WINDOWS or in_wsl() else _linux()
    if len(names) > 1:
        raise InputError(t("In der Zwischenablage sind {} Dateien, hier geht nur eine", len(names)))
    if names:
        file = _here(names[0])
        if not file.is_file():
            raise InputError(t("Keine lesbare Datei: {}", names[0]))
        return file
    if not picture:
        raise InputError(t("In der Zwischenablage ist weder ein Bild noch eine Datei"))
    target = free_path(folder, f"{t('Beleg')}_{datetime.now():%Y-%m-%d_%H-%M-%S}.png")
    target.write_bytes(picture)
    return target
