"""
tests/standin — NRK, for tests.

    from standin import StandIn, MOCKUP_WORLD

    with StandIn() as nrk:
        crawl(base_url=nrk.base_url)
        nrk.control(action="expire", program="loftet-1-2")

`server.py` explains what is served and why; this file is the handle on it.
`extract_fixture.mjs` explains where the data comes from.
"""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

from .server import (  # noqa: F401  (re-exported on purpose)
    FIXTURE_PATH,
    INITIAL_OVERRIDES,
    SERIES_TYPE,
    STANDALONE,
    World,
    letter_bucket,
    load_fixture,
    make_server,
    webvtt,
)

__all__ = [
    "StandIn",
    "MOCKUP_WORLD",
    "FIXTURE_PATH",
    "INITIAL_OVERRIDES",
    "SERIES_TYPE",
    "STANDALONE",
    "World",
    "letter_bucket",
    "load_fixture",
    "make_server",
    "webvtt",
]


#: THE ROUTE FROM A FRESH kvern TO THE MOCKUP'S SCREEN.
#:
#: Design K16 says the UI tests and the acceptance run must share one
#: definition of "the mockup's own shows and lines". This is it. The stand-in's
#: initial world is deliberately NOT the mockup's screen: `loftet` starts out
#: available with subtitles, because the mockup paints it Expired *with a
#: readable transcript*, and kvern can only have that transcript if it
#: downloaded the file while it could (spec "An expired programme keeps its
#: subtitles"). A stand-in that began expired could never reach that screen.
#:
#: Each step is one of:
#:   {"do": "crawl"}    run kvern's full crawl against `StandIn.base_url`
#:   {"do": "control"}  a stand-in control call — pass it to `StandIn.step`
#:   {"do": "check"}    run kvern's nightly check (or "Check again" on the
#:                      named programme); this is when kvern notices the change
#:   {"do": "ignore"}   an operator ignore, applied through kvern's own API
#:
#: Only "control" steps belong to the stand-in; `StandIn.step` runs those and
#: refuses the rest, so a caller cannot silently skip a kvern-side step.
#:
#: Why this order. `syng` is ignored LAST because the mockup lists it under
#: Ignored in the library *with its episodes* — ignoring it before the crawl
#: would leave kvern with nothing to list (spec "Ignored shows are not
#: fetched"). `loftet-1-2` is expired after the crawl and before the check, so
#: the check is what records the expiry, exactly as a nightly check would.
#:
#: After these four steps, `gå på trynet` gives 14 lines in 10 shows with
#: "Da får jeg gå på trynet, da." first — the mockup's own first screen.
MOCKUP_WORLD = (
    {"do": "crawl", "why": "the catalogue, every season, every manifest, every file"},
    {"do": "control", "action": "expire", "program": "loftet-1-2",
     "why": "the mockup's one expired-but-readable programme"},
    {"do": "check", "programme": "loftet-1-2",
     "why": "kvern notices the expiry and keeps the subtitles it already has"},
    {"do": "ignore", "show": "syng",
     "why": "the mockup's one ignored show; it stays visible under Ignored"},
)


class StandIn:
    """The stand-in, running on a free loopback port in this process.

    A thread rather than a container: section 2.1 of the tasks says the
    stand-in's own tests must run without the stack, and every later section
    runs against it in-process too.
    """

    def __init__(self, fixture: dict | Path | None = None, timeout: float = 10.0):
        if isinstance(fixture, (str, Path)):
            fixture = load_fixture(Path(fixture))
        self._fixture = fixture
        self._timeout = timeout
        self._server = None
        self._thread: threading.Thread | None = None

    # -- lifecycle
    def __enter__(self) -> "StandIn":
        return self.start()

    def __exit__(self, *exc) -> None:
        self.stop()

    def start(self) -> "StandIn":
        world = World(self._fixture if self._fixture is not None else load_fixture())
        self._server = make_server(world)
        self._thread = threading.Thread(
            target=self._server.serve_forever, name="nrk-standin", daemon=True
        )
        self._thread.start()
        return self

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None

    # -- what a test needs
    @property
    def base_url(self) -> str:
        if self._server is None:
            raise RuntimeError("the stand-in is not running")
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}"

    @property
    def world(self) -> World:
        if self._server is None:
            raise RuntimeError("the stand-in is not running")
        return self._server.world

    @property
    def fixture(self) -> dict:
        return self.world.fixture

    def control(self, **kw) -> dict:
        """`throttle`, `fail`, `expire`, `block`, `publish`, `replace`,
        `reset` — see `apply_control` in server.py."""
        return self._post("/_standin/control", kw)

    def log(self) -> list[dict]:
        """Every request kvern made, with its path, status and a monotonic
        timestamp in seconds since the stand-in started. Control calls are not
        in it: they are the test talking, not kvern."""
        return self._get("/_standin/log")["requests"]

    def reset(self) -> dict:
        """Back to the fixture's initial state, log included."""
        return self.control(action="reset")

    def url(self, path: str) -> str:
        return f"{self.base_url}{path}"

    def step(self, step: dict) -> dict:
        """Run one MOCKUP_WORLD step. Only the stand-in's own steps can be run
        here; a `crawl`, `check` or `ignore` step is kvern's and is refused
        rather than quietly skipped."""
        if step.get("do") != "control":
            raise ValueError(
                f"MOCKUP_WORLD step {step.get('do')!r} is kvern's to run, not the "
                "stand-in's: " + step.get("why", "")
            )
        return self.control(**{k: v for k, v in step.items() if k not in ("do", "why")})

    # -- plumbing
    def _post(self, path: str, body: dict) -> dict:
        req = urllib.request.Request(
            self.url(path),
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as exc:  # the stand-in says why
            raise ValueError(json.loads(exc.read()).get("error", str(exc))) from None

    def _get(self, path: str) -> dict:
        with urllib.request.urlopen(self.url(path), timeout=self._timeout) as r:
            return json.loads(r.read())
