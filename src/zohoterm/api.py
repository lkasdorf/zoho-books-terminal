"""The Zoho client: reading may repeat itself, writing happens exactly once.

There is no public way to send a POST, PUT or DELETE. transmit() wants a Permit, and only
the gate in writes.py issues one, after the person has confirmed the preview.
"""

from __future__ import annotations

import mimetypes
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass, field

import requests

from .config import API_DOMAIN, Company
from .i18n import t
from .token import TokenSource

GET_TIMEOUT = (10, 90)
WRITE_TIMEOUT = (10, 180)
RATE_FLOOR = 300  # calls left for other programs with the same login
PER_PAGE = 200
BASES = {"books": "books/v3", "expense": "expense/v1"}


class ApiError(RuntimeError):
    def __init__(self, message: str, status: int = 0, code=None):
        super().__init__(message)
        self.status, self.code = status, code


class QuotaReached(ApiError):
    pass


@dataclass(frozen=True)
class Upload:
    field: str
    name: str
    content: bytes = field(repr=False)

    @property
    def mime(self) -> str:
        return mimetypes.guess_type(self.name)[0] or "application/octet-stream"


@dataclass(frozen=True)
class Request:
    method: str
    path: str
    product: str = "books"
    params: dict = field(default_factory=dict)
    body: dict | None = None
    upload: Upload | None = None
    form: bool = False  # the body goes as the fields of a form, not as JSON


_ISSUER = object()


class Permit:
    """Leave to send one request once."""

    def __init__(self, issuer: object, request: Request):
        if issuer is not _ISSUER:
            raise PermissionError(t("Eine Erlaubnis stellt nur das Buchungstor aus"))
        self.request = request
        self._used = False
        self._lock = threading.Lock()

    def consume(self) -> Request:
        with self._lock:
            if self._used:
                raise PermissionError(t("Diese Erlaubnis ist verbraucht, eine Buchung wird nie wiederholt"))
            self._used = True
        return self.request


@dataclass(frozen=True)
class Reply:
    """What came back for a write. sent is False only if the request surely never left."""

    sent: bool
    status: int = 0
    body: dict | None = None
    error: str = ""


def _never_left(exc: Exception) -> bool:
    """True when no connection was ever made: name not found, refused, connect timeout."""
    from urllib3.exceptions import ConnectTimeoutError, MaxRetryError, NewConnectionError

    if isinstance(exc, requests.exceptions.ConnectTimeout):
        return True
    cause = exc.args[0] if exc.args else None
    if isinstance(cause, MaxRetryError):
        cause = cause.reason
    return isinstance(cause, (NewConnectionError, ConnectTimeoutError))


