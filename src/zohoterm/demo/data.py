"""Invented books. No name, number or amount comes from the real ones."""

from __future__ import annotations

from datetime import date, timedelta

from ..months import NAMES

STAMP = "2026-01-05T08:00:00+0300"


def _accounts(base: str) -> list[dict]:
    rows = [
        ("1001", "1001_Hausbank", "bank", base),
        ("1002", "1002_Dollarbank", "bank", "USD"),
        ("1003", "1003_Handkasse", "cash", base),
        ("1004", "1004_Firmenkarte", "credit_card", base),
        ("1200", "1200_Forderungen", "accounts_receivable", ""),
        ("1500", "1500_Fahrzeuge", "fixed_asset", ""),
        ("1510", "1510_Abschreibung Fahrzeuge", "fixed_asset", ""),
        ("2010", "2010_Büromaterial", "expense", ""),
        ("2020", "2020_Reisekosten", "expense", ""),
        ("2030", "2030_Internet und Telefon", "expense", ""),
        ("2040", "2040_Beratung", "expense", ""),
        ("2050", "2050_Miete", "expense", ""),
        ("2060", "2060_Löhne", "expense", ""),
        ("2070", "2070_Abschreibung", "expense", ""),
        ("2090", "2090_Bankgebühren", "expense", ""),
        ("2095", "2095_Altes Konto", "expense", ""),
        ("2096", "2096_Bad Debt", "expense", ""),
        ("3000", "3000_Verbindlichkeiten", "accounts_payable", ""),
        ("3010", "3010_Auslagen Mitarbeiter", "other_current_liability", ""),
        ("3020", "3020_Vorsteuer und Umsatzsteuer", "other_current_liability", ""),
        ("3030", "3030_Löhne und Abgaben", "other_current_liability", ""),
        ("3500", "3500_Gezeichnetes Kapital", "equity", ""),
        ("4000", "4000_Beratungserlöse", "income", ""),
        ("4010", "4010_Produkterlöse", "income", ""),
    ]
    return [
        {
            "account_id": f"A{code}",
            "account_code": code,
            "account_name": name,
            "account_type": kind,
            "currency_code": currency,
            "currency_id": f"C-{currency}" if currency else "",
            "is_active": code != "2095",
            "is_system_account": code in ("1200", "3000", "3020"),  # those that Zoho books on by itself
            "can_show_in_ze": kind == "expense",
            "parent_account_id": "",
            "description": "",
        }
        for code, name, kind, currency in rows
    ]


def _asset_type(number: str, name: str, method: str, percent: float, months: int) -> dict:
    return {
        "fixed_asset_type_id": number,
        "fixed_asset_type_name": name,
        "depreciation_method": method,
        "depreciation_percentage": percent,
        "depreciation_frequency": "monthly",
        "total_life": months,
        "computation_type": "prorata_basis",
        "expense_account_id": "A2070",
        "expense_account_name": "2070_Abschreibung",
        "depreciation_account_id": "A1510",
        "depreciation_account_name": "1510_Abschreibung Fahrzeuge",
    }


def _asset(number: str, count: int, name: str, status: str, bought: str, cost: float, place: str) -> dict:
    return {
        **_asset_type("AT1", "Fahrzeuge", "straight_line", 0, 72),
        "fixed_asset_id": number,
        "asset_number": f"AN-{count}",
        "asset_name": name,
        "status": status,
        "asset_account_id": "A1500",
        "asset_account_name": "1500_Fahrzeuge",
        "asset_purchase_date": bought,
        "depreciation_start_date": bought,
        "asset_cost": cost,
        "dep_start_value": cost,
        "salvage_value": 0,
        "serial_no": "",
        "warranty_expiry_date": "",
        "description": "",
        "notes": "",
        "tags": [],
        "custom_fields": [{"customfield_id": "AF1", "label": "Standort", "value": place}] if place else [],
        "created_time": 1767225600000 + count,
    }


def exchange_rates(today: date, currency: dict) -> list[dict]:
    """The rates of a currency so far. The last one is what the list of currencies names."""
    if currency["is_base_currency"]:
        return []
    return [
        {
            "effective_date": (today - timedelta(days=back)).isoformat(),
            "rate": round(currency["exchange_rate"] * part, 6),
        }
        for back, part in ((92, 0.97), (61, 0.985), (30, 1))
    ]


TAG = {"tag_id": "T1", "tag_name": "Bereich", "tag_option_id": "T1A", "tag_option_name": "Beratung"}


def _contact(number: int, name: str, kind: str, currency: str, mail: str, first: str, last: str) -> dict:
    return {
        "contact_id": f"K{number:03}",
        "contact_name": name,
        "company_name": name,
        "contact_type": kind,
        "status": "active",
        "currency_code": currency,
        "currency_id": f"C-{currency}",
        "email": mail,
        "phone": f"+255 000 000 {number:03}",
        "payment_terms_label": "Netto 14",
        "payment_terms": 14,
        "notes": "",
        "website": "",
        "outstanding_receivable_amount": 0,
        "outstanding_payable_amount": 0,
        "billing_address": {"address": f"Musterweg {number}", "city": "Musterstadt", "country": "Tanzania"},
        "contact_persons": [
            {
                "contact_person_id": f"P{number:03}",
                "first_name": first,
                "last_name": last,
                "email": mail,
                "phone": "",
                "is_primary_contact": True,
            }
        ],
        "custom_fields": [],
        "bank_accounts": [],
        "created_time": STAMP,
        "last_modified_time": STAMP,
    }


def _files(name: str) -> list[dict]:
    return [{"document_id": "D1", "file_name": name, "file_size_formatted": "21 B"}]


def _tasks(*rows: tuple) -> list[dict]:
    return [
        {
            "task_id": number,
            "task_name": name,
            "description": "",
            "rate": rate,
            "budget_hours": "",
            "status": "active",
            "is_billable": not billable or billable[0],
        }
        for number, name, rate, *billable in rows
    ]


def _worker(rate: float = 0.0) -> dict:
    """The person who uses this program, on a project."""
    return {"user_id": "U1", "rate": rate, "budget_hours": "", "cost_rate": 45.0}


