"""The guided setup, played through against the rebuilt Zoho under the addresses of the real one."""

import json
import os
import stat
from types import SimpleNamespace

import pytest
import requests

from zohoterm import __main__ as cli
from zohoterm import guide, secrets
from zohoterm.config import REGIONS, Settings, load_settings, save_settings, settings_file
from zohoterm.demo.server import COMPANIES as DEMO
from zohoterm.demo.server import CREDENTIALS
from zohoterm.session import open_company

MINE = CREDENTIALS["muster"]
SHOP = {"organization_id": "1000001", "name": "Müller & Söhne GmbH", "currency_code": "EUR"}
FARM = {"organization_id": "77", "name": "Hof Müller", "currency_code": "CHF"}


class SignIn:
    """Zoho as the guide sees it: which addresses were asked, and what came back."""

    def __init__(self):
        self.asked, self.sent, self.orgs = [], [], [SHOP]
        self.answers = []  # for the trade of the code, the last one stays
        self.good = {
            "access_token": "zugriff",
            "refresh_token": MINE.refresh_token,
            "api_domain": "https://www.zohoapis.eu",
            "expires_in": 3600,
        }


class Answer:
    def __init__(self, body):
        self.body = body

    def json(self):
        return self.body


@pytest.fixture
def signin(monkeypatch):
    signin = SignIn()

    def post(url, timeout, data):
        signin.asked.append(url)
        signin.sent.append(data)
        return Answer(signin.answers.pop(0) if signin.answers else signin.good)

    def get(url, timeout, headers):
        signin.asked.append(url)
        assert headers == {"Authorization": "Zoho-oauthtoken zugriff"}
        return Answer({"code": 0, "organizations": signin.orgs})

    monkeypatch.setattr(guide, "requests", SimpleNamespace(post=post, get=get, RequestException=OSError))
    return signin


@pytest.fixture
def person(monkeypatch):
    """Types the answers one after the other, the secret where it is not shown."""

    def types(*answers, secret=MINE.client_secret):
        left = list(answers)

        def answer(prompt=""):
            assert left, f"keine Antwort mehr für: {prompt}"
            return left.pop(0)

        monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: True, raising=False)
        monkeypatch.setattr("builtins.input", answer)
        monkeypatch.setattr(guide, "getpass", lambda prompt: secret)
        return left

    return types


def test_from_nothing_to_the_open_company(signin, person, store, capsys):
    left = person("2", "n", MINE.client_id, "1000.code", "", "", "mueller")
    assert cli.main(["einrichten"]) == 0 and left == []
    settings = load_settings()
    company = settings.companies["mueller"]
    assert (company.name, company.word, company.org_id) == ("Müller & Söhne GmbH", "MUELLER", "1000001")
    assert (company.currency, company.region, company.products) == ("EUR", "eu", ("books",))
    assert settings.level("mueller") == "lesen"
    assert signin.asked == ["https://accounts.zoho.eu/oauth/v2/token", "https://www.zohoapis.eu/books/v3/organizations"]
    assert signin.sent[0]["grant_type"] == "authorization_code" and signin.sent[0]["code"] == "1000.code"
    assert secrets.read_credentials(company) == MINE
    out = capsys.readouterr().out
    assert "ZohoBooks.fullaccess.all\n" in out and "zoho-terminal release mueller write" in out  # nobody chose German
    for text in (out, settings_file().read_text(encoding="utf-8")):
        assert MINE.client_secret not in text and MINE.refresh_token not in text


def test_the_saved_login_opens_the_books(signin, person, store, zoho, monkeypatch):
    person("2", "n", MINE.client_id, "code", "", "", "MUELLER")
    assert cli.main(["setup"]) == 0
    monkeypatch.setitem(REGIONS, "eu", ("zoho.eu", zoho.url, zoho.url))  # now the rebuilt server answers there
    settings = load_settings()
    settings.token_cache = str(settings_file().parent / "token.json")
    session = open_company("mueller", settings)
    assert session.client.get("organizations")["organizations"][0]["name"] == DEMO["muster"].name
    assert session.client.tokens.state()["requests"] == 1


def test_only_the_typed_word_releases(signin, person, store, capsys):
    person("2", "n", MINE.client_id, "code", "", "go", "GO")  # the release still wants the short word
    assert cli.main(["einrichten"]) == 0
    settings = load_settings()
    assert settings.level("mueller") == "gesperrt" and settings.word(settings.companies["mueller"]) == "GO"
    assert "still locked" in capsys.readouterr().out


def test_a_bad_code_can_be_typed_again(signin, person, store, capsys):
    signin.answers = [{"error": "invalid_code"}, {"error": "invalid_client"}, {"access_token": "x"}, signin.good]
    person(
        "9", "2", "", MINE.client_id, "alt", "n", "alt", "j", MINE.client_id, "", "alt", "n", "neu", "", "", "MUELLER"
    )
    assert cli.main(["einrichten"]) == 0
    assert [sent["code"] for sent in signin.sent] == ["alt", "alt", "alt", "neu"]
    out = capsys.readouterr().out
    assert "expired" in out and "do not fit" in out and "no refresh token" in out and "1 to 8" in out


