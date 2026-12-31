"""Every page renders, and pages, scripts and icons fit together."""
import re
from pathlib import Path

import pytest

from app.routers.pages import OLD, PAGES
from app.services.icons import names

ROOT = Path(__file__).parent.parent / "app"


@pytest.mark.parametrize("path", [*PAGES, "/case/abc", "/daily", "/manifest.webmanifest", "/robots.txt", "/health"])
def test_page_loads_and_its_files_exist(client, path):
    page = client.get(path)
    assert page.status_code == 200
    # The content policy blocks inline code, so none may be written.
    assert " style=" not in page.text and "onclick=" not in page.text and "<script>" not in page.text
    for asset in set(re.findall(r'(?:src|href|poster)="(/static/[^"#]+)', page.text)):
        assert client.get(asset).status_code == 200, asset


def test_internal_links_work(client):
    found = {m for f in (ROOT / "templates").glob("*.html") for m in re.findall(r'href="(/[a-z/]*)["#?]', f.read_text())}
    found |= {m for f in (ROOT / "static/js").glob("*.js") for m in re.findall(r'(?:href: |href = |empty\(.*)["`](/[a-z/]+)["#?`]', f.read_text())}
    assert len(found) > 10
    for path in found:
        assert client.get(path).status_code == 200, path


def test_icons_used_in_scripts_exist():
    used = {m for f in (ROOT / "static/js").glob("*.js") for m in re.findall(r'(?:icon|empty)\("([a-z0-9-]+)"', f.read_text())}
    used |= {m for f in (ROOT / "static/js").glob("*.js") for m in re.findall(r'note\([^,()]*, "([a-z0-9-]+)"', f.read_text())}
    assert used and not used - names()


def test_old_addresses_redirect(client):
    for old, new in OLD.items():
        r = client.get(f"/{old}", follow_redirects=False)
        assert r.status_code == 301 and r.headers["location"] == new


def test_disguised_page_gives_nothing_away(client):
    page = client.get("/daily")
    assert not re.search(r"juris|legal|vault|abuse|sos", page.text, re.I)
    assert page.headers["cache-control"] == "no-store" and "noindex" in page.headers["x-robots-tag"]


def test_unknown_page(client):
    page = client.get("/nothing-here")
    assert page.status_code == 404 and "Page not found" in page.text
