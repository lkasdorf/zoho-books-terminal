"""Export of a table to Excel or CSV."""

from __future__ import annotations

import csv
import re
from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

from .i18n import language
from .tables import Table
from .values import NUMBERS, show, to_decimal


def file_name(company: str, title: str, suffix: str) -> str:
    clean = re.sub(r"[^\w\-]+", "_", title).strip("_")
    return f"{datetime.now():%Y%m%d_%H%M%S}_{company}_{clean}.{suffix}"


def free_path(folder: Path, name: str) -> Path:
    """A path nothing is at yet; an existing file is never overwritten."""
    folder.mkdir(parents=True, exist_ok=True)
    stem, dot, suffix = Path(name).name.rpartition(".")
    if not dot:
        stem, suffix = suffix, ""
    path, number = folder / Path(name).name, 1
    while path.exists():
        number += 1
        path = folder / f"{stem}_{number}{dot}{suffix}"
    return path


def _cell(value, kind: str):
    if kind in NUMBERS:
        number = to_decimal(value)
        return float(number) if number is not None else show(value)
    if kind == "date":
        try:
            return date.fromisoformat(str(value)[:10])
        except ValueError:
            return show(value)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value
    return show(value, kind)


def to_xlsx(table: Table, path: Path) -> Path:
    book = Workbook()
    sheet = book.active
    sheet.title = re.sub(r"[\[\]:*?/\\]", " ", table.title)[:31]
    row = 1
    for text in (table.title, table.subtitle, *table.notes):
        if text:
            sheet.cell(row, 1, text).font = Font(bold=row == 1)
            row += 1
    head = row + 1 if row > 1 else row
    for col, column in enumerate(table.columns, 1):
        cell = sheet.cell(head, col, column.title)
        cell.font = Font(bold=True)
        if column.kind in NUMBERS:
            cell.alignment = Alignment(horizontal="right")
        sheet.column_dimensions[get_column_letter(col)].width = max(column.width, len(column.title)) + 2
    for number, values in enumerate(table.rows):
        for col, (value, column) in enumerate(zip(values, table.columns, strict=True), 1):
            content = _cell(value, column.kind)
            cell = sheet.cell(head + 1 + number, col)
            cell.value = content
            if isinstance(content, str):
                cell.data_type = "s"  # a text such as "=1+1" stays a text
            if column.kind in ("amount", "whole"):
                cell.number_format = "#,##0.00"
            elif column.kind == "date" and isinstance(content, date):
                cell.number_format = "YYYY-MM-DD" if language() == "en" else "DD.MM.YYYY"
            if table.levels and col == 1:
                cell.alignment = Alignment(indent=table.levels[number])
    sheet.freeze_panes = sheet.cell(head + 1, 1)
    if table.rows and not table.levels:
        sheet.auto_filter.ref = f"A{head}:{get_column_letter(len(table.columns))}{head + len(table.rows)}"
    book.save(path)
    return path


def to_csv(table: Table, path: Path) -> Path:
    """As the Excel of the language reads it: semicolons and decimal commas in German."""
    english = language() == "en"

    def text(value, kind: str) -> str:
        if kind in NUMBERS and (number := to_decimal(value)) is not None:
            return str(number) if english else str(number).replace(".", ",")
        shown = show(value, kind)
        # a spreadsheet would run such a text as a formula
        return "'" + shown if shown[:1] in ("=", "+", "-", "@") else shown

    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh, delimiter="," if english else ";")
        writer.writerow([c.title for c in table.columns])
        for row in table.rows:
            writer.writerow([text(v, c.kind) for v, c in zip(row, table.columns, strict=True)])
    return path


def save(table: Table, folder: Path, company: str, kind: str = "xlsx") -> Path:
    path = free_path(folder, file_name(company, table.title, kind))
    return (to_csv if kind == "csv" else to_xlsx)(table, path)
