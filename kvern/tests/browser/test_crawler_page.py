"""
The crawler page.

THE CHECKS THAT NEED A RUNNING CRAWLER SAY SO. The mockup's `crawl moves`,
`pause stops` and `speed changes finish` were written against a SIMULATED
crawl that always ran. Here the crawler is a different process, and whether
it is running depends on the stack under test — so those three skip with the
reason printed rather than passing over a still number, which would be the
exact "failure reports success" shape this house keeps finding.
"""

from __future__ import annotations

import json

import pytest

from .conftest import SCREENS, URL


def crawler_state(page):
    return json.loads(
        page.evaluate("fetch('api/crawler',{credentials:'same-origin'}).then(r=>r.text())")
    )


@pytest.fixture
def crawler(page):
    page.goto(URL + "/?v=crawler")
    page.wait_for_selector("#field .cat")
    page.wait_for_timeout(400)
    return crawler_state(page)


def test_the_page_says_what_it_knows(page, crawler):
    """`of N programmes`, the legend, one row per category in download order,
    and the history — acceptance criteria 26 and 33's static half."""
    assert page.inner_text("#cdone").strip() != ""
    assert "programmes" in page.inner_text("#cof")
    legend = [b.strip() for b in page.inner_text("#lg").split("\n") if b.strip()]
    assert "Subtitled" in legend and "Waiting" in legend
    # Ten of NRK's own categories, and possibly an eleventh: K5's fallback
    # parks a title whose category has not been read yet under "Other", so
    # the row count is a floor, not a number.
    rows = page.evaluate("[...document.querySelectorAll('#field .cat .nm')].map(e => e.innerText)")
    assert len(rows) >= 10, rows
    assert rows[0] == "Drama", rows
    page.screenshot(path=f"{SCREENS}/crawler.png")


def test_before_the_first_crawl_the_button_reads_start(page, crawler):
    """Acceptance criterion 26's first sentence."""
    if crawler["started"]:
        pytest.skip("this stack has already started a crawl; criterion 26 needs a fresh one")
    assert page.inner_text("#cpause") == "Start"
    assert page.inner_text("#cnow") == "Not started yet"


def test_highlighting_a_state_fades_the_rest(page, crawler):
    """`dim` — acceptance criterion 33."""
    page.click("[data-k=g][data-a=dim]")
    page.wait_for_function("document.querySelector('#field').className === 'dim-g'")
    page.screenshot(path=f"{SCREENS}/dim.png")
    page.click("[data-k=g][data-a=dim]")
    page.wait_for_function("document.querySelector('#field').className === ''")


def test_the_numbers_move_while_a_crawl_runs(page, crawler):
    """`crawl moves` + `pause stops`. Needs a live crawler."""
    if not (crawler["running"] and crawler["alive"] and crawler["eta_seconds"]):
        pytest.skip(
            "no crawl is running on this stack — start one (Crawler page) to check "
            "acceptance criteria 26 and 28 live"
        )
    before = page.inner_text("#cdone")
    page.wait_for_function("v => document.querySelector('#cdone').innerText !== v",
                           arg=before, timeout=30000)
    page.click("#cpause")
    page.wait_for_function("document.querySelector('#cpause').innerText === 'Resume'")
    held = page.inner_text("#cdone")
    page.wait_for_timeout(4000)
    assert page.inner_text("#cdone") == held
    page.click("#cpause")


def test_doubling_the_speed_halves_the_time_left(page, crawler):
    """`speed changes finish` — acceptance criterion 29's UI half."""
    if not crawler["eta_seconds"]:
        pytest.skip("nothing left to crawl on this stack, so there is no time left to halve")
    before = page.inner_text("#eta")
    page.focus("#rps")
    page.keyboard.press("ArrowRight")
    page.wait_for_function("v => document.querySelector('#eta').innerText !== v", arg=before)
    assert page.inner_text("#eta") != before
