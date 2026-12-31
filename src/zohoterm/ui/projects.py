"""The tasks of a project and the people who work on it, from the list of projects or from the project itself."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from rich.markup import escape
from textual.widgets import Static

from ..forms import task_values
from ..i18n import t
from ..modules import MODULES
from ..projects import (
    ONE_TASK,
    PEOPLE,
    about_project,
    one_task,
    people_lines,
    people_plan,
    task_line,
    task_plan,
    task_undo_plan,
    ways,
)
from ..session import load_record
from ..values import show
from ..writes import Outcome, Plan
from .base import BaseScreen
from .booking import FormScreen, PreviewScreen
from .dialogs import MenuDialog

PROJECTS = MODULES["projects"]


def about(project: dict) -> Static:
    """Whose project it is and how it is billed, above the fields."""
    return Static(escape(", ".join(text for _, text in about_project(project))), id="facts")


class TaskScreen(FormScreen):
    """A new task of a project, or one that is there already."""

    def __init__(self, project: dict, old: dict | None = None):
        super().__init__(ONE_TASK, {**ways(project), **(task_values(old) if old else {})}, old=old)
        self.project = project

    def headline(self) -> str:
        name = show(self.project.get("project_name"))
        return t("{}: Aufgabe ändern", name) if self.old else t("{}: neue Aufgabe", name)

    def body(self) -> list:
        return [about(self.project), *super().body()]

    def make_plan(self, values: dict, lines: list[dict]) -> Plan:
        return task_plan(self.project, values, self.session.company, self.old)


class PeopleScreen(FormScreen):
    """Who works on a project, with rates and budgets where the project asks for them."""

    def __init__(self, project: dict, lines: list[dict]):
        super().__init__(PEOPLE, ways(project), lines)
        self.project = project

    def headline(self) -> str:
        return t("{}: Mitarbeiter", show(self.project.get("project_name")))

    def body(self) -> list:
        return [about(self.project), *super().body()]

    def make_plan(self, values: dict, lines: list[dict]) -> Plan:
        return people_plan(self.project, lines, self.session.masters, self.session.company)


def add_task(screen: BaseScreen, row: dict, after: Callable) -> None:
    session = screen.session
    screen.job(
        lambda: load_record(session, PROJECTS, row),
        lambda project: screen.app.push_screen(TaskScreen(project), after),
    )


def change_people(screen: BaseScreen, row: dict, after: Callable) -> None:
    session = screen.session

    def prepare() -> tuple[dict, list[dict]]:
        project = load_record(session, PROJECTS, row)
        return project, people_lines(project, session.masters)

    screen.job(
        prepare,
        lambda found: screen.app.push_screen(PeopleScreen(*found), after),
        t("Auswahllisten werden geladen ..."),
    )


def change_task(screen: BaseScreen, row: dict, after: Callable) -> None:
    def then(project: dict, task: dict) -> None:
        screen.app.push_screen(TaskScreen(project, task), after)

    _one_task(screen, row, after, t("Welche Aufgabe ändern?"), then)


def delete_task(screen: BaseScreen, row: dict, after: Callable) -> None:
    def done(outcome: Outcome | None) -> None:
        # it is the task that has gone, the project is still there
        after(outcome and replace(outcome, gone=False))

    def then(project: dict, task: dict) -> None:
        screen.job(
            lambda: task_undo_plan(project, task, screen.session.company),
            lambda plan: screen.app.push_screen(PreviewScreen(plan, PROJECTS), done),
        )

    _one_task(screen, row, after, t("Welche Aufgabe löschen?"), then)


def _one_task(screen: BaseScreen, row: dict, after: Callable, title: str, then: Callable) -> None:
    """Go on with one task of this project. If there are several, the person chooses."""
    session = screen.session

    def ready(project: dict) -> None:
        tasks = project.get("tasks") or []

        def chosen(number: str | None) -> None:
            if number is None:
                after(None)
                return
            screen.job(lambda: one_task(project, tasks[int(number)], session.masters), lambda task: then(project, task))

        if not tasks:
            screen.say(t("Das Projekt hat noch keine Aufgaben"), "warn")
            after(None)
        elif len(tasks) == 1:
            chosen("0")
        else:
            screen.app.push_screen(MenuDialog(title, [(str(i), task_line(r)) for i, r in enumerate(tasks)]), chosen)

    screen.job(lambda: load_record(session, PROJECTS, row), ready)
