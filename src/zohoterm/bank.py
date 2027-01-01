"""The lines of the bank: matched to bookings that exist, or turned into new ones.

A line is a row of `banktransactions` that nobody has booked yet. Zoho answers every request about it with a
message only. So the lists of the account are read right before sending, whether the line still waits, and
again afterwards, what has become of it (Trace in writes.py).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal

from .api import Request, ZohoClient
from .config import Company
from .forms import FORMS, FormField, FormSpec, build, follow_up, payment_for, total_of
from .i18n import t
from .masters import Choice, Masters
from .modules import MODULES
from .values import InputError, show, show_amount, show_date, show_rate, to_decimal
from .writes import Batch, Plan, Trace, Traced

ZERO, CENT = Decimal(0), Decimal("0.005")
PATH = "banktransactions"
OPEN, EXCLUDED, BOOKED = "Status.Uncategorized", "Status.Excluded", "Status.All"
SPAN = timedelta(days=100)  # how far the bookings behind one line may lie apart
OFF = Decimal("0.1")  # a rate that differs more from the one in Zoho is worth a word
DOCUMENTS = {"invoice": "invoices", "bill": "bills"}  # suggested by Zoho, but they need a payment first
CREDITS = {"creditnote": "creditnotes", "vendorcredit": "vendorcredits"}  # suggested too, but need a refund first


# --- what a line says ------------------------------------------------------------


def signed(row: dict) -> Decimal:
    """Money that comes in is a debit for Zoho, also on a credit card."""
    amount = to_decimal(row.get("amount")) or ZERO
    return amount if row.get("debit_or_credit") == "debit" else -amount


def adding_up(line: dict, rows: list[dict]) -> Decimal:
    """What the rows come to, seen from the line: positive if they move the money the same way."""
    total = sum(map(signed, rows), ZERO)
    return total if signed(line) > 0 else -total


def fits(line: dict, rows: list[dict]) -> bool:
    return abs(adding_up(line, rows) - abs(signed(line))) <= CENT


def is_open(row: dict) -> bool:
    return str(row.get("status") or "").lower() == "uncategorized"


def is_excluded(row: dict) -> bool:
    return str(row.get("status") or "").lower() == "excluded"


def money(row: dict) -> str:
    return f"{show_amount(row.get('amount'))} {row.get('currency_code') or ''}".strip()


def describe(line: dict) -> str:
    way = t("Eingang {}", money(line)) if signed(line) > 0 else t("Ausgang {}", money(line))
    words = [line.get(key) for key in ("payee", "description", "reference_number")]
    parts = [show_date(line.get("date")), line.get("account_name"), way, *dict.fromkeys(words)]
    return ", ".join(str(part) for part in parts if part)


# --- what Zoho says about it -----------------------------------------------------


def rows_with(client: ZohoClient, account_id: str, status: str) -> Iterable[dict]:
    params = {"account_id": account_id, "filter_by": status, "sort_column": "date", "sort_order": "D"}
    return client.pages(PATH, PATH, params)


def _find(client: ZohoClient, line: dict, status: str) -> dict | None:
    rows = rows_with(client, str(line["account_id"]), status)
    return next((r for r in rows if str(r.get("transaction_id")) == str(line["transaction_id"])), None)


def bookings_of(client: ZohoClient, account_id: str, number: str, day: str) -> list[dict]:
    """The bookings behind the line with this number. `day` is the date of the line or of one of them."""
    since, newer, found = (date.fromisoformat(day[:10]) - SPAN).isoformat(), False, []
    for row in rows_with(client, account_id, BOOKED):
        if str(row.get("date"))[:10] >= since:
            newer = True
        elif newer:  # from here on they only get older
            break
        if str(row.get("imported_transaction_id") or "") == number:
            found.append(row)
    return found


def suggestions(client: ZohoClient, line: dict, everything: bool = False) -> list[dict]:
    """Bookings that could belong to the line: those Zoho suggests, or all it would accept."""
    params = {"account_id": line["account_id"], "show_all_transactions": "true" if everything else ""}
    return list(client.pages(f"{PATH}/uncategorized/{line['transaction_id']}/match", "matching_transactions", params))


def _same(line: dict, status: str) -> Callable[[ZohoClient], str]:
    """Whether the line still waits, asked right before something is done with it."""

    def ready(client: ZohoClient) -> str:
        now = _find(client, line, status)
        if now is None:
            return (
                t("Der Bankumsatz ist in Zoho nicht mehr offen. Bitte neu laden.")
                if status == OPEN
                else t("Der Bankumsatz ist in Zoho nicht mehr ausgeschlossen. Bitte neu laden.")
            )
        if signed(now) != signed(line) or now.get("date") != line.get("date"):
            return t("Der Bankumsatz wurde in Zoho inzwischen geändert. Bitte neu laden.")
        return ""

    return ready


def _request(line: dict, action: str, body: dict) -> Request:
    path = f"{PATH}/uncategorized/{line['transaction_id']}/{action}"
    return Request("POST", path, params={"account_id": str(line["account_id"])}, body=body)


# --- match, exclude, restore, take back --------------------------------------------


COLUMNS = ("Datum", "Art", "Kontakt", "Nummer", "Eingang", "Ausgang")


def _table(rows: list[dict]) -> tuple[tuple[str, ...], ...]:
    out = [tuple(t(title) for title in COLUMNS)]
    for row in rows:
        amount = show_amount(row.get("amount"))
        name = row.get("contact_name") or row.get("payee") or row.get("description")
        number = row.get("transaction_number") or row.get("reference_number")
        sides = (amount, "") if signed(row) > 0 else ("", amount)
        kind = show(row.get("transaction_type"), "booking")
        out.append((show_date(row.get("date")), kind, str(name or ""), str(number or ""), *sides))
    return tuple(out)


def is_document(row: dict) -> bool:
    return row.get("transaction_type") in DOCUMENTS


def _plain(row: dict) -> str:
    return str(row.get("transaction_type")).replace("_", "")


def match_plan(line: dict, chosen: list[dict], company: Company) -> Plan:
    """The line belongs to these bookings. Zoho only takes what adds up."""
    if not chosen:
        raise InputError(t("Es ist keine Buchung markiert"))
    if any(is_document(row) for row in chosen):
        raise InputError(t("Eine offene Rechnung braucht erst ihre Zahlung. Enter auf der Rechnung erfasst sie"))
    if credits := [CREDITS[kind] for row in chosen if (kind := _plain(row)) in CREDITS]:
        name = MODULES[credits[0]].title
        raise InputError(t("Eine offene Gutschrift braucht erst ihre Erstattung, in der Liste {} mit Code E", name))
    if not fits(line, chosen):
        marked = show_amount(adding_up(line, chosen))
        raise InputError(t("Markiert sind {}, der Bankumsatz ist {}. Es muss aufgehen", marked, money(line)))
    wanted = {str(row["transaction_id"]) for row in chosen}
    first = min(str(row["date"]) for row in (*chosen, line))

    def look(client: ZohoClient) -> Traced:
        if _find(client, line, OPEN):
            return Traced(False, t("Der Bankumsatz ist in Zoho noch offen"))
        have = {str(r["transaction_id"]) for r in bookings_of(client, str(line["account_id"]), _number(line), first)}
        if missing := len(wanted - have):
            text = t("Der Bankumsatz ist nicht mehr offen, aber {} von {} Buchungen fehlen", missing, len(wanted))
            return Traced(False, text)
        return Traced(True, t("Bankumsatz ist zugeordnet"))

    parts = [{"transaction_id": str(r["transaction_id"]), "transaction_type": r["transaction_type"]} for r in chosen]
    return Plan(
        company.key,
        t("Bankumsatz zuordnen"),
        _request(line, "match", {"transactions_to_be_matched": parts}),
        ((t("Bankumsatz"), describe(line)),),
        _table(chosen),
        before=line,
        trace=Trace(_same(line, OPEN), look),
    )


def _number(line: dict) -> str:
    return str(line["transaction_id"])


def exclude_plan(line: dict, company: Company) -> Plan:
    note = t("Zoho zählt ihn dann nicht mehr als offen. F7 mit Status Ausgeschlossen zeigt ihn wieder.")
    return _move(line, company, "exclude", t("Bankumsatz ausschließen"), note)


def restore_plan(line: dict, company: Company) -> Plan:
    return _move(line, company, "restore", t("Bankumsatz wieder öffnen"))


def _move(line: dict, company: Company, action: str, title: str, *notes: str) -> Plan:
    before, after = (OPEN, EXCLUDED) if action == "exclude" else (EXCLUDED, OPEN)

    def look(client: ZohoClient) -> Traced:
        if _find(client, line, after):
            text = t("Bankumsatz ist ausgeschlossen") if after == EXCLUDED else t("Bankumsatz ist wieder offen")
            return Traced(True, text)
        return Traced(False, t("Der Bankumsatz hat seinen Status in Zoho nicht gewechselt"))

    return Plan(
        company.key,
        title,
        _request(line, action, {}),
        ((t("Bankumsatz"), describe(line)),),
        before=line,
        notes=notes,
        trace=Trace(_same(line, before), look),
    )


def line_behind(row: dict, record: dict) -> tuple[str, str]:
    """Number and account of the line behind a booking. A transfer can have one on either side."""
    lines = [r for r in record.get("imported_transactions") or [] if r.get("imported_transaction_id")]
    mine = [r for r in lines if str(r.get("account_id")) == str(row.get("account_id"))] or lines
    if mine:
        return str(mine[0]["imported_transaction_id"]), str(mine[0].get("account_id") or row.get("account_id"))
    return str(row.get("imported_transaction_id") or ""), str(row.get("account_id") or "")


def release_plan(row: dict, record: dict, client: ZohoClient, company: Company) -> Plan:
    """Take a line back out of its booking. One that was made from the line disappears with that."""
    (number, account_id), day = line_behind(row, record), str(row["date"])

    def now(client: ZohoClient) -> list[dict]:
        return bookings_of(client, account_id, number, day)

    bookings = now(client) if number else []
    if not bookings:
        raise InputError(t("Hinter dieser Buchung steht kein Bankumsatz"))
    wanted, deletes = {str(r["transaction_id"]) for r in bookings}, bookings[0].get("status") == "categorized"
    if deletes:
        notes = [t("Zoho löscht dabei die Buchung, die aus dem Bankumsatz entstanden ist, ohne Weg zurück.")]
    else:
        notes = [t("Die Buchungen bleiben stehen, nur der Bankumsatz ist danach wieder offen.")]
    if any(r.get("reconcile_status") == "reconciled" for r in bookings):
        notes.append(t("Achtung: In Zoho ist diese Buchung schon mit dem Kontoauszug abgestimmt."))

    def ready(client: ZohoClient) -> str:
        same = {str(r["transaction_id"]) for r in now(client)} == wanted
        return "" if same else t("Die Zuordnung hat sich in Zoho geändert. Bitte neu laden.")

    def look(client: ZohoClient) -> Traced:
        if now(client):
            return Traced(False, t("Der Bankumsatz ist noch zugeordnet"))
        if not _find(client, {"account_id": account_id, "transaction_id": number}, OPEN):
            return Traced(False, t("Die Zuordnung ist gelöst, aber der Bankumsatz steht nicht unter den offenen"))
        return Traced(True, t("Bankumsatz ist wieder offen"))

    # with the number of the booking Zoho finds nothing, it wants that of the line
    path = f"{PATH}/{number}/{'uncategorize' if deletes else 'unmatch'}"
    return Plan(
        company.key,
        t("Buchung zum Bankumsatz löschen") if deletes else t("Zuordnung zum Bankumsatz lösen"),
        Request("POST", path, params={"account_id": account_id}, body={}),
        ((t("Bankkonto"), str(bookings[0].get("account_name") or "")),),
        _table(bookings),
        before={"bookings": bookings},
        notes=tuple(notes),
        deletes=deletes,
        trace=Trace(ready, look),
    )


def release_batch(rows: list[dict], read: Callable[[dict], dict], client: ZohoClient, company: Company) -> Batch:
    """Several lines taken back out of their bookings, with one confirmation. `read` gets the record of a row."""
    with ThreadPoolExecutor(4) as pool:  # Zoho allows five calls at once
        plans = tuple(pool.map(lambda row: release_plan(row, read(row), client, company), rows))
    seen: set[str] = set()
    for row, plan in zip(rows, plans, strict=True):
        numbers = {str(booking["transaction_id"]) for booking in plan.before["bookings"]}
        if seen & numbers:  # a transfer stands in two accounts, and one line can have several bookings
            raise InputError(
                t("Zwei markierte Zeilen gehören zusammen, bitte nur eine davon markieren: {}", describe(row))
            )
        seen |= numbers
    head, lines = tuple(t(title) for title in COLUMNS), []
    for plan in plans:
        fate = t("löschen") if plan.deletes else t("behalten")  # the result shows it as well
        lines.append((*("\n".join(cells) for cells in zip(*plan.table[1:], strict=True)), fate))
    notes = []
    if gone := sum(plan.deletes for plan in plans):
        text = t(
            "Zoho löscht dabei die Buchungen, die aus einem Bankumsatz entstanden sind, ohne Weg zurück: {}.", gone
        )
        notes.append(text)
    found = [booking for plan in plans for booking in plan.before["bookings"]]
    if done := sum(booking.get("reconcile_status") == "reconciled" for booking in found):
        notes.append(t("Achtung: In Zoho schon mit dem Kontoauszug abgestimmt: {}.", done))
    return _batch(t("Zuordnung zum Bankumsatz lösen"), plans, rows, (*head, t("Buchung dazu")), lines, notes)


def move_batch(lines: list[dict], company: Company, action: str) -> Batch:
    """Several lines excluded or opened again, with one confirmation."""
    plans = tuple((exclude_plan if action == "exclude" else restore_plan)(line, company) for line in lines)
    table = _table(lines)
    notes = [t("Zoho zählt sie dann nicht mehr als offen. F7 mit Status Ausgeschlossen zeigt sie wieder.")]
    return _batch(plans[0].action, plans, lines, table[0], table[1:], notes if action == "exclude" else [])


def _batch(action: str, plans: tuple[Plan, ...], rows: list[dict], head, table, notes: list[str]) -> Batch:
    accounts = ", ".join(dict.fromkeys(str(row.get("account_name") or "") for row in rows))
    preview = ((t("Bankkonto"), accounts), (t("Bankumsätze"), str(len(plans))))
    return Batch(action, plans, preview, (tuple(head), *table), tuple(notes))


# --- a new booking from a line -------------------------------------------------------


@dataclass(frozen=True)
class Way:
    """What a line can become: the form for it and the request behind it."""

    form: FormSpec
    bank: str  # the field with the bank account, which the line decides
    path: str = ""  # behind categorize
    keys: tuple[str, ...] = (  # what Zoho documents for this request; anything else stays here
        "transaction_type",
        "from_account_id",
        "to_account_id",
        "amount",
        "date",
        "currency_id",
        "exchange_rate",
        "payment_mode",
        "reference_number",
        "description",
    )


def _form(key: str, *hidden: str, **hints: str) -> FormSpec:
    """A form without the fields that the line has already decided."""
    form = FORMS[key]  # vars: the texts as written, whatever the language is when this is read
    fields = tuple(
        FormField(**{**vars(f), "hint": hints.get(f.key, vars(f)["hint"])}) for f in form.fields if f.key not in hidden
    )
    return FormSpec(**{**vars(form), "fields": fields})


WHOLE = "leer: der ganze Bankumsatz"
PAYMENT = ("payment_mode", "description", "date", "reference_number", "exchange_rate", "amount")
OUT = (
    Way(
        _form("expense", "paid_through", "payment_mode", "currency"),
        "paid_through",
        "/expenses",
        (
            "account_id",
            "paid_through_account_id",
            "date",
            "amount",
            "tax_id",
            "is_inclusive_tax",
            "currency_id",
            "exchange_rate",
            "reference_number",
            "description",
            "vendor_id",
            "line_items",
        ),
    ),
    Way(
        _form("vendorpayment", "paid_through", amount=WHOLE),
        "paid_through",
        "/vendorpayments",
        (*PAYMENT, "vendor_id", "bills", "paid_through_account_id"),
    ),
    Way(_form("transfer", "from_account"), "from_account"),
    Way(_form("drawing", "from_account", "amount", "currency"), "from_account"),
)
IN = (
    Way(
        _form("customerpayment", "account", amount=WHOLE),
        "account",
        "/customerpayments",
        (*PAYMENT, "customer_id", "invoices", "account_id", "bank_charges"),
    ),
    Way(_form("transfer", "to_account"), "to_account"),
    Way(_form("moneyin", "to_account", "amount", "currency"), "to_account"),
)
KINDS = {"/expenses": "expense", "/vendorpayments": "vendor_payment", "/customerpayments": "customer_payment"}


def ways(line: dict) -> tuple[Way, ...]:
    return IN if signed(line) > 0 else OUT


def way_for(document: dict) -> Way:
    """The payment that settles an invoice or a bill."""
    return IN[0] if document["transaction_type"] == "invoice" else OUT[1]


def start(way: Way, line: dict, masters: Masters) -> tuple[dict, list[dict]]:
    """The form with everything in it that the line says."""
    amount, code = abs(signed(line)), str(line.get("currency_code") or "")
    values = {
        way.bank: masters.by_id("money", line["account_id"], str(line.get("account_name") or "")),
        "date": date.fromisoformat(str(line["date"])[:10]),
        "reference_number": str(line.get("reference_number") or ""),
        "description": str(line.get("description") or line.get("payee") or ""),
    }
    if way.path not in ("/vendorpayments", "/customerpayments"):  # they take the currency of the contact
        values["currency"] = masters.by_id("currencies", line.get("currency_id"), code)
        values.update(follow_up(way.form, "currency", values, masters))
        values["amount"] = amount
    return values, [{"amount": amount}] if way.path == "/expenses" else []


def start_payment(document: dict, line: dict, client: ZohoClient, masters: Masters) -> tuple[Way, dict, list[dict]]:
    """The payment of an invoice or a bill that Zoho suggests for the line."""
    way, module = way_for(document), MODULES[DOCUMENTS[document["transaction_type"]]]
    record = client.get(module.record_path().format(id=document["transaction_id"]))[module.wrapper]
    values, lines = payment_for(module, record, masters)
    applied, amount = lines[0].get("amount_applied") or ZERO, abs(signed(line))
    if record.get("currency_code") == line.get("currency_code"):
        lines[0]["amount_applied"] = min(applied, amount)
    return way, {**start(way, line, masters)[0], **values}, lines


def booking_plan(way: Way, line: dict, values: dict, lines: list[dict], masters: Masters, company: Company) -> Plan:
    """The plan of the form, sent as the new booking behind the line. It has to move what the bank has moved."""
    values, amount, code = dict(values), abs(signed(line)), str(line.get("currency_code") or "")
    currency, charges, notes = values.get("currency"), values.get("bank_charges") or ZERO, []
    if (other := _elsewhere(way, values, code, masters)) and (not currency or currency.label != other):
        raise InputError(t("Das andere Konto läuft in {}. Bitte dessen Währung und Betrag angeben", other))
    own = currency is None or currency.label == code
    if own and way.path in ("/vendorpayments", "/customerpayments") and not values.get("amount"):
        values["amount"] = amount + charges
    moved = total_of(way.form, values, lines) - charges if all(_filled(way.form, lines)) else ZERO
    if not own and moved > 0:
        notes = _rate(values, currency, moved, amount, code, masters)
    plan = build(way.form, values, lines, masters, company)
    if own and abs(moved - amount) > CENT:
        raise InputError(t("Die Buchung ergibt {}, der Bankumsatz ist {}", show_amount(moved), money(line)))
    for party in ("vendor", "customer"):
        if way.path == f"/{party}payments" and (held := values[party].data.get("currency_code")) != currency.label:
            name = values[party].label
            raise InputError(t("{} wird in {} geführt, die Zahlung geht nur in dieser Währung", name, held))
    for row in suggestions(masters.client, line):
        if row.get("is_best_match") and not is_document(row) and fits(line, [row]):
            words = (show_date(row["date"]), show(row["transaction_type"], "booking"), row.get("contact_name"))
            text = ", ".join(str(word) for word in (*words, row.get("reference_number")) if word)
            notes.append(t("Achtung: Zoho hat dazu schon eine passende Buchung, dann besser zuordnen: {}", text))
    body = _body(way, plan.request.body)
    search = plan.search and replace(
        plan.search, describe=lambda row, say=plan.search.describe: t("{} (dann besser zuordnen)", say(row))
    )
    return replace(
        plan,
        action=t("{} zum Bankumsatz anlegen", way.form.title),
        request=_request(line, "categorize" + way.path, body),
        preview=((t("Bankumsatz"), describe(line)), *plan.preview),
        notes=(*plan.notes, *notes),
        search=search,
        trace=Trace(_same(line, OPEN), _look(line, KINDS.get(way.path) or body["transaction_type"], values["date"])),
    )


def _filled(form: FormSpec, lines: list[dict]) -> Iterable[bool]:
    return (line.get(f.key) not in (None, "") for line in lines for f in form.lines if f.required)


def _elsewhere(way: Way, values: dict, code: str, masters: Masters) -> str:
    """The currency of the account on the other side of a transfer, if the amount has to be given in it."""
    side = {"from_account": "to_account", "to_account": "from_account"}.get(way.bank, "")
    other = values.get(side)
    held = str(other.data.get("currency_code") or "") if isinstance(other, Choice) else ""
    base = masters.base_currency().label
    if held in ("", code, base):
        return ""
    if code != base:
        raise InputError(t("Zwischen {} und {} bitte in Zoho selbst umbuchen", code, held))
    return held


def _rate(values: dict, currency: Choice, moved: Decimal, amount: Decimal, code: str, masters: Masters) -> list[str]:
    """Another currency than that of the account: what the bank has moved decides the rate."""
    name = currency.label
    if code != masters.base_currency().label:
        raise InputError(t("Das Bankkonto läuft in {}, dort geht eine Buchung in {} nur in Zoho selbst", code, name))
    if moved == amount:
        raise InputError(t("Bitte den Betrag in {} angeben, der Kurs ergibt sich dann von selbst", name))
    rate = values["exchange_rate"] = (amount / moved).quantize(Decimal("0.000001"))
    notes = [t("Kurs {} ergibt sich aus Betrag und Bankumsatz.", show_rate(rate))]
    known = to_decimal(currency.data.get("exchange_rate"))
    if known and abs(rate / known - 1) > OFF:
        notes.append(t("Achtung: In Zoho steht für {} der Kurs {}. Stimmt der Betrag?", name, show_rate(known)))
    return notes


def _body(way: Way, body: dict) -> dict:
    body = {k: v for k, v in body.items() if k in way.keys and v not in (None, "")}
    if body.get("exchange_rate") == 1:
        del body["exchange_rate"]
    if way.path == "/expenses":
        lines = body.pop("line_items")
        body["amount"] = float(sum(Decimal(str(row["amount"])) for row in lines))
        if len(lines) == 1 and not (body.get("description") and lines[0]["description"]):
            text = body.get("description") or lines[0]["description"]
            body |= {k: v for k, v in (("tax_id", lines[0]["tax_id"]), ("description", text)) if v}
        else:
            body["line_items"] = [
                {**{k: v for k, v in row.items() if v != ""}, "item_order": n} for n, row in enumerate(lines, 1)
            ]
    return body


def _look(line: dict, kind: str, day: date) -> Callable[[ZohoClient], Traced]:
    """The new booking: it is the one that names the line."""
    first = min(str(line["date"])[:10], day.isoformat())

    def look(client: ZohoClient) -> Traced:
        if _find(client, line, OPEN):
            return Traced(False, t("Der Bankumsatz ist in Zoho noch offen"))
        rows = bookings_of(client, str(line["account_id"]), _number(line), first)
        rows = [r for r in rows if r.get("transaction_type") == kind]
        # the fee of a payment may be a movement of its own, on the other side
        rows.sort(key=lambda r: r.get("debit_or_credit") != line.get("debit_or_credit"))
        if not rows:
            return Traced(False, t("Der Bankumsatz ist nicht mehr offen, aber die Buchung dazu ist nicht zu finden"))
        return Traced(True, t("Bankumsatz ist verbucht"), str(rows[0]["transaction_id"]))

    return look