def test_several_companies_and_expense(signin, person, store, capsys):
    signin.orgs = [SHOP, {**FARM, "organization_id": "55", "name": "Dritte"}, FARM]
    person("2", "y", MINE.client_id, "code", "1;9", "1,3", "", "y", "los!", "los", "MUELLER", "HOF", "n", "", "", "hof")
    assert cli.main(["einrichten"]) == 0
    settings = load_settings()
    assert [(c.key, c.org_id, len(c.products)) for c in settings.companies.values()] == [
        ("mueller", "1000001", 2),
        ("hof", "77", 1),
    ]
    assert (settings.level("mueller"), settings.level("hof")) == ("gesperrt", "lesen") and settings.words == {
        "mueller": "LOS"
    }
    assert "ZohoBooks.fullaccess.all,ZohoExpense.fullaccess.ALL" in capsys.readouterr().out


def test_known_books_keep_their_name_and_lose_the_release(signin, person, store, companies):
    before = companies["muster"]
    access, words = {"muster": "schreiben", "beispiel": "lesen"}, {"muster": "GO", "beispiel": "JA"}
    save_settings(Settings(access, companies=companies, language="de", words=words))
    signin.orgs = [{**SHOP, "organization_id": before.org_id}]
    person("2", "n", MINE.client_id, "code", "", "", "")
    assert cli.main(["einrichten"]) == 0
    settings = load_settings()
    assert list(settings.companies) == ["muster", "beispiel"]
    assert (settings.companies["muster"].word, settings.companies["muster"].login) == ("MUSTER", "rechner")
    assert (settings.level("muster"), settings.level("beispiel")) == ("gesperrt", "lesen")
    assert settings.companies["beispiel"] == companies["beispiel"] and settings.words == words


def test_no_word_and_no_key_twice(companies):
    taken = {"MUSTER", "BEISPIEL"}
    assert guide.suggest("Muster und Partner", taken) == "MUSTER2"
    assert (guide.suggest("Ä & Öl AG", taken), guide.suggest("漢字", taken)) == ("AE", "FIRMA")
    assert guide.suggest("Setup Ltd", taken) == "SETUP1"


def test_a_word_that_is_taken_is_asked_again(signin, person, store, companies):
    save_settings(Settings(companies=companies))
    person("2", "n", MINE.client_id, "code", "MUSTER", "x y", "release", "NEU", "", "")
    assert cli.main(["einrichten"]) == 0
    assert list(load_settings().companies) == ["muster", "beispiel", "neu"]


def test_without_a_store_only_with_consent(signin, person, store, capsys):
    store.broken = True
    person("2", "n", MINE.client_id, "code", "", "", "n")
    assert cli.main(["einrichten"]) == 1
    assert not settings_file().exists() and not secrets.login_file().exists()
    person("2", "n", MINE.client_id, "code", "", "", "y", "MUELLER")
    assert cli.main(["einrichten"]) == 0
    company = load_settings().companies["mueller"]
    assert secrets.read_credentials(company) == MINE and store.found == {}
    if os.name != "nt":
        assert stat.S_IMODE(secrets.login_file().stat().st_mode) == 0o600
    # once there is a store, the login moves there and the file forgets it
    store.broken = False
    assert secrets.keep_in_store("mueller", MINE) and secrets.read_credentials(company) == MINE
    assert json.loads(secrets.login_file().read_text(encoding="utf-8")) == {}


def test_a_missing_login_is_explained(store):
    company = guide.build(SHOP, "MUELLER", "eu", False, Settings())
    with pytest.raises(secrets.SecretsError, match="kein Zugang für Müller"):
        secrets.read_credentials(company)
    store.broken = True
    with pytest.raises(secrets.SecretsError, match="antwortet nicht"):
        secrets.read_credentials(company)


def test_cancelling_leaves_nothing_behind(signin, person, store, monkeypatch):
    person("2", "n")

    def stop(prompt=""):
        raise KeyboardInterrupt

    monkeypatch.setattr("builtins.input", stop)
    assert cli.main(["einrichten"]) == 1
    assert not settings_file().exists() and store.found == {} and signin.asked == []


def test_a_pipe_cannot_set_up(monkeypatch, capsys):
    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: False, raising=False)
    assert cli.main(["einrichten"]) == 2 and "console" in capsys.readouterr().err


@pytest.mark.parametrize(
    "answer, message",
    [
        ({"error": "invalid_client_secret"}, "Secret stimmt nicht"),
        ({"error": "etwas_neues"}, "etwas_neues"),
        ({"access_token": "a", "refresh_token": "b", "api_domain": "https://www.zohoapis.com"}, "erwartet war"),
        ([], "kein Refresh Token"),
    ],
)
def test_what_zoho_may_answer(signin, answer, message):
    signin.answers = [answer]
    with pytest.raises(guide.GuideError, match=message):
        guide.trade("eu", "id", "geheim", "code")


def test_a_login_without_books(signin):
    signin.orgs = []
    with pytest.raises(guide.GuideError, match="keine Firma"):
        guide.organizations("eu", "zugriff")


def test_no_connection_shows_no_secret(monkeypatch):
    def fail(url, timeout, data):
        raise requests.ConnectionError(f"{url} {data}")

    monkeypatch.setattr(requests, "post", fail)
    with pytest.raises(guide.GuideError) as caught:
        guide.trade("ca", "id", "geheim", "code")
    assert "geheim" not in str(caught.value) and "ConnectionError" in str(caught.value)
