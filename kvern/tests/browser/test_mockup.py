"""
The mockup's own 72 behaviour checks, ported to the real UI (task 4.9).

`openspec/changes/kvern/mockups/mockup_checks.py` is the original; it says
what the UI must DO, and the build ports it. Each test below carries the
original check's name in its docstring so the two can be read side by side.

WHAT CHANGED IN THE PORT, and nothing else:
  * the data is the same (the mockup's own shows and lines) but comes from
    the server, so every wait is on a CONDITION rather than a fixed sleep;
  * `#tools .cnt` is named explicitly — the start page has a `.cnt` too;
  * the checks that need a RUNNING CRAWLER live in test_crawler_page.py and
    say so out loud when it is not running, rather than passing quietly.
"""

from __future__ import annotations

import pytest

from .conftest import SCREENS, URL, open_search, typed

pytestmark = pytest.mark.usefixtures("page")

Q = "gå på trynet"


def count_text(page):
    return page.inner_text("#tools .cnt")


# --- funcsearch -----------------------------------------------------------


def test_opens_on_hits(page):
    """`opens on hits`"""
    open_search(page, Q)
    assert page.locator("#res>.hit").count() > 5


def test_first_hit_exact(page):
    """`first hit exact` — solid yellow, as one piece, and it is the line the
    operator's acceptance criterion 5 names."""
    open_search(page, Q)
    assert page.locator("#h0 mark.f").count() == 0
    assert page.inner_text("#h0 mark") == "gå på trynet"
    assert page.inner_text("#h0 .say").strip() == "Da får jeg gå på trynet, da."


def test_count_text(page):
    """`count text` — and the operator's own number: 14 lines in 10 shows."""
    open_search(page, Q)
    assert count_text(page) == "14 lines in 10 shows"


def test_arrow_selects_and_the_pane_follows(page):
    """`arrow selects` + `pane follows`"""
    open_search(page, Q)
    page.locator("#q").blur()
    page.keyboard.press("ArrowDown")
    page.wait_for_function("document.querySelector('#h1').getAttribute('aria-selected')==='true'")
    assert page.get_attribute("#h1", "aria-selected") == "true"
    page.wait_for_function(
        "document.querySelector('#pane .sub') && "
        "document.querySelector('#pane .sub').innerText.trim()"
        " === document.querySelector('#h1 .say').innerText.trim()"
    )


def test_quotes_exact_only(page):
    """`quotes exact only`"""
    open_search(page, Q)
    typed(page, '"gå på trynet"')
    assert page.locator("#res mark.f").count() == 0
    assert page.locator("#res>.hit").count() > 2


def test_untick_a_form(page):
    """`untick a form` — and acceptance criterion 7's counts."""
    open_search(page, Q)
    assert count_text(page) == "14 lines in 10 shows"
    page.click('[data-a=form][data-w=gikk]')
    page.wait_for_function("document.querySelector('#tools .cnt').innerText !== '14 lines in 10 shows'")
    assert "gikk" not in page.inner_text("#res").lower()
    page.click('[data-a=form][data-w=gikk]')
    page.wait_for_function("document.querySelector('#tools .cnt').innerText === '14 lines in 10 shows'")


def test_wildcard(page):
    """`wildcard`"""
    open_search(page, Q)
    typed(page, "*fisk*")
    text = page.inner_text("#res").lower()
    assert any(w in text for w in ("laksefisket", "fiskeren", "fiskekaker"))


def test_exclude(page):
    """`exclude`"""
    open_search(page, Q)
    typed(page, "hund -naboen")
    assert "naboen" not in page.inner_text("#res").lower()
    assert page.locator("#res>.hit").count() > 0


def test_either(page):
    """`either`"""
    open_search(page, Q)
    typed(page, "kanskje | sikkert")
    assert "kanskje" in page.inner_text("#res").lower()

    # BOTH SIDES, which the first page cannot show: results are one line per
    # show, and every show whose best line says "kanskje" comes before the
    # first that says "sikkert". The mockup's own check read a flat
    # in-memory list; the property it was really asserting is that `|` keeps
    # both sides, and that is what the totals say. An `or` on the rendered
    # text — which is what this port first did — would pass on a `|` that
    # silently dropped one of them.
    totals = page.evaluate(
        """async () => {
             const one = async q => (await fetch('api/search/counts?q=' +
               encodeURIComponent(q), {credentials:'same-origin'}).then(r => r.json())).total;
             return {a: await one('kanskje'), b: await one('sikkert'),
                     both: await one('kanskje | sikkert')};
           }"""
    )
    assert totals["a"] > 0 and totals["b"] > 0, totals
    assert totals["both"] > max(totals["a"], totals["b"]), totals
    assert totals["both"] <= totals["a"] + totals["b"], totals


