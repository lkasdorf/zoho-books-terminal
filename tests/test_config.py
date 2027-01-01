import json
import sys
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from zohoterm import config, secrets, session
from zohoterm.config import ConfigError, Settings, load_settings, save_settings, set_up
from zohoterm.modules import menu_for

ENTRY = """
[firmen.neu]
name = "Neu GmbH"
kuerzel = "NEU"
organisation = "3333"
waehrung = "EUR"
tresor = "Tresor"
eintrag = "Zoho"
"""


def test_no_settings_no_company():
    settings = load_settings()
    assert settings.companies == {} and settings.level("muster") == "gesperrt"


def test_everything_is_locked_by_default(companies, monkeypatch):
    settings = load_settings()
    assert [settings.level(k) for k in settings.companies] == ["gesperrt", "gesperrt"]
    monkeypatch.setattr(session, "read_credentials", lambda c: pytest.fail("Proton Pass wurde gefragt"))
    for key in settings.companies:
        with pytest.raises(session.Locked):
            session.open_company(key, settings)


def test_settings_survive_saving(companies):
    folder = 'C:\\Users\\Wer "auch"\\Export'
    before = Settings({"muster": "lesen", "beispiel": "gesperrt"}, folder, "", companies, "Andere/token.json")
    assert load_settings(save_settings(before)) == before


@pytest.mark.parametrize("text", ['[zugriff]\nneu = "alles"', '[zugriff]\nfremd = "lesen"', "kaputt ="])
def test_bad_settings_are_refused(text):
    path = config.settings_file()
    path.parent.mkdir(parents=True)
    path.write_text(ENTRY + text, encoding="utf-8")
    with pytest.raises(ConfigError):
        load_settings()


@pytest.mark.parametrize(
    "old, new, message",
    [
        ('organisation = "3333"', "", "organisation fehlt"),
        ('organisation = "3333"', "organisation = 3333", "organisation fehlt"),
        ('"3333"', '"33 33"', "nur Ziffern"),
        ('"NEU"', '"neu"', "kuerzel"),
        ('"EUR"', '"Euro"', "waehrung"),
        ('"Zoho"', '"Zoho"\nexpense = "ja"', "expense"),
        ('"Zoho"', '"Zoho"\nclient_secret = "x"', "unbekannt client_secret"),
        ('"Zoho"', '"Zoho"\nlogo = 5', "logo"),
        ("firmen.neu", "firmen.freigabe", "Schlüssel"),
        ("firmen.neu", 'firmen."a b"', "Schlüssel"),
    ],
)
def test_a_wrong_company_is_explained(tmp_path, old, new, message):
    source = tmp_path / "firmen.toml"
    source.write_text(ENTRY.replace(old, new), encoding="utf-8")
    with pytest.raises(ConfigError, match=message):
        set_up(source)


def test_two_companies_never_share_word_or_books(companies, tmp_path):
    source = tmp_path / "firmen.toml"
    for old, new in (('"NEU"', '"MUSTER"'), ('"3333"', '"2222"')):
        source.write_text(ENTRY.replace(old, new), encoding="utf-8")
        with pytest.raises(ConfigError, match="doppelt"):
            set_up(source)


def test_set_up_adds_and_never_releases(companies, tmp_path):
    save_settings(Settings({"muster": "lesen"}, "export", "", companies))
    source = tmp_path / "firmen.toml"
    source.write_text(ENTRY + '[zugriff]\nneu = "schreiben"\n[token]\ncache = "X/t.json"', encoding="utf-8")
    settings, locked = set_up(source)
    assert list(settings.companies) == ["muster", "beispiel", "neu"] and locked == []
    assert settings.level("neu") == "gesperrt" and settings.level("muster") == "lesen"
    assert settings.export_dir == "export" and settings.token_cache == "X/t.json"


def test_other_books_lose_the_release(companies, tmp_path):
    save_settings(Settings({"muster": "schreiben", "beispiel": "lesen"}, companies=companies))
    text = config.settings_file().read_text(encoding="utf-8").replace("1111", "9999")
    source = tmp_path / "firmen.toml"
    source.write_text(text, encoding="utf-8")
    settings, locked = set_up(source)
    assert locked == ["Muster GmbH"]
    assert settings.level("muster") == "gesperrt" and settings.level("beispiel") == "lesen"


