"""THROWAWAY — independent tester's observations. Delete after the run."""

from __future__ import annotations

import json

import pytest

from .conftest import SCREENS, URL, open_search, typed

pytestmark = pytest.mark.usefixtures("page")

Q = "gå på trynet"


def say(label, value):
    print(f"\n  OBSERVED [{label}] {value}")


def cnt(page):
    return page.inner_text("#tools .cnt")


# --- 5 ---------------------------------------------------------------------


def test_c5_start_view_focus_and_typing(page):
    page.goto(URL + "/")
    page.wait_for_function(
        "!document.querySelector('#start').hidden && document.querySelector('#start').innerHTML.length>0"
    )
    say("5 start page headings", page.evaluate(
        "[...document.querySelectorAll('#start h2,#start h3,#start .ttl,#start .hd')].map(e=>e.innerText)"))
    say("5 start innerText (first 400)", page.inner_text("#start")[:400])
    say("5 focused element", page.evaluate("document.activeElement.id + '/' + document.activeElement.tagName"))
    # type it, character group by character group, and watch results appear
    page.click("#q")
    seen = []
    for ch in Q:
        page.keyboard.type(ch)
        page.wait_for_timeout(120)
        seen.append((ch, page.locator("#res>.hit").count()))
    say("5 hits while typing", seen)
    page.wait_for_function("document.querySelector('#tools .cnt').innerText.includes('lines in')")
    say("5 count line", repr(cnt(page)))
    say("5 first hit", repr(page.inner_text("#h0 .say").strip()))
    say("5 order (show / line / date)", page.evaluate(
        "[...document.querySelectorAll('#res>.hit')].map(h=>[h.querySelector('.meta b').innerText,"
        "h.querySelector('.say').innerText.slice(0,46),h.querySelector('.meta .num')?h.querySelector('.meta .num').innerText:''])"))


# --- 6 ---------------------------------------------------------------------


def test_c6_marks(page):
    open_search(page, Q)
    say("6 marks on #h0", page.evaluate(
        "[...document.querySelectorAll('#h0 mark')].map(m=>[m.className,m.innerText])"))
    rekka = page.evaluate(
        "(() => { const h=[...document.querySelectorAll('#res>.hit')].find(h=>h.querySelector('.say').innerText.includes('gikk på trynet sist'));"
        " return h ? [...h.querySelectorAll('mark')].map(m=>[m.className,m.innerText]) : null })()")
    say("6 marks on the 'Jeg gikk på trynet sist…' line", rekka)
    style = page.evaluate(
        "(() => { const m=[...document.querySelectorAll('#res mark.f')][0]; if(!m) return null;"
        " const s=getComputedStyle(m); return {cls:m.className,text:m.innerText,bg:s.backgroundColor,"
        " deco:s.textDecorationLine,decoStyle:s.textDecorationStyle,borderBottom:s.borderBottomStyle+' '+s.borderBottomWidth} })()")
    say("6 computed style of an 'other form' mark", style)
    exact = page.evaluate(
        "(() => { const m=[...document.querySelectorAll('#h0 mark')][0]; const s=getComputedStyle(m);"
        " return {cls:m.className,text:m.innerText,bg:s.backgroundColor,deco:s.textDecorationLine} })()")
    say("6 computed style of the exact mark", exact)


# --- 7 ---------------------------------------------------------------------


def test_c7_drop_a_form(page):
    open_search(page, Q)
    say("7 count before", repr(cnt(page)))
    say("7 form chips", page.evaluate(
        "[...document.querySelectorAll('[data-a=form]')].map(b=>[b.dataset.w,b.className,b.getAttribute('aria-pressed')])"))
    bars_before = page.evaluate("[...document.querySelectorAll('.yrs .b')].map(b=>b.getAttribute('title')||b.dataset.n||b.style.height)")
    lines_before = page.evaluate("[...document.querySelectorAll('#res>.hit .say')].map(e=>e.innerText)")
    page.click('[data-a=form][data-w=gikk]')
    page.wait_for_function("document.querySelector('#tools .cnt').innerText !== '14 lines in 10 shows'")
    say("7 count after dropping gikk", repr(cnt(page)))
    lines_after = page.evaluate("[...document.querySelectorAll('#res>.hit .say')].map(e=>e.innerText)")
    say("7 lines that went away", [l for l in lines_before if l not in lines_after])
    bars_after = page.evaluate("[...document.querySelectorAll('.yrs .b')].map(b=>b.getAttribute('title')||b.dataset.n||b.style.height)")
    say("7 bars changed", bars_before != bars_after)
    say("7 bars before/after", [bars_before, bars_after])
    page.click('[data-a=form][data-w=gikk]')
    page.wait_for_function("document.querySelector('#tools .cnt').innerText === '14 lines in 10 shows'")


# --- 8 ---------------------------------------------------------------------


def test_c8_syntax(page):
    open_search(page, Q)
    typed(page, '"gå på trynet"')
    say("8 quoted count", repr(cnt(page)))
    say("8 quoted lines", page.evaluate("[...document.querySelectorAll('#res>.hit .say')].map(e=>e.innerText)"))
    say("8 quoted: any 'other form' marks?", page.locator("#res mark.f").count())
    typed(page, "*fisk*")
    say("8 *fisk* count", repr(cnt(page)))
    say("8 *fisk* words marked", page.evaluate("[...new Set([...document.querySelectorAll('#res mark')].map(m=>m.innerText))]"))
    typed(page, "hund -naboen")
    say("8 hund -naboen count", repr(cnt(page)))
    say("8 hund -naboen lines", page.evaluate("[...document.querySelectorAll('#res>.hit .say')].map(e=>e.innerText)"))
    typed(page, "kanskje | sikkert")
    say("8 either count", repr(cnt(page)))
    say("8 either marked words", page.evaluate("[...new Set([...document.querySelectorAll('#res mark')].map(m=>m.innerText.toLowerCase()))]"))


# --- 10 --------------------------------------------------------------------


