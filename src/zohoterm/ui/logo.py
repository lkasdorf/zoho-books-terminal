"""The logo of a company: coloured text from a file, shown only where all of it has room."""

from __future__ import annotations

from pathlib import Path

from rich.text import Text
from textual.widgets import Static


def read_logo(path: str) -> Text:
    """Text with ANSI colours, as chafa writes it. A missing or broken file is no reason to stop."""
    try:
        text = Path(path).read_text(encoding="utf-8") if path else ""
    except (OSError, UnicodeDecodeError):
        text = ""
    return Text.from_ansi(text.rstrip("\n"))


class Logo(Static):
    def __init__(self, path: str = "") -> None:
        super().__init__(id="logo")
        self.display = False
        self.wide = self.high = 0
        self.show(path)

    def show(self, path: str) -> None:
        text = read_logo(path)
        lines = text.split("\n") if text.plain.strip() else []
        self.wide, self.high = max((line.cell_len for line in lines), default=0), len(lines)
        self.update(text)

    def fit(self, taken: int) -> None:
        """Appear if the logo has room beside the lines the rest of the page takes."""
        room = self.parent.size
        self.display = 0 < self.high <= room.height - taken and self.wide <= room.width