class ZohoClient:
    def __init__(self, company: Company, tokens: TokenSource, api_domain: str = API_DOMAIN, pause: float = 1.0):
        self.company = company
        self.tokens = tokens
        self.api_domain = api_domain
        self.pause = pause  # seconds between two tries of a GET, 0 in the tests
        self.remaining: int | None = None
        self.calls = 0
        self.written = 0  # requests that may have changed the books
        self._local = threading.local()

    # --- building blocks ---

    def _url(self, product: str, path: str) -> str:
        if product not in self.company.products:
            raise ApiError(t("{} nutzt Zoho {} nicht", self.company.name, product.capitalize()))
        return f"{self.api_domain}/{BASES[product]}/{path}"

    def _headers(self, product: str, token: str) -> dict:
        headers = {"Authorization": f"Zoho-oauthtoken {token}"}
        if product == "expense":
            headers["X-com-zoho-expense-organizationid"] = self.company.org_id
        return headers

    def _query(self, product: str, params: dict | None) -> dict:
        query = {k: v for k, v in (params or {}).items() if v not in (None, "")}
        if product == "books":
            query["organization_id"] = self.company.org_id
        return query

    def _note(self, resp: requests.Response) -> None:
        self.calls += 1
        left = resp.headers.get("X-Rate-Limit-Remaining", "")
        if left.isdigit():
            self.remaining = int(left)

    # --- reading ---

    def _read(self, path: str, params: dict | None, product: str, essential: bool) -> requests.Response:
        if not essential and self.remaining is not None and self.remaining < RATE_FLOOR:
            raise QuotaReached(
                t("Nur noch {} Zoho-Abrufe heute. Der Rest bleibt für andere Programme.", self.remaining)
            )
        url, query = self._url(product, path), self._query(product, params)
        session = getattr(self._local, "session", None)
        if session is None:
            session = self._local.session = requests.Session()
        token, renewed, problem = self.tokens.current(), False, ""
        tries = 0
        while tries < 4:
            try:
                resp = session.get(url, headers=self._headers(product, token), params=query, timeout=GET_TIMEOUT)
            except (requests.ConnectionError, requests.Timeout) as exc:
                problem = t("Zoho nicht erreichbar ({})", type(exc).__name__)
            else:
                self._note(resp)
                if resp.status_code == 401 and not renewed:
                    # code 57 means the scope is missing, a new token would not help
                    if self._code(resp) == 57:
                        return resp
                    token, renewed = self.tokens.renew(token), True
                    continue
                if resp.status_code == 429:
                    problem = t("Zoho bremst (zu viele Abrufe je Minute)")
                elif resp.status_code >= 500:
                    problem = t("Zoho meldet HTTP {}", resp.status_code)
                elif resp.status_code == 200 and not resp.content:
                    # seen on chartofaccounts/transactions: 200 with an empty body, fine seconds later
                    problem = t("Zoho hat leer geantwortet")
                else:
                    return resp
            tries += 1
            time.sleep(self.pause * tries * (5 if "bremst" in problem else 1))
        raise ApiError(f"{problem}: {path}")

    @staticmethod
    def _code(resp: requests.Response):
        try:
            return resp.json().get("code")
        except (ValueError, AttributeError):
            return None

    def get(self, path: str, params: dict | None = None, product: str = "books", essential: bool = False) -> dict:
        resp = self._read(path, params, product, essential)
        try:
            body = resp.json()
        except ValueError:
            body = None
        if not isinstance(body, dict):
            raise ApiError(t("{}: HTTP {} ohne lesbare Antwort", path, resp.status_code), resp.status_code)
        if resp.status_code >= 400 or body.get("code"):
            raise ApiError(
                t(
                    "{}: {} (HTTP {}, Code {})",
                    path,
                    body.get("message") or t("Fehler"),
                    resp.status_code,
                    body.get("code"),
                ),
                resp.status_code,
                body.get("code"),
            )
        return body

    def get_file(self, path: str, params: dict | None = None, product: str = "books") -> tuple[bytes, str]:
        """A file, with the name Zoho gives it (may be empty)."""
        resp = self._read(path, params, product, False)
        kind = resp.headers.get("Content-Type", "")
        if resp.status_code >= 400 or "json" in kind:
            raise ApiError(t("{}: keine Datei erhalten (HTTP {})", path, resp.status_code), resp.status_code)
        name = ""
        if "filename=" in (disposition := resp.headers.get("Content-Disposition", "")):
            name = disposition.split("filename=", 1)[1].split(";")[0].strip().strip('"')
        return resp.content, name

    def page(
        self,
        path: str,
        key: str,
        params: dict | None = None,
        product: str = "books",
        number: int = 1,
        size: int = PER_PAGE,
    ) -> tuple[list[dict], bool]:
        body = self.get(path, {**(params or {}), "page": number, "per_page": size}, product)
        # the documentation writes some of these names in one word, such as recurringbills
        names = [name for part in key.split("|") for name in (part, part.replace("_", ""))]
        rows = next((body[name] for name in names if body.get(name) is not None), None)
        if rows is None:
            raise ApiError(t("{}: Antwort ohne '{}'", path, key.split("|")[0]))
        return rows, bool((body.get("page_context") or {}).get("has_more_page"))

    def pages(self, path: str, key: str, params: dict | None = None, product: str = "books") -> Iterator[dict]:
        number, more = 1, True
        while more:
            rows, more = self.page(path, key, params, product, number)
            yield from rows
            number += 1

    # --- writing ---

    def prepare(self) -> str:
        """A token Zoho has just accepted. Raises before anything is written."""
        self.get("organizations", essential=True)
        return self.tokens.current()

    def transmit(self, permit: Permit, token: str) -> Reply:
        """Send the permitted request once. No retry, no redirect, whatever comes back."""
        req = permit.consume()
        self.written += 1
        kwargs: dict = {}
        if req.body is not None:
            kwargs["data" if req.form else "json"] = req.body
        if req.upload:
            kwargs["files"] = {req.upload.field: (req.upload.name, req.upload.content, req.upload.mime)}
        url, query = self._url(req.product, req.path), self._query(req.product, req.params)
        try:
            # a session of its own: a pooled connection could be dead without anybody knowing
            with requests.Session() as session:
                resp = session.request(
                    req.method,
                    url,
                    headers=self._headers(req.product, token),
                    params=query,
                    timeout=WRITE_TIMEOUT,
                    allow_redirects=False,
                    **kwargs,
                )
        except requests.RequestException as exc:
            return Reply(sent=not _never_left(exc), error=type(exc).__name__)
        self._note(resp)
        try:
            body = resp.json()
        except ValueError:
            body = None
        return Reply(True, resp.status_code, body if isinstance(body, dict) else None)
