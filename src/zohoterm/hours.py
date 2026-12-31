"""An invoice for the hours of the timesheet: the open entries of a customer become its lines.

The price of an hour comes from the project, its task or the person, as the project is billed in Zoho. Every line
names the entries behind it, and Zoho marks those as invoiced. That is looked at right before sending and afterwards,
so that no hour is billed twice and none is lost.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal

from .api import ZohoClient
from .forms import FORMS, people_of, template
from .i18n import t
from .masters import Choice, Masters, fold
from .times import KEY, PATH, TARGET, clock, describe, is_billable, is_billed, is_running, minutes_of, same_entry
from .values import InputError, round_half_up, show_amount, show_date, to_decimal
from .writes import Taken

TASK, PERSON, PROJECT, ENTRY = "task", "person", "project", "entry"
WAYS = {
    TASK: "eine je Aufgabe",
    PERSON: "eine je Mitarbeiter",
    PROJECT: "eine je Projekt",
    ENTRY: "eine je Eintrag",
}
FIXED = "fixed_cost_for_project"  # the hours do not set the price
NAME, TEXT = 100, 2000  # characters that Zoho takes for the name and the text of a line


@dataclass(frozen=True)
class Open:
    """The hours of one customer that are on no invoice yet, the oldest first."""

    customer: Choice
    entries: tuple[dict, ...]

    def within(self, first: date | None = None, last: date | None = None) -> Open:
        start, end = first.isoformat() if first else "", last.isoformat() if last else "9999"
        return replace(self, entries=tuple(e for e in self.entries if start <= _day(e) <= end))


@dataclass(frozen=True)
class Basis:
    """What the lines are made from."""

    open: Open
    projects: dict[str, dict]  # the whole records, for only they name the rates
    invoices: list[dict]  # the last ones of the customer


def _day(entry: dict) -> str:
    return str(entry.get("log_date") or "")[:10]


def _id(entry: dict) -> str:
    return str(entry[TARGET.id_field])


def _word(entry: dict, key: str) -> str:
    return str(entry.get(key) or "").strip()


def minutes_in(entries: Iterable[dict]) -> int:
    return sum(map(minutes_of, entries))


def span(entries: Iterable[dict]) -> str:
    days = sorted(map(_day, entries))
    first, last = show_date(days[0]), show_date(days[-1])
    return first if first == last else f"{first} {t('bis')} {last}"


# --- what is open ---------------------------------------------------------------


def open_hours(client: ZohoClient, project_id: str = "") -> list[Open]:
    """All hours that can be invoiced, by customer. Every row is checked again, whatever Zoho makes of the filter."""
    found: dict[str, list[dict]] = {}
    for entry in client.pages(PATH, KEY, {"filter_by": "Status.Unbilled"}):
        if is_billed(entry) or is_running(entry) or not is_billable(entry) or not minutes_of(entry):
            continue
        customer = _word(entry, "customer_id")
        if customer and project_id in ("", str(entry.get("project_id"))):
            found.setdefault(customer, []).append(entry)
    out = []
    for number, entries in found.items():
        entries.sort(key=lambda e: (_day(e), str(e.get("created_time") or ""), _id(e)))
        out.append(Open(Choice(number, _word(entries[0], "customer_name") or number), tuple(entries)))
    return sorted(out, key=lambda one: fold(one.customer.label))


def basis(open_: Open, client: ZohoClient, masters: Masters) -> Basis:
    wanted = dict.fromkeys(str(entry["project_id"]) for entry in open_.entries)
    projects = {number: client.get(f"projects/{number}").get("project") or {} for number in wanted}
    for number, project in projects.items():
        if project.get("billing_type") == "based_on_staff_hours":  # their rates may stand in a list of their own
            projects[number] = {**project, "users": people_of({"project_id": number, **project}, masters)}
    return Basis(open_, projects, masters.last("invoice", open_.customer.id, 2))


# --- from hours to lines ----------------------------------------------------------


def rate_of(project: dict, entry: dict) -> Decimal | None:
    """What an hour costs, or None if Zoho has no price for it."""

    def among(rows, key: str):
        return next((r.get("rate") for r in rows or [] if str(r.get(key)) == str(entry.get(key))), None)

    kind = project.get("billing_type")
    if kind == "based_on_project_hours":
        found = project.get("rate")
    elif kind == "based_on_task_hours":
        found = among(project.get("tasks"), "task_id")
    elif kind == "based_on_staff_hours":
        found = among(project.get("users"), "user_id")
    else:
        found = None
    return to_decimal(found) or None


def lines_of(base: Basis, entries: Iterable[dict], way: str = TASK, notes: bool = False) -> list[dict]:
    """The lines of the invoice. Hours with different prices never share one."""
    groups: dict[tuple, list[dict]] = {}
    for entry in entries:
        project = base.projects.get(str(entry["project_id"]), {})
        number, name = str(entry["project_id"]), fold(_word(entry, "project_name"))
        if project.get("billing_type") == FIXED:
            key = (name, number)
        else:
            what = {
                TASK: (fold(_word(entry, "task_name")), str(entry.get("task_id"))),
                PERSON: (fold(_word(entry, "user_name")), str(entry.get("user_id"))),
                PROJECT: ("", ""),
                ENTRY: (_day(entry), _id(entry)),
            }[way]
            key = (name, number, *what, rate_of(project, entry) or Decimal(0))
        groups.setdefault(key, []).append(entry)
    return [_line(base, group, way, notes) for _, group in sorted(groups.items())]


def _line(base: Basis, entries: list[dict], way: str, notes: bool) -> dict:
    first = entries[0]
    project = base.projects.get(str(first["project_id"]), {})
    fixed = project.get("billing_type") == FIXED
    more = "" if fixed else _word(first, {TASK: "task_name", ENTRY: "task_name", PERSON: "user_name"}.get(way, ""))
    name = ": ".join(filter(None, (_word(first, "project_name"), more)))
    said = dict.fromkeys(_word(entry, "notes") for entry in entries) if notes else {}
    text = "\n".join(filter(None, (span(entries), *said)))
    if len(text) > TEXT:
        problem = t(
            "Die Notizen zu {} sind zusammen länger als die {} Zeichen, die Zoho für eine Zeile nimmt", name, TEXT
        )
        raise InputError(problem)
    minutes = minutes_in(entries)
    line = {
        "name": name[:NAME],
        "description": text,
        "quantity": Decimal(1) if fixed else _hours(minutes),
        "project": Choice(str(first["project_id"]), _word(first, "project_name")),
        "_line": {"time_entry_ids": [_id(entry) for entry in entries], "clock": clock(minutes)},
    }
    return line if fixed or not (rate := rate_of(project, first)) else {**line, "rate": rate}


def _hours(minutes: int) -> Decimal:
    return round_half_up(Decimal(minutes) / 60)


def total(lines: list[dict]) -> Decimal | None:
    """What the lines come to, or None while a price is missing."""
    if any("rate" not in line for line in lines):
        return None
    return sum((round_half_up(line["quantity"] * line["rate"]) for line in lines), Decimal(0))


def currency_of(base: Basis) -> str:
    """The currency of the rates. Zoho keeps a project in that of its customer."""
    return next((p["currency_code"] for p in base.projects.values() if p.get("currency_code")), "")


# --- from lines to the form -------------------------------------------------------


def from_hours(base: Basis, entries: list[dict], way: str, notes: bool, masters: Masters) -> tuple[dict, list[dict]]:
    """The invoice form for these hours. Texts, account, tax and tags are those of the last invoice."""
    who, lines = base.open.customer, lines_of(base, entries, way, notes)
    customer = masters.by_id("customers", who.id, who.label)
    values: dict = {"customer": customer, "date": date.today()}
    before: list[dict] = []
    if base.invoices:
        head, before = template(FORMS["invoice"], base.invoices, masters)
        # the lines are new, so nothing in them is left from an invoice
        head["_standing"] |= {"descriptions": set(), "quantities": set(), "hours": False}
        values |= head
    own = masters.by_id("currencies", customer.data.get("currency_id"), customer.data.get("currency_code") or "")
    code = currency_of(base)
    named = next((c for c in masters.choices("currencies") if c.label == code), None)
    if currency := named or values.get("currency") or own:
        values["currency"] = currency
        if (rate := to_decimal(currency.data.get("exchange_rate"))) and not currency.data.get("is_base_currency"):
            values["exchange_rate"] = rate
    values["_hours"] = Worked(
        customer,
        {_id(entry): entry for entry in entries},
        code,
        str(base.invoices[0].get("invoice_number") or "") if any(line.get("tax") for line in before) else "",
        {number: note for number, project in base.projects.items() if (note := _fixed_price(project))},
    )
    return values, [_like_before(line, before) for line in lines]


def _fixed_price(project: dict) -> str:
    if project.get("billing_type") != FIXED:
        return ""
    price = f"{show_amount(project.get('rate'))} {project.get('currency_code') or ''}".strip()
    return t(
        "{} hat einen Festpreis über {}. Bitte prüfen, was davon schon berechnet ist", project["project_name"], price
    )


def _like_before(line: dict, before: list[dict]) -> dict:
    """Account, tax and tags as on the last invoice, if its lines agree. Those for the same project count first."""
    mine = line["project"].id
    same = [old for old in before if old.get("project") and old["project"].id == mine] or before
    out = dict(line)
    for key in ("account", "tax"):
        found = {old[key].id if old.get(key) else "" for old in same}
        if len(found) == 1 and same[0].get(key):
            out[key] = same[0][key]
    kept = [old.get("_line") or {} for old in same]
    for key in ("tags", "unit"):
        if kept and kept[0].get(key) and all(old.get(key) == kept[0][key] for old in kept):
            out["_line"] = {**out["_line"], key: kept[0][key]}
    return out


# --- from the form to the booking ---------------------------------------------------


@dataclass(frozen=True)
class Worked:
    """The hours behind the lines of a new invoice. The form keeps them beside its values."""

    customer: Choice
    entries: dict[str, dict] = field(repr=False)
    currency: str = ""  # that of the rates
    taxed: str = ""  # number of the last invoice if it had a tax
    fixed: dict[str, str] = field(default_factory=dict)  # projects with a price of their own, and what to say of it

    def about(self, values: dict, lines: list[dict]) -> tuple[list[tuple[str, str]], list[str], Taken | None]:
        """For the plan: what the preview shows, what to check, and the entries that are used up."""
        if values["customer"].id != self.customer.id:
            raise InputError(t("Die Stunden gehören zu {}, der Kunde muss bleiben", self.customer.label))
        used: list[str] = []
        notes: list[str] = []
        for number, line in enumerate(lines, 1):
            mine = [self.entries[i] for i in (line.get("_line") or {}).get("time_entry_ids") or []]
            if not mine:
                continue
            used += map(_id, mine)
            name = _word(mine[0], "project_name")
            if not line.get("project") or line["project"].id != str(mine[0]["project_id"]):
                raise InputError(t("Zeile {}: Die Stunden gehören zu {}, das Projekt muss bleiben", number, name))
            minutes = minutes_in(mine)
            if price := self.fixed.get(line["project"].id):
                notes.append(price)
            elif line["quantity"] != _hours(minutes):
                shown = show_amount(line["quantity"])
                notes.append(t("Zeile {} rechnet {} Stunden ab, die Menge ist {}", number, clock(minutes), shown))
            if self.taxed and not line.get("tax"):
                notes.append(t("Zeile {} hat keine Steuer, {} hatte eine", number, self.taxed))
        if self.currency and values["currency"].label != self.currency:
            notes.append(t("Die Stundensätze der Projekte sind in {}", self.currency))
        left = [entry for number, entry in self.entries.items() if number not in used]
        if left:
            notes.append(t("Nicht mehr dabei und weiter offen: {} Stunden", clock(minutes_in(left))))
        if not used:
            return [], notes, None
        billed = {number: self.entries[number] for number in used}
        worth = t(
            "{} Stunden in {} Einträgen, {}", clock(minutes_in(billed.values())), len(used), span(billed.values())
        )
        return [(t("Erfasste Zeiten"), worth)], notes, _taken(billed)


def _taken(billed: dict[str, dict]) -> Taken:
    def now(client: ZohoClient) -> dict[str, dict]:
        """These entries as the list shows them at the moment."""
        days = sorted(map(_day, billed.values()))
        asked = {"filter_by": "Date.All", "from_date": days[0], "to_date": days[-1]}
        projects = {str(entry["project_id"]) for entry in billed.values()}
        if len(projects) == 1:
            asked["project_id"] = projects.pop()
        return {_id(row): row for row in client.pages(PATH, KEY, asked) if _id(row) in billed}

    def ready(client: ZohoClient) -> str:
        rows = now(client)
        moved = [e for number, e in billed.items() if number not in rows or not same_entry(e, rows[number])]
        moved += [e for number, e in billed.items() if e not in moved and is_billed(rows[number])]
        if not moved:
            return ""
        return t(
            "In Zoho inzwischen geändert, gelöscht oder abgerechnet: {}. Bitte die Stunden neu laden", _some(moved)
        )

    def look(client: ZohoClient, invoice_id: str) -> str:
        rows = now(client)

        def shows(number: str) -> bool:
            row = rows.get(number, {})
            on = _word(row, "invoice_id")
            return is_billed(row) and (not on or not invoice_id or on == invoice_id)

        missing = [entry for number, entry in billed.items() if not shows(number)]
        if not missing:
            return ""
        return t("In Zoho nicht als abgerechnet verzeichnet: {}", _some(missing))

    return Taken(t("Die erfassten Zeiten"), ready, look)


def _some(entries: list[dict]) -> str:
    more = t(" und {} weitere", len(entries) - 1) if len(entries) > 1 else ""
    return describe(entries[0]) + more
