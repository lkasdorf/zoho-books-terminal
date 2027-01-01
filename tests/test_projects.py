"""Items, projects, their tasks and the people who work on them."""

from decimal import Decimal

import pytest
from textual.widgets import Input

from test_expense_reports import at, choose, confirm
from test_forms import CASES, book, fixed_day, plan  # noqa: F401, the day of the invented books
from test_ui import ui, writing  # noqa: F401
from zohoterm import forms
from zohoterm.demo.server import Fault
from zohoterm.forms import budget_of, build, delete_plan, form_for, load, read_field, status_plan, task_values
from zohoterm.modules import MODULES
from zohoterm.projects import ONE_TASK, one_task, people_lines, people_plan, task_plan, task_undo_plan
from zohoterm.session import load_record
from zohoterm.ui.booking import FormScreen, LineDialog, PreviewScreen
from zohoterm.ui.lists import ListScreen, RecordScreen
from zohoterm.ui.projects import PeopleScreen, TaskScreen
from zohoterm.values import InputError
from zohoterm.writes import BOOKED, REFUSED, UNCLEAR, GateError

ITEMS, PROJECTS = MODULES["items"], MODULES["projects"]
SERVICE = {"name": "Wartung", "product_type": "dienst", "item_type": "verkauf", "rate": "95", "account": "4000"}


def item(session, number="I3"):
    return load_record(session, ITEMS, {"item_id": number})


def project(session, number="PR1"):
    return load_record(session, PROJECTS, {"project_id": number})


def changed(session, module, old, lines=(), **typed):
    """The plan for a record with some of its fields typed anew."""
    form, masters = form_for(module, old), session.masters
    values, had = load(form, old, masters)
    fields = {f.key: f for f in form.fields}
    values |= {key: read_field(fields[key], text, masters, values) for key, text in typed.items()}
    return build(form, values, lines or had, masters, session.company, old)


def done(session, made):
    outcome = book(session, made)
    assert (outcome.status, outcome.differences) == (BOOKED, []), (outcome.message, outcome.differences, outcome.check)
    return outcome


def typed_task(session, project, old=None, **typed):
    fields = {f.key: f for f in ONE_TASK.fields}
    values = {} if old else {"billable": "yes"}
    if old:
        values = task_values(old)
    values |= {key: read_field(fields[key], text, session.masters) for key, text in typed.items()}
    return task_plan(project, values, session.company, old)


# --- items ---


def test_an_item_that_is_only_sold(writer, zoho):
    made = plan(writer, "item", {**SERVICE, "purchase_rate": "50"})
    assert (made.request.method, made.request.path) == ("POST", "items")
    assert made.request.body == {
        "name": "Wartung",
        "product_type": "service",
        "item_type": "sales",
        "rate": 95,
        "account_id": "A4000",
    }  # what was typed for the purchase counts no longer
    shown = dict(made.preview)
    assert shown["Verkaufspreis"] == "95,00" and shown["Währung"] == "TZS" and "Einkaufspreis" not in shown
    assert done(writer, made).record["status"] == "active" and len(zoho.writes()) == 1


def test_an_item_that_is_only_bought_still_sends_a_price(writer):
    typed = {"name": "Toner", "product_type": "ware", "item_type": "einkauf", "purchase_account": "2010"}
    made = plan(writer, "item", {**typed, "purchase_rate": "80"})
    assert made.request.body["rate"] == 0 and "account_id" not in made.request.body
    assert any("Gesendet wird 0,00" in note for note in made.notes)
    done(writer, made)


@pytest.mark.parametrize(
    "typed, problem",
    [
        ({"name": ""}, "Name fehlt"),
        ({"product_type": ""}, "Art fehlt"),
        ({"rate": ""}, "Verkaufspreis fehlt"),
        ({"rate": "-1"}, "Verkaufspreis darf nicht negativ sein"),
        ({"account": ""}, "Erlöskonto fehlt"),
        ({"item_type": "einkauf"}, "Aufwandskonto fehlt"),
        ({"name": "x" * 101}, "Name: Zoho nimmt höchstens 100 Zeichen, das sind 1 zu viel"),
        ({"description": "x" * 2001}, "Beschreibung: Zoho nimmt höchstens 2000 Zeichen"),
    ],
)
def test_what_an_item_needs(writer, typed, problem):
    with pytest.raises(InputError, match=problem):
        plan(writer, "item", {**SERVICE, **typed})


