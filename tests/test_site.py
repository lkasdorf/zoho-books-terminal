"""The website: both languages complete, every link to a file good, and about the version that is here."""

import json
import re
import sys
from importlib import util
from pathlib import Path

import pytest

from zohoterm import __version__

ROOT = Path(__file__).resolve().parent.parent
_spec = util.spec_from_file_location("website", ROOT / "site" / "build.py")
website = util.module_from_spec(_spec)
_path = list(sys.path)
_spec.loader.exec_module(website)
sys.path[:] = _path


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("website") / "_site"
    website.build(out)
    return out


@pytest.fixture(params=website.PAGES)
def page(request, built):
    path = built / website.PAGES[request.param]
    return request.param, path, path.read_text("utf-8")


def test_links_and_pictures_lead_somewhere(page):
    _, path, text = page
    targets = re.findall(r'(?:href|src|srcset)="([^"]*)"', text)
    for target in targets:
        if target.startswith("#"):
            assert f'id="{target[1:]}"' in text, target
        elif not target.startswith("https://"):
            file = path.parent / target
            assert (file / "index.html" if target.endswith("/") else file).exists(), target
    own = [target.removeprefix(website.URL) for target in targets if target.startswith(website.URL)]
    images = re.findall(r'og:image" content="([^"]*)"', text)
    assert own and images
    assert all((website.HERE / image.removeprefix(website.URL)).exists() for image in images)
    assert all(re.search(r' width="\d+" height="\d+"', tag) for tag in re.findall(r"<img[^>]*>", text))


def test_what_search_engines_read(page, built):
    language, _, text = page
    title, about = re.search("<title>(.*)</title>", text)[1], re.search('name="description" content="(.*)"', text)[1]
    assert len(title) <= 60 and len(about) <= 160 and "Zoho Books" in title and "Zoho Books" in about
    assert text.count("<h1>") == 1 and f'<html lang="{language}">' in text
    assert f'rel="canonical" href="{website.address(language)}"' in text
    for other in website.PAGES:
        assert f'hreflang="{other}" href="{website.address(other)}"' in text
    data = json.loads(re.search(r'ld\+json">(.*?)</script>', text, re.S)[1])
    assert data["softwareVersion"] == __version__ and data["url"] == website.address(language)
    assert f"<loc>{website.address(language)}</loc>" in (built / "sitemap.xml").read_text("utf-8")


def test_the_page_is_about_this_version(page):
    """A new version needs its own words in "New in version", in site/index.html and site/de/index.html."""
    _, _, text = page
    assert re.search(r'id="new">\s*<h2>\D*([\d.]+)</h2>', text)[1] == __version__


def test_both_languages_say_the_same(built):
    def shape(language):
        text = (built / website.PAGES[language]).read_text("utf-8")
        return re.findall(r"<(h1|h2|h3|li|tr|section|article|figure)\b", text), re.findall(r'data-n="([\d.]+)"', text)

    assert shape("en") == shape("de")