def _hours(today: date) -> list[dict]:
    """The hours of this week up to today and of the four weeks before, the oldest of them invoiced."""
    monday = today - timedelta(days=today.weekday())
    # day of the week, project, task, hours, note
    usual = [
        (0, "PR1", "TA2", "06:30", "Masken für den Wareneingang"),
        (0, "PR1", "TA3", "01:00", "Wochenplanung"),
        (1, "PR1", "TA2", "07:15", "Masken für den Wareneingang"),
        (2, "PR1", "TA2", "04:00", "Bestandsliste mit Filter"),
        (2, "PR2", "TA5", "03:30", "Umzug auf den neuen Rechner"),
        (3, "PR2", "TA5", "02:45", "Sicherung geprüft"),
        (3, "PR1", "TA2", "05:00", "Bestandsliste mit Filter"),
        (4, "PR1", "TA2", "06:00", "Tests und Übergabe"),
        (4, "PR1", "TA3", "00:45", "Rückblick mit dem Kunden"),
    ]
    rows = []
    for week in range(4, -1, -1):
        for weekday, project, task, hours, note in usual:
            day = monday + timedelta(days=weekday - 7 * week)
            if day <= today:
                rows.append(
                    {
                        "project_id": project,
                        "task_id": task,
                        "user_id": "U1",
                        "log_date": day.isoformat(),
                        "log_time": hours,
                        "is_billable": True,
                        "billed_status": "invoiced" if week > 2 else "unbilled",
                        "notes": note,
                    }
                )
    return rows


def _estimates(base: str, other: str, unit: float, rate: float, vat: str, today: date) -> list[dict]:
    """Quotes in every state, with the accepted ones waiting to be invoiced."""

    def day(back: int) -> str:
        return (today - timedelta(days=back)).isoformat()

    def line(name: str, text: str, price: float, quantity: float, item: str = "", **more) -> dict:
        return {"item_id": item, "name": name, "description": text, "rate": price, "quantity": quantity} | more

    tagged = {"tags": [dict(TAG)], "unit": "h"}
    rows = [
        ("K002", base, 120, "invoiced", [line("Beratung", "Einführung der Kasse", unit * 1.5, 10, "I1", tax_id=vat)]),
        ("K003", other, 75, "sent", [line("Schulungstag", "Zwei Tage in Musterstadt", 900.0, 2, "I2")]),
        (
            "K001",
            other,
            26,
            "accepted",
            [
                line("Beratung", "Umbau der Lagerverwaltung", 120.0, 24, "I1", **tagged),
                line("Reisekosten", "Pauschal", 350.0, 1),
            ],
        ),
        ("K002", base, 19, "declined", [line("Schulungstag", "Kassenschulung", unit * 9, 1, "I2", tax_id=vat)]),
        (
            "K002",
            base,
            9,
            "accepted",
            [
                line("Beratung", "Wartung je Quartal", unit * 1.5, 12, "I1", tax_id=vat),
                line("Ersatzteile", "Belegdrucker mit Kabel", unit * 4.8, 1, tax_id=vat),
            ],
        ),
        ("K001", other, 5, "sent", [line("Beratung", "Zweiter Standort", 120.0, 16, "I1", **tagged)]),
        ("K003", other, 2, "draft", [line("Schulungstag", "Sechs Tage", 900.0, 6, "I2")]),
    ]
    return [
        {
            "customer_id": customer,
            "estimate_number": f"AN-{today.year}-{n:03}",
            "date": day(back),
            "expiry_date": day(back - 30),
            "currency_id": f"C-{currency}",
            "exchange_rate": 1 if currency == base else rate,
            "is_inclusive_tax": False,
            "reference_number": f"Anfrage {300 + n}" if n % 2 else "",
            "subject_content": lines[0]["description"],
            "project_id": "PR1" if customer == "K001" else "",
            "notes": "Wir freuen uns auf Ihren Auftrag.",
            "terms": "Preise ohne Reisekosten.",
            "template_id": "V2",
            "status": status,
            "is_emailed": status != "draft",
            "line_items": lines,
        }
        for n, (customer, currency, back, status, lines) in enumerate(rows, 1)
    ]


def _orders(base: str, other: str, unit: float, rate: float, vat: str, today: date) -> list[dict]:
    """Orders to vendors in every state. "billed" is the bill for the first line."""

    def day(back: int) -> str:
        return (today - timedelta(days=back)).isoformat()

    def line(name: str, text: str, price: float, quantity: float, account: str = "A2010", **more) -> dict:
        about = {"name": name, "description": text, "rate": price, "quantity": quantity, "account_id": account}
        return {**about, "tax_id": vat, **more}

    net = "A2030"
    rows = [
        ("K011", base, 142, "billed", [line("Büromaterial", "Lieferung 6", unit * 1.2, 1)], "SB/4106"),
        ("K012", base, 84, "cancelled", [line("Richtfunk", "Antenne für den zweiten Standort", unit * 7, 1, net)]),
        (
            "K011",
            base,
            52,
            "open",
            [
                line("Büromaterial", "Lieferung 12", unit * 1.2, 1),
                line("Aktenschrank", "Abschließbar, zwei Meter hoch", unit * 3, 2),
            ],
            "SB/4112",
        ),
        (
            "K014",
            other,
            12,
            "open",
            [
                line("Handscanner", "Scanner HS-20", 180.0, 5, item_id="I3", unit="Stück", tax_id=""),
                line("Einrichtung", "Je Gerät, aus der Ferne", 25.0, 5, "A2040", tax_id=""),
            ],
        ),
        (
            "K011",
            base,
            6,
            "open",
            [
                line("Kopierpapier", "A4, 80 g, Karton", unit * 0.25, 12, tags=[dict(TAG)]),
                line("Toner", "Schwarz, für zwei Drucker", unit * 0.9, 4),
            ],
        ),
        (
            "K012",
            base,
            1,
            "draft",
            [
                line("Router", "Für den Empfang und das Lager", unit * 1.8, 2, net),
                line("Montage", "Vor Ort, ein halber Tag", unit * 1.5, 1, net),
            ],
        ),
    ]
    return [
        {
            "vendor_id": vendor,
            "purchaseorder_number": f"BE-{today.year}-{n:03}",
            "date": day(back),
            "delivery_date": day(back - 14),
            "currency_id": f"C-{currency}",
            "exchange_rate": 1 if currency == base else rate,
            "is_inclusive_tax": bool(vat) and currency == base,
            "reference_number": f"Angebot {500 + n}" if n % 2 else "",
            "notes": "Bitte die Bestellnummer auf der Rechnung nennen.",
            "terms": "Lieferung frei Haus.",
            "template_id": "V3",
            "status": status,
            "is_emailed": status != "draft",
            "documents": _files("angebot-505.pdf") if n == 5 else [],
            "line_items": lines,
            "billed": "".join(bill),
        }
        for n, (vendor, currency, back, status, lines, *bill) in enumerate(rows, 1)
    ]


