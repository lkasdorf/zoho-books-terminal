"""The main menu in a large window: framed groups, what is waiting, and the chart."""

from __future__ import annotations

from dataclasses import dataclass, replace

from rich.cells import cell_len, set_cell_size
from rich.style import Style
from rich.text import Text
from textual.containers import Vertical
from textual.widgets import Digits, Static

from ..config import OVERVIEW, ROOMY
from ..i18n import t
from ..modules import LISTS, Entry
from ..session import Query
from ..tables import Table, from_list
from ..values import NUMBERS, show, show_amount, show_date
from ..work import SOON, TASKS, Task, Work, load_work
from .base import EXPECTED
from .lists import ListScreen

BRIGHT, SOFT, QUIET = "bold #f2fff4", "#a5dfb0", "#5f9a6c"
COLOURS = {"late": "#ff6b5e", "soon": "#e3b341", "": SOFT}  # red and yellow mean nothing else here
CHART = 14  # least height of the chart with its frame
GAP = 2  # columns between two values
Place = tuple[int, int, int, int]  # x, y, width, height


# --- which part goes where -----------------------------------------------------------


@dataclass(frozen=True)
class Layout:
    view: str
    menu: int  # width of the menu
    air: bool  # a free line between two entries
    places: dict[str, Place]  # the parts beside the menu, counted from their own corner


def menu_width(entries: list[Entry]) -> int:
    """Of one group: the number, the longest title and the frame."""
    return max(cell_len(e.title) for e in entries) + 5 + 4


def lay_out(view: str, width: int, height: int, groups: list[list[Entry]], rows: dict[str, int], logo: tuple[int, int]):
    """The chosen view, the roomy one if the window is too small for the other, None if it is for both."""
    one = max(map(menu_width, groups))
    sizes = [len(group) for group in groups]
    if view == OVERVIEW and (found := _overview(width, height, one, sizes, rows, logo)):
        return found
    return _roomy(width, height, one, sizes, rows, logo)


def _roomy(width: int, height: int, one: int, sizes: list[int], rows: dict[str, int], logo: tuple[int, int]):
    """Two groups side by side, on the right the work, one or two lists and the chart."""
    pairs = [max(sizes[i : i + 2]) for i in range(0, len(sizes), 2)]
    air = height >= sum(2 * size + 2 for size in pairs)
    menu = 2 * one + 1 + (8 if air else 0)
    right = width - menu - 2
    if height < sum(size + 2 for size in pairs) or right < 96:
        return None
    wide, high = logo
    upper = Todo.height(2 if air else 0)
    with_logo = high and height - max(high + 1, upper) >= 34 and right - wide - 5 >= 90
    if with_logo:
        upper = max(high + 1, upper)
    more = right >= 170
    middle = _list_height(height - upper, max(rows["due"], rows["banklines"] if more else 0), air)
    places = {"todo": (0, 0, right - (wide + 5 if with_logo else 0), upper)}
    if with_logo:
        places["logo"] = (right - wide - 4, 0, wide + 4, upper)
    if more:
        half = right // 2
        places["due"] = (0, upper, half, middle)
        places["banklines"] = (half + 1, upper, right - half - 1, middle)
    else:
        places["due"] = (0, upper, right, middle)
    below = upper + middle
    return Layout(ROOMY, menu, air, {**places, "cash": (0, below, right, height - below)})


def _overview(width: int, height: int, one: int, sizes: list[int], rows: dict[str, int], logo: tuple[int, int]):
    """All groups in one column, on the right the key figures, two or three lists and the chart."""
    right = width - one - 2
    if height < sum(size + 2 for size in sizes) or right < 160:
        return None
    places, each = {}, (right + 1) // len(TASKS)
    for n, task in enumerate(TASKS):
        places[task.key] = (n * each, 0, right - n * each if task is TASKS[-1] else each - 1, Card.HEIGHT)
    parts = ("due", "banklines", "noreceipt")[: 3 if right >= 240 else 2]
    middle, x = _list_height(height - Card.HEIGHT, max(rows[p] for p in parts), True), 0
    for part in parts:  # the due dates have the most columns
        each = right - x if part == parts[-1] else (right + 1) // len(parts) - 1 + (8 if part == "due" else -4)
        places[part] = (x, Card.HEIGHT, each, middle)
        x += each + 1
    below, (wide, high) = Card.HEIGHT + middle, logo
    with_logo = 0 < high <= height - below and right - wide - 5 >= 90
    places["cash"] = (0, below, right - (wide + 5 if with_logo else 0), height - below)
    if with_logo:
        places["logo"] = (right - wide - 4, below, wide + 4, height - below)
    return Layout(OVERVIEW, one, False, places)


