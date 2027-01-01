"""Builds the website for GitHub Pages: python site/build.py _site

Texts are written in index.html and de/index.html. Filled in here, so that nobody has to keep them up
to date by hand: the entries of the menu, the version, the pictures of docs/bilder and their sizes.
"""

from __future__ import annotations

import re
import shutil
import sys
from html import escape
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src"))

from zohoterm import __version__, i18n  # noqa: E402
from zohoterm.modules import menu_for  # noqa: E402

URL = "https://lkasdorf.github.io/zoho-books-terminal/"
PAGES = {"en": "index.html", "de": "de/index.html"}
COPIED = ("style.css", "site.js", "icon.svg", "social.png", "social.de.png", "fonts")


def address(language: str) -> str:
    return URL + PAGES[language].removesuffix("index.html")


def released() -> str:
    """The day of the newest version in the changelog."""
    return re.search(r"^## \[\d[^]]*] - (\S+)", (ROOT / "CHANGELOG.md").read_text("utf-8"), re.M)[1]


def menu(language: str) -> dict[str, str]:
    """Title and entries of each part of the menu, as the program shows them."""
    before = i18n.language()
    i18n.use(language)
    try:
        filled = {}
        for title, entries in menu_for(("books", "expense")):
            number = title.split()[0]
            rows = (f'<li data-n="{e.number}"><b>{e.number}</b> <span>{escape(e.title)}</span></li>' for e in entries)
            filled["title:" + number] = escape(title)
            filled["menu:" + number] = '<ul class="entries">' + "".join(rows) + "</ul>"
        return filled
    finally:
        i18n.use(before)


def picture(name: str, out: Path) -> tuple[int, int]:
    """Saves a picture of docs/bilder without loss, at about a fifth of its size."""
    with Image.open(ROOT / "docs" / "bilder" / f"{name}.png") as image:
        target = out / "img" / f"{name}.webp"
        if not target.exists():
            target.parent.mkdir(exist_ok=True)
            image.convert("RGB").save(target, lossless=True, method=6)
        return image.size


def sitemap() -> str:
    others = "".join(
        f'<xhtml:link rel="alternate" hreflang="{code}" href="{address(language)}"/>'
        for code, language in (("en", "en"), ("de", "de"), ("x-default", "en"))
    )
    urls = "".join(
        f"<url><loc>{address(language)}</loc><lastmod>{released()}</lastmod>{others}</url>\n" for language in PAGES
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        f'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n{urls}</urlset>\n'
    )


def build(out: Path) -> None:
    if out.exists() and any(out.iterdir()) and not (out / "sitemap.xml").exists():
        raise SystemExit(f"{out} is not a website built here, so it is not replaced")
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for name in COPIED:
        source = HERE / name
        (shutil.copytree if source.is_dir() else shutil.copy)(source, out / name)
    for language, page in PAGES.items():
        values = {"version": __version__, "url": URL, **menu(language)}
        text = (HERE / page).read_text("utf-8")
        text = re.sub(r"\{\{([\w:]+)}}", lambda m, v=values: v[m[1]], text)

        def sized(match: re.Match) -> str:
            width, height = picture(match[1], out)
            return f'{match[0]} width="{width}" height="{height}"'

        text = re.sub(r'src(?:set)?="(?:\.\./)?img/([\w.-]+)\.webp"', sized, text)
        (out / page).parent.mkdir(exist_ok=True)
        (out / page).write_text(text, "utf-8", newline="\n")
    (out / "sitemap.xml").write_text(sitemap(), "utf-8", newline="\n")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("python site/build.py FOLDER")
    build(Path(sys.argv[1]))