def _sales_orders(base: str, other: str, unit: float, rate: float, vat: str, today: date) -> list[dict]:
    """Orders from customers in every state. "billed" is the invoice for the first line."""

    def day(back: int) -> str:
        return (today - timedelta(days=back)).isoformat()

    def line(name: str, text: str, price: float, quantity: float, item: str = "", **more) -> dict:
        return {"item_id": item, "name": name, "description": text, "rate": price, "quantity": quantity} | more

    tagged = {"tags": [dict(TAG)], "unit": "h", "project_id": "PR1"}
    rows = [
        ("K002", base, 104, 74, "open", [line("Beratung", "Kasse, Paket 8", unit * 1.5, 16, "I1")], "008"),
        ("K003", other, 90, 60, "void", [line("Schulungstag", "Zwei Tage in Musterstadt", 900.0, 2, "I2")]),
        (
            "K001",
            other,
            74,
            -20,
            "open",
            [
                line("Beratung", "Umbau der Lagerverwaltung", 120.0, 40, "I1", **tagged),
                line("Handbuch", "Druck und Bindung, je Stück", 18.5, 30),
            ],
            "010",
        ),
        ("K003", other, 33, 4, "open", [line("Schulungstag", "Grundkurs Lager", 900.0, 3, "I2")]),
        (
            "K002",
            base,
            8,
            -14,
            "open",
            [
                line("Beratung", "Wartung je Quartal", unit * 1.5, 12, "I1", tax_id=vat),
                line("Ersatzteile", "Belegdrucker mit Kabel", unit * 4.8, 2, tax_id=vat),
            ],
        ),
        (
            "K001",
            other,
            1,
            -45,
            "draft",
            [
                line("Beratung", "Zweiter Standort", 120.0, 16, "I1", **tagged),
                line("Reisekosten", "Pauschal", 350.0, 1, project_id="PR1"),
            ],
        ),
    ]
    return [
        {
            "customer_id": customer,
            "salesorder_number": f"AU-{today.year}-{n:03}",
            "date": day(back),
            "shipment_date": day(until),
            "currency_id": f"C-{currency}",
            "exchange_rate": 1 if currency == base else rate,
            "is_inclusive_tax": False,
            "reference_number": f"Abruf {200 + n}" if n % 2 else "",
            "notes": "Wir bestätigen Ihren Auftrag wie folgt.",
            "terms": "Lieferung frei Haus, Zahlung 14 Tage nach Rechnung.",
            "template_id": "V4",
            "delivery_method": "Kurier" if n == 3 else "",
            "status": status,
            "is_emailed": status != "draft",
            "documents": _files("auftrag-kilima.pdf") if n == 5 else [],
            "line_items": lines,
            "billed": "".join(f"RE-{today.year}-{one}" for one in billed),
        }
        for n, (customer, currency, back, until, status, lines, *billed) in enumerate(rows, 1)
    ]


def _credits(base: str, other: str, unit: float, rate: float, vat: str, today: date) -> tuple[list[dict], list[dict]]:
    """Credit notes for customers and credits from vendors, in every state. The first of each is used up."""

    def day(back: int) -> str:
        return (today - timedelta(days=back)).isoformat()

    def hours(quantity: float, price: float, text: str, **more) -> dict:
        line = {"item_id": "I1", "name": "Beratung", "description": text, "rate": price, "quantity": quantity}
        return line | {"account_id": "A4000"} | more

    tagged = {"tags": [dict(TAG)], "unit": "h", "project_id": "PR1"}
    given = [
        ("K003", other, 118, "open", f"RE-{today.year}-006", hours(3, 120.0, "Termin ausgefallen")),
        ("K003", other, 61, "void", "", hours(1, 120.0, "Doppelt berechnet")),
        ("K002", base, 24, "open", f"RE-{today.year}-011", hours(2, unit * 1.5, "Nachlass nach Reklamation")),
        ("K001", other, 11, "open", "", hours(1, 90.0, "Kulanz", **tagged)),
        ("K001", other, 3, "draft", f"RE-{today.year}-013", hours(4, 120.0, "Weniger Stunden geleistet", **tagged)),
    ]
    taken = [
        ("K011", 112, "open", "SB/4106", "A2010", 0.2, "Zwei Kartons zurück"),
        ("K011", 70, "void", "", "A2010", 0.1, "Falsch erfasst"),
        ("K013", 33, "open", "HI/4111", "A2050", 0.9, "Mietminderung wegen Wasserschaden"),
        ("K012", 8, "open", "", "A2030", 0.15, "Ausfall der Leitung"),
    ]
    customers = [
        {
            "customer_id": customer,
            "creditnote_number": f"GS-{today.year}-{n:03}",
            "date": day(back),
            "currency_id": f"C-{currency}",
            "exchange_rate": 1 if currency == base else rate,
            "is_inclusive_tax": False,
            "reference_number": reference,
            "notes": "Bitte bei der nächsten Zahlung abziehen." if status == "open" and n > 1 else "",
            "terms": "",
            "template_id": "V3",
            "status": status,
            "is_emailed": n == 1,
            "line_items": [line],
        }
        for n, (customer, currency, back, status, reference, line) in enumerate(given, 1)
    ]
    vendors = [
        {
            "vendor_id": vendor,
            "vendor_credit_number": f"LG-{today.year}-{n:03}",
            "date": day(back),
            "currency_id": f"C-{base}",
            "exchange_rate": 1,
            "is_inclusive_tax": bool(vat),
            "reference_number": reference,
            "notes": "",
            "status": status,
            "line_items": [
                {"account_id": account, "description": text, "rate": unit * share, "quantity": 1, "tax_id": vat}
            ],
        }
        for n, (vendor, back, status, reference, account, share, text) in enumerate(taken, 1)
    ]
    # both have paid the rest of a document that was paid short by the same amount
    customers[0]["covers"] = vendors[0]["covers"] = 5
    return customers, vendors


