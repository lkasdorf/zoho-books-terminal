"""Hours worked, week by week: a row for each task, a cell for each day, as in the weekly log of Zoho Books.

Zoho keeps single entries (task, day, hours, note). This module puts them into the grid of a week and turns
what was changed in the grid back into entries: new ones, changed ones and deleted ones.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from .api import Request, ZohoClient
from .config import Company
from .i18n import t
from .masters import Choice, Masters, fold
from .values import InputError, round_half_up, show_date, to_decimal
from .writes import BOOKED, REFUSED, Batch, Outcome, Plan, Search, Target, booked_record

PATH, KEY = "projects/timeentries", "time_entries"
TARGET = Target(PATH + "/{id}", "time_entry", "time_entry_id")
DAYS = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")
BACK = 4  # the tasks of so many weeks before stand ready as empty rows
FULL_DAY = 24 * 60
LONGEST = 500  # characters of a note

NEW, CHANGED, DELETED = "neu", "geändert", "gelöscht"


# --- hours --------------------------------------------------------------------


def parse_hours(text: str) -> int:
    """Minutes from 8, 8:30, 8,5 or 8.5. Nothing typed and 0 both mean no time."""
    raw = text.strip()
    if not raw:
        return 0
    if m := re.fullmatch(r"(\d{1,2}):([0-5]\d)", raw):
        minutes = int(m[1]) * 60 + int(m[2])
    elif m := re.fullmatch(r"(\d{0,2})(?:[.,](\d{1,2}))?", raw):
        minutes = int(round_half_up(Decimal(raw.replace(",", ".")) * 60, 0))
        # some write half past eight as 8.30, which as a number is 08:18
        if m[2] and len(m[2]) == 2 and m[2] not in ("00", "25", "50") and int(m[2]) < 60:
            other = clock(int(m[1] or 0) * 60 + int(m[2]))
            raise InputError(
                t("{} kann {} oder {} heißen. Bitte mit Doppelpunkt eintippen", raw, other, clock(minutes))
            )
    else:
        raise InputError(t("Keine gültige Zeit: {}. Stunden als 8, 8:30 oder 8,5 eintippen", raw))
    if minutes > FULL_DAY:
        raise InputError(t("{} ist mehr als ein Tag", raw))
    return minutes


def clock(minutes: int) -> str:
    """As Zoho writes and reads it: 07:30."""
    return f"{minutes // 60:02}:{minutes % 60:02}"


def minutes_of(entry: dict) -> int:
    m = re.fullmatch(r"(\d+):(\d\d)", str(entry.get("log_time") or "").strip())
    return int(m[1]) * 60 + int(m[2]) if m else 0


def monday_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


def day_name(day: date) -> str:
    return f"{t(DAYS[day.weekday()])} {show_date(day.isoformat())}"


# --- the grid -------------------------------------------------------------------


def _text(value) -> str:
    """Zoho also writes a blank for nothing."""
    return str(value or "").strip()


def _said(value) -> str:
    """A note for comparing: Zoho may change the space in it."""
    return " ".join(str(value or "").split())


def is_billable(entry: dict) -> bool:
    return bool(entry.get("is_billable", True))


def is_billed(entry: dict) -> bool:
    """Whether an invoice has this time already."""
    return bool(_text(entry.get("invoice_id"))) or entry.get("billed_status") in ("invoiced", "billed")


def is_running(entry: dict) -> bool:
    """Whether a timer in Zoho still counts it."""
    return bool(_text(entry.get("timer_started_at")))


@dataclass
class Cell:
    """One day of a row: what Zoho has and what it should be."""

    entry: dict | None = None
    minutes: int = 0
    notes: str = ""
    lost: bool = False  # it was sent, and what became of it is not known for sure

    @classmethod
    def of(cls, entry: dict) -> Cell:
        return cls(entry, minutes_of(entry), _text(entry.get("notes")))

    @property
    def locked(self) -> str:
        """Why nothing can be changed here, or ""."""
        if self.lost:
            return t("Was Zoho hier gespeichert hat, ist nicht geklärt. F5 lädt die Woche neu")
        entry = self.entry or {}
        if is_billed(entry):
            return t("Diese Zeit ist schon abgerechnet und lässt sich nicht mehr ändern")
        if is_running(entry):
            return t("Hier läuft in Zoho eine Stoppuhr. Bitte dort zuerst anhalten")
        return ""


@dataclass
class Row:
    project_id: str
    project: str
    customer: str
    task_id: str
    task: str
    billable: bool = True
    cells: list[Cell] = field(default_factory=lambda: [Cell() for _ in DAYS])

    @classmethod
    def of(cls, entry: dict) -> Row:
        return cls(
            str(entry.get("project_id") or ""),
            _text(entry.get("project_name")),
            _text(entry.get("customer_name")),
            str(entry.get("task_id") or ""),
            _text(entry.get("task_name")),
            is_billable(entry),
        )

    @property
    def key(self) -> tuple[str, str, bool]:
        return self.project_id, self.task_id, self.billable

    @property
    def minutes(self) -> int:
        return sum(cell.minutes for cell in self.cells)

    def state(self, day: int) -> str:
        """NEW, CHANGED or DELETED, and "" while nothing is to be booked for this day."""
        cell = self.cells[day]
        if cell.lost:
            return ""
        if cell.entry is None:
            return NEW if cell.minutes else ""
        if not cell.minutes:
            return DELETED if minutes_of(cell.entry) else ""
        return CHANGED if self.touched(day) else ""

    def touched(self, day: int) -> list[str]:
        """What is different from the entry in Zoho."""
        cell = self.cells[day]
        entry = cell.entry or {}
        found = {
            "Stunden": cell.minutes != minutes_of(entry),
            "Notiz": _said(cell.notes) != _said(entry.get("notes")),
            "Abrechenbar": self.billable != is_billable(entry),
        }
        return [t(name) for name, different in found.items() if different]


@dataclass(frozen=True)
class Change:
    row: Row
    day: int

    @property
    def cell(self) -> Cell:
        return self.row.cells[self.day]

    @property
    def kind(self) -> str:
        return self.row.state(self.day)


@dataclass
class Week:
    user: Choice
    monday: date
    rows: list[Row]

    @property
    def number(self) -> int:
        return self.monday.isocalendar().week

    def date(self, day: int) -> date:
        return self.monday + timedelta(days=day)

    def cells(self, day: int | None = None) -> Iterator[Cell]:
        for row in self.rows:
            yield from row.cells if day is None else row.cells[day : day + 1]

    def total(self, day: int | None = None) -> int:
        return sum(cell.minutes for cell in self.cells(day))

    @property
    def billable(self) -> int:
        return sum(row.minutes for row in self.rows if row.billable)

    @property
    def before(self) -> int:
        """The hours as Zoho has them."""
        return sum(minutes_of(cell.entry) for cell in self.cells() if cell.entry)

    def changes(self) -> list[Change]:
        """What is to be booked, day by day. What is deleted comes last, so nothing is lost if it stops halfway."""
        found = [Change(row, day) for day in range(len(DAYS)) for row in self.rows if row.state(day)]
        return sorted(found, key=lambda change: change.kind == DELETED)

    def add(self, project: Choice, task: Choice) -> int:
        """A row for a task, and its place. One that is there and still empty is taken."""
        for i, row in enumerate(self.rows):
            used = any(cell.entry or cell.minutes for cell in row.cells)
            if (row.project_id, row.task_id) == (project.id, task.id) and not used:
                return i
        self.rows.append(
            Row(
                project.id,
                project.label,
                _text(project.data.get("customer_name")),
                task.id,
                task.label,
                is_billable(task.data),
            )
        )
        return len(self.rows) - 1


def asked_for(user: Choice, first: date, last: date) -> dict:
    return {
        "filter_by": "Date.All",
        "from_date": first.isoformat(),
        "to_date": last.isoformat(),
        "user_id": user.id,
    }


def fits(entry: dict, user: Choice, first: date, last: date) -> bool:
    """Checked again here: a filter that Zoho ignores must not bring in the hours of somebody else."""
    day = str(entry.get("log_date") or "")
    return first.isoformat() <= day <= last.isoformat() and str(entry.get("user_id") or user.id) == user.id


def load_week(client: ZohoClient, masters: Masters, user: Choice, monday: date) -> Week:
    first, last = monday - timedelta(weeks=BACK), monday + timedelta(days=6)
    entries = [e for e in client.pages(PATH, KEY, asked_for(user, first, last)) if fits(e, user, first, last)]
    entries.sort(key=lambda e: (str(e["log_date"]), str(e.get("created_time") or ""), str(e[TARGET.id_field])))
    now = [e for e in entries if str(e["log_date"]) >= monday.isoformat()]
    rows = grid(now, monday)
    there = {(row.project_id, row.task_id) for row in rows}
    earlier = {(row.project_id, row.task_id): row for row in map(Row.of, entries)}  # the newest of each task counts
    if ready := [row for key, row in earlier.items() if key not in there]:
        active = {project.id for project in masters.choices("projects")}
        rows += [row for row in ready if row.project_id in active]
    rows.sort(key=lambda row: (fold(row.project), fold(row.task), not row.billable))
    return Week(user, monday, rows)


def grid(entries: Iterable[dict], monday: date) -> list[Row]:
    """A second entry for the same task on one day goes to a row of its own, by the note if that tells them apart."""
    rows: list[Row] = []
    for entry in entries:
        fresh, day = Row.of(entry), (date.fromisoformat(str(entry["log_date"])[:10]) - monday).days
        note = _said(entry.get("notes"))
        free = [row for row in rows if row.key == fresh.key and row.cells[day].entry is None]
        same = [row for row in free if any(cell.entry and _said(cell.notes) == note for cell in row.cells)]
        row = (same or free or [fresh])[0]
        if row is fresh:
            rows.append(fresh)
        row.cells[day] = Cell.of(entry)
    return rows


# --- booking --------------------------------------------------------------------


def _hours_are(minutes: int):
    def problem(found) -> str:
        there = minutes_of({"log_time": found})
        return "" if there == minutes else t("{} erwartet, {} gefunden", clock(minutes), _text(found) or t("leer"))

    return problem


def _body(week: Week, change: Change) -> dict:
    row, cell, entry = change.row, change.cell, change.cell.entry or {}
    body = {
        "project_id": row.project_id,
        "task_id": row.task_id,
        "user_id": week.user.id,
        "log_date": week.date(change.day).isoformat(),
        "is_billable": row.billable,
        "notes": cell.notes,
    }
    span = {name: _text(entry.get(name)) for name in ("begin_time", "end_time")}
    if all(span.values()) and cell.minutes == minutes_of(entry):
        body |= span  # the hours follow from them, and without them they would be gone
    else:
        body["log_time"] = clock(cell.minutes)
    if to_decimal(_text(entry.get("cost_rate"))):
        body["cost_rate"] = entry["cost_rate"]
    return body


def same_entry(entry: dict, now: dict) -> bool:
    """Whether an entry still says what it said when it was loaded."""

    def essence(row: dict) -> tuple:
        words = (_said(row.get(key)) for key in ("project_id", "task_id", "log_date", "notes", "billed_status"))
        return *words, minutes_of(row), is_billable(row)

    return essence(entry) == essence(now)


def _fetch(client: ZohoClient, entry: dict) -> dict:
    body = client.get(TARGET.path.format(id=entry[TARGET.id_field]), essential=True)
    now = booked_record(body, TARGET)
    if not same_entry(entry, now):
        day = show_date(entry.get("log_date"))
        raise InputError(t("Die Zeit vom {} wurde in Zoho inzwischen geändert. F5 lädt die Woche neu", day))
    return now


def describe(entry: dict) -> str:
    what = f"{_text(entry.get('project_name'))}, {_text(entry.get('task_name'))}"
    note = _said(entry.get("notes"))
    return f"{show_date(entry.get('log_date'))} {what}, {clock(minutes_of(entry))}" + (f", {note}" if note else "")


def _plan(week: Week, change: Change, client: ZohoClient, company: Company, known: frozenset[str]) -> Plan:
    cell, kind = change.cell, change.kind
    if kind == NEW:
        body = _body(week, change)

        def same(entry: dict) -> bool:
            return (
                str(entry.get(TARGET.id_field)) not in known
                and fits(entry, week.user, week.date(change.day), week.date(change.day))
                and (str(entry.get("project_id")), str(entry.get("task_id"))) == (body["project_id"], body["task_id"])
            )

        return Plan(
            company.key,
            t("Zeit erfassen"),
            Request("POST", PATH, body=body),
            (),
            target=TARGET,
            expect=_expected(body, cell.minutes),
            search=Search(PATH, KEY, asked_for(week.user, week.monday, week.date(6)), same, describe),
        )
    before = _fetch(client, cell.entry)
    record_id = str(cell.entry[TARGET.id_field])
    path = f"{PATH}/{record_id}"
    if kind == DELETED:
        title, request = t("Zeit löschen"), Request("DELETE", path)
        return Plan(company.key, title, request, (), target=TARGET, record_id=record_id, before=before, deletes=True)
    entry = {**cell.entry, **before}  # the list may leave something out
    body = _body(week, Change(_with(change.row, change.day, entry), change.day))
    expect = _expected(body, cell.minutes)
    if own := before.get("timesheet_custom_fields"):
        expect["timesheet_custom_fields"] = own
    return Plan(
        company.key,
        t("Zeit ändern"),
        Request("PUT", path, body=body),
        (),
        target=TARGET,
        record_id=record_id,
        expect=expect,
        before=before,
    )


def _with(row: Row, day: int, entry: dict) -> Row:
    """The row with the full record behind one of its days."""
    cells = list(row.cells)
    cells[day] = Cell(entry, cells[day].minutes, cells[day].notes)
    return Row(row.project_id, row.project, row.customer, row.task_id, row.task, row.billable, cells)


def _expected(body: dict, minutes: int) -> dict:
    return {**body, "log_time": _hours_are(minutes)}


def week_batch(week: Week, client: ZohoClient, company: Company) -> tuple[list[Change], Batch]:
    """Everything that is not booked yet, ready for one preview."""
    changes = week.changes()
    if not changes:
        raise InputError(t("Es gibt nichts zu buchen, die Woche steht so schon in Zoho"))
    known = frozenset(str(cell.entry[TARGET.id_field]) for cell in week.cells() if cell.entry)
    plans = tuple(_plan(week, change, client, company, known) for change in changes)
    kinds = [change.kind for change in changes]
    counted = ", ".join(f"{kinds.count(kind)} {t(kind)}" for kind in (NEW, CHANGED, DELETED) if kind in kinds)
    name = t("KW {}", week.number)
    head = (t("Tag"), t("Projekt"), t("Aufgabe"), t("Bisher"), t("Neu"), t("Abr."), t("Notiz"), t("Änderung"))
    return changes, Batch(
        t("Zeiten {} buchen", name),
        plans,
        (
            (t("Benutzer"), week.user.label),
            (t("Woche"), f"{name}, {day_name(week.monday)} {t('bis')} {day_name(week.date(6))}"),
            (t("Einträge"), counted),
            (t("Stunden der Woche"), t("{}, bisher {}", clock(week.total()), clock(week.before))),
        ),
        (head, *(_line(week, change) for change in changes)),
        tuple(_warnings(week, changes)),
    )


def _line(week: Week, change: Change) -> tuple[str, ...]:
    row, cell, kind = change.row, change.cell, change.kind
    old = clock(minutes_of(cell.entry)) if cell.entry else ""
    new = clock(cell.minutes) if cell.minutes else ""
    note = cell.notes if kind != DELETED else _text(cell.entry.get("notes"))
    what = f"{t(kind)}: {', '.join(row.touched(change.day))}" if kind == CHANGED else t(kind)
    billable = t("ja") if row.billable else t("nein")
    return day_name(week.date(change.day)), row.project, row.task, old, new, billable, note, what


def _warnings(week: Week, changes: list[Change]) -> Iterator[str]:
    for day in sorted({change.day for change in changes}):
        if (total := week.total(day)) > FULL_DAY:
            yield t("{} hat zusammen {} Stunden", day_name(week.date(day)), clock(total))
    for change in changes:
        entry = change.cell.entry or {}
        begin, end = _text(entry.get("begin_time")), _text(entry.get("end_time"))
        if change.kind == CHANGED and begin and end and change.cell.minutes != minutes_of(entry):
            yield t(
                "{}: Beginn {} und Ende {} fallen weg, weil sich die Stunden ändern",
                day_name(week.date(change.day)),
                begin,
                end,
            )
    if any(change.kind == DELETED for change in changes):
        yield t("Löschen lässt sich in Zoho nicht zurücknehmen. Der Datensatz bleibt im Protokoll.")


def settle(changes: list[Change], outcomes: list[Outcome]) -> None:
    """Put into the grid what became of the bookings. What was refused or never sent is still to be booked."""
    for change, outcome in zip(changes, outcomes, strict=False):
        clean = outcome.status == BOOKED and not outcome.differences
        if outcome.status == REFUSED:
            continue
        if clean and (outcome.gone or outcome.record):
            change.row.cells[change.day] = Cell.of(outcome.record) if outcome.record else Cell()
        else:
            change.cell.lost = True