def test_c10_facet_counts_equal_the_lines(page):
    open_search(page, Q)
    page.click("[data-a=fcat]")
    page.wait_for_selector("#pop .mi")
    cats = page.evaluate("[...document.querySelectorAll('#pop .mi')].map(m=>m.innerText.replace(/\\n/g,' | '))")
    say("10 category list with counts", cats)
    first = page.evaluate("document.querySelector('#pop .mi').innerText.replace(/\\n/g,' | ')")
    page.click("#pop .mi >> nth=0")
    page.wait_for_selector(".chip.on")
    page.wait_for_timeout(500)
    say("10 chose " + first + " -> count line", repr(cnt(page)))
    say("10 rows now", page.locator("#res>.hit").count())
    page.click(".chip.on [data-a=unf]")
    page.wait_for_function("document.querySelectorAll('.chip.on').length === 0")

    # show list
    page.click("[data-a=fshow]")
    page.wait_for_selector("#pop .mi")
    shows = page.evaluate("[...document.querySelectorAll('#pop .mi')].map(m=>m.innerText.replace(/\\n/g,' | '))")
    say("10 show list with counts", shows)
    pick = page.evaluate("document.querySelector('#pop .mi').innerText.replace(/\\n/g,' | ')")
    page.click("#pop .mi >> nth=0")
    page.wait_for_selector(".chip.on")
    page.wait_for_timeout(500)
    say("10 chose show " + pick + " -> count line", repr(cnt(page)))
    page.click(".chip.on [data-a=unf]")
    page.wait_for_function("document.querySelectorAll('.chip.on').length === 0")

    # language list
    page.click("[data-a=flang]")
    page.wait_for_selector("#pop .mi")
    langs = page.evaluate("[...document.querySelectorAll('#pop .mi')].map(m=>m.innerText.replace(/\\n/g,' | '))")
    say("10 language list with counts", langs)
    page.keyboard.press("Escape")


# --- 11 --------------------------------------------------------------------


def test_c11_three_more(page):
    open_search(page, Q)
    say("11 fold buttons", page.evaluate(
        "[...document.querySelectorAll('.more6')].map(b=>[b.innerText,b.closest('.hit')?b.closest('.hit').querySelector('.meta b').innerText:''])"))
    first = page.locator(".more6").nth(0)
    say("11 first button text", repr(first.inner_text()))
    before = page.locator("#res .hit").count()
    first.click()
    page.wait_for_function("n => document.querySelectorAll('#res .hit').length > n", arg=before)
    say("11 rows before/after unfold", [before, page.locator("#res .hit").count()])
    say("11 lines inside the fold", page.evaluate(
        "[...document.querySelectorAll('#fold-nattskiftet .hit .say')].map(e=>e.innerText)"))
    say("11 button now reads", repr(page.locator(".more6").nth(0).inner_text()))
    page.locator(".more6").nth(0).click()
    page.wait_for_function("n => document.querySelectorAll('#res .hit').length === n", arg=before)
    say("11 after folding back", page.locator("#res .hit").count())


# --- 12 --------------------------------------------------------------------


def test_c12_sort_and_flat(page):
    open_search(page, Q)
    say("12 best-match order", page.evaluate(
        "[...document.querySelectorAll('#res>.hit')].map(h=>[h.querySelector('.meta b').innerText,h.querySelector('.meta .num').innerText])"))
    page.click("[data-a=fsort]")
    page.wait_for_selector("#pop .mi")
    say("12 sort options", page.evaluate("[...document.querySelectorAll('#pop .mi')].map(m=>m.innerText.trim())"))
    page.click("#pop .mi >> nth=1")
    page.wait_for_timeout(700)
    say("12 after Newest", page.evaluate(
        "[...document.querySelectorAll('#res>.hit')].map(h=>[h.querySelector('.meta b').innerText,h.querySelector('.meta .num').innerText])"))
    page.goto(URL + "/?v=options")
    page.wait_for_selector(".sgm")
    page.click('[data-a=ogroup][data-k=false]')
    page.wait_for_timeout(500)
    page.goto(URL + "/?q=" + Q.replace(" ", "%20"))
    page.wait_for_selector("#res>.hit")
    say("12 flat list count line", repr(cnt(page)))
    say("12 flat rows", page.locator("#res>.hit").count())
    say("12 fold buttons in flat list", page.locator(".more6").count())
    page.goto(URL + "/?v=options")
    page.wait_for_selector(".sgm")
    page.click('[data-a=ogroup][data-k=true]')
    page.wait_for_timeout(500)


# --- 13 --------------------------------------------------------------------


def test_c13_ignore_persists(page):
    open_search(page, Q)
    third = page.locator("#res>.hit").nth(2)
    title = third.locator(".meta b").inner_text()
    say("13 third result's show", title)
    third.locator("[data-a=rowm]").click()
    page.wait_for_selector("[data-a=igs]")
    say("13 menu item", page.inner_text("[data-a=igs]"))
    page.click("[data-a=igs]")
    page.wait_for_timeout(900)
    say("13 count after ignoring", repr(cnt(page)))
    say("13 shows still listed", page.evaluate("[...document.querySelectorAll('#res>.hit .meta b')].map(e=>e.innerText)"))
    page.click("[data-a=undo]")
    page.wait_for_timeout(900)
    say("13 count after undo", repr(cnt(page)))
    # ignore again, then reload
    third = page.locator("#res>.hit").nth(2)
    third.locator("[data-a=rowm]").click()
    page.wait_for_selector("[data-a=igs]")
    page.click("[data-a=igs]")
    page.wait_for_timeout(900)
    page.goto(URL + "/?q=" + Q.replace(" ", "%20"))
    page.wait_for_selector("#res>.hit")
    say("13 count after a reload", repr(cnt(page)))
    say("13 Kveldsrunden present after reload", "Kveldsrunden" in page.inner_text("#res"))
    page.goto(URL + "/?v=options")
    page.wait_for_selector(".sgm")
    say("13 settings 'Ignored' section", page.evaluate(
        "(() => { const r=[...document.querySelectorAll('#v-options .ig, #v-options .igrow, #v-options li')]"
        ".map(e=>e.innerText.replace(/\\n/g,' | ')); return r.filter(t=>/Kveldsrunden|Syng/.test(t)) })()"))
    page.goto(URL + "/?v=library&lst=ign")
    page.wait_for_selector(".pst")
    say("13 library Ignored list", page.evaluate("[...document.querySelectorAll('.pst')].map(p=>p.innerText.replace(/\\n/g,' | '))"))
    say("13 Ignored tab label", page.inner_text("[data-a=lst][data-k=ign]").replace("\n", " | "))
    # put it back
    page.evaluate("""async () => { await fetch('api/ignore', {method:'DELETE', credentials:'same-origin',
        headers:{'Content-Type':'application/json'}, body: JSON.stringify({scope:'show', id:'kvelden'})}) }""")
    page.wait_for_timeout(900)
    page.goto(URL + "/?q=" + Q.replace(" ", "%20"))
    page.wait_for_selector("#res>.hit")
    say("13 restored count", repr(cnt(page)))