def _recurring(base: str, other: str, unit: float, vat: str, today: date) -> dict[str, list[dict]]:
    """What comes back by itself: running, stopped and over."""

    def day(back: int) -> str:
        return (today - timedelta(days=back)).isoformat()

    def turn(name: str, every: int, often: str, start: int, end: int | None = None, status: str = "", **more) -> dict:
        about = {"recurrence_name": name, "repeat_every": every, "recurrence_frequency": often, "status": status}
        return {**about, "start_date": day(start), "end_date": "" if end is None else day(end), **more}

    def hours(quantity: float, price: float, text: str, **more) -> dict:
        line = {"item_id": "I1", "name": "Beratung", "description": text, "rate": price, "quantity": quantity}
        return line | {"account_id": "A4000"} | more

    def sale(customer: str, currency: str, days: int, *lines: dict) -> dict:
        about = {"customer_id": customer, "currency_id": f"C-{currency}", "is_inclusive_tax": False}
        terms = {"payment_terms": days, "payment_terms_label": f"Net {days}"}
        return {**about, **terms, "notes": "Vielen Dank für den Auftrag.", "line_items": list(lines)}

    def purchase(vendor: str, account: str, share: float, text: str) -> dict:
        line = {"account_id": account, "description": text, "rate": unit * share, "quantity": 1, "tax_id": vat}
        about = {"vendor_id": vendor, "currency_id": f"C-{base}", "is_inclusive_tax": bool(vat)}
        return {**about, "payment_terms": 14, "payment_terms_label": "Net 14", "notes": "", "line_items": [line]}

    def outgo(account: str, through: str, share: float, text: str, **more) -> dict:
        about = {"account_id": account, "paid_through_account_id": through, "currency_id": f"C-{base}"}
        return {**about, "amount": unit * share, "is_inclusive_tax": True, "tax_id": "", "description": text, **more}

    tagged = {"tags": [dict(TAG)], "unit": "h", "project_id": "PR1"}
    care = hours(6, unit * 1.5, "Wartung der Kasse", tax_id=vat)
    return {
        "recurringinvoices": [
            turn("Wartung Kilima", 1, "months", 140, **sale("K002", base, 14, care)),
            turn(
                "Betreuung Nordlicht",
                2,
                "weeks",
                100,
                **sale("K001", other, 30, hours(8, 120.0, "Betreuung", **tagged)),
            )
            | {"reference_number": "BE-4711"},
            turn(
                "Schulung Uferwind",
                3,
                "months",
                200,
                None,
                "stop",
                **sale("K003", other, 14, hours(7, 120.0, "Auffrischung")),
            ),
            turn("Hotline Uferwind", 1, "months", 400, 35, **sale("K003", other, 14, hours(2, 120.0, "Hotline"))),
        ],
        "recurringbills": [
            turn("Miete Büro", 1, "months", 310, **purchase("K013", "A2050", 6.0, "Miete")),
            turn("Internet Büro", 1, "months", 95, **purchase("K012", "A2030", 0.9, "Anschluss und Leitung")),
            turn("Kopierer", 3, "months", 260, None, "stop", **purchase("K011", "A2010", 1.2, "Wartung Kopierer")),
        ],
        "recurringexpenses": [
            turn("Kontoführung", 1, "months", 170, **outgo("A2090", "A1001", 0.125, "Hausbank")),
            turn(
                "Mobilfunk",
                1,
                "months",
                64,
                **outgo("A2030", "A1004", 0.3, "Tarif im Büro", vendor_id="K012", tax_id=vat),
            ),
            turn("Domain und Postfächer", 1, "years", 500, **outgo("A2030", "A1004", 0.8, "Jahresgebühr")),
            turn("Fachzeitschrift", 2, "weeks", 90, None, "stop", **outgo("A2010", "A1003", 0.05, "Abonnement")),
        ],
    }


def bank_lines(company: str, today: date) -> list[dict]:
    """What the banks report and nobody has booked yet.

    "of" names the bookings behind a line by their references, "open" the invoice or bill it pays.
    """
    unit = 100_000 if company == "muster" else 40
    old, late = f"RE-{today.year}-010", f"RE-{today.year}-011"
    toner = ("Savanne Bürobedarf Ltd", "Kartenzahlung Toner", "POS 5501")
    rows = [
        # account, days ago, in or out, what it is about, payee, text, reference
        ("A1001", 13, "out", {"of": ["Q-9028"]}, *toner),
        ("A1001", 34, "out", {"of": ["Q-9022", "Q-9025"]}, "", "Sammelbuchung Karte", "POS 5480"),
        ("A1001", 9, "out", {"open": "HI/4111"}, "Hafenblick Immobilien", "Überweisung HI/4111", "TT 7004"),
        ("A1001", 6, "in", {"open": late}, "Kilima Handels Ltd", late, "TT 7011"),
        ("A1001", 5, "out", {"amount": unit * 1.5}, "", "Barabhebung am Automaten", "ATM 118"),
        ("A1001", 2, "in", {"amount": unit * 0.034}, "", "Habenzinsen", ""),
        ("A1001", 1, "out", {"amount": unit * 0.125}, "", "Kontoführung", ""),
        ("A1002", 4, "in", {"open": old, "less": 25.0}, "Nordlicht Beratung GmbH", old, "SWIFT 88"),
        ("A1004", 6, "out", {"of": ["Q-9029"]}, "", "Taxi", "4471"),
        ("A1001", 13, "out", {"of": ["Q-9028"], "status": "excluded"}, *toner),
    ]
    return [
        {
            "account_id": account,
            "date": (today - timedelta(days=back)).isoformat(),
            "debit_or_credit": "debit" if way == "in" else "credit",
            "payee": payee,
            "description": text,
            "reference_number": reference,
            **about,
        }
        for account, back, way, about, payee, text, reference in rows
        if company == "muster" or account != "A1002"  # there the customer pays in another currency
    ]


