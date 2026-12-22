"""
The mockup's four screen passes — desk, dark, mid, phone — ported.

Each one walks the same six screens and asserts the one thing the original
asserted about every page: **no sideways scrolling**. The screenshots are
written beside them so `mockups/screens/` can be compared with the real UI
(task 4.10); they are evidence, not assertions — a pixel comparison against a
mockup with invented data would fail on the data, not on the design.
"""

from __future__ import annotations

import pytest

from .conftest import SCREENS, URL

#: The mockup's own `WIDE` probe. Elements inside a deliberately scrollable
#: strip (the filter row, the forms, the library's segmented control, SVG)
#: are excluded there and here.
WIDE = (
    "[...document.querySelectorAll('body *')]"
    ".filter(e => e.getBoundingClientRect().right > innerWidth + 1 &&"
    " !e.closest('.tools,.forms,.seg,.cells,svg'))"
    ".slice(0, 6).map(e => e.tagName + '.' + e.className + ' ' + Math.round(e.getBoundingClientRect().right))"
)

PAGES = [
    ("search", "/?q=g%C3%A5%20p%C3%A5%20trynet", "#res .hit, .nil"),
    ("start", "/", ".sv, #start .cnt"),
    ("library", "/?v=library", ".pst, #posters"),
    ("show", "/?v=show&id=nattskiftet", "#v-show .ep"),
    ("crawler", "/?v=crawler", "#field .cat"),
    ("options", "/?v=options", ".ordl"),
]


@pytest.mark.parametrize("page", ["desk", "dark", "mid", "phone"], indirect=True)
@pytest.mark.parametrize("name,path,ready", PAGES, ids=[p[0] for p in PAGES])
def test_no_sideways_scroll(page, name, path, ready, request):
    shape = request.node.callspec.params["page"]
    page.goto(URL + path)
    page.wait_for_selector(ready, timeout=8000)
    page.wait_for_timeout(350)
    page.screenshot(path=f"{SCREENS}/{shape}-{name}.png", full_page=False)
    overflow = page.evaluate(WIDE)
    width = page.evaluate("document.documentElement.scrollWidth")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, overflow)


@pytest.mark.parametrize("page", ["phone", "mid"], indirect=True)
def test_the_sheet_opens_on_a_narrow_screen(page):
    """Acceptance criterion 21 — tapping a result opens the sheet with the
    same content and the menu."""
    page.goto(URL + "/?q=g%C3%A5%20p%C3%A5%20trynet")
    page.wait_for_selector("#res .hit")
    first = page.inner_text("#h1 .say").strip()
    page.locator("#res>.hit").nth(1).click()
    page.wait_for_selector(".bx .script")
    assert page.inner_text(".bx .sub").strip() == first
    assert page.locator(".bx [data-a=panem]").count() == 1
    page.screenshot(path=f"{SCREENS}/{page.viewport_size['width']}-sheet.png")
    page.click(".bx .cl")
    page.wait_for_function("document.querySelectorAll('.bx').length === 0")


@pytest.mark.parametrize("page", ["phone"], indirect=True)
def test_the_dock_is_the_navigation_on_a_phone(page):
    page.goto(URL + "/")
    page.wait_for_selector(".dock")
    page.click(".dock [data-v=library]")
    page.wait_for_selector("#posters")
    assert page.is_visible("#posters")