def test_a_changed_item_keeps_what_the_form_does_not_show(writer, zoho):
    old = item(writer)
    made = changed(writer, ITEMS, old, rate="275,50", description="")
    body = made.request.body
    assert (made.request.method, made.request.path) == ("PUT", "items/I3")
    assert body["rate"] == 275.5 and body["hsn_or_sac"] == "8471" and body["purchase_rate"] == 180
    assert body["description"] == ""  # taken away and not just left out
    shown = dict(made.preview)
    assert shown["Verkaufspreis bisher"] == "260,00" and shown["Beschreibung bisher"] == "Handscanner für das Lager"
    done(writer, made)
    now = zoho.of("muster").table("books", "items")["I3"]
    assert (now["rate"], now["description"], now["sku"], now["hsn_or_sac"]) == (275.5, "", "HS-20", "8471")


def test_an_item_that_is_no_longer_bought(writer):
    made = changed(writer, ITEMS, item(writer), item_type="verkauf")
    assert not {k for k in made.request.body if k.startswith("purchase")}
    assert done(writer, made).record["purchase_rate"] == 0


def test_a_tax_takes_the_place_of_an_exemption(writer, zoho):
    zoho.of("muster").table("books", "items")["I3"].update(is_taxable=False, tax_exemption_id="X1")
    old = item(writer)
    assert {"is_taxable", "tax_exemption_id"} <= set(changed(writer, ITEMS, old, rate="1").request.body)
    body = changed(writer, ITEMS, old, tax="VAT").request.body
    assert body["tax_id"] and not {"is_taxable", "tax_exemption_id"} & set(body)


def test_somebody_else_changed_the_item(writer, zoho):
    """Its record names no time of the last change, so what is replaced has to tell."""
    old = item(writer)
    assert "last_modified_time" not in old
    made = changed(writer, ITEMS, old, rate="275")
    zoho.of("muster").table("books", "items")["I3"]["purchase_rate"] = 190.0
    with pytest.raises(GateError, match="inzwischen geändert"):
        book(writer, made)
    assert zoho.writes() == []


def test_a_copy_of_an_item_has_no_name_yet(writer):
    form = form_for(ITEMS, item(writer), copy=True)
    values, _ = load(form, item(writer), writer.masters, copy=True)
    assert not {"name", "sku"} & set(values) and values["purchase_rate"] == 180
    with pytest.raises(InputError, match="Name fehlt"):
        build(form, values, [], writer.masters, writer.company)
    done(writer, build(form, {**values, "name": "Handscanner 2"}, [], writer.masters, writer.company))


def test_the_same_item_twice_is_found(writer):
    review = writer.gate.review(plan(writer, "item", {**SERVICE, "name": "BERATUNG"}))
    assert review.duplicates == ["Beratung (120,00 TZS, aktiv)"] and review.word.endswith("DOPPELT")


@pytest.mark.parametrize(
    "more, word",
    [
        ({"item_type": "inventory"}, "Lagerartikel"),
        ({"is_combo_product": True}, "Kombiartikel"),
        ({"attribute_name1": "Größe", "attribute_option_name1": "L"}, "Variante"),
        ({"has_variant": True}, "Variante"),
    ],
)
def test_items_with_more_to_them_are_left_to_zoho(writer, zoho, more, word):
    zoho.of("muster").table("books", "items")["I3"].update(more)
    with pytest.raises(InputError, match=word):
        form_for(ITEMS, item(writer))