def test_a_logo_counts_from_the_file_and_locks_nothing(companies, tmp_path):
    save_settings(Settings({"muster": "lesen"}, companies=companies))
    source = tmp_path / "firmen.toml"
    text = config.settings_file().read_text(encoding="utf-8")
    source.write_text(text.replace("[firmen.muster]", '[firmen.muster]\nlogo = "bild/m.ans"'), encoding="utf-8")
    with pytest.raises(ConfigError, match="logo"):
        set_up(source)
    logo = tmp_path / "bild" / "m.ans"
    logo.parent.mkdir()
    logo.write_text("M", encoding="utf-8")
    settings, locked = set_up(source)
    assert locked == [] and settings.level("muster") == "lesen"
    assert Path(load_settings(save_settings(settings)).companies["muster"].logo) == logo


def test_a_word_of_ones_own_is_kept_and_locks_nothing(companies, tmp_path):
    save_settings(Settings({"muster": "schreiben"}, companies=companies))
    path, muster, beispiel = config.save_word("GO", "muster"), companies["muster"], companies["beispiel"]
    settings = load_settings()
    assert (settings.word(muster), settings.word(beispiel)) == ("GO", "BEISPIEL") and settings.words == {"muster": "GO"}
    assert settings.level("muster") == "schreiben" and settings.companies == companies
    source = tmp_path / "firmen.toml"
    source.write_text(path.read_text(encoding="utf-8").replace('muster = "GO"', 'beispiel = "JA"'), encoding="utf-8")
    merged, locked = set_up(source)
    assert merged.words == {"muster": "GO", "beispiel": "JA"} and locked == []
    for usual in ("", "MUSTER"):
        config.save_word("GO", "muster")
        config.save_word(usual, "muster")
        assert load_settings().words == {} and "bestaetigung" not in path.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "text, message",
    [
        ('[bestaetigung]\nmuster = "go"', "bestaetigung.muster: 2 bis 20"),
        ("[bestaetigung]\nmuster = 5", "bestaetigung.muster: 2 bis 20"),
        ('[bestaetigung]\nmuster = "G O"', "bestaetigung.muster: 2 bis 20"),
        ('[bestaetigung]\nmustre = "GO"', "bestaetigung: .*mustre"),
    ],
)
def test_a_wrong_word_to_confirm_is_explained(companies, text, message):
    path = config.settings_file()
    path.write_text(path.read_text(encoding="utf-8") + text, encoding="utf-8")
    with pytest.raises(ConfigError, match=message):
        load_settings()


def test_the_template_is_valid():
    template = Path(__file__).parent.parent / "firmen.beispiel.toml"
    settings, _ = set_up(template)
    assert settings.companies["muster"].products == ("books",)
    commented = template.read_text(encoding="utf-8").replace("# [", "[").replace("# cache", "cache")
    assert tomllib.loads(commented)["token"]["cache"] == "zoho-terminal/zoho_token.json"