def books(company: str, today: date) -> dict[str, list[dict]]:
    """Raw documents per API path, as a person would have entered them."""
    base = "TZS" if company == "muster" else "USD"
    unit = 100_000 if base == "TZS" else 40
    other = "USD" if base == "TZS" else "EUR"
    rate = 2500.0 if base == "TZS" else 1.1

    def day(back: int) -> str:
        return (today - timedelta(days=back)).isoformat()

    currencies = [
        {
            "currency_id": f"C-{code}",
            "currency_code": code,
            "currency_name": name,
            "exchange_rate": 1.0 if code == base else value,
            "is_base_currency": code == base,
            "effective_date": day(30),
            "price_precision": 2,
        }
        for code, name, value in (
            ("TZS", "Tanzanian Shilling", 0.0004),
            ("USD", "US Dollar", 2500.0),
            ("EUR", "Euro", 2750.0 if base == "TZS" else 1.1),
        )
    ]
    contacts = [
        _contact(1, "Nordlicht Beratung GmbH", "customer", other, "rechnung@nordlicht.example", "Nele", "Nord"),
        _contact(2, "Kilima Handels Ltd", "customer", base, "accounts@kilima.example", "Asha", "Muster"),
        _contact(3, "Uferwind AG", "customer", other, "buchhaltung@uferwind.example", "Uwe", "Ufer"),
        _contact(11, "Savanne Bürobedarf Ltd", "vendor", base, "sales@savanne.example", "Sam", "Papier"),
        _contact(12, "Baobab Netz Ltd", "vendor", base, "billing@baobab.example", "Bea", "Baum"),
        _contact(13, "Hafenblick Immobilien", "vendor", base, "miete@hafenblick.example", "Hanna", "Hafen"),
        _contact(14, "Wolkenwerk Software Inc", "vendor", other, "invoices@wolkenwerk.example", "Willi", "Wolke"),
    ]
    second = {"contact_person_id": "P101", "first_name": "Ole", "last_name": "Nord", "email": "ole@nordlicht.example"}
    contacts[0]["contact_persons"].append({**second, "phone": "", "is_primary_contact": False})
    contacts[0]["custom_fields"] = [{"customfield_id": "KF3", "label": "Tax Number", "value": "XX 100 200 300"}]
    contacts[1]["custom_fields"] = [
        {"customfield_id": "KF1", "label": "TIN No", "value": "300100200"},
        {"customfield_id": "KF2", "label": "VRN", "value": "40100200K"},
    ]
    taxes = (
        []
        if company == "beispiel"
        else [
            {"tax_id": "T18", "tax_name": "VAT", "tax_percentage": 18.0, "tax_type": "tax", "status": "Active"},
            {"tax_id": "T0", "tax_name": "Zero Rate", "tax_percentage": 0.0, "tax_type": "tax", "status": "Active"},
        ]
    )
    vat = "T18" if taxes else ""

    invoices, bills, expenses, journals = [], [], [], []
    for n in range(1, 15):
        customer, currency = ("K001", other) if n % 3 == 1 else ("K002", base) if n % 3 == 2 else ("K003", other)
        price = 120.0 if currency == other else unit * 1.5
        invoices.append(
            {
                "customer_id": customer,
                "invoice_number": f"RE-{today.year}-{n:03}",
                "date": day(230 - 16 * n),
                "due_date": day(216 - 16 * n),
                "currency_id": f"C-{currency}",
                "exchange_rate": 1 if currency == base else rate,
                "is_inclusive_tax": False,
                "reference_number": f"PO-{700 + n}",
                "notes": "Vielen Dank für den Auftrag.",
                "terms": "Zahlbar ohne Abzug." + (f"\nPreisliste Stand {n:02}" if customer == "K001" else ""),
                "subject_content": f"Beratung Monat {n}",
                "template_id": "V1",
                # the order number stays, the other one is new on every invoice
                "custom_fields": ([{"customfield_id": "RF1", "value": "BE-4711"}] if customer == "K001" else [])
                + ([{"customfield_id": "RF2", "value": f"PN-{8000 + 7 * n}"}] if n != 14 else []),
                "status": "draft" if n == 14 else "sent",
                "reminders_sent": 1 if n == 12 else 0,
                "last_reminder_sent_date": day(17) if n == 12 else "",
                "next_reminder_date_formatted": (today + timedelta(6)).strftime("%d.%m.%Y") if n == 13 else "",
                "line_items": [
                    {
                        "item_id": "I1",
                        "name": "Beratung",
                        "description": f"Leistungspaket {n}"
                        + ("\nTermine nach Absprache" if customer == "K001" else ""),
                        **({"project_id": "PR1", "tags": [dict(TAG)]} if customer == "K001" else {}),
                        "rate": price,
                        "quantity": 8 + n,
                        "account_id": "A4000",
                        "tax_id": "",
                    },
                    {
                        "item_id": "",
                        "name": "Überweisungsgebühr",
                        "description": "",
                        "rate": 35.0 if currency == other else unit / 10,
                        "quantity": 1,
                        "account_id": "A4000",
                        "tax_id": "",
                    },
                ],
            }
        )
        vendor, account, amount = [("K011", "A2010", 1.2), ("K012", "A2030", 0.9), ("K013", "A2050", 6.0)][n % 3]
        bills.append(
            {
                "vendor_id": vendor,
                "bill_number": f"{['SB', 'BN', 'HI'][n % 3]}/{4100 + n}",
                "date": day(225 - 15 * n),
                "due_date": day(195 - 15 * n),
                "currency_id": f"C-{base}",
                "exchange_rate": 1,
                "is_inclusive_tax": bool(vat),
                "reference_number": "",
                "notes": "",
                "status": "open",
                "documents": [] if n % 4 == 0 else _files(f"rechnung-{4100 + n}.pdf"),
                "line_items": [
                    {
                        "account_id": account,
                        "description": f"Lieferung {n}",
                        "rate": unit * amount,
                        "quantity": 1,
                        "tax_id": vat,
                    }
                ],
            }
        )
    for n in range(1, 31):
        account, text, amount = [
            ("A2010", "Papier und Toner", 0.45),
            ("A2020", "Taxi zum Kunden", 0.2),
            ("A2030", "Datenpaket", 0.3),
            ("A2090", "Kontoführung", 0.05),
        ][n % 4]
        expenses.append(
            {
                "date": day(210 - 7 * n),
                "account_id": account,
                "paid_through_account_id": ["A1003", "A1001", "A1004"][n % 3],
                "vendor_id": "K011" if account == "A2010" else "",
                "currency_id": f"C-{base}",
                "exchange_rate": 1,
                "is_inclusive_tax": True,
                "payment_mode": ["Cash", "Bank Transfer", "Credit Card"][n % 3],
                "reference_number": f"Q-{9000 + n}",
                "description": text,
                "documents": [] if n in (1, 30) or n % 4 == 3 else _files(f"quittung-{9000 + n}.pdf"),
                "line_items": [
                    {
                        "account_id": account,
                        "description": text,
                        "amount": round(unit * amount + n * unit / 400, 2),
                        "tax_id": vat if account == "A2010" else "",
                    }
                ],
            }
        )
    opening = [
        ("A1001", "debit", 90.0),
        ("A1002", "debit", 60.0),
        ("A1003", "debit", 5.0),
        ("A1500", "debit", 45.0),
        ("A3500", "credit", 200.0),
    ]
    journals.append(
        {
            "journal_date": day(360),
            "reference_number": "Eröffnung",
            "notes": "Eröffnungsbestände",
            "line_items": [
                {"account_id": a, "debit_or_credit": side, "amount": unit * x, "description": "Eröffnung"}
                for a, side, x in opening
            ],
        }
    )
    for n in range(1, 7):
        journals.append(
            {
                "journal_date": day(200 - 30 * n),
                "reference_number": f"Abgrenzung {n:02}",
                "notes": "Miete anteilig",
                "line_items": [
                    {"account_id": "A2050", "debit_or_credit": "debit", "amount": unit, "description": "Miete"},
                    {"account_id": "A3010", "debit_or_credit": "credit", "amount": unit, "description": "Miete"},
                ],
            }
        )
    # what comes back every month: the texts name the month, some amounts stay and some do not
    end = today.replace(day=1) - timedelta(days=1)
    for n in range(4):
        month, year = NAMES["de"][end.month - 1], end.year
        wages = [
            ("A2060", "debit", 9.0, "Büro", True),
            ("A2060", "debit", 6.0 - n * 0.5, "Lager", True),
            ("A3030", "credit", 15.0 - n * 0.5, "Auszahlung und Abgaben", False),
        ]
        journals.append(
            {
                "journal_date": end.isoformat(),
                "reference_number": f"Löhne {month} {year % 100}",
                "notes": f"Löhne {end.month:02}/{year}",
                "line_items": [
                    {"account_id": a, "debit_or_credit": side, "amount": unit * x, "description": text}
                    | ({"tags": [dict(TAG)]} if tagged else {})
                    for a, side, x, text, tagged in wages
                ],
            }
        )
        journals.append(
            {
                "journal_date": end.isoformat(),
                "reference_number": f"AfA {year}-{end.month:02}",
                "notes": f"Abschreibung {month} {year}, Anlagenliste vom {today.replace(day=1) - timedelta(days=20)}",
                "line_items": [
                    {"account_id": a, "debit_or_credit": side, "amount": unit * 0.75, "description": f"AfA {month}"}
                    for a, side in (("A2070", "debit"), ("A1510", "credit"))
                ],
            }
        )
        end = end.replace(day=1) - timedelta(days=1)
    transfers = [
        {
            "transaction_type": "transfer_fund",
            "from_account_id": "A1001",
            "to_account_id": "A1003",
            "currency_id": f"C-{base}",
            "amount": unit * 1.0,
            "exchange_rate": 1,
            "date": day(40 * n),
            "reference_number": f"BAR-{n}",
            "description": "Kasse aufgefüllt",
        }
        for n in range(1, 4)
    ]
    customers, vendors = _credits(base, other, unit, rate, vat, today)
    return {
        "settings/currencies": currencies,
        "settings/taxes": taxes,
        "settings/fields": [
            {"field_id": "VF1", "label": "TIN No", "data_type": "number", "entity": "vendor", "is_active": True},
            {"field_id": "VF2", "label": "VRN", "data_type": "string", "entity": "vendor", "is_active": True},
            {"field_id": "VF3", "label": "Tax Number", "data_type": "string", "entity": "vendor", "is_active": True},
            {"field_id": "KF1", "label": "TIN No", "data_type": "number", "entity": "contact", "is_active": True},
            {"field_id": "KF2", "label": "VRN", "data_type": "string", "entity": "contact", "is_active": True},
            {"field_id": "KF3", "label": "Tax Number", "data_type": "string", "entity": "contact", "is_active": True},
            {
                "field_id": "RF1",
                "label": "Bestellnummer",
                "data_type": "string",
                "entity": "invoice",
                "is_active": True,
            },
            {"field_id": "RF2", "label": "Prüfnummer", "data_type": "string", "entity": "invoice", "is_active": True},
            {
                "field_id": "AF1",
                "label": "Standort",
                "data_type": "dropdown",
                "entity": "fixed_asset",
                "is_active": True,
                "values": [{"name": "Büro"}, {"name": "Lager"}],
            },
            {
                "field_id": "AF2",
                "label": "Kennzeichen",
                "data_type": "string",
                "entity": "fixed_asset",
                "is_active": True,
            },
        ],
        "chartofaccounts": _accounts(base),
        "contacts": contacts,
        "projects": [
            {
                "project_id": "PR1",
                "project_name": "Leuchtturm",
                "customer_name": "Nordlicht Beratung GmbH",
                "customer_id": "K001",
                "status": "active",
                "billing_type": "based_on_task_hours",
                "rate": 0.0,
                "currency_code": other,
                "total_hours": "148:30",
                "description": "Warenwirtschaft für das neue Lager",
                "budget_type": "total_project_hours",
                "budget_hours": "200",
                "users": [_worker()],
                "tasks": _tasks(("TA1", "Konzept", 140.0), ("TA2", "Umsetzung", 120.0), ("TA3", "Abstimmung", 95.0)),
            },
            {
                "project_id": "PR2",
                "project_name": "Bootshaus",
                "customer_name": "Uferwind AG",
                "customer_id": "K003",
                "status": "active",
                "billing_type": "based_on_project_hours",
                "rate": 110.0,
                "currency_code": other,
                "total_hours": "36:15",
                "description": "",
                "users": [_worker()],
                "tasks": _tasks(("TA4", "Schulung", 0.0), ("TA5", "Wartung", 0.0), ("TA6", "Reisezeit", 0.0, False)),
            },
        ],
        "invoices": invoices,
        "bills": bills,
        "expenses": expenses,
        "journals": journals,
        "banktransactions": transfers,
        "customerpayments": [
            {
                "customer_id": invoices[i]["customer_id"],
                "payment_mode": "Bank Transfer",
                "pay": i,
                # one customer pays late and later every time, one in time, one early
                "date": day(200 - 16 * i - [3, -1, 0, 9, 0, -4, 20, 0, -6][i]),
                "reference_number": f"EING-{i + 1}",
                "account_id": "A1001",
                "currency_id": invoices[i]["currency_id"],
                "exchange_rate": invoices[i]["exchange_rate"],
                # one customer paid a little less, and the rest was written off three weeks later
                **({"short": 15.0, "written_off": day(200 - 16 * i - 21)} if i == 2 else {}),
                **({"short": 360.0} if i == 5 else {}),  # a credit note covers the rest
            }
            for i in range(9)
        ],
        "vendorpayments": [
            {
                "vendor_id": bills[i]["vendor_id"],
                "payment_mode": "Bank Transfer",
                "pay": i,
                "date": day(200 - 15 * i),
                "reference_number": f"AUSG-{i + 1}",
                **({"short": unit * 0.2} if i == 5 else {}),  # and here a vendor credit
                "paid_through_account_id": "A1001",
                "currency_id": f"C-{base}",
                "exchange_rate": 1,
            }
            for i in range(8)
        ],
        "items": []
        if company == "beispiel"
        else [
            {
                "item_id": "I1",
                "name": "Beratung",
                "group_id": "GI1",
                "attribute_name1": "",
                "attribute_option_name1": "",
                "has_variant": False,
                "description": "Beratungsstunde",
                "rate": 120.0,
                "unit": "h",
                "sku": "BER-1",
                "product_type": "service",
                "item_type": "sales",
                "status": "active",
                "account_id": "A4000",
                "account_name": "4000_Beratungserlöse",
            },
            {
                "item_id": "I2",
                "name": "Schulungstag",
                "group_id": "GI2",
                "attribute_name1": "",
                "attribute_option_name1": "",
                "has_variant": False,
                "description": "Schulung vor Ort",
                "rate": 900.0,
                "unit": "Tag",
                "sku": "",
                "product_type": "service",
                "item_type": "sales",
                "status": "active",
                "account_id": "A4000",
                "account_name": "4000_Beratungserlöse",
            },
            {
                "item_id": "I3",
                "name": "Handscanner",
                "group_id": "GI3",
                "attribute_name1": "",
                "attribute_option_name1": "",
                "has_variant": False,
                "description": "Handscanner für das Lager",
                "rate": 260.0,
                "unit": "Stück",
                "sku": "HS-20",
                "product_type": "goods",
                "item_type": "sales_and_purchases",
                "status": "active",
                "account_id": "A4000",
                "account_name": "4000_Beratungserlöse",
                "purchase_rate": 180.0,
                "purchase_description": "Scanner HS-20",
                "purchase_account_id": "A2010",
                "purchase_account_name": "2010_Büromaterial",
                "hsn_or_sac": "8471",
            },
        ],
        "users": [
            {
                "user_id": "U1",
                "name": "Demo Nutzer",
                "email": "demo@terminal.example",
                "user_role": "Admin",
                "status": "active",
                "is_current_user": True,
            },
            {
                "user_id": "U2",
                "name": "Erika Beispiel",
                "email": "erika@terminal.example",
                "user_role": "Staff",
                "status": "inactive",
                "is_current_user": False,
            },
            {
                "user_id": "U3",
                "name": "Max Muster",
                "email": "max@terminal.example",
                "user_role": "Staff",
                "status": "invited",
                "is_current_user": False,
            },
        ],
        "fixedassettypes": [
            _asset_type("AT1", "Fahrzeuge", "straight_line", 0, 72),
            _asset_type("AT2", "Büroausstattung", "declining_method", 30, 60),
        ],
        "fixedassets": []
        if company == "beispiel"
        else [
            # what has been written off so far is in the journals
            _asset("F1", 1, "Lieferwagen", "active", day(360), unit * 45, "Lager"),
            _asset("F2", 2, "Anhänger", "draft", day(20), unit * 6, ""),
        ],
        "estimates": _estimates(base, other, unit, rate, vat, today),
        "creditnotes": customers,
        "vendorcredits": vendors,
        **_recurring(base, other, unit, vat, today),
        "projects/timeentries": _hours(today),
        "purchaseorders": _orders(base, other, unit, rate, vat, today),
        "salesorders": _sales_orders(base, other, unit, rate, vat, today),
    }