# --- 14 --------------------------------------------------------------------


def test_c14_no_hits_offer(page):
    page.goto(URL + "/?q=sauene&y0=2018&y1=2023")
    page.wait_for_selector(".nil")
    say("14 card heading", repr(page.inner_text(".nil h2")))
    say("14 card body", page.inner_text(".nil").replace("\n", " | "))
    say("14 buttons", page.evaluate("[...document.querySelectorAll('.nil button')].map(b=>b.innerText.replace(/\\n/g,' / '))"))
    page.click(".nil button >> nth=0")
    page.wait_for_selector("#res>.hit")
    say("14 after clicking", [page.locator("#res>.hit").count(), cnt(page),
                              page.inner_text("#h0 .say").strip()])


# --- 16 --------------------------------------------------------------------


def test_c16_address_reproduces(page, browser):
    from .conftest import make_page

    open_search(page, Q)
    page.click("[data-a=fsort]")
    page.wait_for_selector("#pop .mi")
    page.click("#pop .mi >> nth=1")
    page.wait_for_timeout(600)
    box = page.locator(".yrs .bars").bounding_box()
    span = page.locator(".yrs .b").count()
    first = int(page.inner_text(".yrs .b >> nth=0").split(",")[0])
    w = box["width"] / span
    y = box["y"] + 20
    page.mouse.move(box["x"] + w * (2018 - first + 0.5), y)
    page.mouse.down()
    page.mouse.move(box["x"] + w * (2023 - first + 0.5), y, steps=6)
    page.mouse.up()
    page.wait_for_function("document.querySelectorAll('.chip.on').length > 0")
    page.wait_for_timeout(400)
    url = page.url
    tools = page.inner_text("#tools").replace("\n", " | ")
    rows = page.evaluate("[...document.querySelectorAll('#res>.hit .say')].map(e=>e.innerText)")
    say("16 address", url)
    say("16 tools here", tools)
    ctx, other = make_page(browser, "desk")
    try:
        other.goto(url)
        other.wait_for_selector("#res>.hit")
        other.wait_for_timeout(600)
        say("16 new window q", other.input_value("#q"))
        say("16 new window tools", other.inner_text("#tools").replace("\n", " | "))
        say("16 new window rows", other.evaluate("[...document.querySelectorAll('#res>.hit .say')].map(e=>e.innerText)"))
        say("16 same rows", rows == other.evaluate("[...document.querySelectorAll('#res>.hit .say')].map(e=>e.innerText)"))
    finally:
        ctx.close()


# --- 17 --------------------------------------------------------------------


def test_c17_keys(page):
    open_search(page, Q)
    say("17 help list", page.evaluate(
        "(() => { document.querySelector('[data-a=help]').click(); return null })()"))
    page.wait_for_selector("#pop .hp")
    say("17 help popover", page.inner_text("#pop").replace("\n", " | "))
    page.keyboard.press("Escape")
    # typing s / x into the box only types
    page.click("#q")
    page.fill("#q", "")
    page.keyboard.type("sx")
    page.wait_for_timeout(400)
    say("17 after typing 'sx' in the box: value", repr(page.input_value("#q")))
    say("17 after typing 'sx': star pressed?", page.get_attribute("#qs", "aria-pressed"))
    say("17 after typing 'sx': any toast?", page.evaluate("document.querySelector('#toast') ? document.querySelector('#toast').innerText : ''"))
    page.fill("#q", Q)
    page.wait_for_selector("#res>.hit")
    page.locator("#q").blur()
    # '/' focuses the box
    page.keyboard.press("Escape")
    page.locator("#q").blur()
    page.keyboard.press("/")
    page.wait_for_timeout(300)
    say("17 after '/': focused", page.evaluate("document.activeElement.id"))
    page.locator("#q").blur()
    page.keyboard.press("ArrowDown")
    page.wait_for_timeout(300)
    say("17 after ArrowDown: selected row", page.evaluate(
        "document.querySelector('[aria-selected=true]') ? document.querySelector('[aria-selected=true]').id : null"))
    page.keyboard.press("ArrowUp")
    page.wait_for_timeout(200)
    say("17 after ArrowUp: selected row", page.evaluate(
        "document.querySelector('[aria-selected=true]') ? document.querySelector('[aria-selected=true]').id : null"))
    # S saves
    page.evaluate("""async () => { const rows = await fetch('api/saved',{credentials:'same-origin'}).then(r=>r.json());
        for (const r of rows) await fetch('api/saved/'+r.id,{method:'DELETE',credentials:'same-origin'}) }""")
    page.wait_for_timeout(300)
    page.keyboard.press("s")
    page.wait_for_timeout(600)
    say("17 after 's': star pressed", page.get_attribute("#qs", "aria-pressed"))
    page.keyboard.press("s")
    page.wait_for_timeout(600)
    say("17 after 's' again: star pressed", page.get_attribute("#qs", "aria-pressed"))
    # X ignores the selected show
    sel_show = page.evaluate("(() => { const h=document.querySelector('[aria-selected=true]'); return h?h.querySelector('.meta b').innerText:null })()")
    page.keyboard.press("x")
    page.wait_for_timeout(900)
    say("17 after 'x' on " + str(sel_show) + ": count", repr(cnt(page)))
    say("17 after 'x': show gone", sel_show not in page.inner_text("#res"))
    page.click("[data-a=undo]")
    page.wait_for_timeout(900)
    say("17 after undo: count", repr(cnt(page)))