def test_a_group_alone_makes_no_variant(writer):
    """The real Zoho sends a group with every item. One that stands alone can be changed and copied all the same."""
    made = plan(writer, "item", {**SERVICE, "name": "Wartung"})
    old = item(writer, done(writer, made).record_id)
    assert old["group_id"] and old["has_variant"] is False
    assert form_for(ITEMS, old).key == form_for(ITEMS, old, copy=True).key == "item"
    now = done(writer, changed(writer, ITEMS, old, rate="3")).record
    assert (now["rate"], now["group_id"]) == (3, old["group_id"])


def test_an_item_on_an_invoice_is_put_by_and_not_deleted(writer, zoho):
    made = delete_plan(ITEMS, item(writer, "I1"), writer.company)
    assert any("Stilllegen" in note for note in made.notes)
    assert book(writer, made).status == REFUSED
    by = next(a for a in ITEMS.actions if a.key == "inactive")
    assert done(writer, status_plan(ITEMS, by, item(writer, "I1"), writer.company)).record["status"] == "inactive"
    assert "Beratung" not in [c.label for c in _fresh(writer).choices("items")]
    assert book(writer, delete_plan(ITEMS, item(writer), writer.company)).gone


def _fresh(session):
    session.masters.reload()
    return session.masters


# --- projects ---

HEAD, TASKS = CASES["project"]


def test_a_project_with_its_tasks(writer, zoho):
    made = plan(writer, "project", HEAD, TASKS)
    assert (made.request.method, made.request.path) == ("POST", "projects")
    assert made.request.body == {
        "project_name": "Seebrücke",
        "customer_id": "K001",
        "description": "Neue Anzeige",
        "billing_type": "based_on_task_hours",
        "budget_type": "hours_per_task",
        "user_id": "U1",
        "users": [{"user_id": "U1"}],  # otherwise nobody is on the project
        "tasks": [
            {"task_name": "Entwurf", "rate": 130, "budget_hours": "20", "description": "Zwei Fassungen"},
            {"task_name": "Reise", "rate": 0, "is_billable": False},
        ],
    }
    assert made.table[0] == ("Aufgabe", "Stundensatz", "Budget in Stunden", "Abrechenbar", "Text")
    assert dict(made.preview)["Währung"] == "USD"  # that of the customer
    record = done(writer, made).record
    assert [task["task_name"] for task in record["tasks"]] == ["Entwurf", "Reise"] and len(zoho.writes()) == 1
    tasks = _fresh(writer).tasks(record["project_id"])
    assert [c.label for c in tasks] == ["Entwurf", "Reise"]  # ready for the timesheet


@pytest.mark.parametrize(
    "billing, typed, sent",
    [
        ("festpreis", {"fixed_price": "9000"}, {"rate": 9000, "users": [{"user_id": "U1"}]}),
        ("stundensatz des projekts", {"project_rate": "87,50"}, {"rate": 87.5, "users": [{"user_id": "U1"}]}),
        ("stundensatz je mitarbeiter", {"user_rate": "70"}, {"users": [{"user_id": "U1", "rate": 70}]}),
    ],
)
def test_every_way_to_bill(writer, billing, typed, sent):
    values = {"project_name": "Seebrücke", "customer": "Nordlicht", "billing_type": billing, "user": "Demo"}
    made = plan(writer, "project", {**values, **typed, "budget_type": ""}, [{"task_name": "Entwurf", "rate": "130"}])
    body = made.request.body
    assert {k: body.get(k) for k in ("rate", "users") if k in body} == sent
    assert body["tasks"] == [{"task_name": "Entwurf"}]  # a rate that no longer counts stays behind
    assert "Stundensatz" not in made.table[0]
    done(writer, made)