def _asked(person: dict, status: str) -> dict:
    """What an advance and a trip have in common: whose it is, and who decides."""
    decided = status != "draft"
    return {
        "user_id": person["user_id"],
        "user_name": person["name"],
        "user_email": person["email"],
        "status": status,
        "approver_id": "U1" if decided else "",
        "approver_name": "Demo Nutzer" if decided else "",
        "last_modified_time": STAMP,
    }


def _advance(
    number: str, person: dict, day: date, reference: str, note: str, amount: float, status: str, trip: tuple[str, ...]
) -> dict:
    """One advance. None names an account, so that the books of the demo stay as they are."""
    return {
        "advance_payment_id": number,
        **_asked(person, status),
        "date": day.isoformat(),
        "reference_number": reference,
        "notes": note,
        "amount": amount,
        "currency_id": "C-TZS",
        "currency_code": "TZS",
        "exchange_rate": 1.0,
        "account_id": "",
        "account_name": "",
        "advance_status": "unreported",
        **dict(zip(("trip_id", "trip_number", "trip_name"), trip, strict=True)),
    }


def _trip(number: str, person: dict, name: str, status: str, purpose: str, legs: list[tuple[str, dict]]) -> dict:
    abroad = number == "TR2"
    days = [day for _, leg in legs for key, day in leg.items() if key.endswith("_date")]
    budget = {"amount": 1200000.0 if abroad else 350000.0, "currency_id": "C-TZS", "currency_code": "TZS"}
    return {
        "trip_id": number,
        "trip_number": f"TRIP-{int(number[2:]):05}",
        "trip_name": name,
        **_asked(person, status),
        "travel_type": "international" if abroad else "domestic",
        "destination_country_code": "KE" if abroad else "",
        "is_visa_required": False,
        "business_purpose": purpose,
        "start_date": min(days),
        "end_date": max(days),
        "budget": {**budget, "exchange_rate": 1.0},
        "itineraries": [
            {"itinerary_id": f"{number}-{i}", "travel_mode": mode, mode: leg, "description": ""}
            for i, (mode, leg) in enumerate(legs, 1)
        ],
    }