def _list_height(room: int, rows: int, air: bool) -> int:
    """With free lines if there is room for all rows that way. The chart keeps two fifths."""
    rows, most = max(rows, 3), room - max(CHART, room * 2 // 5)
    return 2 * rows + 5 if air and 2 * rows + 5 <= most else min(rows + 3, most)


# --- the parts -----------------------------------------------------------------------


class Panel(Static):
    """A frame with a title. It paints itself again whenever its size changes."""

    def __init__(self, key: str):
        super().__init__(id=key, classes="panel")
        self.display = False

    def on_resize(self) -> None:
        self.paint()

    def paint(self) -> None:
        raise NotImplementedError

    def note(self, text: str) -> None:
        self.update(Text(text, QUIET))


class Todo(Panel):
    """A line for everything that waits: how many, how much and since when."""

    @staticmethod
    def height(gap: int) -> int:
        lines = 1 + len(TASKS)
        return lines + 2 + ((lines - 1) * gap + 2 if gap else 0)

    def paint(self) -> None:
        work = self.screen.work
        self.border_title = t("Zu erledigen")
        self.border_subtitle = t("Stand {}, F5 lädt neu", f"{work.at:%H:%M}") if work else ""
        self.tasks: dict[int, Task] = {}  # the line each of them stands in
        if not work:
            self.note(self.screen.work_state)
            return
        room, base = self.size.width, self.app.session.company.currency
        sums = {task.key: work.sums(task) for task in TASKS}
        codes = sorted({c for found in sums.values() for c, v in found.items() if v}, key=lambda c: (c != base, c))
        titles = {task.key: task.title for task in TASKS}
        label, number = max(map(cell_len, titles.values())), max(len(t("Anzahl")), 5)
        widths = {c: max(len(c), *(len(show_amount(s.get(c, 0))) for s in sums.values())) for c in codes}
        used = 6 + label + number + 10 + 2 * GAP
        shown = [c for n, c in enumerate(codes) if used + sum(widths[x] + GAP for x in codes[: n + 1]) <= room]
        if shown != codes:  # an amount nobody sees must at least be named
            self.border_subtitle = t("ohne Platz: {}", ", ".join(c for c in codes if c not in shown))
        spare = room - used - sum(widths[c] + GAP for c in shown)
        pad = " " * (GAP + max(0, min(8, spare // (len(shown) + 2))))
        gap = next(g for g in (2, 1, 0) if not g or self.height(g) <= self.size.height + 2)
        text = Text("\n" if gap else "", no_wrap=True)
        head = [f"{t('Nr.'):<6}{'':<{label}}", f"{t('Anzahl'):>{number}}", *(f"{c:>{widths[c]}}" for c in shown)]
        text.append(pad.join([*head, t("Älteste")]), f"bold {QUIET}")
        for n, task in enumerate(TASKS):
            text.append("\n" * (1 + gap))
            self.tasks[(1 if gap else 0) + (n + 1) * (1 + gap)] = task
            text.append(f"{task.number:<6}", BRIGHT)
            problem, rows = work.problems.get(task.part), work.of(task)
            colour = COLOURS[task.urgency] if rows else SOFT
            text.append(set_cell_size(titles[task.key], label) + pad, colour)
            if problem:
                text.append(t("nicht geladen: {}", problem), QUIET)
                continue
            text.append(f"{len(rows):>{number}}", f"bold {colour}" if rows else QUIET)
            for code in shown:
                value = sums[task.key].get(code)
                text.append(pad + f"{show_amount(value) if value else '':>{widths[code]}}", SOFT)
            text.append(pad + show_date(work.oldest(task)), QUIET)
        self.update(text)

    def on_click(self, event) -> None:
        if task := self.tasks.get(event.get_content_offset_capture(self).y):
            self.screen.open_task(task)


class Card(Vertical):
    """One of them as a key figure in large digits."""

    HEIGHT = 8

    def __init__(self, task: Task):
        super().__init__(Digits(""), Static(), id=task.key, classes="panel card")
        self.what, self.display = task, False

    def on_resize(self) -> None:
        self.paint()

    def paint(self) -> None:
        work, task = self.screen.work, self.what
        self.border_title, self.border_subtitle = task.title, task.number
        problem, rows = self.screen.work_state, []
        if work:
            problem, rows = work.problems.get(task.part), work.of(task)
            problem = problem and t("nicht geladen: {}", problem)
        self.set_class(bool(rows) and task.urgency == "late", "late")
        digits, below = self.query_one(Digits), self.query_one(Static)
        digits.update("" if problem else str(len(rows)))
        digits.styles.color = COLOURS[task.urgency] if rows and task.urgency else Style.parse(BRIGHT).color.name
        found = sorted((c, v) for c, v in work.sums(task).items() if v) if work else []
        parts = [f"{c} {show_amount(v)}" for c, v in found]
        lines, room = [], self.content_size.width
        for part in parts:  # as many side by side as there is room for
            if lines and cell_len(lines[-1]) + 3 + cell_len(part) <= room:
                lines[-1] += f"   {part}"
            else:
                lines.append(part)
        if len(lines) > 2:
            lines = [lines[0], t("und {} weitere Währungen", len(parts) - 1)]
        below.update(Text(problem or "\n".join(lines), QUIET))

    def on_click(self) -> None:
        self.screen.open_task(self.what)


# columns of each list, and the one that gives way when there is little room
COLUMNS = {
    "due": (
        ("due_date", "days", "kind", "vendor_name|customer_name", "bill_number|invoice_number", "currency_code"),
        "vendor_name|customer_name",
        "balance",
    ),
    "banklines": (("date", "account_name", "description", "currency_code"), "description", "in"),
    "noreceipt": (
        ("date", "vendor_name|merchant_name", "bill_number|reference_number", "currency_code"),
        "vendor_name|merchant_name",
        "total",
    ),
}


class Waiting(Panel):
    """The first rows of a list of the menu, as many as there is room for."""

    def __init__(self, part: str):
        super().__init__(part)
        self.part = part
        self.number = next(task.number for task in reversed(TASKS) if task.part == part)

    def table(self) -> Table:
        module, rows = LISTS[self.part], self.screen.work.rows[self.part]
        if self.part == "banklines":  # one column instead of two, what goes out has a minus
            rows = [{**r, "in": r["in"] if r.get("in") else -(r.get("out") or 0)} for r in rows]
            rows = [
                {**r, "description": r.get("description") or r.get("payee") or r.get("reference_number")} for r in rows
            ]
        if self.part == "noreceipt":  # an expense often names nobody
            rows = [
                {**r, "vendor_name": r.get("vendor_name") or r.get("merchant_name") or r.get("account_name")}
                for r in rows
            ]
        keys, _, amount = COLUMNS[self.part]
        made = from_list(module, rows)
        order = [next(n for n, c in enumerate(made.columns) if c.key == key) for key in (*keys, amount)]
        columns = [made.columns[n] for n in order]
        if self.part == "due":  # only the number, the words stand in the list itself
            columns[1] = replace(columns[1], kind="number")
        if self.part == "banklines":
            columns[-1] = replace(LISTS["noreceipt"].columns[6], key="in")
        return Table(module.title, tuple(columns), [[row[n] for n in order] for row in made.rows])

    def paint(self) -> None:
        work = self.screen.work
        self.border_title = t("Offene Bankumsätze") if self.part == "banklines" else LISTS[self.part].title
        self.border_subtitle = self.number
        if not work or self.part in work.problems:
            self.note(t("nicht geladen: {}", work.problems[self.part]) if work else self.screen.work_state)
            return
        table, room, high = self.table(), self.size.width, self.size.height
        if not table.rows:
            self.note(t("Es fehlt kein Beleg") if self.part == "noreceipt" else t("Es ist nichts offen"))
            return
        cells = [[show(v, c.kind) for v, c in zip(row, table.columns, strict=True)] for row in table.rows]
        widths = [
            min(max(cell_len(c.title), *(cell_len(row[n]) for row in cells)), max(c.width, 10))
            for n, c in enumerate(table.columns)
        ]
        elastic = COLUMNS[self.part][0].index(COLUMNS[self.part][1])
        widths[elastic] = max(8, min(widths[elastic], room - sum(widths) - GAP * (len(widths) - 1) + widths[elastic]))
        gap = 1 if 2 * len(cells) + 2 <= high else 0
        if not gap and len(cells) + 1 > high:
            cells, left = cells[: max(high - 2, 0)], len(cells) - max(high - 2, 0)
        else:
            left = 0
        text = Text("\n" if gap else "", no_wrap=True)

        def line(values: list[str], styles: list[str]) -> None:
            for n, (value, width, style) in enumerate(zip(values, widths, styles, strict=True)):
                number = table.columns[n].kind in NUMBERS
                cut = value if number or cell_len(value) <= width else set_cell_size(value, width - 1) + "…"
                space = " " * max(0, width - cell_len(cut))
                text.append((space + cut if number else cut + space) + " " * GAP, style)

        line([c.title for c in table.columns], [f"bold {QUIET}"] * len(widths))
        for row, values in zip(table.rows, cells, strict=False):
            styles = [SOFT] * (len(widths) - 1) + [BRIGHT]
            if self.part == "due" and row[1] is not None and row[1] <= SOON:
                styles[0] = styles[1] = COLOURS["late" if row[1] < 0 else "soon"]
            text.append("\n" * (1 + gap))
            line(values, styles)
        if left:
            text.append("\n" + t("und {} weitere, alle mit {}", left, self.number), QUIET)
        self.update(text)

    def on_click(self) -> None:
        self.screen.action_open(self.number)


# --- the screen ----------------------------------------------------------------------


class Desk:
    """What the menu screen does in a large window. In a small one it stays as it was."""

    layout_: Layout | None = None
    work: Work | None = None
    looking = False  # Zoho is being asked for the work
    trouble = ""

    def parts(self) -> list:
        return [Todo("todo"), *map(Card, TASKS), *map(Waiting, COLUMNS)]

    @property
    def work_state(self) -> str:
        """Instead of the figures as long as there are none."""
        if self.trouble:
            return t("nicht geladen: {}", self.trouble)
        return t("wird geladen ...")

    def group_text(self, entries: tuple[Entry, ...]) -> str:
        """One group of the menu with its numbers brighter than the titles. The frame has its title."""
        from rich.markup import escape

        line = "[@click=screen.open('{0}')][{1}]{0:<5}[/][{2}]{3}[/][/]"
        lines = [line.format(e.number, BRIGHT, SOFT, escape(e.title)) for e in entries]
        return ("\n\n" if self.layout_.air else "\n").join(lines)

    def place_parts(self) -> None:
        """Move every part to its place, and hide what has none."""
        layout = self.layout_
        self.set_class(layout is not None, "desk")
        for view in (ROOMY, OVERVIEW):
            self.set_class(layout is not None and layout.view == view, view)
        self.set_class(layout is not None and layout.air, "air")
        self.query_one("#menu").styles.width = layout.menu if layout else None
        for part in self.query_one("#start").children:
            place = layout.places.get(part.id) if layout else None
            if layout or part.id not in ("cash", "logo"):
                part.display = place is not None
            styles = part.styles
            styles.position = "absolute" if place else None
            styles.offset = place[:2] if place else None
            styles.width, styles.height = place[2:] if place else (None, None)

    def paint_parts(self) -> None:
        for part in self.query(".panel").results():
            if part.display and part.id != "cash":
                part.paint()

    # --- what is waiting ---

    def look(self) -> None:
        """Ask Zoho what is waiting. The menu works meanwhile, and a mistake stays in the frames."""
        if self.looking:
            return
        self.looking, self.trouble = True, ""
        session = self.app.session
        self.written = session.client.written
        ahead = session.ahead if session.ahead and session.ahead.take("work") else None

        def run() -> None:
            work, trouble = None, ""
            try:
                if ahead:
                    work = ahead.found()
                else:
                    with session.loading:
                        if not self.is_attached or not self.app.is_running:
                            return  # the company was left meanwhile
                        work = load_work(session)
            except EXPECTED as exc:
                trouble = str(exc)
            if self.is_attached and self.app.is_running:
                self.app.call_from_thread(self.looked, work, trouble)

        self.run_worker(run, thread=True)

    def looked(self, work: Work | None, trouble: str) -> None:
        self.looking, self.trouble = False, trouble
        self.work = work
        self.fit()  # the lists are as high as their rows need
        self.paint_parts()

    def look_again(self) -> None:
        """After a booking the figures are old."""
        if self.layout_ and self.work and self.app.session.client.written != self.written:
            self.look()

    def open_task(self, task: Task) -> None:
        module, (name, value) = LISTS[task.opens or task.part], task.choice
        index = next((n for n, (_, params) in enumerate(module.filters) if name and params.get(name) == value), 0)
        self.app.push_screen(ListScreen(module, Query(filter_index=index)))
