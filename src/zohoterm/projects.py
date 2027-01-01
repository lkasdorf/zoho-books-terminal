"""What belongs to a project that is already there: its tasks and the people who work on it.

A task has paths of its own in Zoho. The people go in with the project itself, because only there Zoho documents
their rates and budgets together.
"""

from __future__ import annotations

from .api import Request
from .config import Company
from .forms import (
    FORMS,
    TASK,
    FormField,
    FormSpec,
    asked,
    budget_of,
    form_for,
    has_hours,
    load,
    need,
    not_negative,
    once,
    people_of,
    person_row,
    person_title,
    plain,
    preview_of,
    project_draft,
    table_of,
    target_of,
    task_body,
    task_title,
    task_values,
    told_as,
    what_changed,
    with_people,
    write_field,
)
from .i18n import t
from .masters import Masters
from .modules import MODULES
from .values import InputError, show, show_rate, to_decimal
from .writes import Plan, Search, Target, booked_record, same_text

PROJECTS = MODULES["projects"]
ONE_TASK = FormSpec("project_task", "Aufgabe", "projects", TASK)
PEOPLE = FormSpec(
    "project_people",
    "Mitarbeiter",
    "projects",
    (),
    (
        FormField("user", "Mitarbeiter", "lookup", True, "users"),
        FormField("rate", "Stundensatz", "number", True, only=("billing_type", "based_on_staff_hours")),
        FormField("budget_hours", "Budget in Stunden", "number", only=("budget_type", "hours_per_staff")),
    ),
    "Mitarbeiter im Projekt",
)


def ways(project: dict) -> dict:
    """How the project is billed and limited. The forms ask for rates and budgets by it, without showing it."""
    return {key: project.get(key) or "" for key in ("billing_type", "budget_type")}


def about_project(project: dict) -> tuple[tuple[str, str], ...]:
    rows = (
        (t("Projekt"), project.get("project_name")),
        (t("Kunde"), project.get("customer_name")),
        (t("Abrechnung"), show(project.get("billing_type"), "billing")),
        (t("Budget"), show(project.get("budget_type"), "budget")),
    )
    return tuple((label, str(text)) for label, text in rows if text)


def _currency(project: dict, lines: list[dict]) -> tuple[tuple[str, str], ...]:
    """What the rates are in, if there are any."""
    code = project.get("currency_code")
    return ((t("Währung"), str(code)),) if code and any(line.get("rate") for line in lines) else ()


# --- tasks ---


def _task_target(project: dict) -> Target:
    return Target(f"projects/{project['project_id']}/tasks/{{id}}", "task", "task_id")


def one_task(project: dict, row: dict, masters: Masters) -> dict:
    """A task with all that Zoho says about it, some of it only in the record of the project."""
    target = _task_target(project)
    return {**row, **booked_record(masters.client.get(target.path.format(id=row["task_id"])), target)}


def task_line(row: dict) -> str:
    """A task in one line, to choose from."""
    rate = to_decimal(row.get("rate"))
    words = [
        task_title(row),
        show_rate(rate) if rate else "",
        t("{} Stunden", row.get("total_hours")) if has_hours(row) and row.get("total_hours") else "",
        t("nicht abrechenbar") if row.get("is_billable") is False else "",
    ]
    return ", ".join(word for word in words if word)


def task_plan(project: dict, values: dict, company: Company, old: dict | None = None) -> Plan:
    """A new task, or the change of one."""
    way = ways(project)
    values = {f.key: values.get(f.key) for f in TASK if asked(f, way)}
    need(ONE_TASK, {**way, **values}, [])
    body = task_body({**values, "_line": old or {}}, way["billing_type"], way["budget_type"])
    task_id, name = str(body.pop("task_id", "")), body["task_name"]
    others = [row for row in project.get("tasks") or [] if str(row.get("task_id")) != task_id]
    if any(plain(row.get("task_name")) == plain(name) for row in others):
        raise InputError(t("Das Projekt hat schon eine Aufgabe {}", name))
    home = f"projects/{project['project_id']}"
    path = f"{home}/tasks"
    # the list under this path comes back without the documented name, the record of the project has them all
    search = Search(home, "tasks", {}, lambda row: same_text(row.get("task_name"), name), task_title, within="project")
    return Plan(
        company.key,
        t("Aufgabe ändern") if old else t("Aufgabe anlegen"),
        Request("PUT", f"{path}/{task_id}", body=body) if old else Request("POST", path, body=body),
        (
            *about_project(project),
            *preview_of(ONE_TASK, values, list(_currency(project, [values]))),
            *(what_changed(ONE_TASK, {**way, **task_values(old)}, values) if old else ()),
        ),
        (),
        _task_target(project),
        task_id if old else "",
        {"task_name": name, **{key: told_as(key, value) for key, value in body.items() if key != "task_name"}},
        old,
        None if old else search,
    )


