"""Behaviour checks for the kvern mockup (72 checks). They say what the UI must do;
the build ports them to the real UI with its own fixture data.

  python3 mockup_checks.py <pass> <url> <screenshot-dir> [chromium-binary]
  passes: funcsearch funcsettings funclibrary desk dark phone mid
"""
import sys
from playwright.sync_api import sync_playwright
mode,U,OUT=sys.argv[1],sys.argv[2],sys.argv[3]; BROWSER=sys.argv[4] if len(sys.argv)>4 else None; part=mode[4:] if mode.startswith("func") else ""; mode="func" if part else mode;
VP={"desk":(1360,860),"dark":(1360,860),"phone":(390,844),"mid":(720,860),"func":(1360,860)}[mode]
fails=[]
def ok(n,c,x=""):
    print(("ok   " if c else "FAIL ")+n,x if not c else ""); 
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=BROWSER); c=b.new_context(viewport={"width":VP[0],"height":VP[1]},color_scheme="dark" if mode=="dark" else "light",has_touch=mode=="phone",device_scale_factor=2 if mode=="phone" else 1)
    g=c.new_page(); g.set_default_timeout(5000); errs=[]; g.on("pageerror",lambda e:errs.append(str(e))); g.on("console",lambda m:errs.append(m.text) if m.type=="error" and "ERR_" not in m.text else None)
    g.goto(U); g.wait_for_timeout(700)
    S=lambda n:g.screenshot(path=f"{OUT}/{mode}-{n}.png")
    nav=lambda v:(g.click(f".dock [data-v={v}]" if mode in("phone","mid") and v!="options" else f".top nav [data-v={v}]" if v!="options" else ".gear"),g.wait_for_timeout(600))
    WIDE="[...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>innerWidth+1&&!e.closest('.tools,.forms,.seg,svg')).slice(0,6).map(e=>e.tagName+'.'+e.className+' '+Math.round(e.getBoundingClientRect().right))"
    over=lambda n:ok(f"no sideways scroll {n}",g.evaluate("document.documentElement.scrollWidth<=innerWidth"),[g.evaluate("document.documentElement.scrollWidth"),g.evaluate(WIDE)])
    T=lambda s:g.inner_text(s)
    if mode!="func":
        S("1search"); over("search")
        if mode in("phone","mid"): g.click(".hit >> nth=1"); g.wait_for_timeout(500); S("2pane"); g.click(".cl"); 
        else: g.click(".more6 >> nth=0"); g.wait_for_timeout(500); S("2fold")
        g.click("#qx"); g.wait_for_timeout(250); S("3start"); over("start")
        nav("library"); S("4library"); over("library")
        g.click(".pst >> nth=1"); g.wait_for_timeout(700); S("5show"); over("show")
        nav("crawler"); S("6crawler"); over("crawler"); g.evaluate("scrollTo(0,9999)"); g.wait_for_timeout(200); S("7runs")
        nav("options"); S("8options"); over("options")
        if mode in("desk","phone"): g.evaluate("scrollTo(0,430)"); g.wait_for_timeout(200); S("9cats")
    else:
        if part=="search":
            ok("opens on hits",g.locator("#res>.hit").count()>5,g.locator("#res>.hit").count())
            ok("first hit exact",g.locator("#h0 mark.f").count()==0 and g.inner_text("#h0 mark")=="gå på trynet")
            ok("count text","shows" in T(".cnt")); print("     ",T(".cnt"))
            order=g.evaluate("[...document.querySelectorAll('#res>.hit')].map(h=>[h.querySelector('.say').innerText,h.querySelector('.meta b').innerText,h.querySelectorAll('mark.f').length])"); [print("     ",o) for o in order]
            g.keyboard.press("ArrowDown"); g.wait_for_timeout(100); ok("arrow selects",g.get_attribute("#h1","aria-selected")=="true"); ok("pane follows",g.inner_text("#pane .sub").strip()==g.inner_text("#h1 .say").strip())
            g.fill("#q",'"gå på trynet"'); g.wait_for_timeout(80); ok("quotes exact only",g.locator("#res mark.f").count()==0 and g.locator("#res>.hit").count()>2)
            g.fill("#q","gå på trynet"); n0=g.locator("#res>.hit").count(); g.click('[data-a=form][data-w=gikk]'); g.wait_for_timeout(80); ok("untick a form","gikk" not in T("#res").lower() )
            g.fill("#q","*fisk*"); g.wait_for_timeout(80); ok("wildcard",any(w in T("#res").lower() for w in("laksefisket","storfisk"))); 
            g.fill("#q","hund -naboen"); g.wait_for_timeout(80); ok("exclude","naboen" not in T("#res").lower())
            g.fill("#q","kanskje | sikkert"); g.wait_for_timeout(80); ok("either","sikkert" in T("#res").lower() and "kanskje" in T("#res").lower())
            g.fill("#q","gå trynet"); g.wait_for_timeout(80); ok("near",g.locator("#res>.hit").count()>4)
            g.fill("#q","hunden"); g.wait_for_timeout(80); g.click("[data-a=fcat]"); S("pop"); g.click(".mi >> nth=0"); g.wait_for_timeout(80); ok("category filter",g.evaluate("[...document.querySelectorAll('.meta b')].every(b=>['Nattskiftet','Siste ferje'].includes(b.innerText))")); g.keyboard.press("Escape"); ok("esc closes",g.is_hidden("#pop"))
            g.click(".chip.on [data-a=unf]"); g.wait_for_timeout(80); ok("chip removed",g.locator(".chip.on").count()==0)
            bx=g.locator(".yrs .bars").bounding_box(); w=bx["width"]/29; y=bx["y"]+30
            g.mouse.move(bx["x"]+w*20.5,y); g.mouse.down(); g.mouse.move(bx["x"]+w*25.5,y,steps=6); g.mouse.up(); g.wait_for_timeout(80); ok("drag years","2018–2023" in T("#tools"),T("#tools")); S("years")
            ok("only those years",g.evaluate("[...document.querySelectorAll('#res>.hit .meta .num')].every(s=>{const y=+s.innerText.slice(-4);return y>=2018&&y<=2023})"))
            g.fill("#q","sauene"); g.wait_for_timeout(80); ok("empty offers way out",g.locator(".nil button").count()>0); S("nil"); g.click(".nil button >> nth=0"); g.wait_for_timeout(80); ok("relax works",g.locator("#res>.hit").count()==1)
            g.fill("#q","kanskje"); g.wait_for_timeout(80); g.locator("#q").blur(); t=g.inner_text("#h0 .meta b"); g.hover("#h0"); g.click("#h0 [data-a=rowm]"); S("menu"); g.click("[data-a=igs]"); g.wait_for_timeout(80); ok("ignore hides",t not in g.evaluate("[...document.querySelectorAll('.meta b')].map(b=>b.innerText)")); g.click("[data-a=undo]"); g.wait_for_timeout(80); ok("undo",g.inner_text("#h0 .meta b")==t)
            g.click("#qs"); ok("star on",g.get_attribute("#qs","aria-pressed")=="true"); g.click("#qx"); g.wait_for_timeout(60); ok("saved listed","kanskje" in T("#start"))
            g.click(".sv .m >> nth=2"); g.wait_for_timeout(80); ok("saved restores filters",g.locator(".chip.on").count()==1 and "Newest" in T("#tools"),T("#tools"))
            g.click("#pane .w >> nth=4"); g.wait_for_timeout(200); ok("word click searches",g.input_value("#q")!="*fisk*",g.input_value("#q"))
        if part=="settings":
            nav("options"); S("opts"); g.click('[data-a=ogroup][data-k=false]'); 
            gr=g.locator('.ordl[data-w=search] li >> nth=9').locator(".grip"); gr.scroll_into_view_if_needed(); r=gr.bounding_box(); g.mouse.move(r["x"]+10,r["y"]+20); g.mouse.down(); g.mouse.move(r["x"]+10,r["y"]-200,steps=8); S("drag"); g.mouse.move(r["x"]+10,r["y"]+20-48*9,steps=8); g.mouse.up(); g.wait_for_timeout(250)
            A=lambda w:g.evaluate(f"[...document.querySelectorAll('.ordl[data-w={w}] li')].map(l=>l.dataset.c)")
            ok("drag puts News first",A("search")[0]=="News",A("search")); ok("lists independent",A("crawl")[0]=="Drama")
            g.focus('.ordl[data-w=crawl] li:nth-child(3) .grip'); g.keyboard.press("ArrowUp"); ok("arrow keys reorder",A("crawl")[1]=="Entertainment",A("crawl"))
            g.click('.ordl[data-w=search] [data-c=Children].sw'); nav("search"); g.fill("#q","gå på trynet"); g.wait_for_timeout(80)
            ok("news exact first",g.inner_text("#h0 .meta b")=="Kveldsrunden"); ok("children hidden","Bittelille" not in T("#res")); ok("flat list",g.locator(".more6").count()==0 and g.locator("#res>.hit").count()>9)
            nav("crawler"); a=T("#cdone"); g.wait_for_timeout(2200); ok("crawl moves",T("#cdone")!=a); g.click("#cpause"); a=T("#cdone"); g.wait_for_timeout(1300); ok("pause stops",T("#cdone")==a and T("#cpause")=="Resume")
            e=T("#eta"); g.focus("#rps"); g.keyboard.press("ArrowRight"); g.keyboard.press("ArrowRight"); ok("speed changes finish",T("#eta")!=e,T("#eta")); print("     ",e,"->",T("#eta"))
            ok("order on crawler",g.evaluate("document.querySelectorAll('.cat')[1].dataset.c")=="Entertainment")
            g.click("[data-k=g][data-a=dim]"); g.wait_for_timeout(250); S("dim"); g.click(".run >> nth=1"); g.wait_for_timeout(400); S("run"); g.click("[data-a=retry]"); g.wait_for_timeout(100); ok("retry","failed" not in T("#runs"))
        if part=="library":
            nav("library"); g.click("[data-a=lst][data-k=geo]"); ok("norway only list",g.locator(".pst").count()==3,g.locator(".pst").count()); g.click(".pst >> nth=0"); g.wait_for_timeout(600); g.click("[data-a=again] >> nth=0"); g.wait_for_timeout(1100); ok("check again","Still" in T(".ep")); S("geo")
            g.click(".back"); g.wait_for_timeout(500); ok("back to library",g.is_visible("#posters")); g.click("[data-a=lst][data-k=all]"); g.fill("#lq","natt"); g.click(".pst"); g.wait_for_timeout(600); g.click(".ep.can >> nth=2"); g.wait_for_timeout(500); ok("reader opens",g.is_visible(".bx .script")); S("reader"); g.keyboard.press("Escape"); ok("esc closes reader",not g.locator(".bx").count()); g.click("[data-a=inshow]"); g.wait_for_timeout(500); ok("search in show",g.is_visible("#res") and "Nattskiftet" in T("#tools"))
    g.wait_for_timeout(50); ok("no script errors",not errs,errs); b.close()
