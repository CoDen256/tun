"""
Installable app (ore-trainer "installable" requirement, task 4.9) — the same
contract shadow/tests/test_pwa_manifest.py asserts, against Øre's layout,
plus the service worker the operator asked for (shadow and stabbur have none).
"""

from __future__ import annotations

import pathlib
import struct

import pytest

from tests.conftest import AUTH

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("prefix, base", [("/ore", "/ore/"), (None, "/")])
def test_the_manifest_is_scoped_to_the_prefix_as_served(client, prefix, base):
    headers = dict(AUTH)
    if prefix:
        headers["X-Forwarded-Prefix"] = prefix
    r = client.get("/manifest.webmanifest", headers=headers)
    assert r.status_code == 200
    assert r.mimetype == "application/manifest+json"
    m = r.get_json(force=True)
    assert m["name"] == "Øre"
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


def test_the_page_links_the_manifest_and_ios_tags():
    html = (ROOT / "ui" / "index.html").read_text()
    assert '<link rel="manifest" href="manifest.webmanifest" crossorigin="use-credentials">' in html
    assert '<link rel="apple-touch-icon" href="icons/icon-192.png">' in html
    assert 'name="apple-mobile-web-app-capable" content="yes"' in html
    assert 'name="theme-color"' in html


def test_the_service_worker_is_served_at_the_scope(client):
    r = client.get("/sw.js", headers={**AUTH, "X-Forwarded-Prefix": "/ore"})
    assert r.status_code == 200 and "javascript" in r.mimetype
    assert r.headers["Service-Worker-Allowed"] == "/ore/"
    js = (ROOT / "ui" / "app.js").read_text()
    assert "serviceWorker.register('sw.js'" in js


def test_the_image_ships_the_icons():
    assert "COPY ore/icons/ ./icons/" in (ROOT / "Dockerfile").read_text()
