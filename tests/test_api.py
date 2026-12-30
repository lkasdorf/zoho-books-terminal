import threading

import pytest

from zohoterm import api
from zohoterm.api import ApiError, Permit, QuotaReached, Request
from zohoterm.demo.server import Fault
from zohoterm.modules import JOINED, MODULES, label_of, module_of
from zohoterm.session import Query, load_next, load_page, load_record
from zohoterm.values import InputError, without_receipt

# lists the rebuilt Zoho fills
FILLED = [
    m
    for m in MODULES.values()
    if m.key
    not in (
        "creditnotes",
        "recurringinvoices",
        "vendorcredits",
        "purchaseorders",
        "recurringbills",
        "recurringexpenses",
    )
]


@pytest.mark.parametrize("kind", ["drop", "empty", "html", "http_429", "http_500"])
def test_get_repeats_after_a_passing_fault(muster, zoho, kind):
    zoho.faults.append(Fault(kind, "GET", "invoices", times=2))
    rows, _ = muster.client.page("invoices", "invoices")
    assert len(rows) == 14


def test_get_gives_up_after_four_tries(muster, zoho):
    zoho.faults.append(Fault("empty", "GET", "invoices", times=99))
    with pytest.raises(ApiError, match="leer"):
        muster.client.page("invoices", "invoices")
    assert len([s for s in zoho.seen if s.path == "invoices"]) == 4


def test_get_renews_the_token_once(muster, zoho):
    muster.client.get("organizations")
    zoho.tokens.clear()
    assert muster.client.get("organizations")["code"] == 0 and zoho.token_requests == 2
    zoho.faults.append(Fault("http_401", "GET", "invoices", times=99))
    with pytest.raises(ApiError):
        muster.client.get("invoices")
    assert zoho.token_requests == 3


def test_refusal_carries_the_message(muster):
    with pytest.raises(ApiError, match="does not exist") as caught:
        muster.client.get("bills/nix")
    assert caught.value.status == 404 and caught.value.code == 1002


def test_rest_of_the_day_stays_for_the_scripts(muster, zoho):
    zoho.remaining = api.RATE_FLOOR
    muster.client.get("organizations")
    with pytest.raises(QuotaReached):
        muster.client.get("invoices")
    muster.client.prepare()  # the check before a booking still goes through


def test_all_pages(muster):
    rows = list(muster.client.pages("expenses", "expenses"))
    small, more = muster.client.page("expenses", "expenses", number=2, size=7)
    assert len(rows) == 30 and len(small) == 7 and more


def test_expense_uses_its_header_and_only_muster(muster, world, zoho):
    rows, _ = muster.client.page("merchants", "merchants", product="expense")
    assert len(rows) == 4 and "organization_id" not in zoho.seen[-1].params
    with pytest.raises(ApiError, match="nutzt Zoho Expense nicht"):
        world.open("beispiel").client.page("merchants", "merchants", product="expense")


def test_companies_stay_apart(muster, world):
    beispiel = world.open("beispiel")
    assert muster.client.get("organizations")["organizations"][0]["name"].startswith("Muster")
    assert beispiel.client.get("organizations")["organizations"][0]["name"].startswith("Beispiel")
    assert {r["currency_code"] for r in beispiel.client.pages("bills", "bills")} == {"USD"}


@pytest.mark.parametrize("module", FILLED, ids=lambda m: m.key)
def test_every_list_and_record_opens(muster, module):
    listing = load_page(muster, module, Query())
    assert listing.rows and not listing.dropped
    record = load_record(muster, module, listing.rows[0])
    assert record[module.id_field] == listing.rows[0][module.id_field]


# --- lists: what was asked for is what is shown ---


def test_expense_dates_go_without_a_filter(muster, zoho):
    """Zoho drops the dates of expenses when filter_by comes along."""
    listing = load_page(muster, MODULES["expenses"], Query(start="2026-03-01", end="2026-03-31"))
    assert listing.rows and all("2026-03-01" <= r["date"] <= "2026-03-31" for r in listing.rows)
    assert "filter_by" not in zoho.seen[-1].params and not listing.dropped


def test_expense_status_is_kept_beside_the_dates(muster):
    index = [name for name, _ in MODULES["expenses"].filters].index("Erstattet")
    listing = load_page(muster, MODULES["expenses"], Query(index, start="2026-01-01", end="2026-06-30"))
    assert listing.rows == [] and listing.dropped > 0


def small_pages(monkeypatch, size):
    page = api.ZohoClient.page
    monkeypatch.setattr(api.ZohoClient, "page", lambda *a, **k: page(*a, **k, size=size))


def all_pages(session, module, query):
    pages = [load_next(session, module, query)]
    while pages[-1].more:
        pages.append(load_next(session, module, query, pages[-1]))
        assert len(pages) < 500
    return [p.rows for p in pages]


MONEY = [
    Query(),
    Query(sort="date"),
    Query(start="2026-03-01", end="2026-05-31"),
    Query(text="a"),
]


