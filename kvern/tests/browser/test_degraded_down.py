"""THROWAWAY — criterion 4 (database down). Delete after the run."""
from __future__ import annotations

import time

from .conftest import SCREENS, URL, make_page


def say(label, value):
    print(f"\n  OBSERVED [{label}] {value}")


def test_pages_while_the_database_is_down(browser):
    ctx, page = make_page(browser, "desk")
    try:
        for name, url in (("search", "/"), ("search+q", "/?q=hund"),
                          ("library", "/?v=library"), ("crawler", "/?v=crawler"),
                          ("options", "/?v=options")):
            r = page.goto(URL + url)
            page.wait_for_timeout(1500)
            body = page.inner_text("body").replace("\n", " | ")
            say(f"4 {name}: HTTP", r.status)
            say(f"4 {name}: visible text", body[:360])
            page.screenshot(path=f"{SCREENS}/zz-down-{name.replace('+','-')}.png")

        # Now sit on a search page and wait for the database to come back,
        # WITHOUT reloading.
        page.goto(URL + "/?q=g%C3%A5%20p%C3%A5%20trynet")
        page.wait_for_timeout(1200)
        say("4 before recovery", page.inner_text("body").replace("\n", " | ")[:220])
        print("\n  >>> START THE TUNNEL NOW <<<", flush=True)
        deadline = time.time() + 120
        got = None
        while time.time() < deadline:
            page.wait_for_timeout(1000)
            try:
                if page.locator("#res>.hit").count() > 0:
                    got = page.inner_text("#tools .cnt")
                    break
            except Exception:
                pass
        say("4 recovered without a reload", got)
        say("4 url is still the same, no reload", page.url)
        say("4 navigation entries (1 == never reloaded)", page.evaluate(
            "performance.getEntriesByType('navigation').length"))
        page.screenshot(path=f"{SCREENS}/zz-recovered.png")
    finally:
        ctx.close()
