"""THROWAWAY — the three screens the ported suite does not save. Delete after."""
from __future__ import annotations

from .conftest import SCREENS, URL, open_search

Q = "gå på trynet"


def test_zz_pop(page):
    open_search(page, "hunden")
    page.click("[data-a=fcat]")
    page.wait_for_selector("#pop .mi")
    page.wait_for_timeout(400)
    page.screenshot(path=f"{SCREENS}/zz-pop.png")


def test_zz_help(page):
    open_search(page, Q)
    page.click("[data-a=help]")
    page.wait_for_selector("#pop .hp")
    page.wait_for_timeout(400)
    page.screenshot(path=f"{SCREENS}/zz-help.png")


def test_zz_runs(page):
    page.goto(URL + "/?v=crawler")
    page.wait_for_selector("#runs")
    page.wait_for_timeout(900)
    rows = page.locator(".run")
    print("\n  OBSERVED [runs] ", rows.count(), page.inner_text("#runs").replace("\n", " | ")[:500])
    if rows.count() > 1:
        rows.nth(1).click()
    elif rows.count():
        rows.nth(0).click()
    page.wait_for_timeout(700)
    page.evaluate("window.scrollTo(0, 9999)")
    page.wait_for_timeout(400)
    page.screenshot(path=f"{SCREENS}/zz-runs.png")
    print("\n  OBSERVED [runs open] ", page.inner_text("#runs").replace("\n", " | ")[:700])


def say(label, value):
    print(f"\n  OBSERVED [{label}] {value}")


def test_zz_fold_settled(page):
    open_search(page, Q)
    page.locator(".more6").nth(0).click()
    page.wait_for_timeout(2500)
    page.screenshot(path=f"{SCREENS}/zz-fold-settled.png")


def test_zz_ignore_toast(page):
    open_search(page, Q)
    third = page.locator("#res>.hit").nth(2)
    third.locator("[data-a=rowm]").click()
    page.wait_for_selector("[data-a=igs]")
    page.click("[data-a=igs]")
    page.wait_for_timeout(1200)
    page.screenshot(path=f"{SCREENS}/zz-ignored-toast.png")
    page.click("[data-a=undo]")
    page.wait_for_timeout(1200)


def test_zz_years_hunden(page):
    open_search(page, "hunden")
    box = page.locator(".yrs .bars").bounding_box()
    span = page.locator(".yrs .b").count()
    first = int(page.inner_text(".yrs .b >> nth=0").split(",")[0])
    w = box["width"] / span
    y = box["y"] + 20
    page.mouse.move(box["x"] + w * (2018 - first + 0.5), y)
    page.mouse.down()
    page.mouse.move(box["x"] + w * (2023 - first + 0.5), y, steps=6)
    page.mouse.up()
    page.wait_for_timeout(1200)
    page.mouse.move(box["x"] + w * (2023 - first + 0.5), box["y"] + 10)
    page.wait_for_timeout(500)
    page.screenshot(path=f"{SCREENS}/zz-years-hunden.png")
    say("06 count", page.inner_text("#tools .cnt"))


def test_zz_geo_show(page):
    page.goto(URL + "/?v=library&lst=geo")
    page.wait_for_selector(".pst")
    page.fill("#lq", "havne")
    page.wait_for_timeout(700)
    page.click(".pst")
    page.wait_for_selector("#v-show .ep")
    page.wait_for_timeout(900)
    page.screenshot(path=f"{SCREENS}/zz-geo-show.png")
    say("11 show page category line", page.inner_text("#v-show .k"))
    say("11 gear aria-current", page.evaluate(
        "(() => { const g=document.querySelector('.gear'); return [g.getAttribute('aria-current'), getComputedStyle(g).backgroundColor] })()"))


def test_zz_show_category_casing(page):
    page.goto(URL + "/?v=library")
    page.wait_for_selector(".pst")
    page.fill("#lq", "natt")
    page.wait_for_timeout(700)
    say("10 library card subtitle", page.inner_text(".pst small"))
    page.click(".pst")
    page.wait_for_selector("#v-show h1")
    page.wait_for_timeout(600)
    say("10 show page category line", page.inner_text("#v-show .k"))


def test_zz_gear_on_settings(page):
    page.goto(URL + "/?v=options")
    page.wait_for_selector(".sgm")
    page.wait_for_timeout(500)
    say("16 gear", page.evaluate(
        "(() => { const g=document.querySelector('.gear'); const s=getComputedStyle(g);"
        " return {current: g.getAttribute('aria-current'), bg: s.backgroundColor, cls: g.className} })()"))


import pytest


@pytest.mark.parametrize("page", ["phone"], indirect=True)
def test_zz_sheet_settled(page):
    open_search(page, Q)
    page.locator("#res>.hit").nth(1).tap()
    page.wait_for_selector(".bx")
    page.wait_for_timeout(2500)
    page.screenshot(path=f"{SCREENS}/zz-sheet-settled.png")
    say("22 sheet background", page.evaluate(
        "(() => { const b=document.querySelector('.bx'); const s=getComputedStyle(b);"
        " return {bg: s.backgroundColor, opacity: s.opacity, backdrop: s.backdropFilter} })()"))
    say("22 scrim", page.evaluate(
        "(() => { const o=document.querySelector('.sheet, .scrim, .bxw, .ov');"
        " return o ? [o.className, getComputedStyle(o).backgroundColor] : null })()"))