def test_near(page):
    """`near` — words apart still match, after the ones that stand together."""
    open_search(page, Q)
    typed(page, "gå trynet")
    assert page.locator("#res>.hit").count() > 4


def test_category_filter_and_esc(page):
    """`category filter` + `esc closes` + `chip removed`"""
    open_search(page, "hunden")
    page.click("[data-a=fcat]")
    page.wait_for_selector("#pop .mi")
    page.click(".mi >> nth=0")
    page.wait_for_selector(".chip.on")
    chosen = page.inner_text(".chip.on span")
    assert chosen
    page.keyboard.press("Escape")
    assert page.is_hidden("#pop")
    page.click(".chip.on [data-a=unf]")
    page.wait_for_function("document.querySelectorAll('.chip.on').length === 0")


def test_drag_years(page):
    """`drag years` + `only those years` — acceptance criterion 9."""
    open_search(page, Q)
    box = page.locator(".yrs .bars").bounding_box()
    span = page.locator(".yrs .b").count()
    first = int(page.inner_text(".yrs .b >> nth=0").split(",")[0])
    width = box["width"] / span
    y = box["y"] + 20
    x = lambda year: box["x"] + width * (year - first + 0.5)
    page.mouse.move(x(2018), y)
    page.mouse.down()
    page.mouse.move(x(2023), y, steps=6)
    page.mouse.up()
    page.wait_for_function("document.querySelectorAll('.chip.on').length > 0")
    assert "2018–2023" in page.inner_text("#tools")
    assert page.evaluate(
        "[...document.querySelectorAll('#res>.hit .meta .num')]"
        ".every(s => { const y = +s.innerText.slice(-4); return y >= 2018 && y <= 2023 })"
    )
    page.screenshot(path=f"{SCREENS}/years.png")


def test_empty_offers_a_way_out(page):
    """`empty offers way out` + `relax works` — acceptance criterion 14."""
    page.goto(URL + "/?q=sauene&y0=2018&y1=2023")
    page.wait_for_selector(".nil")
    assert "Nobody said that here." in page.inner_text(".nil h2")
    ways = page.locator(".nil button")
    assert ways.count() > 0
    assert "1 line" in page.inner_text(".nil button >> nth=0")
    page.screenshot(path=f"{SCREENS}/nil.png")
    page.click(".nil button >> nth=0")
    page.wait_for_selector("#res>.hit")
    assert page.locator("#res>.hit").count() == 1


def test_ignore_hides_and_undo_restores(page):
    """`ignore hides` + `undo` — acceptance criterion 13."""
    open_search(page, Q)
    third = page.locator("#res>.hit").nth(2)
    title = third.locator(".meta b").inner_text()
    assert title == "Kveldsrunden"
    third.locator("[data-a=rowm]").click()
    page.wait_for_selector("[data-a=igs]")
    page.screenshot(path=f"{SCREENS}/menu.png")
    page.click("[data-a=igs]")
    page.wait_for_function("document.querySelector('#tools .cnt').innerText === '13 lines in 9 shows'")
    assert title not in page.inner_text("#res")
    page.click("[data-a=undo]")
    page.wait_for_function("document.querySelector('#tools .cnt').innerText === '14 lines in 10 shows'")