def task_undo_plan(project: dict, task: dict, company: Company) -> Plan:
    """Delete a task that nobody has worked on."""
    if has_hours(task):
        raise InputError(
            t(
                "Auf diese Aufgabe sind Stunden gebucht, und was beim Löschen aus ihnen wird, ist nicht dokumentiert. "
                "Bitte in Zoho selbst entscheiden"
            )
        )
    target, task_id = _task_target(project), str(task["task_id"])
    return Plan(
        company.key,
        t("Aufgabe löschen"),
        Request("DELETE", target.path.format(id=task_id)),
        (*about_project(project), *preview_of(ONE_TASK, task_values(task), [])),
        (),
        target,
        task_id,
        before=task,
        notes=(t("Löschen lässt sich in Zoho nicht zurücknehmen. Der Datensatz bleibt im Protokoll."),),
        deletes=True,
    )


# --- people ---


def people_lines(project: dict, masters: Masters) -> list[dict]:
    """Who works on the project, as lines of the form."""
    return [
        {
            "user": masters.by_id("users", row.get("user_id"), person_title(row)),
            "rate": to_decimal(row.get("rate")),
            "budget_hours": budget_of(row.get("budget_hours")),
            "_line": row,
        }
        for row in people_of(project, masters)
    ]


def people_plan(project: dict, lines: list[dict], masters: Masters, company: Company) -> Plan:
    """Who works on the project from now on, with rates and budgets. Everything else goes back as it is."""
    form_for(PROJECTS, project)
    project = with_people(project, masters)
    way, was = ways(project), people_lines(project, masters)
    lines = [{k: v for k, v in line.items() if k == "_line" or _fits(k, way)} for line in lines]
    if not lines:
        raise InputError(t("Ein Projekt braucht mindestens einen Mitarbeiter"))
    need(PEOPLE, way, lines)
    for line in lines:
        not_negative(PEOPLE.lines, line)
    once([line["user"].label for line in lines], [line["user"].id for line in lines])
    head, _ = load(FORMS["project_head"], project, masters)
    rows = [person_row(line, way["billing_type"], way["budget_type"]) for line in lines]
    draft = project_draft(FORMS["project_head"], head, [], masters, project, rows)
    now, before = ({line["user"].id: line for line in some} for some in (lines, was))
    came = [line["user"].label for number, line in now.items() if number not in before]
    left = [line for number, line in before.items() if number not in now]
    notes = [t("Die Änderung ersetzt den ganzen Datensatz in Zoho.")]
    if gone := [line["user"].label for line in left if has_hours(line["_line"])]:
        notes.append(
            t(
                "Was aus den erfassten Stunden von {} wird, ist nicht dokumentiert. Bitte in 5.4 nachsehen.",
                ", ".join(gone),
            )
        )
    return Plan(
        company.key,
        t("Mitarbeiter des Projekts ändern"),
        Request("PUT", f"projects/{project['project_id']}", body=draft.body),
        (
            *about_project(project),
            *_currency(project, lines),
            *(((t("Neu dabei"), ", ".join(came)),) if came else ()),
            *(((t("Nicht mehr dabei"), ", ".join(line["user"].label for line in left)),) if left else ()),
            *(
                (t("{} bisher", line["user"].label), terms or t("leer"))
                for number, line in before.items()
                if number in now and (terms := _terms(line, way)) != _terms(now[number], way)
            ),
        ),
        table_of(PEOPLE, lines),
        target_of(PROJECTS),
        str(project["project_id"]),
        draft.expect,
        project,
        notes=(*notes, *draft.notes),
        beside=draft.beside,
    )


def _fits(key: str, way: dict) -> bool:
    return any(f.key == key and asked(f, way) for f in PEOPLE.lines)


def _terms(line: dict, way: dict) -> str:
    """Rate and budget of a person, as far as they count for this project."""
    fields = [f for f in PEOPLE.lines[1:] if asked(f, way) and line.get(f.key) is not None]
    return ", ".join(f"{f.label} {write_field(f, line[f.key])}" for f in fields)