# --- 6b / 7b / 8b re-probes -----------------------------------------------


def test_c6b_underline_and_bars(page):
    open_search(page, Q)
    say("6b mark.f box-shadow", page.evaluate(
        "(() => { const m=document.querySelector('#res mark.f'); const s=getComputedStyle(m);"
        " return [m.innerText, s.boxShadow, s.background.slice(0,40)] })()"))
    say("6b exact mark is one element", page.evaluate(
        "(() => { const h=document.querySelector('#h0'); return [...h.querySelectorAll('mark')].length })()"))
    bars = lambda: page.evaluate("[...document.querySelectorAll('.yrs .b')].map(b=>[b.querySelector('em').innerText, b.querySelector('i').style.height])")
    b0 = bars()
    say("7b bars with all forms", [x for x in b0 if x[1] and x[1] != '0%'])
    page.click('[data-a=form][data-w=gikk]')
    page.wait_for_function("document.querySelector('#tools .cnt').innerText !== '14 lines in 10 shows'")
    page.wait_for_timeout(500)
    b1 = bars()
    say("7b bars without gikk", [x for x in b1 if x[1] and x[1] != '0%'])
    say("7b bars differ", b0 != b1)
    page.click('[data-a=form][data-w=gikk]')
    page.wait_for_function("document.querySelector('#tools .cnt').innerText === '14 lines in 10 shows'")


def test_c8b_either_shows_both(page):
    open_search(page, Q)
    typed(page, "kanskje | sikkert")
    say("8b count", repr(cnt(page)))
    say("8b grouped rows", page.evaluate(
        "[...document.querySelectorAll('#res>.hit')].map(h=>[h.querySelector('.meta b').innerText,h.querySelector('.say').innerText])"))
    page.goto(URL + "/?q=kanskje%20%7C%20sikkert&group=0")
    page.wait_for_selector("#res>.hit")
    page.wait_for_timeout(400)
    say("8b flat: marked words", page.evaluate(
        "[...new Set([...document.querySelectorAll('#res mark')].map(m=>m.innerText.toLowerCase()))]"))
    say("8b flat: lines containing sikkert", page.evaluate(
        "[...document.querySelectorAll('#res>.hit .say')].map(e=>e.innerText).filter(t=>/sikkert/i.test(t))"))


# --- 18 / 19 / 20 ----------------------------------------------------------


STUB = """() => { window.__opened = []; window.open = (u, t, f) => { window.__opened.push([u,t,f]); return null } }"""


def test_c18_arrow_moves_everything(page):
    open_search(page, Q)
    page.locator("#q").blur()

    def pane():
        return page.evaluate(
            "(() => { const p=document.querySelector('#pane');"
            " const img=p.querySelector('.still img'); return {"
            " art: img ? img.getAttribute('src') : (p.querySelector('.still .ph2')?'placeholder':null),"
            " sub: p.querySelector('.sub') ? p.querySelector('.sub').innerText.trim() : null,"
            " open: p.querySelector('.open') ? p.querySelector('.open').innerText.trim() : null,"
            " cur: p.querySelector('.script .cur') ? p.querySelector('.script .cur').innerText.replace(/\\n/g,' ') : null,"
            " lines: p.querySelectorAll('.script .ln').length,"
            " title: p.querySelector('.ph h2') ? p.querySelector('.ph h2').innerText : null } })()")

    a = pane()
    say("18 pane for h0", a)
    page.keyboard.press("ArrowDown")
    page.wait_for_timeout(500)
    b = pane()
    say("18 pane for h1", b)
    say("18 everything moved", {k: (a[k] != b[k]) for k in a})
    say("18 h1 line text", page.inner_text("#h1 .say").strip())
    page.keyboard.press("ArrowDown")
    page.wait_for_timeout(500)
    c = pane()
    say("18 pane for h2", c)
    # click a time in the transcript
    page.click(".script .ln >> nth=0")
    page.wait_for_timeout(400)
    say("18 after clicking the first transcript time", {k: pane()[k] for k in ("sub", "open", "cur")})
    # click a place on the strip
    rail = page.locator("#pane .rail")
    box = rail.bounding_box()
    page.mouse.click(box["x"] + box["width"] * 0.8, box["y"] + box["height"] / 2)
    page.wait_for_timeout(400)
    say("18 after clicking 80% along the strip", {k: pane()[k] for k in ("sub", "open", "cur")})


def test_c19_word_click(page):
    open_search(page, Q)
    page.click("[data-a=fcat]")
    page.wait_for_selector("#pop .mi")
    page.click("#pop .mi >> nth=0")
    page.wait_for_selector(".chip.on")
    page.wait_for_timeout(500)
    say("19 filters before", page.inner_text("#tools").replace("\n", " | "))
    word = page.locator("#pane .script .w").nth(3).inner_text()
    page.locator("#pane .script .w").nth(3).click()
    page.wait_for_timeout(700)
    say("19 clicked word", repr(word))
    say("19 box now", repr(page.input_value("#q")))
    say("19 chips now", page.locator(".chip.on").count())
    say("19 tools now", page.inner_text("#tools").replace("\n", " | "))


