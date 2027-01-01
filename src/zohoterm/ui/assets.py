"""The sale and the write-off of a fixed asset, and the form of one with the custom fields of the company."""

from __future__ import annotations

from collections.abc import Callable

from rich.markup import escape
from textual.widgets import Static

from ..assets import WRITE_OFF, about_asset, in_use, sale_form, sale_plan, sold_lines, write_off_plan
from ..i18n import t
from ..modules import MODULES
from ..session import load_record
from ..values import show
from ..writes import Plan
from .base import BaseScreen
from .booking import FormScreen

ASSETS = MODULES["fixedassets"]


class WriteOffScreen(FormScreen):
    """When an asset was gone, and where what it was still worth goes."""

    def __init__(self, asset: dict):
        super().__init__(WRITE_OFF)
        self.asset = asset

    def headline(self) -> str:
        return t("{} ausbuchen", show(self.asset.get("asset_name")))

    def body(self) -> list:
        return [about(self.asset), *super().body()]

    def make_plan(self, values: dict, lines: list[dict]) -> Plan:
        return write_off_plan(self.asset, values, self.session.company)


class SaleScreen(FormScreen):
    """The line of an invoice that an asset was sold with."""

    def __init__(self, asset: dict, sold: list[dict]):
        only = {"line": str(sold[0]["line"]["line_item_id"])} if len(sold) == 1 else {}
        super().__init__(sale_form(sold), only)
        self.asset, self.sold = asset, sold

    def headline(self) -> str:
        return t("{} verkaufen", show(self.asset.get("asset_name")))

    def body(self) -> list:
        return [about(self.asset), *super().body()]

    def make_plan(self, values: dict, lines: list[dict]) -> Plan:
        return sale_plan(self.asset, self.sold, values, self.session.company)


def about(asset: dict) -> Static:
    """What the asset is and what it is worth, above the fields."""
    return Static(escape(", ".join(f"{label} {text}" for label, text in about_asset(asset)[1:])), id="facts")


def write_off(screen: BaseScreen, row: dict, after: Callable) -> None:
    def prepare() -> dict:
        asset = load_record(screen.session, ASSETS, row)
        in_use(asset)
        return asset

    screen.job(prepare, lambda asset: screen.app.push_screen(WriteOffScreen(asset), after))


def sell(screen: BaseScreen, row: dict, after: Callable) -> None:
    session = screen.session

    def prepare() -> tuple[dict, list[dict]]:
        asset = load_record(session, ASSETS, row)
        in_use(asset)
        return asset, sold_lines(asset, session.client)

    screen.job(
        prepare,
        lambda found: screen.app.push_screen(SaleScreen(*found), after),
        t("Rechnungen zum Anlagekonto werden gesucht ..."),
    )
