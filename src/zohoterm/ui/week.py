"""The timesheet: a week as a grid. Hours are typed right into the day, F2 shows and books them together."""

from __future__ import annotations

import json
from datetime import date, timedelta

from rich.markup import escape
from rich.text import Text
from textual.binding import Binding
from textual.coordinate import Coordinate
from textual.widgets import DataTable, Label, Static

from ..i18n import t
from ..masters import Choice
from ..times import (
    CHANGED,
    DAYS,
    DELETED,
    LONGEST,
    NEW,
    Change,
    Row,
    Week,
    clock,
    day_name,
    load_week,
    minutes_of,
    monday_of,
    parse_hours,
    settle,
    week_batch,
)
from ..values import InputError, parse_date, show_date
from ..writes import BOOKED, REFUSED, Batch, Outcome, Review
from .base import BaseScreen, key
from .booking import BREAK, UNSURE, PreviewScreen, one_line
from .dialogs import ChoiceDialog, MenuDialog, TextDialog

FIRST = 3  # column of the Monday, behind project, task and whether it is billed
LAST = FIRST + len(DAYS) - 1
HOURS, MARK, TOTAL = 5, 4, 6  # widths
HELD = "nicht gesendet"  # the booking before it was not clean
OPEN = "bold yellow1"  # plain "yellow" is one of the 16 terminal colours here, which Textual shows as orange
STYLES = {NEW: OPEN, CHANGED: OPEN, DELETED: f"{OPEN} strike"}


class WeekTable(DataTable):
    """The grid. Its cursor stays in the days, and what is typed goes to the screen."""

    BINDINGS = [
        Binding("up", "screen.move(-1, 0)", show=False),
        Binding("down", "screen.move(1, 0)", show=False),
        Binding("left", "screen.move(0, -1)", show=False),
        Binding("right", "screen.move(0, 1)", show=False),
        Binding("enter", "screen.enter", show=False),
        Binding("tab", "screen.step(1)", show=False),
        Binding("shift+tab", "screen.step(-1)", show=False),
        Binding("delete", "screen.empty", show=False),
        Binding("backspace", "screen.rub", show=False),
        Binding("home", "screen.move(0, -9)", show=False),
        Binding("end", "screen.move(0, 9)", show=False),
    ]

    def validate_cursor_coordinate(self, value: Coordinate) -> Coordinate:
        row, column = super().validate_cursor_coordinate(value)
        return Coordinate(row, min(max(column, FIRST), LAST))

    def on_key(self, event) -> None:
        if event.character and event.character in "0123456789:,.":
            event.stop()
            event.prevent_default()
            self.screen.type(event.character)


