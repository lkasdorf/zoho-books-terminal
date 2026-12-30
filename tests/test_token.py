"""The token cache: rules of its own, and the same file as other programs that share it."""

import hashlib
import importlib.util
import json
import sys
import threading
import time
from pathlib import Path

import pytest

from zohoterm import token as token_module
from zohoterm.config import set_up
from zohoterm.demo.server import CREDENTIALS
from zohoterm.token import BUDGET, TokenError, TokenSource, TokenThrottled, fingerprint

# lokal/ is not in the repository: there a machine names the program it shares the cache with,
# first the path of its module, then the environment variable that moves its cache
LOCAL = Path(__file__).parent.parent / "lokal"
CREDS = CREDENTIALS["muster"]


@pytest.fixture(autouse=True)
def cache(tmp_path, monkeypatch):
    path = tmp_path / "cache" / "zoho_token.json"
    monkeypatch.setattr(sys.modules[__name__], "cache_file", lambda: path)
    return path


def cache_file():
    raise AssertionError("nur mit der Fixture")


@pytest.fixture
def source(zoho):
    return TokenSource(CREDS, cache_file(), zoho.url)


def entry():
    return json.loads(cache_file().read_text(encoding="utf-8"))["entries"][fingerprint(CREDS)]


def change(**fields):
    data = json.loads(cache_file().read_text(encoding="utf-8"))
    data["entries"][fingerprint(CREDS)].update(fields)
    cache_file().write_text(json.dumps(data), encoding="utf-8")


def test_one_request_serves_many_callers(source, zoho):
    found = []
    threads = [threading.Thread(target=lambda: found.append(source.current())) for _ in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(set(found)) == 1 and zoho.token_requests == 1


def test_format_of_the_file(source):
    token = source.current()
    data = json.loads(cache_file().read_text(encoding="utf-8"))
    assert data["version"] == 1
    assert list(data["entries"]) == [
        hashlib.sha256(f"{CREDS.client_id}|{CREDS.refresh_token}".encode()).hexdigest()[:16]
    ]
    e = entry()
    assert set(e) == {"access_token", "obtained_at", "expires_at", "blocked_until", "requests"}
    assert e["access_token"] == token and 3500 < e["expires_at"] - time.time() <= 3600 and len(e["requests"]) == 1


def test_no_credentials_in_the_file(source):
    source.current()
    text = cache_file().read_text(encoding="utf-8")
    assert CREDS.refresh_token not in text and CREDS.client_secret not in text and CREDS.client_id not in text


def test_token_about_to_expire_is_replaced(source, zoho):
    first = source.current()
    change(expires_at=time.time() + 299)
    assert source.current() != first and zoho.token_requests == 2


def test_renew_takes_the_token_another_process_has_fetched(source, zoho):
    source.current()
    change(access_token="von-nebenan")
    assert source.renew("alt") == "von-nebenan" and zoho.token_requests == 1


def test_budget_stops_before_zoho_does(source, zoho):
    source.current()
    change(requests=[time.time()] * BUDGET, expires_at=0)
    with pytest.raises(TokenThrottled):
        source.current()
    assert zoho.token_requests == 1


@pytest.mark.parametrize("answer", ["You have made too many requests continuously", "Access Denied"])
def test_throttling_blocks_for_ten_minutes(source, zoho, answer):
    zoho.token_answer = (400, {"error": "x", "error_description": answer})
    for _ in range(2):
        with pytest.raises(TokenThrottled):
            source.current()
    assert zoho.token_requests == 1 and 590 < entry()["blocked_until"] - time.time() <= 600


def test_wrong_credentials_do_not_block(source, zoho):
    zoho.token_answer = (400, {"error": "invalid_code"})
    with pytest.raises(TokenError) as caught:
        source.current()
    assert not isinstance(caught.value, TokenThrottled) and not entry().get("blocked_until")


def test_broken_file_counts_as_empty(source):
    cache_file().parent.mkdir(parents=True, exist_ok=True)
    cache_file().write_text("{kaputt", encoding="utf-8")
    assert source.current()


@pytest.fixture
def original(monkeypatch):
    pointer = LOCAL / "original_token_module.txt"
    if not pointer.exists():
        pytest.skip("Auf diesem Rechner teilt sich kein anderes Programm den Cache")
    place, variable = pointer.read_text(encoding="utf-8").strip().splitlines()
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    monkeypatch.setenv(variable, str(cache_file()))
    spec = importlib.util.spec_from_file_location("original_token", place)
    module = importlib.util.module_from_spec(spec)
    module.VARIABLE = variable
    spec.loader.exec_module(module)
    # the original must never talk to the real Zoho from here
    monkeypatch.setattr(module, "_post_token", lambda cfg: (200, {"access_token": "vom-original", "expires_in": 3600}))
    return module


CFG = {"client_id": CREDS.client_id, "client_secret": CREDS.client_secret, "refresh_token": CREDS.refresh_token}


def test_same_place_rules_and_fingerprint_as_the_original(original, monkeypatch):
    monkeypatch.delenv(original.VARIABLE)
    settings, _ = set_up(LOCAL / "firmen.toml")
    assert original.cache_file() == settings.token_path
    assert original.fingerprint(CFG) == fingerprint(CREDS)
    for name in ("REUSE_MARGIN", "BLOCK_SECONDS", "WINDOW", "BUDGET", "LOCK_WAIT", "HTTP_TIMEOUT"):
        assert getattr(original, name) == getattr(token_module, name), name


def test_the_original_takes_our_token(source, original):
    assert original.access_token(CFG, validate=False) == source.current()


def test_we_take_the_token_of_the_original(source, original, zoho):
    assert original.access_token(CFG, validate=False) == "vom-original"
    assert source.current() == "vom-original" and zoho.token_requests == 0


def test_the_lock_of_the_original_keeps_us_out(source, original, monkeypatch):
    monkeypatch.setattr(token_module, "LOCK_WAIT", 0.3)
    with original._locked(cache_file()), pytest.raises(TokenError, match="gesperrt"):
        source.current()


def test_our_lock_keeps_the_original_out(original, monkeypatch):
    monkeypatch.setattr(original, "LOCK_WAIT", 0.3)
    with token_module._locked(cache_file()), pytest.raises(SystemExit):
        original.access_token(CFG, validate=False)