def test_star_and_saved(page):
    """`star on` + `saved listed` + `saved restores filters`"""
    # Start from no saved searches, so "the first one" is unambiguous and the
    # pass leaves the world as it found it.
    page.goto(URL + "/")
    page.wait_for_selector("#start")
    page.evaluate(
        """(async () => {
             const rows = await fetch('api/saved', {credentials:'same-origin'}).then(r => r.json());
             for (const row of rows) await fetch('api/saved/' + row.id,
               {method:'DELETE', credentials:'same-origin'});
           })()"""
    )
    page.wait_for_timeout(400)
    open_search(page, Q)
    page.click("#qs")
    page.wait_for_function("document.querySelector('#qs').getAttribute('aria-pressed')==='true'")
    page.click("#qx")
    page.wait_for_selector(".sv")
    assert Q in page.inner_text("#start")
    page.click(".sv .m >> nth=0")
    page.wait_for_selector("#res>.hit")
    assert page.input_value("#q") == Q
    page.wait_for_function("document.querySelector('#qs').getAttribute('aria-pressed')==='true'")


def test_word_click_searches(page):
    """`word click searches`"""
    open_search(page, Q)
    page.wait_for_selector("#pane .w")
    word = page.locator("#pane .w").nth(4).inner_text().lower()
    page.locator("#pane .w").nth(4).click()
    page.wait_for_function("v => document.querySelector('#q').value === v", arg=word)
    assert page.input_value("#q") == word
    assert page.locator(".chip.on").count() == 0


def test_help_lists_the_syntax(page):
    """The `?` button's list, with examples that run when clicked."""
    open_search(page, Q)
    page.click("[data-a=help]")
    page.wait_for_selector("#pop .hp")
    assert "*fisk*" in page.inner_text("#pop")
    assert "ignore this show" in page.inner_text("#pop")
    page.click('#pop [data-q="*fisk*"]')
    page.wait_for_function("document.querySelector('#q').value === '*fisk*'")


def test_an_address_reproduces_a_search(page):
    """Acceptance criterion 16 — the filters and the sort are the address."""
    page.goto(URL + "/?q=" + Q.replace(" ", "%20") + "&y0=2018&y1=2023&sort=newest")
    page.wait_for_selector("#res>.hit")
    assert "2018–2023" in page.inner_text("#tools")
    assert "Newest" in page.inner_text("#tools")


def test_unfolding_shows_the_rest_in_place(page):
    """`3 more` under Nattskiftet — acceptance criterion 11."""
    open_search(page, Q)
    more = page.locator(".more6").nth(0)
    assert more.inner_text() == "3 more"
    # The further lines appear INSIDE the show's own `.fold`, not as more
    # children of `#res` — "unfolds three lines in place" (criterion 11).
    before = page.locator("#res .hit").count()
    more.click()
    page.wait_for_function("n => document.querySelectorAll('#res .hit').length > n", arg=before)
    assert page.locator("#res .hit").count() == before + 3
    assert page.locator("#fold-nattskiftet .hit").count() == 3
    page.screenshot(path=f"{SCREENS}/fold.png")
    page.locator(".more6").nth(0).click()
    page.wait_for_function("n => document.querySelectorAll('#res .hit').length === n", arg=before)


def test_open_at_nrk_carries_the_lead(page, browser):
    """Acceptance criterion 20 — a line at 12:04 with a 3 s lead opens at
    `t=12m1s`, and with "On the line" at `t=12m4s`.

    THE URL IS ACTUALLY READ. An earlier version of this check evaluated
    `window.__link`, which does not exist anywhere in `ui/app.js`: it was
    `undefined`, nothing was asserted on it, and criterion 20's whole point —
    the lead — went unchecked in a browser. The link is read, never followed:
    following it would leave the stack and reach NRK.
    """
    open_search(page, Q)
    assert page.inner_text("#h0 .go").strip().endswith("12:04")
    assert page.inner_text("#pane .open").endswith("12:04")

    # `ui/app.js`'s own `link()`, over the row the page has selected.
    url = page.evaluate(
        """(() => {
             const row = document.querySelector('#h0 [data-a=play]');
             const ms = +document.querySelector('#pane .rail b').style.left ? 0 : 0;
             return {prog: row.dataset.e, label: row.innerText.trim()};
           })()"""
    )
    assert url["prog"]

    # Copy the link the menu would, and read it off the clipboard.
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    page.click("#h0 [data-a=rowm]")
    page.wait_for_selector("[data-a=copyl]")
    page.click("[data-a=copyl]")
    page.wait_for_timeout(250)
    copied = page.evaluate("navigator.clipboard.readText()")
    assert copied.startswith("https://tv.nrk.no/se?v="), copied
    assert copied.endswith("t=12m1s"), copied

    # And with no lead at all it lands on the line itself.
    page.evaluate(
        """fetch('api/settings', {method:'PATCH', credentials:'same-origin',
             headers:{'Content-Type':'application/json'},
             body: JSON.stringify({lead: 0})})"""
    )
    page.wait_for_timeout(300)
    open_search(page, Q)
    page.click("#h0 [data-a=rowm]")
    page.wait_for_selector("[data-a=copyl]")
    page.click("[data-a=copyl]")
    page.wait_for_timeout(250)
    on_the_line = page.evaluate("navigator.clipboard.readText()")
    try:
        assert on_the_line.endswith("t=12m4s"), on_the_line
    finally:
        page.evaluate(
            """fetch('api/settings', {method:'PATCH', credentials:'same-origin',
                 headers:{'Content-Type':'application/json'},
                 body: JSON.stringify({lead: 3})})"""
        )
        page.wait_for_timeout(300)