def test_c20_open_at_nrk(page):
    open_search(page, Q)
    page.evaluate(STUB)
    say("20 row button text", page.inner_text("#h0 .go").strip())
    say("20 pane button text", page.inner_text("#pane .open").strip())
    page.click("#h0 .go")
    page.wait_for_timeout(300)
    say("20 window.open with 3 s lead (default)", page.evaluate("window.__opened"))
    # 'On the line'
    page.goto(URL + "/?v=options")
    page.wait_for_selector(".sgm")
    page.click('[data-a=olead][data-k="0"]')
    page.wait_for_timeout(500)
    page.goto(URL + "/?q=" + Q.replace(" ", "%20"))
    page.wait_for_selector("#res>.hit")
    page.evaluate(STUB)
    page.click("#h0 .go")
    page.wait_for_timeout(300)
    say("20 window.open with 'On the line'", page.evaluate("window.__opened"))
    page.goto(URL + "/?v=options")
    page.wait_for_selector(".sgm")
    page.click('[data-a=olead][data-k="3"]')
    page.wait_for_timeout(500)
    # expired programme
    page.goto(URL + "/?q=loftet&v=search")
    page.wait_for_timeout(600)
    page.goto(URL + "/?v=library&lst=exp")
    page.wait_for_selector(".pst")
    say("20 expired shows", page.evaluate("[...document.querySelectorAll('.pst')].map(p=>p.innerText.replace(/\\n/g,' | '))"))
    page.click(".pst >> nth=0")
    page.wait_for_selector("#v-show .ep")
    say("20 expired show episodes", page.evaluate(
        "[...document.querySelectorAll('#v-show .ep')].map(e=>[e.className, e.innerText.replace(/\\n/g,' | ')])"))
    # an expired LINE in the search results: turn expired on
    page.goto(URL + "/?q=loftet&exp=1")
    page.wait_for_timeout(800)
    page.goto(URL + "/?q=trappa&exp=1")
    page.wait_for_timeout(900)
    say("20 expired search rows", page.evaluate(
        "[...document.querySelectorAll('#res>.hit')].map(h=>[h.querySelector('.meta b').innerText,"
        " h.querySelector('.meta').innerText.replace(/\\n/g,' '), h.querySelector('.go').disabled])"))
    say("20 pane open button for the selected row", page.evaluate(
        "(() => { const b=document.querySelector('#pane .open'); return b ? [b.innerText.trim(), b.disabled] : null })()"))


def test_c20b_enter_opens(page):
    open_search(page, Q)
    page.locator("#q").blur()
    page.evaluate(STUB)
    page.keyboard.press("Enter")
    page.wait_for_timeout(300)
    say("20b Enter on the selected line opened", page.evaluate("window.__opened"))


# --- 21 --------------------------------------------------------------------


@pytest.mark.parametrize("page", ["phone"], indirect=True)
def test_c21_phone_sheet(page):
    open_search(page, Q)
    say("21 count line", repr(cnt(page)))
    page.locator("#res>.hit").nth(1).tap()
    page.wait_for_selector(".bx")
    page.wait_for_timeout(500)
    page.screenshot(path=f"{SCREENS}/zz-390-sheet.png")
    say("21 sheet contents", page.evaluate(
        "(() => { const b=document.querySelector('.bx'); return {"
        " art: !!b.querySelector('.still img'),"
        " open: b.querySelector('.open') ? b.querySelector('.open').innerText.trim() : null,"
        " sub: b.querySelector('.sub') ? b.querySelector('.sub').innerText.trim() : null,"
        " lines: b.querySelectorAll('.script .ln').length,"
        " title: b.querySelector('.ph h2') ? b.querySelector('.ph h2').innerText : null,"
        " menu: !!b.querySelector('[data-a=panem]'), rail: !!b.querySelector('.rail') } })()"))
    say("21 row 1 line", page.locator("#res>.hit").nth(1).locator(".say").inner_text())
    page.click(".bx [data-a=panem]")
    page.wait_for_selector("#pop .mi")
    say("21 menu items", page.evaluate("[...document.querySelectorAll('#pop .mi')].map(m=>m.innerText.replace(/\\n/g,' '))"))
    page.keyboard.press("Escape")


# --- re-probes -------------------------------------------------------------


def test_c11b_fold_lines(page):
    open_search(page, Q)
    page.locator(".more6").nth(0).click()
    page.wait_for_timeout(600)
    say("11b fold inner HTML text", page.evaluate(
        "[...document.querySelectorAll('#fold-nattskiftet .hit')].map(h=>h.innerText.replace(/\\n/g,' | '))"))
    say("11b fold sits inside the Nattskiftet row", page.evaluate(
        "(() => { const f=document.querySelector('#fold-nattskiftet'); return f ? f.parentElement.className + ' / prev=' + (f.previousElementSibling? f.previousElementSibling.className : '') : null })()"))


def test_c13b_settings_lists_ignored(page):
    page.goto(URL + "/?v=options")
    page.wait_for_selector(".sgm")
    say("13b options page text", page.inner_text("#v-options").replace("\n", " | ")[:1800])


def test_c13c_settings_shows_the_ignored_show(page):
    open_search(page, Q)
    third = page.locator("#res>.hit").nth(2)
    third.locator("[data-a=rowm]").click()
    page.wait_for_selector("[data-a=igs]")
    page.click("[data-a=igs]")
    page.wait_for_timeout(900)
    page.goto(URL + "/?v=options")
    page.wait_for_selector(".sgm")
    txt = page.inner_text("#v-options").replace("\n", " | ")
    say("13c Settings 'Ignored' block", txt[txt.find("Ignored"):txt.find("Ignored") + 180])
    page.evaluate("""async () => { await fetch('api/ignore', {method:'DELETE', credentials:'same-origin',
        headers:{'Content-Type':'application/json'}, body: JSON.stringify({scope:'show', id:'kvelden'})}) }""")
    page.wait_for_timeout(900)


# --- 22 / 23 / 25 ----------------------------------------------------------


def test_c22_library_counts(page):
    page.goto(URL + "/?v=library")
    page.wait_for_selector(".pst")
    say("22 state tabs", page.evaluate(
        "[...document.querySelectorAll('[data-a=lst]')].map(b=>[b.dataset.k, b.innerText.replace(/\\n/g,' = ')])"))
    for key in ("all", "sub", "none", "geo", "exp", "soon", "ign"):
        b = page.locator(f"[data-a=lst][data-k={key}]")
        label = b.inner_text().replace("\n", " = ")
        b.click()
        page.wait_for_timeout(600)
        say(f"22 {label} -> posters listed", [page.locator(".pst").count(),
            page.evaluate("[...document.querySelectorAll('.pst')].map(p=>p.innerText.split('\\n')[0])")])
    page.click("[data-a=lst][data-k=geo]")
    page.wait_for_timeout(600)
    say("22 Norway-only pictures greyed", page.evaluate(
        "[...document.querySelectorAll('.pst')].map(p=>[p.className, getComputedStyle(p.querySelector('.ph')||p).filter])"))
    page.screenshot(path=f"{SCREENS}/zz-geo.png")


