"""The gateway zone (acceptance criterion 2), through the REAL gateway.

Unlike every other browser check, this one goes to `grind`'s Caddy on 8080
and authenticates the way a person does — `basic_auth` with the operator
credential — because the thing under test is the zone, not the service
behind it.
"""
from __future__ import annotations

import os

import pytest
from .conftest import SCREENS

# THE OPERATOR CREDENTIAL IS NEVER A LITERAL. It was one here, briefly, and
# the orchestrator committed it by renaming this file without reading it —
# so the token is in this repository's history and has to be rotated
# (DEPLOY.md §4). Read from the environment, like every other secret in the
# stack; the test skips rather than guesses when it is absent.
OP = os.environ.get("OPERATOR_AUTH_TOKEN", "")
GW = "http://127.0.0.1:8080"


def say(label, value):
    print(f"\n  OBSERVED [{label}] {value}")


pytestmark = pytest.mark.skipif(
    not os.environ.get("OPERATOR_AUTH_TOKEN"),
    reason="OPERATOR_AUTH_TOKEN is not set; pass it through to check the gateway zone",
)


def test_gateway_zone(browser):
    anon = browser.new_context(viewport={"width": 1360, "height": 860})
    pg = anon.new_page()
    r = pg.goto(GW + "/kvern/")
    say("2 /kvern/ with no credential", [r.status, pg.content()[:120]])
    anon.close()

    ctx = browser.new_context(viewport={"width": 1360, "height": 860},
                              http_credentials={"username": "operator", "password": OP})
    pg = ctx.new_page()
    r = pg.goto(GW + "/kvern/")
    pg.wait_for_timeout(1500)
    say("2 /kvern/ with the credential", [r.status, pg.title()])
    say("2 page header", pg.inner_text("header.top").replace("\n", " | ")[:200])
    pg.screenshot(path=f"{SCREENS}/zz-gateway-kvern.png")

    r = pg.goto(GW + "/ore/")          # a zone that is down -> the status page
    pg.wait_for_timeout(600)
    say("2 status page status", r.status)
    say("2 status page zone list", pg.evaluate(
        "[...document.querySelectorAll('li')].map(l=>l.innerText.replace(/\\n/g,' — '))"))
    say("2 kvern row markup", pg.evaluate(
        "(() => { const a=[...document.querySelectorAll('a,span')].find(e=>/^kvern/.test(e.innerText));"
        " return a ? a.outerHTML.slice(0,300) : null })()"))
    say("2 head icon link", pg.evaluate(
        "(() => { const l=document.querySelector('link[rel=icon]'); return l ? l.getAttribute('href') : null })()"))
    pg.screenshot(path=f"{SCREENS}/zz-status-page.png", full_page=True)

    pg.goto(GW + "/kvern")
    pg.wait_for_timeout(800)
    say("2 /kvern (no slash) lands on", pg.url)

    pg.goto(GW + "/backup/")
    pg.wait_for_timeout(1500)
    say("2 zone switcher on another zone", pg.evaluate(
        "[...document.querySelectorAll('nav a, .zones a, header a')].map(a=>a.innerText.trim()).filter(Boolean)"))
    pg.screenshot(path=f"{SCREENS}/zz-zone-switcher.png")
    ctx.close()


def test_icon_on_the_status_page(browser):
    ctx = browser.new_context(viewport={"width": 700, "height": 500},
                              http_credentials={"username": "operator", "password": OP})
    pg = ctx.new_page()
    pg.goto(GW + "/icon/kvern.svg")
    pg.wait_for_timeout(400)
    pg.screenshot(path=f"{SCREENS}/zz-kvern-icon.png")
    say("icon served", pg.url)
    ctx.close()