@pytest.mark.parametrize(
    "head, lines, problem",
    [
        ({"project_name": ""}, TASKS, "Name fehlt"),
        ({"user": ""}, TASKS, "Mitarbeiter fehlt"),
        ({"billing_type": "festpreis"}, TASKS, "Festpreis fehlt"),
        ({"budget_type": "betrag"}, TASKS, "Budget als Betrag fehlt"),
        ({"budget_type": "stunden für"}, TASKS, "Budget in Stunden fehlt"),
        ({"description": "x" * 501}, TASKS, "Beschreibung: Zoho nimmt höchstens 500 Zeichen"),
        ({}, [{"task_name": "Entwurf"}], "Zeile 1: Stundensatz fehlt"),
        ({}, [TASKS[0], {**TASKS[1], "task_name": "entwurf "}], "Zeile 2: entwurf steht schon in Zeile 1"),
        ({}, [{**TASKS[0], "budget_hours": "7,5"}], "bitte ganze Stunden"),
        ({}, [{**TASKS[0], "rate": "-1"}], "Stundensatz darf nicht negativ sein"),
    ],
)
def test_what_a_project_needs(writer, head, lines, problem):
    with pytest.raises(InputError, match=problem):
        plan(writer, "project", {**HEAD, **head}, lines)


def test_a_project_without_tasks_gets_a_word(writer):
    assert any("Ohne Aufgabe" in note for note in plan(writer, "project", HEAD).notes)


def test_a_changed_project_sends_tasks_and_people_along(writer, zoho):
    old = project(writer)
    assert [row["user_id"] for row in old["users"]] == ["U1"]  # not documented there, the real Zoho names them
    made = changed(writer, PROJECTS, old, project_name="Leuchtturm 2", budget_hours="250")
    body = made.request.body
    assert (made.request.method, made.request.path) == ("PUT", "projects/PR1")
    assert [task["task_id"] for task in body["tasks"]] == ["TA1", "TA2", "TA3"]
    assert body["users"] == [{"user_id": "U1", "rate": 0.0, "cost_rate": 45.0}] and body["user_id"] == "U1"
    assert body["budget_hours"] == "250" and dict(made.preview)["Budget in Stunden bisher"] == "200,00"
    done(writer, made)
    now = zoho.of("muster").table("books", "projects")["PR1"]
    assert [task["rate"] for task in now["tasks"]] == [140, 120, 95] and now["users"][0]["cost_rate"] == 45


def test_somebody_else_changed_the_people(writer, zoho):
    made = changed(writer, PROJECTS, project(writer), project_name="Leuchtturm 2")
    assert made.before["users"][0]["user_id"] == "U1"  # for the log too
    zoho.of("muster").table("books", "projects")["PR1"]["users"][0]["rate"] = 33.0
    with pytest.raises(GateError, match="in Zoho inzwischen geändert"):
        book(writer, made)
    assert zoho.writes() == []


def test_a_project_without_people_can_be_changed(writer, zoho):
    """For such a project the real Zoho says to the list of its people that the project does not exist."""
    zoho.of("muster").table("books", "projects")["PR1"]["users"] = []
    made = changed(writer, PROJECTS, project(writer), description="Neue Beschreibung")
    assert "users" not in made.request.body
    assert done(writer, made).record["description"] == "Neue Beschreibung"


def test_the_people_as_they_are_documented(writer, zoho, monkeypatch):
    """Then only the list below the project names them, and that is where a change is noticed."""
    record = {key: value for key, value in project(writer).items() if key != "users"}
    rows, asked = [{"user_id": "U1", "rate": 0}], []
    client = writer.masters.client
    monkeypatch.setattr(client, "get", lambda path, *_, **__: {"project": record})
    monkeypatch.setattr(client, "pages", lambda path, *_, **__: asked.append(path) or [dict(row) for row in rows])
    moved = forms._people_moved(forms.with_people(record, writer.masters), writer.masters)
    assert moved() == "" and set(asked) == {"projects/PR1/users"}
    rows[0]["rate"] = 33
    assert "Mitarbeiter des Projekts wurden in Zoho inzwischen geändert" in moved()