def test_c23_poster_opens_show_and_back(page):
    page.goto(URL + "/?v=library")
    page.wait_for_selector(".pst")
    page.evaluate("window.scrollTo(0, 420)")
    page.wait_for_timeout(300)
    before = page.evaluate("window.scrollY")
    title = page.evaluate("(() => { const p=[...document.querySelectorAll('.pst')][4]; return p.innerText.split('\\n')[0] })()")
    say("23 scroll before", before)
    say("23 clicking poster", title)
    page.locator(".pst").nth(4).click()
    page.wait_for_selector("#v-show h1")
    page.wait_for_timeout(500)
    say("23 show page heading", page.inner_text("#v-show h1"))
    say("23 hero poster has view-transition-name", page.evaluate(
        "(() => { const b=document.querySelector('#v-show .big'); return b ? b.style.viewTransitionName : null })()"))
    page.click(".back")
    page.wait_for_selector("#posters .pst")
    page.wait_for_timeout(600)
    say("23 scroll after Back", page.evaluate("window.scrollY"))
    say("23 same position", abs(page.evaluate("window.scrollY") - before) < 20)


def test_c25_episode_transcript(page):
    page.goto(URL + "/?v=library")
    page.wait_for_selector(".pst")
    page.fill("#lq", "natt")
    page.wait_for_function("document.querySelectorAll('.pst').length === 1")
    page.click(".pst")
    page.wait_for_selector("#v-show .ep")
    page.locator(".ep.can").nth(2).click()
    page.wait_for_selector(".bx .script")
    say("25 reader opened", page.evaluate(
        "(() => { const b=document.querySelector('.bx'); return [b.querySelector('.ph h2').innerText,"
        " b.querySelectorAll('.script .ln').length, b.querySelector('.script .ln').innerText.replace(/\\n/g,' ')] })()"))
    page.keyboard.press("Escape")
    page.wait_for_function("document.querySelectorAll('.bx').length === 0")
    say("25 Esc closed it", page.locator(".bx").count())
    page.click("[data-a=inshow]")
    page.wait_for_selector("#res>.hit")
    page.wait_for_timeout(500)
    say("25 'Search this show' tools", page.inner_text("#tools").replace("\n", " | "))
    say("25 shows in the results", page.evaluate(
        "[...new Set([...document.querySelectorAll('#res>.hit .meta b')].map(e=>e.innerText))]"))


# --- 34 / 35 ---------------------------------------------------------------


def test_c34_order_in_results(page):
    page.goto(URL + "/?v=options")
    page.wait_for_selector(".ordl")
    names = lambda w: page.evaluate(
        f"[...document.querySelectorAll('.ordl[data-w={w}] li .nm')].map(e=>e.innerText)")
    ids = lambda w: page.evaluate(
        f"[...document.querySelectorAll('.ordl[data-w={w}] li')].map(l=>l.dataset.c)")
    say("34 search order before", names("search"))
    say("34 crawl order before", names("crawl"))
    at = names("search").index("News")
    grip = page.locator('.ordl[data-w=search] li').nth(at).locator(".grip")
    grip.scroll_into_view_if_needed()
    box = grip.bounding_box()
    page.mouse.move(box["x"] + 10, box["y"] + 10)
    page.mouse.down()
    page.mouse.move(box["x"] + 10, box["y"] - 200, steps=8)
    page.mouse.move(box["x"] + 10, box["y"] + 10 - 48 * at, steps=8)
    page.mouse.up()
    page.wait_for_timeout(700)
    say("34 search order after a MOUSE drag", names("search"))
    say("34 crawl order unchanged", names("crawl"))
    page.goto(URL + "/?q=" + Q.replace(" ", "%20"))
    page.wait_for_selector("#res>.hit")
    page.wait_for_timeout(400)
    say("34 results with News first", page.evaluate(
        "[...document.querySelectorAll('#res>.hit')].map(h=>[h.querySelector('.meta b').innerText,h.querySelector('.say').innerText.slice(0,40)])"))
    # arrow keys
    page.goto(URL + "/?v=options")
    page.wait_for_selector(".ordl")
    page.focus('.ordl[data-w=search] li:nth-child(3) .grip')
    page.keyboard.press("ArrowUp")
    page.wait_for_timeout(600)
    say("34 search order after an ARROW-KEY move", names("search"))
    # switch Children off
    children = ids("search")[names("search").index("Children")]
    page.click(f'.ordl[data-w=search] [data-c="{children}"].sw')
    page.wait_for_timeout(600)
    say("34 Children switch now", page.evaluate(
        "c => { const b=document.querySelector(`.ordl[data-w=search] [data-c=\"${c}\"].sw`);"
        " return b ? b.getAttribute('aria-pressed') : null }", children))
    say("34 crawl list Children still on", page.evaluate(
        "c => { const b=document.querySelector(`.ordl[data-w=crawl] [data-c=\"${c}\"].sw`);"
        " return b ? b.getAttribute('aria-pressed') : null }", children))
    page.goto(URL + "/?q=" + Q.replace(" ", "%20"))
    page.wait_for_selector("#res>.hit")
    page.wait_for_timeout(400)
    say("34 results without Children", page.evaluate(
        "[...document.querySelectorAll('#res>.hit')].map(h=>h.querySelector('.meta b').innerText)"))
    say("34 count line", repr(cnt(page)))
    # restore
    page.goto(URL + "/?v=options")
    page.wait_for_selector(".ordl")
    page.click(f'.ordl[data-w=search] [data-c="{children}"].sw')
    page.evaluate("""async () => {
         const want = ['Drama','Humour','Entertainment','Documentary','Lifestyle',
                       'Nature','Culture','Sport','Children','News'];
         const s = await fetch('api/settings', {credentials:'same-origin'}).then(r => r.json());
         const byName = Object.fromEntries(s.cats.search.map(c => [c.t, c.c]));
         const order = want.map(n => byName[n]).filter(Boolean);
         for (const list of ['search', 'crawl'])
           await fetch('api/settings/categories', {method:'PUT', credentials:'same-origin',
             headers:{'Content-Type':'application/json'},
             body: JSON.stringify({list, order})});
       }""")
    page.wait_for_timeout(800)
    page.reload()
    page.wait_for_selector(".ordl")
    say("34 restored search order", names("search"))