class WeekScreen(BaseScreen):
    """The hours of one user in one week."""

    BINDINGS = [
        *key("f2", "preview", "Vorschau", "ctrl+s"),
        *key("f4", "note", "Notiz"),
        *key("f5", "reload", "Neu laden", "ctrl+r"),
        *key("f6", "add_row", "Neue Zeile"),
        *key("f7", "turn(-1)", "Vorwoche", "ctrl+f"),
        *key("f8", "turn(1)", "Folgewoche", "ctrl+b"),
        *key("f9", "more", "Mehr", "ctrl+a"),
    ]

    def __init__(self, day: date):
        super().__init__()
        self.monday = monday_of(day)
        self.at: Coordinate | None = None  # where the cursor starts
        self.user: Choice | None = None
        self.week: Week | None = None
        self.typed: str | None = None  # hours that are being typed into the cell under the cursor
        self.leave = ""  # what was asked for once with unsaved hours
        self.day = day

    # --- what is on the screen ---

    def headline(self) -> str:
        return t("Zeiterfassung KW {}", self.monday.isocalendar().week)

    def body(self) -> list:
        return [
            Static(id="week-head"),
            WeekTable(id="week", cursor_type="cell"),
            Static(id="week-sums"),
            Static(id="week-cell"),
        ]

    def on_mount(self) -> None:
        super().on_mount()
        self.load()

    @property
    def table(self) -> WeekTable:
        return self.query_one(WeekTable)

    @property
    def unsaved(self) -> bool:
        return self.typed is not None or bool(self.week and self.week.changes())

    def load(self) -> None:
        """This user and this week from Zoho. The first time the user has to be found out."""

        def work() -> tuple[Choice | None, Week | None]:
            masters, user = self.session.masters, self.user
            if user is None:
                users = masters.choices("users")
                mine = [c for c in users if c.data.get("is_current_user")] or users
                user = mine[0] if len(mine) == 1 else None
            return user, load_week(self.session.client, masters, user, self.monday) if user else None

        def ready(found: tuple[Choice | None, Week | None]) -> None:
            self.user, self.week = found
            if self.week is None:
                self.choose_user()
                return
            self.build()
            if not self.week.rows:
                self.say(t("In dieser Woche und den vier davor steht nichts. F6 wählt Projekt und Aufgabe"), "warn")
            else:
                self.hint()

        self.typed, self.leave = None, ""
        self.job(work, ready, t("Die Woche wird geladen ..."))

    def build(self) -> None:
        """The table from scratch: another week, another row or another width of the window."""
        week, table = self.week, self.table
        if week is None:
            return
        at = self.at or (table.cursor_coordinate if table.row_count else Coordinate(0, FIRST + self.start_day()))
        self.at = None
        fixed = (HOURS + 2) * len(DAYS) + MARK + 2 + TOTAL + 2 + 4 + 1  # with the space beside the cells
        room = max(self.app.size.width - 2 - fixed, 20)
        project = max([10, *(len(row.project) for row in week.rows)])
        task = max([10, *(len(row.task) for row in week.rows)])
        if project + task > room:
            project = max(min(project, room // 2), room - task)
            task = room - project
        self.widths = (project, task)
        table.clear(columns=True)
        table.add_column(t("Projekt"), width=project)
        table.add_column(t("Aufgabe"), width=task)
        table.add_column(t("Abr."), width=MARK)
        for i in range(len(DAYS)):
            day = week.date(i)
            style = "bold reverse" if day == date.today() else ""
            table.add_column(Text(f"{t(DAYS[i])} {day:%d}", style=style, justify="right"), width=HOURS)
        table.add_column(Text(t("Summe"), justify="right"), width=TOTAL)
        for row in week.rows:
            table.add_row(*self.line(row))
        table.move_cursor(row=at.row, column=at.column)
        table.focus()
        self.paint()

    def hint(self) -> None:
        self.say(t("Stunden eintippen: 8, 8:30 oder 8,5. Enter öffnet die Notiz, Entf leert den Tag"))

    def start_day(self) -> int:
        """The day that was asked for, today or that of the command."""
        return self.day.weekday() if monday_of(self.day) == self.monday else 0

    def line(self, row: Row) -> list[Text]:
        names = [Text(text, no_wrap=True, overflow="ellipsis") for text in (row.project, row.task)]
        mark = Text(t("ja") if row.billable else t("nein"))
        return [*names, mark, *(self.hours(row, day) for day in range(len(DAYS))), self.total(row.minutes)]

    @staticmethod
    def hours(row: Row, day: int) -> Text:
        cell, state = row.cells[day], row.state(day)
        if cell.lost:
            text, style = clock(cell.minutes), "bold red"
        elif state == DELETED:
            text, style = clock(minutes_of(cell.entry)), STYLES[state]
        elif cell.minutes:
            text, style = clock(cell.minutes), STYLES.get(state) or ("dim" if cell.locked else "")
        else:
            text, style = "·", "dim"
        return Text(text, style=style, justify="right")

    @staticmethod
    def total(minutes: int) -> Text:
        return Text(clock(minutes) if minutes else "", justify="right")

    def paint(self) -> None:
        """The same rows with what they hold now."""
        for i, row in enumerate(self.week.rows):
            for j, text in enumerate(self.line(row)):
                self.table.update_cell_at(Coordinate(i, j), text)
        if self.typed is not None:
            self.table.update_cell_at(
                self.table.cursor_coordinate, Text(f"{self.typed}_"[-HOURS:], style=OPEN, justify="right")
            )
        self.show_rest()

    def show_rest(self) -> None:
        """What stands around the table: user, sums, and everything about the cell under the cursor."""
        week = self.week
        first, last = (show_date(week.date(day).isoformat()) for day in (0, 6))
        head = t("KW {}, {} bis {}, Benutzer {}", week.number, first, last, week.user.label)
        self.query_one("#week-head", Static).update(escape(head))
        self.query_one("#week-sums", Static).update(self.sums())
        self.query_one("#week-cell", Static).update(self.about())

    def sums(self) -> Text:
        week = self.week
        if not week.rows:
            return Text("")
        project, task = self.widths
        days = "".join(f" {clock(m) if (m := week.total(day)) else '':>{HOURS}} " for day in range(len(DAYS)))
        head = f" {t('Summe'):<{project + task + MARK + 4}} "
        text = Text(f"{head}{days} {clock(week.total()):>{TOTAL}} ", style="bold", no_wrap=True)
        text.append("\n" + " " + t("davon abrechenbar {}", clock(week.billable)), style="not bold")
        if changes := len(week.changes()):
            text.append("   " + t("{} noch nicht gebucht, F2 bucht", changes), style=OPEN)
        return text

    def about(self) -> str:
        if not self.week.rows:
            return ""
        row, day = self.here()
        cell, state = row.cells[day], row.state(day)
        names = ", ".join(name for name in (row.customer, row.project, row.task) if name)
        billable = t("abrechenbar") if row.billable else t("nicht abrechenbar")
        hours = clock(cell.minutes) if cell.minutes else t("keine Zeit")
        entry = cell.entry or {}
        begin, end = (str(entry.get(name) or "").strip() for name in ("begin_time", "end_time"))
        if begin and end and cell.minutes == minutes_of(entry):
            hours += f" ({begin} {t('bis')} {end})"
        facts = f"{day_name(self.week.date(day))}: [b]{hours}[/b]"
        if state:
            old = t(", in Zoho {}", clock(minutes_of(entry))) if entry else ""
            facts += f"  [yellow]{t('noch nicht gebucht')}{old}[/]"
        elif cell.locked:
            facts += f"  [dim]{escape(cell.locked)}[/]"
        note = escape(one_line(cell.notes)) if cell.minutes and cell.notes else f"[dim]{t('keine')}[/]"
        return f"{escape(names)}, {billable}\n{facts}\n{t('Notiz')}: {note}"

    def here(self) -> tuple[Row, int]:
        at = self.table.cursor_coordinate
        return self.week.rows[at.row], at.column - FIRST

    def on_resize(self) -> None:
        if self.week is not None and self.table.row_count:
            self.build()

    def on_data_table_cell_highlighted(self, event: DataTable.CellHighlighted) -> None:
        if self.week and self.week.rows and event.coordinate == self.table.cursor_coordinate:
            self.query_one("#week-cell", Static).update(self.about())

    # --- typing hours ---

    @property
    def usable(self) -> bool:
        """Whether there is a cell to work in."""
        return bool(self.week and self.week.rows) and not self.working

    def refuse(self) -> bool:
        """Say why this cell cannot be changed, if so."""
        row, day = self.here()
        if reason := row.cells[day].locked:
            self.say(reason, "warn")
        return bool(reason)

    def type(self, character: str) -> None:
        if not self.usable or (self.typed is None and self.refuse()):
            return
        self.typed = ((self.typed or "") + character)[:HOURS]
        self.leave = ""
        self.say(t("Enter übernimmt und geht zum nächsten Tag, F4 öffnet die Notiz dazu, Esc verwirft"))
        self.paint()

    def action_rub(self) -> None:
        if self.typed is not None:
            self.typed = self.typed[:-1] or None
            self.paint()

    def take(self) -> bool:
        """Put what was typed into its cell. A mistake stays there and is explained."""
        if self.typed is None:
            return True
        row, day = self.here()
        try:
            row.cells[day].minutes = parse_hours(self.typed)
        except InputError as exc:
            self.say(str(exc), "error")
            return False
        self.typed = None
        self.say("")
        self.paint()
        return True

    def action_move(self, rows: int, columns: int) -> None:
        if self.usable and self.take():
            row, column = self.table.cursor_coordinate
            self.table.move_cursor(row=row + rows, column=column + columns)

    def action_step(self, by: int) -> None:
        """The next day, behind the Sunday the Monday of the next row."""
        if self.usable and self.take():
            row, column = self.table.cursor_coordinate
            place = row * len(DAYS) + column - FIRST + by
            if 0 <= place < len(self.week.rows) * len(DAYS):
                self.table.move_cursor(row=place // len(DAYS), column=FIRST + place % len(DAYS))

    def action_enter(self) -> None:
        if self.typed is None:
            self.action_note()
        else:
            self.action_step(1)

    def action_empty(self) -> None:
        if self.usable and not self.refuse():
            row, day = self.here()
            self.typed, row.cells[day].minutes = None, 0
            self.leave = ""
            self.paint()

    def on_mouse_down(self) -> None:
        """A click may move the cursor away from what was typed, so that has to find its place before."""
        if not self.take():
            self.typed = None
            self.paint()

    # --- notes and rows ---

    def note_dialog(self, title: str, value: str, done) -> None:
        def check(text: str) -> str:
            much = len(text) - LONGEST
            return t("Zoho nimmt höchstens {} Zeichen, das sind {} zu viel", LONGEST, much) if much > 0 else ""

        def taken(text: str | None) -> None:
            if text is not None:
                done(text.replace(BREAK, "\n"))
                self.leave = ""
                self.paint()

        self.app.push_screen(TextDialog(title, one_line(value), check=check), taken)

    def action_note(self) -> None:
        if not self.usable or not self.take() or self.refuse():
            return
        row, day = self.here()
        cell = row.cells[day]
        if not cell.minutes:
            self.say(t("Zuerst die Stunden eintippen, dann die Notiz"), "warn")
            return
        title = t("Notiz für {}, {}", day_name(self.week.date(day)), row.task)
        self.note_dialog(title, cell.notes, lambda text: setattr(cell, "notes", text))

    def note_for_all(self) -> None:
        row, day = self.here()
        cells = [cell for cell in row.cells if cell.minutes and not cell.locked]
        if not cells:
            self.say(t("In dieser Zeile gibt es keine Zeit, die sich ändern lässt"), "warn")
            return

        def done(text: str) -> None:
            for cell in cells:
                cell.notes = text

        self.note_dialog(t("Notiz für alle Tage, {}", row.task), row.cells[day].notes, done)

    def action_add_row(self) -> None:
        if self.week is None or not self.take():
            return
        masters = self.session.masters

        def projects(found: list[Choice]) -> None:
            if not found:
                self.say(t("In Zoho gibt es kein aktives Projekt"), "warn")
                return
            whole = {c.id: c for c in found}
            shown = [Choice(c.id, ", ".join(filter(None, (c.label, c.data.get("customer_name"))))) for c in found]
            self.app.push_screen(ChoiceDialog(t("Projekt"), shown), lambda c: c and tasks(whole[c.id]))

        def tasks(project: Choice) -> None:
            def choose(found: list[Choice]) -> None:
                if not found:
                    self.say(t("Das Projekt {} hat in Zoho keine offene Aufgabe", project.label), "warn")
                    return
                title = t("Aufgabe in {}", project.label)
                self.app.push_screen(ChoiceDialog(title, found), lambda c: c and add(project, c))

            self.job(lambda: masters.tasks(project.id), choose)

        def add(project: Choice, task: Choice) -> None:
            column = self.table.cursor_coordinate.column if self.week.rows else FIRST + self.start_day()
            self.at = Coordinate(self.week.add(project, task), column)
            self.build()
            self.hint()

        self.job(lambda: masters.choices("projects"), projects)

    def turn_billable(self) -> None:
        row, _ = self.here()
        if any(cell.locked for cell in row.cells):
            text = t("In dieser Zeile steht eine Zeit, die sich nicht mehr ändern lässt. F6 legt eine neue an")
            self.say(text, "warn")
            return
        row.billable = not row.billable
        self.leave = ""
        self.paint()

    def choose_user(self) -> None:
        def chosen(user: Choice | None) -> None:
            if user:
                self.user = user
                self.load()
            elif self.week is None:
                self.dismiss(None)

        users = self.session.masters.choices("users")
        self.app.push_screen(ChoiceDialog(t("Benutzer"), users), chosen)

    def choose_week(self) -> None:
        def check(text: str) -> str:
            try:
                parse_date(text)
            except InputError as exc:
                return str(exc)
            return ""

        def chosen(text: str | None) -> None:
            if text:
                self.day = parse_date(text)
                self.go_to(self.day)

        dialog = TextDialog(t("Woche mit diesem Tag"), hint=t("TT.MM.JJJJ, h, +7, 2512"), check=check)
        self.app.push_screen(dialog, chosen)

    def action_more(self) -> None:
        if self.working or self.week is None or not self.take():
            return
        actions = [("week", t("Andere Woche"))]
        if self.week.rows:
            row, _ = self.here()
            turned = t("Zeile nicht abrechnen") if row.billable else t("Zeile abrechnen")
            actions += [("billable", turned), ("notes", t("Eine Notiz für alle Tage der Zeile"))]
        if len(self.session.masters.choices("users")) > 1:
            actions.append(("user", t("Anderer Benutzer")))

        def chosen(name: str | None) -> None:
            if name in ("week", "user") and not self.may_leave(name):
                return
            if name:
                {
                    "week": self.choose_week,
                    "billable": self.turn_billable,
                    "notes": self.note_for_all,
                    "user": self.choose_user,
                }[name]()

        self.app.push_screen(MenuDialog(t("Zeiterfassung"), actions), chosen)

    # --- other weeks and leaving ---

    def may_leave(self, way: str) -> bool:
        """Unsaved hours are only thrown away when the same thing is asked for twice."""
        if not self.unsaved or self.leave == way:
            return True
        self.leave = way
        self.say(t("Die Zeiten dieser Woche sind nicht gebucht. Noch einmal dieselbe Taste verwirft sie"), "warn")
        return False

    def go_to(self, day: date) -> None:
        self.monday = monday_of(day)
        self.at = Coordinate(0, FIRST + self.start_day())
        self.refresh_top()
        self.load()

    def action_turn(self, by: int) -> None:
        if not self.working and self.may_leave(f"turn {by}"):
            self.go_to(self.monday + timedelta(weeks=by))

    def action_reload(self) -> None:
        if not self.working and self.may_leave("reload"):
            self.session.masters.reload()  # a new project or task shall be there too
            self.load()

    def action_back(self) -> None:
        if self.typed is not None:
            self.typed = None
            self.say("")
            self.paint()
        elif self.may_leave("back"):
            self.dismiss(None)

    # --- booking ---

    def action_preview(self) -> None:
        if self.week is None or self.working or not self.take():
            return
        session = self.session

        def ready(found: tuple[list[Change], Batch]) -> None:
            changes, batch = found
            self.app.push_screen(WeekPreview(batch), lambda outcomes: self.after(changes, outcomes))

        self.job(lambda: week_batch(self.week, session.client, session.company), ready)

    def after(self, changes: list[Change], outcomes: list[Outcome] | None) -> None:
        if not outcomes:
            return
        settle(changes, outcomes)
        self.paint()
        booked = sum(outcome.status == BOOKED for outcome in outcomes)
        clean = booked == len(changes) and not any(change.cell.lost for change in changes)
        self.say(t("{} von {} Einträgen gebucht", booked, len(changes)), "good" if clean else "warn")


class WeekPreview(PreviewScreen):
    """All changes of the week in one table, and afterwards what became of each of them."""

    def __init__(self, batch: Batch):
        super().__init__(batch, None)

    def look(self) -> Review:
        return self.session.gate.review_all(self.plan)

    def send(self, review: Review, typed: str) -> list[Outcome]:
        return self.session.gate.execute_all(self.plan, review, typed)

    def can_attach(self) -> bool:
        return False

    def booked(self, outcomes: list[Outcome]) -> None:
        self.booking = self.app.booking = False
        self.outcome = outcomes
        self.query_one("#word").display = False
        plans = self.plan.plans
        became = [outcome.status for outcome in outcomes] + [HELD] * (len(plans) - len(outcomes))
        head, *rows = self.plan.table
        table = ((t("Ergebnis"), *head), *((t(status), *row) for status, row in zip(became, rows, strict=True)))
        self.show_table(table)
        for i, status in enumerate(became):
            color = {BOOKED: "green", REFUSED: "red"}.get(status, "yellow")
            cell = Text(t(status), style=f"bold {color}")
            self.query_one("#plan-lines", DataTable).update_cell_at(Coordinate(i, 0), cell)
        done = sum(outcome.status == BOOKED for outcome in outcomes)
        color = "green" if done == len(plans) and not any(o.differences for o in outcomes) else "yellow"
        lines = [f"[bold {color}]{t('{} von {} Einträgen gebucht', done, len(plans))}[/]"]
        if len(outcomes) < len(plans):
            lines.append(t("Danach wurde angehalten. Der Rest ist nicht gesendet und steht noch in der Woche."))
        end = outcomes[-1]  # only the last one can be anything but booked as planned
        if end.status != BOOKED or end.differences or not (end.record or end.gone):
            where = ", ".join(self.plan.table[len(outcomes)][:3])
            lines.append(f"[bold]{escape(where)}[/]: {escape(end.message)}")
            lines.append(t("Kontrolle: {}", escape(end.check)))
            lines += [f"[bold red]{t('Abweichung: {}', escape(d))}[/]" for d in end.differences]
            if end.status not in (BOOKED, REFUSED):
                lines.append(f"[bold yellow]{t(UNSURE)}[/]")
        elif done:
            lines.append(t("Kontrolle: {}", t("jeder Eintrag zurückgelesen, alles stimmt überein")))
        numbers = [outcome.number for outcome in outcomes if outcome.number]
        if numbers:
            span = numbers[0] if len(numbers) == 1 else f"{numbers[0]} {t('bis')} {numbers[-1]}"
            lines.append(f"[dim]{t('Protokoll {}', escape(span))}[/]")
        self.query_one("#warnings", Static).update("\n".join(lines))
        self.query_one("#warnings").display = True
        self.query_one("#ask", Label).update(escape(t("F12 zurück")))
        self.refresh_top()
        self.refresh_bindings()
        self.query_one("#plan").focus()
        self.query_one("#warnings").scroll_visible(animate=False)

    def action_body(self) -> None:
        view = self.query_one("#technical", Static)
        requests = (plan.request for plan in self.plan.plans)
        view.update(
            escape(
                "\n".join(
                    f"{r.method} {r.product}/{r.path} {json.dumps(r.body, ensure_ascii=False) if r.body else ''}"
                    for r in requests
                )
            )
        )
        view.display = not view.display