def test_a_task_or_a_person_lost_by_the_change_is_noticed(writer, zoho, monkeypatch):
    made = changed(writer, PROJECTS, project(writer), project_name="Leuchtturm 2")
    books = zoho.of("muster")
    store = books._project

    def forgetful(body, old):
        record = store(body, old)
        kept, twin = record["tasks"][1:], {**record["tasks"][1], "task_id": "TA9"}
        return {**record, "tasks": [*kept, twin], "users": [{**record["users"][0], "rate": 12.0}]}

    monkeypatch.setattr(books, "_project", forgetful)
    outcome = book(writer, made)
    assert outcome.status == BOOKED and len(outcome.differences) == 2
    assert outcome.differences[0] == "Aufgaben: Konzept fehlt, Umsetzung ist dazugekommen"
    assert outcome.differences[1].startswith("Mitarbeiter im Projekt: Demo Nutzer, Stundensatz: 0")


def test_hours_that_are_there_keep_the_customer(writer):
    with pytest.raises(InputError, match="der Kunde lässt sich nicht mehr ändern"):
        changed(writer, PROJECTS, project(writer), customer="Uferwind")


def test_another_way_to_bill_says_what_is_left_to_do(writer):
    notes = changed(writer, PROJECTS, project(writer, "PR2"), billing_type="stundensatz je mitarbeiter").notes
    assert any("zum neuen Preis" in note for note in notes) and any("jedes Mitarbeiters" in note for note in notes)
    made = changed(writer, PROJECTS, project(writer, "PR2"), billing_type="festpreis", fixed_price="4000")
    assert made.request.body["rate"] == 4000 and dict(made.preview)["Stundensatz bisher"] == "110,00"


def test_a_budget_can_go_again(writer):
    made = changed(writer, PROJECTS, project(writer), budget_type="")
    assert made.request.body["budget_type"] == "" and "budget_hours" not in made.request.body
    assert done(writer, made).record["budget_type"] == ""


def test_a_budget_with_minutes_goes_back_as_it_was(writer, zoho):
    zoho.of("muster").table("books", "projects")["PR1"]["budget_hours"] = "200:30"
    made = changed(writer, PROJECTS, project(writer), project_name="Leuchtturm 2")
    assert made.request.body["budget_hours"] == "200:30"
    done(writer, made)
    assert [budget_of(v) for v in ("40", 40, "40:30", "", "0", "0:00", None)] == [
        *(Decimal(40), Decimal(40), Decimal("40.5")),
        *(None, None, None, None),
    ]


def test_a_way_to_bill_that_is_not_documented(writer, zoho):
    zoho.of("muster").table("books", "projects")["PR1"]["billing_type"] = "daily_rate"
    for copy in (True, False):
        with pytest.raises(InputError, match="'daily_rate' ist hier unbekannt"):
            form_for(PROJECTS, project(writer), copy)


def test_a_copy_of_a_project_brings_its_tasks(writer):
    form = form_for(PROJECTS, project(writer), copy=True)
    values, lines = load(form, project(writer), writer.masters, copy=True)
    assert "project_name" not in values and values["user"].id == "U1" and len(lines) == 3
    made = build(form, {**values, "project_name": "Leuchtturm Süd"}, lines, writer.masters, writer.company)
    assert not any("task_id" in task for task in made.request.body["tasks"])
    record = done(writer, made).record
    assert not {task["task_id"] for task in record["tasks"]} & {"TA1", "TA2", "TA3"}


def test_a_project_somebody_worked_on_is_only_put_by(writer, zoho):
    with pytest.raises(InputError, match="Bitte mit F9 stilllegen"):
        delete_plan(PROJECTS, project(writer), writer.company)
    by = next(a for a in PROJECTS.actions if a.key == "inactive")
    done(writer, status_plan(PROJECTS, by, project(writer), writer.company))
    new = done(writer, plan(writer, "project", HEAD, TASKS)).record
    made = delete_plan(PROJECTS, project(writer, new["project_id"]), writer.company)
    assert any("Aufgaben des Projekts" in note for note in made.notes) and book(writer, made).gone


def test_a_lost_answer_to_a_project_is_looked_up(writer, zoho):
    zoho.faults.append(Fault("lost", "POST", "projects"))
    outcome = book(writer, plan(writer, "project", HEAD, TASKS))
    assert outcome.status == UNCLEAR and "Seebrücke (Nordlicht Beratung GmbH, aktiv)" in outcome.check
    assert len(zoho.writes()) == 1