def test_token_path(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert Settings().token_path == tmp_path / "zoho-terminal" / "zoho_token.json"
    assert Settings(token_cache="Andere/t.json").token_path == tmp_path / "Andere" / "t.json"
    assert Settings(token_cache=str(tmp_path / "fest.json")).token_path == tmp_path / "fest.json"


def test_no_expense_menu_without_expense(companies):
    assert not any("Expense" in title for title, _ in menu_for(companies["beispiel"].products))
    assert any("Expense" in title for title, _ in menu_for(companies["muster"].products))


FAKE = """
import json, os, sys
args = sys.argv[1:]
assert args[:2] == ["item", "view"] and os.environ["PROTON_PASS_AGENT_REASON"]
with open(__file__ + ".calls", "a") as calls:
    calls.write("x")
vault, item = (args[args.index(o) + 1] for o in ("--vault-name", "--item-title"))
if "--field" not in args:
    assert args[args.index("--output") + 1] == "json"
    if os.environ.get("FAKE_LOCKED"):
        print("halbes-geheimnis"); sys.exit(1)
    old = os.environ.get("FAKE_OLD")
    if old:
        print(old); sys.exit(0)
    fields = [{"name": n, "content": {k: f"{vault}|{item}|{n}"}} for n, k in
              (("Client ID", "Text"), ("Secret", "Hidden"), ("Refresh Token", "Hidden"))]
    content = {"Custom": {"sections": [{"section_name": "API", "section_fields": fields[2:]}]}}
    print(json.dumps({"item": {"content": {"title": item, "note": "", "content": content,
                                           "extra_fields": fields[:2]}}, "attachments": []}))
    sys.exit(0)
name = args[args.index("--field") + 1]
if name == "Secret" and os.environ.get("FAKE_LOCKED"):
    print("halbes-geheimnis"); print("not logged in", file=sys.stderr); sys.exit(1)
print(f"{vault}|{item}|{name}")
"""


@pytest.fixture
def pass_cli(tmp_path, monkeypatch):
    script = tmp_path / "pass_cli.py"
    script.write_text(FAKE, encoding="utf-8")
    monkeypatch.setenv("ZOHOTERM_PASS_CLI", str(script))

    def calls() -> int:
        asked = Path(f"{script}.calls")
        assert asked.exists()
        return len(asked.read_text())

    return calls


def test_credentials_come_from_the_right_entry(pass_cli, companies):
    creds = secrets.read_credentials(companies["beispiel"])
    assert creds.client_id == "Tresor B|Zoho B|Client ID" and creds.client_secret.endswith("|Secret")
    assert creds.refresh_token.endswith("|Refresh Token") and "BEISPIEL" not in repr(creds)
    assert pass_cli() == 1


TWICE = json.dumps([{"name": "Secret", "content": {"Hidden": v}} for v in "ab"])


@pytest.mark.parametrize("answer", ["kein JSON", "{}", '[{"name": "Secret", "content": "x"}]', TWICE])
def test_another_answer_of_pass_cli_costs_only_time(pass_cli, companies, monkeypatch, answer):
    monkeypatch.setenv("FAKE_OLD", answer)
    creds = secrets.read_credentials(companies["beispiel"])
    assert creds.client_secret == "Tresor B|Zoho B|Secret" and pass_cli() == 4


def test_proton_pass_is_asked_once_and_late(pass_cli, companies, monkeypatch):
    opened = session.open_company("muster", Settings({"muster": "lesen"}, companies=companies))
    with pytest.raises(AssertionError):
        pass_cli()  # nothing was asked yet
    monkeypatch.setattr(session.TokenSource, "current", lambda self: self._creds.client_id)
    with ThreadPoolExecutor(8) as pool:
        assert set(pool.map(lambda _: opened.client.tokens.current(), range(8))) == {"Tresor A|Zoho A|Client ID"}
    assert pass_cli() == 1


def test_a_refusal_of_pass_cli_shows_no_secret(pass_cli, companies, monkeypatch):
    monkeypatch.setenv("FAKE_LOCKED", "1")
    with pytest.raises(secrets.SecretsError, match="not logged in") as caught:
        secrets.read_credentials(companies["muster"])
    assert "halbes" not in str(caught.value)


def test_missing_pass_cli_is_named(monkeypatch, tmp_path):
    monkeypatch.delenv("ZOHOTERM_PASS_CLI")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("PATH", "")
    with pytest.raises(secrets.SecretsError, match="pass-cli nicht gefunden"):
        secrets.find_pass_cli()


def test_old_and_new_place_of_pass_cli(monkeypatch, tmp_path):
    if sys.platform != "win32":
        pytest.skip("nur Windows")
    monkeypatch.delenv("ZOHOTERM_PASS_CLI")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    new = tmp_path / "Programs" / "ProtonPass" / "pass-cli.exe"
    new.parent.mkdir(parents=True)
    new.touch()
    assert secrets.find_pass_cli() == str(new)


def test_region_and_login_decide_the_addresses(tmp_path):
    source = tmp_path / "firmen.toml"
    source.write_text(ENTRY + 'region = "eu"\n', encoding="utf-8")
    company = set_up(source)[0].companies["neu"]
    assert (company.accounts, company.api) == ("https://accounts.zoho.eu", "https://www.zohoapis.eu")
    own = ENTRY.replace('tresor = "Tresor"\neintrag = "Zoho"\n', 'zugang = "rechner"\n')
    source.write_text(own, encoding="utf-8")
    settings, _ = set_up(source)
    assert settings.companies["neu"].login == "rechner" and settings.companies["neu"].region == "com"
    assert load_settings(save_settings(settings)).companies == settings.companies
    for wrong in ('region = "mond"', 'zugang = "zettel"'):
        source.write_text(ENTRY + wrong, encoding="utf-8")
        with pytest.raises(ConfigError, match="möglich sind"):
            set_up(source)


def test_another_region_loses_the_release(companies, tmp_path):
    save_settings(Settings({"muster": "lesen"}, companies=companies))
    text = config.settings_file().read_text(encoding="utf-8")
    source = tmp_path / "firmen.toml"
    source.write_text(text.replace("[firmen.muster]", '[firmen.muster]\nregion = "eu"'), encoding="utf-8")
    settings, locked = set_up(source)
    assert locked == ["Muster GmbH"] and settings.level("muster") == "gesperrt"