def test_c22b_grey_pictures(page):
    page.goto(URL + "/?v=library&lst=geo")
    page.wait_for_selector(".pst")
    page.wait_for_timeout(600)
    say("22b poster images", page.evaluate(
        "[...document.querySelectorAll('.pst')].map(p=>{const i=p.querySelector('.im img,.im svg');"
        " return [p.className, i?i.tagName:null, i?getComputedStyle(i).filter:null, i?getComputedStyle(i).opacity:null]})"))
    say("22b a subtitled poster for contrast", page.evaluate(
        "(async () => null)()") or None)
    page.goto(URL + "/?v=library&lst=sub")
    page.wait_for_selector(".pst")
    page.wait_for_timeout(600)
    say("22b subtitled poster images", page.evaluate(
        "[...document.querySelectorAll('.pst')].slice(0,3).map(p=>{const i=p.querySelector('.im img,.im svg');"
        " return [p.className, i?i.tagName:null, i?getComputedStyle(i).filter:null]})"))


def test_c23b_back_scroll(page):
    page.goto(URL + "/?v=library")
    page.wait_for_selector(".pst")
    page.wait_for_timeout(400)
    say("23b document height / viewport", page.evaluate("[document.documentElement.scrollHeight, innerHeight]"))
    page.evaluate("window.scrollTo(0, 400)")
    page.wait_for_timeout(400)
    before = page.evaluate("window.scrollY")
    say("23b scrollY before", before)
    page.locator(".pst").nth(6).click()
    page.wait_for_selector("#v-show h1")
    page.wait_for_timeout(800)
    say("23b on the show page scrollY", page.evaluate("window.scrollY"))
    page.click(".back")
    page.wait_for_selector("#posters .pst")
    for i in range(6):
        page.wait_for_timeout(400)
        say(f"23b scrollY {0.4*(i+1):.1f}s after Back", page.evaluate("window.scrollY"))
    say("23b browser-Back instead", "---")
    page.evaluate("window.scrollTo(0, 400)")
    page.wait_for_timeout(300)
    page.locator(".pst").nth(6).click()
    page.wait_for_selector("#v-show h1")
    page.wait_for_timeout(600)
    page.go_back()
    page.wait_for_selector("#posters .pst")
    page.wait_for_timeout(1200)
    say("23b scrollY after browser Back", page.evaluate("window.scrollY"))


# --- the mockup itself, as the control ------------------------------------

#: THE approved mockup, mounted read-only by bin/browser-test — not a copy.
#: A copy in the test tree would be the same file in two places (the house
#: forbids exactly that) and would go stale without anything saying so; the
#: whole point of this comparison is that it is against the file the operator
#: approved.
MOCK = "file:///mockups/kvern-mockup.html"


def test_zz_mockup_control(browser):
    from .conftest import make_page
    ctx, m = make_page(browser, "desk")
    try:
        m.goto(MOCK)
        m.wait_for_timeout(900)
        say("M count line", repr(m.inner_text("#tools .cnt")))
        say("M order", m.evaluate(
            "[...document.querySelectorAll('#res>.hit')].map(h=>[h.querySelector('.meta b').innerText,"
            "h.querySelector('.say').innerText.slice(0,46),h.querySelector('.meta .num')?h.querySelector('.meta .num').innerText:''])"))
        say("M fold buttons", m.evaluate("[...document.querySelectorAll('.more6')].map(b=>b.innerText)"))
        # back-to-library scroll
        m.evaluate("(() => { document.querySelector('.top nav [data-v=library]').click() })()")
        m.wait_for_timeout(700)
        say("M library height", m.evaluate("[document.documentElement.scrollHeight, innerHeight]"))
        m.evaluate("window.scrollTo(0, 400)")
        m.wait_for_timeout(400)
        say("M scrollY before", m.evaluate("window.scrollY"))
        m.locator(".pst").nth(6).click()
        m.wait_for_timeout(800)
        say("M on show page scrollY", m.evaluate("window.scrollY"))
        m.click(".back")
        m.wait_for_timeout(1500)
        say("M scrollY after Back", m.evaluate("window.scrollY"))
    finally:
        ctx.close()