# --- tasks ---


def test_a_new_task(writer, zoho):
    typed = {"task_name": "Übergabe", "rate": "110", "budget_hours": "4", "description": "Vor Ort"}
    made = typed_task(writer, project(writer), **typed)
    assert (made.request.method, made.request.path) == ("POST", "projects/PR1/tasks")
    # the project has a budget of its own, so none for the task
    assert made.request.body == {"task_name": "Übergabe", "rate": 110, "description": "Vor Ort"}
    assert dict(made.preview)["Projekt"] == "Leuchtturm" and dict(made.preview)["Währung"] == "USD"
    outcome = done(writer, made)
    assert outcome.record["project_name"] == "Leuchtturm" and len(zoho.writes()) == 1
    assert [c.label for c in _fresh(writer).tasks("PR1")][-1] == "Übergabe"


def test_a_task_asks_only_for_what_counts(writer):
    made = typed_task(writer, project(writer, "PR2"), task_name="Übergabe", rate="110", billable="nein")
    assert made.request.body == {"task_name": "Übergabe", "is_billable": False}
    done(writer, made)
    with pytest.raises(InputError, match="Stundensatz fehlt"):
        typed_task(writer, project(writer), task_name="Übergabe")


def test_a_changed_task(writer, zoho):
    whole = project(writer)
    old = one_task(whole, whole["tasks"][1], writer.masters)
    made = typed_task(writer, whole, old, rate="125", description="Mit Tests")
    assert (made.request.method, made.request.path) == ("PUT", "projects/PR1/tasks/TA2")
    assert made.request.body == {
        "task_name": "Umsetzung",
        "description": "Mit Tests",
        "rate": 125,
        "budget_hours": "",
        "is_billable": True,
    }
    assert dict(made.preview)["Stundensatz bisher"] == "120,00" and dict(made.preview)["Text bisher"] == "leer"
    done(writer, made)
    stored = zoho.of("muster").table("books", "projects")["PR1"]["tasks"]
    assert [task["task_id"] for task in stored] == ["TA1", "TA2", "TA3"] and stored[1]["rate"] == 125
    with pytest.raises(GateError, match="inzwischen geändert"):
        book(writer, typed_task(writer, whole, old, rate="130"))


def test_two_tasks_of_one_project_never_share_a_name(writer):
    whole = project(writer)
    with pytest.raises(InputError, match="hat schon eine Aufgabe konzept"):
        typed_task(writer, whole, task_name=" konzept", rate="1")
    with pytest.raises(InputError, match="hat schon eine Aufgabe Konzept"):
        typed_task(writer, whole, one_task(whole, whole["tasks"][1], writer.masters), task_name="Konzept")


def test_a_task_goes_only_without_hours(writer, zoho):
    whole = project(writer)
    with pytest.raises(InputError, match="Auf diese Aufgabe sind Stunden gebucht"):
        task_undo_plan(whole, one_task(whole, whole["tasks"][1], writer.masters), writer.company)
    made = task_undo_plan(whole, one_task(whole, whole["tasks"][0], writer.masters), writer.company)
    assert (made.request.method, made.request.path) == ("DELETE", "projects/PR1/tasks/TA1")
    review = writer.gate.review(made)
    assert review.word.endswith("LÖSCHEN") and writer.gate.execute(made, review, review.word).gone
    assert len(project(writer)["tasks"]) == 2


# --- people ---


