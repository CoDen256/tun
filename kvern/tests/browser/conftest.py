"""
The browser half of kvern's tests.

RUNS INSIDE A CONTAINER (bin/browser-test), against a kvern that is already
running and already holds the mockup's world. Nothing here imports kvern:
the only thing in the image is Playwright, and the point of these tests is
to look at the page the way a person does — not to reach behind it.

AUTH. The page sits behind the operator gate. A browser cannot be given the
gateway's credential here, so requests carry `Authorization: Bearer
<INTERNAL_TOKEN>` — the other half of `libs/pyservice/auth.py`'s one rule,
and a real credential rather than a hole opened for tests.

It is attached BY ROUTE, to kvern's own origin only, and that is not
fastidiousness: `extra_http_headers` puts the header on every request the
page makes, including the web fonts on `fonts.gstatic.com`, where it turns a
simple cross-origin GET into a preflighted one that Google answers without
`Access-Control-Allow-Headers: authorization`. The fonts then fail to load
and every page reports two console errors — so the suite's own "no script
errors" check fails on a fault the suite created. The gateway attaches a
credential to its origin and nothing else; so does this.
"""

from __future__ import annotations

import os
import pathlib

import pytest
from playwright.sync_api import sync_playwright

URL = os.environ.get("KVERN_URL", "http://127.0.0.1:5059").rstrip("/")
TOKEN = os.environ.get("KVERN_TOKEN", "")
SCREENS = pathlib.Path(__file__).parent / "screens"

#: The four shapes the mockup's own checks use, with the same numbers:
#: `mockups/mockup_checks.py`'s VP table.
VIEWPORTS = {
    "desk": (1360, 860),
    "dark": (1360, 860),
    "mid": (720, 860),
    "phone": (390, 844),
}


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


def make_page(browser, shape="desk"):
    width, height = VIEWPORTS[shape]
    context = browser.new_context(
        viewport={"width": width, "height": height},
        color_scheme="dark" if shape == "dark" else "light",
        has_touch=shape == "phone",
        device_scale_factor=2 if shape == "phone" else 1,
        # The page registers a pass-through service worker so the platform
        # will offer to install it (task 4.8). Its script fetch comes from
        # the worker, not the page, so the credential route below cannot
        # reach it and it 401s — noise this suite would then report as a
        # script error. Blocked here: a worker that caches nothing and
        # intercepts nothing has no behaviour these tests are about.
        service_workers="block",
    )
    if TOKEN:
        def _credential(route, request):
            if request.url.startswith(URL):
                route.continue_(headers={**request.headers, "authorization": f"Bearer {TOKEN}"})
            else:
                route.continue_()

        context.route("**/*", _credential)
    page = context.new_page()
    page.set_default_timeout(8000)
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "console",
        lambda m: errors.append(m.text) if m.type == "error" and "ERR_" not in m.text else None,
    )
    page.errors = errors
    return context, page


@pytest.fixture
def page(browser, request):
    shape = getattr(request, "param", "desk")
    context, page = make_page(browser, shape)
    SCREENS.mkdir(parents=True, exist_ok=True)
    yield page
    # "no script errors" is the mockup's 72nd check, and it belongs to EVERY
    # pass rather than to one of them: a page that threw is not a page that
    # passed, whatever else was asserted.
    assert page.errors == [], f"script errors: {page.errors}"
    context.close()


#: The page has drawn an ANSWER — hits, the "nobody said that" card, or the
#: saved/recent view. Expressed as a predicate rather than a selector list
#: because `#start` is always in the DOM and usually hidden: Playwright's
#: `wait_for_selector` takes the first match in DOM order and then waits for
#: THAT to become visible, so listing it made every search time out on an
#: element that was never going to appear.
SETTLED = """
  !!document.querySelector('#res .hit')
  || !!document.querySelector('.nil')
  || (!document.querySelector('#start').hidden
      && document.querySelector('#start').innerHTML.length > 0)
"""


def open_search(page, query=""):
    suffix = "/?q=" + query.replace(" ", "%20") if query else "/"
    page.goto(URL + suffix)
    page.wait_for_function(SETTLED, timeout=8000)
    page.wait_for_timeout(200)
    return page


def typed(page, query):
    """Type into the box and wait for the answer, rather than sleeping a
    fixed amount: the server is a round trip away and a fixed sleep is how a
    browser test becomes flaky."""
    before = page.evaluate("document.querySelector('#res').innerHTML")
    page.fill("#q", query)
    page.wait_for_function(
        "old => document.querySelector('#res').innerHTML !== old", arg=before, timeout=8000
    )
    page.wait_for_timeout(120)
