"""Fetch what a company shows first while the person still chooses the company."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import Future
from datetime import date
from queue import Queue
from typing import TYPE_CHECKING

from .cashflow import CashMonth, cash_history
from .work import Work, load_work

if TYPE_CHECKING:
    from .session import Session

FRESH = 600  # seconds, older figures are fetched again


class Ahead:
    """Connection, chart and work of one session, fetched once. An early choice joins the running fetch."""

    def __init__(self, session: Session, chart: bool, work: bool, changed: Callable[[], object]):
        self.session, self.chart, self.work, self.busy = session, chart, work, True
        self._left = {"chart": chart, "work": work}  # good for one time
        self._found: Future = Future()
        self.connected: Future = Future()
        self._months: Queue = Queue()
        self._changed, self._made, self._stopped = changed, time.monotonic(), False
        session.ahead = self

    def start(self) -> Ahead:
        threading.Thread(target=self._run, daemon=True).start()
        return self

    def stop(self) -> None:
        """The program ends: no further requests."""
        self._stopped = True

    @property
    def problem(self) -> BaseException | None:
        return self.connected.exception() if self.connected.done() else None

    @property
    def fresh(self) -> bool:
        return time.monotonic() - self._made < FRESH

    def take(self, what: str) -> bool:
        """Whether the chart or the work can be had from here, once and only while it is fresh."""
        left, self._left[what] = self._left[what], False
        return left and self.fresh

    def found(self) -> Work:
        """What is waiting, as soon as it is known."""
        return self._found.result()

    def months(self) -> Iterator[CashMonth]:
        while (item := self._months.get()) is not None:
            if isinstance(item, Exception):
                raise item
            yield item

    def _run(self) -> None:
        client = self.session.client
        try:
            self.connected.set_result(client.get("organizations"))
        except Exception as exc:  # whoever opens the company gets it
            self.connected.set_exception(exc)
        else:
            with self.session.loading:
                if self.chart:
                    self._fetch()
                if self.work:
                    self._look()
        self.busy = False
        self._changed()

    def _look(self) -> None:
        try:
            self._found.set_result(Work() if self._stopped else load_work(self.session))
        except Exception as exc:
            self._found.set_exception(exc)

    def _fetch(self) -> None:
        end = None
        try:
            for month in cash_history(self.session.client, date.today()):
                if self._stopped:
                    break
                self._months.put(month)
        except Exception as exc:
            end = exc
        self._months.put(end)