def test_people_come_with_their_rates(writer, zoho):
    books = zoho.of("muster")
    books.table("books", "users")["U3"]["status"] = "active"
    books.table("books", "projects")["PR2"].update(billing_type="based_on_staff_hours", rate=0)
    whole = project(writer, "PR2")
    lines = people_lines(whole, writer.masters)
    assert [line["user"].label for line in lines] == ["Demo Nutzer"]
    lines[0]["rate"] = Decimal(80)
    lines.append({"user": writer.masters.find("users", "Max")})
    with pytest.raises(InputError, match="Zeile 2: Stundensatz fehlt"):
        people_plan(whole, lines, writer.masters, writer.company)
    lines[1]["rate"] = Decimal(60)
    made = people_plan(whole, lines, writer.masters, writer.company)
    assert (made.request.method, made.request.path) == ("PUT", "projects/PR2")
    assert made.request.body["users"] == [
        {"user_id": "U1", "rate": 80, "cost_rate": 45.0},
        {"user_id": "U3", "rate": 60},
    ]
    assert [task["task_id"] for task in made.request.body["tasks"]] == ["TA4", "TA5", "TA6"]
    shown = dict(made.preview)
    assert shown["Neu dabei"] == "Max Muster" and shown["Demo Nutzer bisher"] == "Stundensatz 0,00"
    done(writer, made)
    with pytest.raises(InputError, match="Zeile 2: Max Muster steht schon in Zeile 1"):
        people_plan(whole, [lines[1], lines[1]], writer.masters, writer.company)
    last = people_plan(project(writer, "PR2"), lines[1:], writer.masters, writer.company)
    assert dict(last.preview)["Nicht mehr dabei"] == "Demo Nutzer" and any("5.4" in note for note in last.notes)
    done(writer, last)
    assert [row["user_id"] for row in books.table("books", "projects")["PR2"]["users"]] == ["U3"]


def test_somebody_always_stays_on_a_project(writer):
    with pytest.raises(InputError, match="mindestens einen Mitarbeiter"):
        people_plan(project(writer), [], writer.masters, writer.company)


def test_somebody_else_on_a_line_does_not_inherit_the_cost(writer, zoho):
    zoho.of("muster").table("books", "users")["U3"]["status"] = "active"
    whole = project(writer)
    (line,) = people_lines(whole, writer.masters)
    made = people_plan(whole, [{**line, "user": writer.masters.find("users", "Max")}], writer.masters, writer.company)
    assert made.request.body["users"] == [{"user_id": "U3"}]


# --- on the screen ---


async def test_a_project_is_entered_with_its_tasks(writing, zoho):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("5.1+")
    assert isinstance(ui.screen, FormScreen) and ui.screen.form.key == "project", ui.message()
    field = {f.spec.key: f for f in ui.screen.query(Input) if hasattr(f, "spec")}
    assert field["user"].value == "Demo Nutzer" and not field["project_rate"].parent.display
    await ui.type("Seebrücke", "tab")
    await ui.type("Nordlicht", "tab")
    await ui.type("festpreis", "tab")
    assert ui.app.focused is field["fixed_price"]
    field["billing_type"].focus()
    await ui.type("stundensatz je aufgabe", "tab")
    assert not field["fixed_price"].parent.display and ui.app.focused is field["budget_type"], ui.message()
    await ui.keys("f6")
    assert isinstance(ui.screen, LineDialog)
    await ui.type("Entwurf", "tab")
    assert ui.app.focused.id == "f-rate"
    await ui.type("130", "f2")
    assert ui.rows("#lines") == [["Entwurf", "130,00", "ja", ""]]
    field["billing_type"].focus()
    await ui.type("festpreis", "tab")
    assert ui.rows("#lines") == [["Entwurf", "ja", ""]]  # the price of an hour counts no longer
    await ui.type("9000", "f2")
    assert isinstance(ui.screen, PreviewScreen) and ui.rows("#plan-lines") == [["Entwurf", "ja"]]
    await confirm(ui)
    (sent,) = zoho.writes()
    assert sent.body["rate"] == 9000 and sent.body["tasks"] == [{"task_name": "Entwurf"}]


