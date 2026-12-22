"""THROWAWAY — criterion 4, second half. Delete after the run."""
from __future__ import annotations

import time

from .conftest import SCREENS, URL, make_page


def say(label, value):
    print(f"\n  OBSERVED [{label}] {value}")


def test_search_works_again_without_a_reload(browser):
    ctx, page = make_page(browser, "desk")
    try:
        page.goto(URL + "/?q=g%C3%A5%20p%C3%A5%20trynet")
        page.wait_for_timeout(1500)
        say("4b degraded page", page.inner_text("body").replace("\n", " | ")[:200])
        print("\n  >>> START THE TUNNEL NOW <<<", flush=True)
        deadline = time.time() + 150
        back = False
        while time.time() < deadline:
            page.wait_for_timeout(1000)
            ok = page.evaluate(
                "() => fetch('_health').then(r => r.status === 200).catch(() => false)")
            if ok:
                back = True
                break
        say("4b database is back", back)
        say("4b did the page recover on its own?", [page.locator("#res>.hit").count(),
            page.inner_text("body").replace("\n", " | ")[:160]])
        # now touch the box, still without a reload
        page.fill("#q", "gå på trynet ")
        page.wait_for_timeout(1500)
        page.fill("#q", "gå på trynet")
        page.wait_for_timeout(2000)
        say("4b after typing in the box (no reload)", [page.locator("#res>.hit").count(),
            page.inner_text("#tools").replace("\n", " | ")])
        say("4b navigation entries (1 == never reloaded)", page.evaluate(
            "performance.getEntriesByType('navigation').length"))
        page.screenshot(path=f"{SCREENS}/zz-recovered.png")
    finally:
        ctx.close()