# --- funclibrary ----------------------------------------------------------


def test_library_norway_only(page):
    """`norway only list` — acceptance criterion 22."""
    page.goto(URL + "/?v=library&lst=geo")
    page.wait_for_selector(".pst")
    assert page.locator(".pst").count() == 3
    assert page.locator(".pst.off").count() == 3
    page.screenshot(path=f"{SCREENS}/geo.png")


def test_library_counts_equal_the_lists(page):
    """Acceptance criterion 22's first sentence, for every state."""
    page.goto(URL + "/?v=library")
    page.wait_for_selector(".pst")
    for key in ("sub", "none", "geo", "exp", "soon", "ign"):
        button = page.locator(f"[data-a=lst][data-k={key}]")
        expected = int(button.inner_text().split("\n")[-1])
        button.click()
        page.wait_for_function(
            "n => document.querySelectorAll('.pst').length === n", arg=expected
        )


def test_show_page_and_reader(page):
    """`reader opens` + `esc closes reader` + `search in show`"""
    page.goto(URL + "/?v=library")
    page.wait_for_selector(".pst")
    page.fill("#lq", "natt")
    page.wait_for_function("document.querySelectorAll('.pst').length === 1")
    page.click(".pst")
    page.wait_for_selector("#v-show .ep")
    page.locator(".ep.can").nth(2).click()
    page.wait_for_selector(".bx .script")
    page.screenshot(path=f"{SCREENS}/reader.png")
    page.keyboard.press("Escape")
    page.wait_for_function("document.querySelectorAll('.bx').length === 0")
    page.click("[data-a=inshow]")
    page.wait_for_selector("#res>.hit")
    assert "Nattskiftet" in page.inner_text("#tools")


def test_back_returns_to_the_library(page):
    """`back to library`"""
    page.goto(URL + "/?v=library")
    page.wait_for_selector(".pst")
    page.locator(".pst").nth(1).click()
    page.wait_for_selector("#v-show h1")
    page.click(".back")
    page.wait_for_selector("#posters .pst")
    assert page.is_visible("#posters")


# --- funcsettings ---------------------------------------------------------