@pytest.mark.parametrize("size", [1, 3, 7, 200])
@pytest.mark.parametrize("query", MONEY, ids=["new", "old", "dates", "text"])
def test_all_money_out_in_the_order_of_its_days(muster, zoho, monkeypatch, size, query):
    """Every payment and every expense comes once, and no page brings a day that belongs further up."""
    expected = []
    for part in ("expenses", "vendorpayments"):
        module = MODULES[part]
        expected += [
            r[module.id_field]
            for r in load_page(muster, module, Query(text=query.text, start=query.start, end=query.end)).rows
        ]
    small_pages(monkeypatch, size)
    rows = [r for page in all_pages(muster, JOINED["moneyout"], query) for r in page]
    days = [r["date"] for r in rows]
    assert expected and days == sorted(days, reverse=query.sort == "")
    assert sorted(r[module_of(JOINED["moneyout"], r).id_field] for r in rows) == sorted(expected)
    assert all(r["currency_code"] for r in rows)


def test_a_list_waits_until_its_rows_are_shown(muster, zoho, monkeypatch):
    """What waits costs no further call, and nothing is held back at the end."""
    small_pages(monkeypatch, 5)
    module = JOINED["moneyout"]
    pages, calls = all_pages(muster, module, Query()), [s.path for s in zoho.seen]
    for part in module.parts:
        count = len(zoho.of("muster").table("books", part))
        assert calls.count(part) == -(-count // 5)
    assert all(pages)


def test_rows_out_of_order_or_without_a_day_get_lost_nowhere(muster, monkeypatch):
    sent = {
        "expenses": [["2026-01-05", "2026-03-01"], ["", "2026-02-01"], []],
        "vendorpayments": [["2026-02-02"], [], ["2026-04-01", "2025-12-31"]],
    }

    def page(path, key, params, product, number):
        rows = [
            {MODULES[path].id_field: f"{path}{number}{i}", "date": day, "currency_code": "TZS"}
            for i, day in enumerate(sent[path][number - 1])
        ]
        return rows, number < 3

    monkeypatch.setattr(muster.client, "page", page)
    rows = [r for p in all_pages(muster, JOINED["moneyout"], Query()) for r in p]
    assert sorted(r["date"] for r in rows) == sorted(d for pages in sent.values() for p in pages for d in p)


@pytest.mark.parametrize("key, path", [("moneyout", "vendorpayments"), ("due", "bills")])
def test_half_a_joined_list_is_an_error(muster, zoho, key, path):
    zoho.faults.append(Fault("http_500", "GET", path, times=99))
    with pytest.raises(ApiError):
        load_next(muster, JOINED[key], Query())


@pytest.mark.parametrize("size", [3, 200])
def test_everything_unpaid_by_its_due_date(muster, zoho, monkeypatch, size):
    """Nothing open is missing, whatever page it is on. Drafts, void and paid ones are no debt."""
    expected, module = {}, JOINED["due"]
    for path in module.parts:
        part = MODULES[path]
        for row in load_page(muster, part, Query()).rows:
            if row["balance"] > 0 and row["status"] not in ("draft", "void"):
                expected[row[part.id_field]] = row["due_date"]
    small_pages(monkeypatch, size)
    listing = load_next(muster, module, Query())
    found = {r[module_of(module, r).id_field]: r["due_date"] for r in listing.rows}
    assert found == expected and len(found) == len(listing.rows) and not listing.more
    days = [r["due_date"] for r in listing.rows]
    assert days == sorted(days) and {label_of(module, r) for r in listing.rows} == {"Zu zahlen", "Zu erhalten"}
    assert not any(r["status"] in ("draft", "void", "paid") for r in listing.rows)


def test_due_dates_can_be_chosen(muster, zoho):
    module = JOINED["due"]
    everything = load_next(muster, module, Query()).rows
    day = everything[3]["due_date"]
    until = load_next(muster, module, Query(end=day)).rows
    since = load_next(muster, module, Query(start=day)).rows
    assert until == [r for r in everything if r["due_date"] <= day] and 0 < len(until) < len(everything)
    assert since == [r for r in everything if r["due_date"] >= day] and 0 < len(since) < len(everything)
    zoho.seen.clear()
    bills = load_next(muster, module, Query(1)).rows
    assert bills and all("bill_id" in r for r in bills) and {s.path for s in zoho.seen} == {"bills"}
    assert {r["vendor_name"] for r in load_next(muster, module, Query(text="hafen")).rows} == {"Hafenblick Immobilien"}
    by_name = load_next(muster, module, Query(sort="vendor_name|customer_name")).rows
    names = [r.get("vendor_name") or r["customer_name"] for r in by_name]
    assert names == sorted(names, key=str.casefold)


@pytest.mark.parametrize("size", [3, 200])
def test_every_booking_without_a_receipt(muster, zoho, monkeypatch, size):
    module, books = JOINED["noreceipt"], zoho.of("muster")
    bills = [b for b in books.table("books", "bills").values() if not b["documents"]]
    bills[0]["status"] = "void"  # nobody needs a receipt for it
    expected = {b["bill_id"] for b in bills[1:]}
    expected |= {e["expense_id"] for e in books.table("books", "expenses").values() if not e["documents"]}
    small_pages(monkeypatch, size)
    listing = load_next(muster, module, Query())
    found = [r[module_of(module, r).id_field] for r in listing.rows]
    assert set(found) == expected and len(found) == len(expected) and not listing.more
    days = [r["date"] for r in listing.rows]
    assert days == sorted(days, reverse=True) and {label_of(module, r) for r in listing.rows} == {
        "Ausgabe",
        "Eingangsrechnung",
    }
    zoho.seen.clear()
    some = load_next(muster, module, Query(2, start=days[-2], end=days[1])).rows
    assert some == [r for r in listing.rows if "bill_id" in r and days[-2] <= r["date"] <= days[1]]
    assert {(s.path, s.params["date_start"], s.params["date_end"]) for s in zoho.seen} == {("bills", days[-2], days[1])}


def test_a_receipt_is_only_missing_if_zoho_says_so():
    assert without_receipt({"has_attachment": False, "attachment_name": ""})
    assert without_receipt({"expense_receipt_name": ""})
    assert not without_receipt({"has_attachment": True})
    assert not without_receipt({"has_attachment": False, "expense_receipt_name": "quittung.pdf"})
    assert not without_receipt({"has_attachment": False, "status": "void"})
    with pytest.raises(InputError, match="nennt in dieser Liste nicht"):
        without_receipt({"expense_id": "1", "total": 5})


def test_dates_zoho_ignored_are_noticed(muster, monkeypatch):
    module = MODULES["bills"]
    rows, _ = muster.client.page("bills", "bills")
    monkeypatch.setattr(muster.client, "page", lambda *a, **k: (rows, False))
    listing = load_page(muster, module, Query(start="2026-05-01", end="2026-05-31"))
    assert listing.dropped == len(rows) - len(listing.rows) > 0


def test_customers_and_vendors_are_two_lists(muster):
    customers = load_page(muster, MODULES["customers"], Query()).rows
    vendors = load_page(muster, MODULES["vendors"], Query()).rows
    assert len(customers) == 3 and len(vendors) == 4


def test_search_filter_and_sort(muster):
    module = MODULES["bills"]
    overdue = [name for name, _ in module.filters].index("Überfällig")
    assert len(load_page(muster, module, Query(overdue)).rows) == 4
    assert {r["vendor_name"] for r in load_page(muster, module, Query(text="hafen")).rows} == {"Hafenblick Immobilien"}
    totals = [r["total"] for r in load_page(muster, module, Query(sort="total")).rows]
    assert totals == sorted(totals)
    assert load_page(muster, MODULES["ze_merchants"], Query(text="taxi")).rows[0]["merchant_name"] == "Taxi Pwani"


# --- writing ---


def test_nobody_issues_a_permit_but_the_gate():
    with pytest.raises(PermissionError):
        Permit(object(), Request("POST", "bills"))


def test_no_public_way_to_write(muster):
    names = [n for n in dir(muster.client) if not n.startswith("_")]
    assert not {"post", "put", "delete", "request", "send"} & set(names)


def test_a_permit_works_once(muster, zoho):
    permit = Permit(api._ISSUER, Request("POST", "contacts/K001/inactive"))
    token = muster.client.prepare()
    assert muster.client.transmit(permit, token).status == 200
    with pytest.raises(PermissionError):
        muster.client.transmit(permit, token)
    assert len(zoho.writes()) == 1


def test_a_permit_works_once_across_threads():
    permit, wins = Permit(api._ISSUER, Request("POST", "x")), []

    def take():
        try:
            wins.append(permit.consume())
        except PermissionError:
            pass

    threads = [threading.Thread(target=take) for _ in range(20)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(wins) == 1


@pytest.mark.parametrize("kind", ["drop", "lost", "html", "empty", "http_401", "http_429", "http_500"])
def test_a_write_is_never_repeated(muster, zoho, kind):
    token = muster.client.prepare()
    zoho.faults.append(Fault(kind, "POST", "contacts", times=1))
    reply = muster.client.transmit(Permit(api._ISSUER, Request("POST", "contacts/K001/inactive")), token)
    assert reply.sent and len(zoho.writes()) == 1


def test_a_write_without_a_connection_never_left(muster, zoho):
    token = muster.client.prepare()
    zoho.stop()
    reply = muster.client.transmit(Permit(api._ISSUER, Request("POST", "contacts/K001/inactive")), token)
    assert not reply.sent


def test_a_write_does_not_follow_redirects(muster, monkeypatch):
    seen = {}

    def request(self, method, url, **kwargs):
        seen.update(kwargs)
        raise api.requests.ConnectionError("x")

    monkeypatch.setattr(api.requests.Session, "request", request)
    muster.client.transmit(Permit(api._ISSUER, Request("POST", "bills", body={})), "t")
    assert seen["allow_redirects"] is False