def test_c34b_arrow_news_to_top_and_download_switch(page):
    page.goto(URL + "/?v=options")
    page.wait_for_selector(".ordl")
    names = lambda w: page.evaluate(
        f"[...document.querySelectorAll('.ordl[data-w={w}] li .nm')].map(e=>e.innerText)")
    ids = lambda w: page.evaluate(
        f"[...document.querySelectorAll('.ordl[data-w={w}] li')].map(l=>l.dataset.c)")
    say("34b order before", names("search"))
    at = names("search").index("News")
    page.focus(f'.ordl[data-w=search] li:nth-child({at + 1}) .grip')
    for _ in range(at):
        page.keyboard.press("ArrowUp")
        page.wait_for_timeout(120)
    page.wait_for_timeout(800)
    say("34b order after ArrowUp x%d" % at, names("search"))
    page.goto(URL + "/?q=" + Q.replace(" ", "%20"))
    page.wait_for_selector("#res>.hit")
    page.wait_for_timeout(400)
    say("34b first result", page.evaluate(
        "[document.querySelector('#h0 .meta b').innerText, document.querySelector('#h0 .say').innerText]"))
    # Children off in results only
    page.goto(URL + "/?v=options")
    page.wait_for_selector(".ordl")
    children = ids("search")[names("search").index("Children")]
    page.click('.ordl[data-w=search] [data-c="%s"].sw' % children)
    page.wait_for_timeout(700)
    page.reload()
    page.wait_for_selector(".ordl")
    state = lambda w: page.evaluate(
        "c => { const b=document.querySelector(`.ordl[data-w=%s] [data-c=\"${c}\"].sw`);"
        " return b ? b.getAttribute('aria-checked') : 'missing' }" % w, children)
    say("34b Children in 'Order in results'", state("search"))
    say("34b Children in 'Order of download'", state("crawl"))
    page.goto(URL + "/?v=crawler")
    page.wait_for_timeout(900)
    say("34b crawler page Children row", page.evaluate(
        "[...document.querySelectorAll('.cat')].map(c=>[c.dataset.c, c.innerText.replace(/\\n/g,' ')]).filter(x=>/Children|barn/i.test(x[0]+x[1]))"))
    # restore
    page.goto(URL + "/?v=options")
    page.wait_for_selector(".ordl")
    page.click('.ordl[data-w=search] [data-c="%s"].sw' % children)
    page.evaluate("""async () => {
         const want = ['Drama','Humour','Entertainment','Documentary','Lifestyle',
                       'Nature','Culture','Sport','Children','News'];
         const s = await fetch('api/settings', {credentials:'same-origin'}).then(r => r.json());
         const byName = Object.fromEntries(s.cats.search.map(c => [c.t, c.c]));
         const order = want.map(n => byName[n]).filter(Boolean);
         for (const list of ['search', 'crawl'])
           await fetch('api/settings/categories', {method:'PUT', credentials:'same-origin',
             headers:{'Content-Type':'application/json'}, body: JSON.stringify({list, order})});
       }""")
    page.wait_for_timeout(800)
    page.reload()
    page.wait_for_selector(".ordl")
    say("34b restored", [names("search"), state("search")])


def test_c35_settings_survive(page, browser):
    from .conftest import make_page
    page.goto(URL + "/?v=options")
    page.wait_for_selector(".sgm")
    before = page.evaluate(
        "(() => { const o={}; document.querySelectorAll('#v-options [aria-pressed],#v-options [aria-checked]')"
        ".forEach(b=>o[(b.dataset.a||'')+':'+(b.dataset.k||b.dataset.c||'')]="
        "(b.getAttribute('aria-pressed')||b.getAttribute('aria-checked'))); return o })()")
    say("35 settings now", before)
    page.click('[data-a=olead][data-k="6"]')
    page.wait_for_timeout(300)
    page.click('[data-a=osort][data-k=newest]')
    page.wait_for_timeout(300)
    page.click('[data-a=orps][data-k="2"]')
    page.wait_for_timeout(300)
    page.click('[data-a=oreread]')
    page.wait_for_timeout(500)
    changed = page.evaluate(
        "(() => { const o={}; document.querySelectorAll('#v-options [aria-pressed],#v-options [aria-checked]')"
        ".forEach(b=>o[(b.dataset.a||'')+':'+(b.dataset.k||b.dataset.c||'')]="
        "(b.getAttribute('aria-pressed')||b.getAttribute('aria-checked'))); return o })()")
    say("35 changed", {k: v for k, v in changed.items() if before.get(k) != v})
    page.reload()
    page.wait_for_selector(".sgm")
    after = page.evaluate(
        "(() => { const o={}; document.querySelectorAll('#v-options [aria-pressed],#v-options [aria-checked]')"
        ".forEach(b=>o[(b.dataset.a||'')+':'+(b.dataset.k||b.dataset.c||'')]="
        "(b.getAttribute('aria-pressed')||b.getAttribute('aria-checked'))); return o })()")
    say("35 survived a reload", after == changed)
    ctx, other = make_page(browser, "desk")
    try:
        other.goto(URL + "/?v=options")
        other.wait_for_selector(".sgm")
        second = other.evaluate(
            "(() => { const o={}; document.querySelectorAll('#v-options [aria-pressed],#v-options [aria-checked]')"
            ".forEach(b=>o[(b.dataset.a||'')+':'+(b.dataset.k||b.dataset.c||'')]="
            "(b.getAttribute('aria-pressed')||b.getAttribute('aria-checked'))); return o })()")
        say("35 same in a second browser", second == changed)
        say("35 second-browser diff", {k: v for k, v in second.items() if changed.get(k) != v})
    finally:
        ctx.close()
    # put everything back
    page.click('[data-a=olead][data-k="3"]')
    page.wait_for_timeout(250)
    page.click('[data-a=osort][data-k=best]')
    page.wait_for_timeout(250)
    page.click('[data-a=orps][data-k="1"]')
    page.wait_for_timeout(250)
    page.click('[data-a=oreread]')
    page.wait_for_timeout(500)
    page.reload()
    page.wait_for_selector(".sgm")
    restored = page.evaluate(
        "(() => { const o={}; document.querySelectorAll('#v-options [aria-pressed],#v-options [aria-checked]')"
        ".forEach(b=>o[(b.dataset.a||'')+':'+(b.dataset.k||b.dataset.c||'')]="
        "(b.getAttribute('aria-pressed')||b.getAttribute('aria-checked'))); return o })()")
    say("35 back to the start", restored == before)


def test_zz_mockup_gear(browser):
    from .conftest import make_page
    ctx, m = make_page(browser, "desk")
    try:
        m.goto(MOCK)
        m.wait_for_timeout(800)
        m.click(".gear")
        m.wait_for_timeout(700)
        say("M gear on settings", m.evaluate(
            "(() => { const g=document.querySelector('.gear'); const s=getComputedStyle(g);"
            " return {current: g.getAttribute('aria-current'), bg: s.backgroundColor, cls: g.className} })()"))
        say("M show page category line", "---")
        m.evaluate("(() => { document.querySelector('.top nav [data-v=library]').click() })()")
        m.wait_for_timeout(700)
        m.locator(".pst").nth(0).click()
        m.wait_for_timeout(800)
        say("M show page category line", m.inner_text("#v-show .k"))
        say("M library card subtitle", "see 09")
    finally:
        ctx.close()