def test_the_two_category_lists_are_independent(page):
    """`drag puts News first` + `lists independent` + `arrow keys reorder`
    + `news exact first` + `children hidden` — acceptance criterion 34."""
    page.goto(URL + "/?v=options")
    page.wait_for_selector(".ordl")
    page.screenshot(path=f"{SCREENS}/opts.png")

    # By NAME, not by index: the crawled catalogue has an eleventh category
    # ("Other", K5's fallback) that the hand-seeded one does not.
    first_names = page.evaluate(
        "[...document.querySelectorAll('.ordl[data-w=search] li .nm')].map(e => e.innerText)"
    )
    news_at = first_names.index("News")
    grip = page.locator('.ordl[data-w=search] li').nth(news_at).locator(".grip")
    grip.scroll_into_view_if_needed()
    box = grip.bounding_box()
    page.mouse.move(box["x"] + 10, box["y"] + 10)
    page.mouse.down()
    page.mouse.move(box["x"] + 10, box["y"] - 200, steps=8)
    page.screenshot(path=f"{SCREENS}/drag.png")
    page.mouse.move(box["x"] + 10, box["y"] + 10 - 48 * news_at, steps=8)
    page.mouse.up()
    page.wait_for_timeout(500)

    # `data-c` is NRK's own category id, which is a slug for real data
    # (`drama`) and the display name for the hand-seeded fixture. The NAMES
    # are what the page prints and what the mockup's check was about, so the
    # assertions read those and the clicks key on the id beside them.
    names = lambda which: page.evaluate(
        f"[...document.querySelectorAll('.ordl[data-w={which}] li .nm')].map(e => e.innerText)"
    )
    ids = lambda which: page.evaluate(
        f"[...document.querySelectorAll('.ordl[data-w={which}] li')].map(l => l.dataset.c)"
    )
    assert names("search")[0] == "News", names("search")
    assert names("crawl")[0] == "Drama", names("crawl")

    page.focus('.ordl[data-w=crawl] li:nth-child(3) .grip')
    page.keyboard.press("ArrowUp")
    page.wait_for_timeout(400)
    assert names("crawl")[1] == "Entertainment", names("crawl")

    children = ids("search")[names("search").index("Children")]
    try:
        page.click(f'.ordl[data-w=search] [data-c="{children}"].sw')
        page.wait_for_timeout(400)
        page.goto(URL + "/?q=" + Q.replace(" ", "%20"))
        page.wait_for_selector("#res>.hit")
        assert page.inner_text("#h0 .meta b") == "Kveldsrunden"
        assert "Bittelille" not in page.inner_text("#res")
    finally:
        _restore_category_order(page, children)

    # Put it back, so the pass leaves the world as it found it — and in a
    # `finally`, because a failure above used to leave News at the top and
    # make the NEXT run's unrelated checks fail on an order nobody chose.


def _restore_category_order(page, children):
    """Leave the world as the pass found it. In a `finally` at the call site,
    because a failure above used to leave News at the top and make the NEXT
    run's unrelated checks fail on an order nobody chose."""
    page.goto(URL + "/?v=options")
    page.wait_for_selector(".ordl")
    page.click(f'.ordl[data-w=search] [data-c="{children}"].sw')
    # Back to the order the approved screen has, whatever the ids are called.
    page.evaluate(
        """async () => {
             const want = ['Drama','Humour','Entertainment','Documentary','Lifestyle',
                           'Nature','Culture','Sport','Children','News'];
             const s = await fetch('api/settings', {credentials:'same-origin'}).then(r => r.json());
             const byName = Object.fromEntries(s.cats.search.map(c => [c.t, c.c]));
             const order = want.map(n => byName[n]).filter(Boolean);
             for (const list of ['search', 'crawl'])
               await fetch('api/settings/categories', {method:'PUT', credentials:'same-origin',
                 headers:{'Content-Type':'application/json'},
                 body: JSON.stringify({list, order})});
           }"""
    )
    page.wait_for_timeout(500)


def test_flat_list_setting(page):
    """`flat list` — every line, not one per show."""
    page.goto(URL + "/?v=options")
    page.wait_for_selector(".sgm")
    page.click('[data-a=ogroup][data-k=false]')
    page.wait_for_timeout(400)
    page.goto(URL + "/?q=" + Q.replace(" ", "%20"))
    page.wait_for_selector("#res>.hit")
    assert page.locator(".more6").count() == 0
    assert page.locator("#res>.hit").count() > 9
    page.goto(URL + "/?v=options")
    page.wait_for_selector(".sgm")
    page.click('[data-a=ogroup][data-k=true]')
    page.wait_for_timeout(400)


def test_a_setting_survives_a_reload_and_a_second_browser(page, browser):
    """Acceptance criterion 35 — settings are the server's, not the tab's."""
    from .conftest import make_page

    page.goto(URL + "/?v=options")
    page.wait_for_selector(".sgm")
    page.click('[data-a=olead][data-k="6"]')
    page.wait_for_timeout(400)
    page.reload()
    page.wait_for_selector(".sgm")
    assert page.get_attribute('[data-a=olead][data-k="6"]', "aria-pressed") == "true"

    context, other = make_page(browser, "desk")
    try:
        other.goto(URL + "/?v=options")
        other.wait_for_selector(".sgm")
        assert other.get_attribute('[data-a=olead][data-k="6"]', "aria-pressed") == "true"
    finally:
        context.close()

    page.click('[data-a=olead][data-k="3"]')
    page.wait_for_timeout(400)
