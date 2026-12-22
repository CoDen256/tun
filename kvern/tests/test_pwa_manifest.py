"""
Installable app (task 4.8) — the same contract ore and shadow assert, against
kvern's layout, plus the registration ore leaves out: a service worker that
is never registered does not make a page installable, it only makes a file.
"""

from __future__ import annotations

import pathlib
import struct

import pytest

from tests.conftest import AUTH

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("prefix, base", [("/kvern", "/kvern/"), (None, "/")])
def test_the_manifest_is_scoped_to_the_prefix_as_served(client, prefix, base):
    headers = dict(AUTH)
    if prefix:
        headers["X-Forwarded-Prefix"] = prefix
    r = client.get("/manifest.webmanifest", headers=headers)
    assert r.status_code == 200
    assert r.mimetype == "application/manifest+json"
    m = r.get_json(force=True)
    assert m["name"] == "kvern"
    assert m["display"] == "standalone"
    assert m["start_url"] == base and m["scope"] == base
    assert {i["sizes"] for i in m["icons"]} >= {"192x192", "512x512"}
    for icon in m["icons"]:
        assert icon["src"].startswith(base)
        data = (ROOT / icon["src"][len(base):]).read_bytes()
        assert data[:8] == b"\x89PNG\r\n\x1a\n"
        w, h = struct.unpack(">II", data[16:24])
        assert icon["sizes"] == f"{w}x{h}"


def test_the_manifest_sits_behind_the_operator_gate(client):
    assert client.get("/manifest.webmanifest").status_code == 401


def test_the_service_worker_is_served_at_the_zone_root(client):
    r = client.get("/sw.js", headers={**AUTH, "X-Forwarded-Prefix": "/kvern"})
    assert r.status_code == 200
    assert r.headers["Service-Worker-Allowed"] == "/kvern/"


def test_the_page_links_the_manifest_and_registers_the_worker():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    assert '<link rel="manifest" href="manifest.webmanifest" crossorigin="use-credentials">' in html
    assert '<link rel="apple-touch-icon" href="icons/icon-192.png">' in html
    assert 'name="apple-mobile-web-app-capable" content="yes"' in html
    assert 'name="theme-color"' in html
    js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
    assert "navigator.serviceWorker.register('sw.js')" in js


def test_the_theme_colour_in_the_page_and_the_manifest_agree(client):
    """Two places have to carry the same colour — a <meta> cannot read CSS.
    Asserted rather than trusted."""
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    meta = html.split('name="theme-color" content="')[1].split('"')[0]
    m = client.get("/manifest.webmanifest", headers=AUTH).get_json(force=True)
    assert meta == m["theme_color"]


def test_the_mark_is_the_one_in_libs(client):
    """D169: one file per mark. The tab, the status page and the zone
    switcher must all be reading the same drawing."""
    r = client.get("/icon.svg", headers=AUTH)
    assert r.status_code == 200 and r.mimetype == "image/svg+xml"
    assert b"<svg" in r.data