def expense(today: date) -> dict[str, list[dict]]:
    """Zoho Expense: one reimbursed report, an own draft for the running month, and two expenses in no report.

    Two reports of colleagues come with it: one waits for approval, the other one for its money. An advance is free to
    be set off against the draft, and of advances and trips one of a colleague waits for approval.
    """
    first = today.replace(day=1)
    before = first - timedelta(days=1)
    next_month = (first + timedelta(days=32)).replace(day=1)
    reports = [
        {
            "report_id": "R1",
            "report_number": "ER-00001",
            "report_name": f"Auslagen {before:%m/%Y}",
            "status": "reimbursed",
            "start_date": before.replace(day=1).isoformat(),
            "end_date": before.isoformat(),
        },
        {
            "report_id": "R2",
            "report_number": "ER-00002",
            "report_name": f"Auslagen {first:%m/%Y}",
            "status": "draft",
            "start_date": first.isoformat(),
            "end_date": (next_month - timedelta(days=1)).isoformat(),
        },
        {
            "report_id": "R3",
            "report_number": "ER-00003",
            "report_name": f"Kundenbesuche {before:%m/%Y}",
            "status": "submitted",
            "start_date": before.replace(day=1).isoformat(),
            "end_date": before.isoformat(),
            "submitted_by": "U3",
            "submitter_name": "Max Muster",
            "submitter_email": "max@terminal.example",
            "submitted_date": before.isoformat(),
            "approver_id": "U1",
            "approver_name": "Demo Nutzer",
        },
        {
            "report_id": "R4",
            "report_number": "ER-00004",
            "report_name": f"Messe {before:%m/%Y}",
            "status": "approved",
            "start_date": before.replace(day=1).isoformat(),
            "end_date": before.isoformat(),
            "submitted_by": "U4",
            "submitter_name": "Frieda Freigabe",
            "submitter_email": "frieda@terminal.example",
            "submitted_date": before.isoformat(),
            "approver_id": "U1",
            "approver_name": "Demo Nutzer",
        },
    ]
    for r in reports:
        usual = {
            "submitted_by": "U1",
            "submitter_name": "Demo Nutzer",
            "submitter_email": "demo@terminal.example",
            "approver_id": "",
            "approver_name": "",
            "currency_code": "TZS",
            "currency_id": "C-TZS",
            "last_modified_time": STAMP,
        }
        r.update({**usual, **r})
    merchants = [
        {"merchant_id": f"M{i}", "merchant_name": n, "status": "active"}
        for i, n in enumerate(("Taxi Pwani", "Hotel Seeblick", "Café Mwezi", "Papierladen am Markt"), 1)
    ]
    categories = [
        {"category_id": f"A{code}", "category_name": name, "status": "active"}
        for code, name in (
            ("2010", "2010_Büromaterial"),
            ("2020", "2020_Reisekosten"),
            ("2030", "2030_Internet und Telefon"),
        )
    ]
    expenses = []
    for n in range(10):
        month = before if n < 6 else today
        when = month.replace(day=min(1 + 3 * n, month.day)) if n < 6 else first
        if n > 7:  # taken with the phone and not put into a report yet
            when = min(first + timedelta(days=n - 6), today)
        expenses.append(
            {
                "date": when.isoformat(),
                "merchant_id": f"M{n % 4 + 1}",
                "report_id": "R1" if n < 6 else "R2" if n < 8 else "",
                "payment_mode": ["Cash", "M-Pesa"][n % 2],
                "currency_id": "C-TZS",
                "is_reimbursable": True,
                "is_inclusive_tax": True,
                "reference_number": f"B-{n + 1}",
                "description": "",
                "custom_fields": [{"customfield_id": "CF1", "label": "Control Number", "value": f"99{n}"}],
                "line_items": [
                    {
                        "category_id": ["A2020", "A2010"][n % 2],
                        "amount": 12000.0 + 1500 * n,
                        "tax_id": "",
                        "description": "Auslage",
                    }
                ],
            }
        )
    for reference, report_id, who, amount, receipt in (
        ("M-1", "R3", "Max Muster", 45000.0, True),
        ("M-2", "R3", "Max Muster", 18000.0, False),
        ("F-1", "R4", "Frieda Freigabe", 95000.0, True),
        ("F-2", "R4", "Frieda Freigabe", 22500.0, True),
    ):
        expenses.append(
            {
                "date": before.replace(day=12 if reference.endswith("1") else 14).isoformat(),
                "merchant_id": "M2" if amount > 40000 else "M1",
                "report_id": report_id,
                "created_by_name": who,
                "payment_mode": "Cash",
                "currency_id": "C-TZS",
                "is_reimbursable": True,
                "is_inclusive_tax": True,
                "reference_number": reference,
                "description": "",
                "documents": _files(f"{reference}.pdf") if receipt else [],
                "line_items": [{"category_id": "A2020", "amount": amount, "tax_id": "", "description": "Auslage"}],
            }
        )
    users = [
        {
            "user_id": f"U{i}",
            "name": name,
            "email": mail,
            "status": status,
            "user_role": role,
            "can_approve": role != "submitter",
            "is_current_user": i == 1,
            "default_approver_id": "U4" if i != 4 else "",
            "default_approver_name": "Frieda Freigabe" if i != 4 else "",
        }
        for i, (name, mail, status, role) in enumerate(
            (
                ("Demo Nutzer", "demo@terminal.example", "active", "admin"),
                ("Erika Beispiel", "erika@terminal.example", "inactive", "approver"),
                ("Max Muster", "max@terminal.example", "active", "submitter"),
                ("Frieda Freigabe", "frieda@terminal.example", "active", "approver"),
            ),
            1,
        )
    ]
    # number, person, day, reference, note, amount, status, trip
    advances = (
        ("V1", users[0], before, "VOR-1", "Reisevorschuss", 30000.0, "approved", ("TR1", "TRIP-00001", "Kundenbesuch")),
        ("V2", users[0], first, "VOR-2", "Messe, Anzahlung Stand", 150000.0, "draft", ("", "", "")),
        ("V3", users[2], first, "VOR-3", "Fahrten zu Kunden", 80000.0, "submitted", ("", "", "")),
    )
    nights = {"check_in_date": before.replace(day=5).isoformat(), "check_out_date": before.replace(day=8).isoformat()}
    there = {"departure_city": "Dar es Salaam", "departure_date": nights["check_in_date"], "arrival_city": "Dodoma"}
    fair = {"departure_date": next_month.isoformat()}
    stand = {"pick_up_location": "Dodoma", "pick_up_date": next_month.isoformat()}
    trips = (
        (
            "TR1",
            users[0],
            "Kundenbesuch",
            "approved",
            "Gespräche vor Ort",
            [("bus", there), ("hotel", {**nights, "city": "Dodoma"})],
        ),
        (
            "TR2",
            users[0],
            "Messe in Nairobi",
            "draft",
            "Stand und Vorträge",
            [("flight", {**fair, "departure_airport_code": "DAR", "arrival_airport_code": "NBO"})],
        ),
        (
            "TR3",
            users[2],
            "Montage in Dodoma",
            "submitted",
            "Aufbau beim Kunden",
            [("car", {**stand, "drop_off_location": "Dodoma", "drop_off_date": next_month.replace(day=3).isoformat()})],
        ),
    )
    return {
        "users": users,
        "expensereports": reports,
        "merchants": merchants,
        "expensecategories": categories,
        "expenses": expenses,
        "advancepayments": [_advance(*row) for row in advances],
        "trips": [_trip(*row) for row in trips],
    }