async def test_tasks_from_the_project_itself(writing, zoho):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("5.1")
    at(ui, "Leuchtturm")
    assert "Stundensatz je Aufgabe" in ui.rows()[ui.screen.query_one("#table").cursor_row]
    await ui.keys("enter")
    assert isinstance(ui.screen, RecordScreen) and len(ui.rows("#section-0")) == 3
    assert ui.rows("#section-1")[0][0] == "Demo Nutzer"  # Zoho names them in a list of its own
    assert "Neue Aufgabe" in str(ui.screen.active_bindings)
    await ui.keys("f6")
    assert isinstance(ui.screen, TaskScreen) and "Leuchtturm, Nordlicht" in ui.shown("#facts")
    await ui.type("Übergabe", "tab")
    await ui.type("110", "f2")
    await confirm(ui)
    assert isinstance(ui.screen, RecordScreen) and len(ui.rows("#section-0")) == 4
    await ui.keys("f9")
    await choose(ui, "Aufgabe ändern")
    await choose(ui, "Übergabe, 110,00")
    assert isinstance(ui.screen, TaskScreen) and ui.screen.query_one("#f-task_name", Input).value == "Übergabe"
    ui.screen.query_one("#f-rate", Input).focus()
    await ui.type("115", "f2")
    await confirm(ui)
    assert "115,00" in str(ui.rows("#section-0"))
    await ui.keys("f9")
    await choose(ui, "Aufgabe löschen")
    await choose(ui, "Übergabe")
    assert isinstance(ui.screen, PreviewScreen)
    await ui.type("muster löschen", "enter")
    assert "in Zoho nicht mehr vorhanden" in ui.shown("#warnings")
    await ui.keys("f12")
    assert isinstance(ui.screen, RecordScreen) and len(ui.rows("#section-0")) == 3
    await ui.keys("f9")
    await choose(ui, "Aufgabe löschen")
    await choose(ui, "Umsetzung")
    assert isinstance(ui.screen, RecordScreen) and "sind Stunden gebucht" in ui.message()
    await ui.keys("f2")
    assert isinstance(ui.screen, FormScreen) and ui.screen.form.key == "project_head"
    ui.screen.query_one("#f-budget_hours", Input).focus()
    await ui.type("250", "f2")
    await confirm(ui)
    assert "250" in ui.shown("#head") and ui.rows("#section-1")[0][0] == "Demo Nutzer"
    assert [s.method for s in zoho.writes()] == ["POST", "PUT", "DELETE", "PUT"]


async def test_people_from_the_list_of_projects(writing, zoho):  # noqa: F811
    ui = writing  # noqa: F811
    zoho.of("muster").table("books", "users")["U3"]["status"] = "active"
    zoho.of("muster").table("books", "projects")["PR2"].update(billing_type="based_on_staff_hours", rate=0)
    await ui.go("5.1")
    at(ui, "Bootshaus")
    await ui.keys("f9")
    await choose(ui, "Mitarbeiter und Sätze")
    assert isinstance(ui.screen, PeopleScreen) and ui.rows("#lines") == [["Demo Nutzer", "0,00"]], ui.message()
    await ui.keys("f6")
    await ui.type("Max", "tab")
    await ui.type("60", "f2")
    assert ui.rows("#lines")[1] == ["Max Muster", "60,00"]
    await ui.keys("f2")
    await confirm(ui)
    assert isinstance(ui.screen, ListScreen)
    assert [row["user_id"] for row in zoho.of("muster").table("books", "projects")["PR2"]["users"]] == ["U1", "U3"]


async def test_an_item_is_changed_and_put_by(writing, zoho):  # noqa: F811
    ui = writing  # noqa: F811
    await ui.go("5.2")
    at(ui, "Handscanner")
    await ui.keys("enter")
    assert "Verkauf und Einkauf" in ui.shown("#head") and "Ware" in ui.shown("#head")
    await ui.keys("f2")
    assert isinstance(ui.screen, FormScreen) and ui.screen.form.key == "item"
    ui.screen.query_one("#f-item_type", Input).focus()
    await ui.type("einkauf", "tab")
    assert ui.app.focused.id == "f-unit" and not ui.screen.query_one("#f-rate", Input).parent.display
    await ui.keys("f2")
    assert "Gesendet wird 260,00" in ui.shown("#warnings")
    await confirm(ui)
    await ui.keys("f9")
    await choose(ui, "Stilllegen")
    await confirm(ui)
    assert "inaktiv" in ui.shown("#head") and [s.method for s in zoho.writes()] == ["PUT", "POST"]
