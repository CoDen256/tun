"""
tests/test_nrk_client.py — the one limiter and the polite client (design K1,
K6; spec "One speed limit covers every request to NRK").

THE RATE IS MEASURED FROM THE OUTSIDE. Every speed assertion below reads the
NRK stand-in's own request log — the timestamps of the requests that actually
arrived — and not the limiter's arithmetic. A limiter that reports the right
interval and makes requests at the wrong one is exactly the shape of defect
this ecosystem keeps producing, and only the log can tell the two apart.

The timings are deliberately coarse (a 5% tolerance, and never more than a
few seconds of wall clock in total) so that a loaded machine cannot make a
correct limiter look broken.
"""

from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from nrk import shapes
from nrk.client import USER_AGENT, FetchError, NrkClient
from nrk.limiter import (
    DEFAULT_RETRY_AFTER,
    MAX_RPS,
    Limiter,
    Stopped,
    retry_after_seconds,
    settings_state,
)
from standin import StandIn

#: How far a measured gap may fall short of the one asked for. Scheduler
#: jitter and the stand-in's own accept loop, not slack in the rule.
TOLERANCE = 0.95


@pytest.fixture
def nrk():
    with StandIn() as server:
        yield server


def client_for(server, rps=4.0, **kw):
    """A client on the stand-in, with a limiter whose speed a test can move
    the way the settings page does."""
    speed = {"rps": rps, "until": None}
    limiter = Limiter(lambda: (speed["rps"], speed["until"]), **kw)
    return NrkClient(server.base_url, limiter=limiter, timeout=5.0), speed, limiter


def gaps(log):
    return [b["t"] - a["t"] for a, b in zip(log, log[1:])]


# --- the speed, measured ---------------------------------------------------


def test_the_measured_rate_is_the_chosen_one(nrk):
    """Eight requests at 4 per second, timed by the server that received
    them."""
    client, _, _ = client_for(nrk, rps=4.0)
    for letter in "abcdefgh":
        client.letter(letter)

    log = nrk.log()
    assert len(log) == 8
    interval = 1 / 4.0
    assert min(gaps(log)) >= interval * TOLERANCE, gaps(log)
    # Seven intervals between eight requests.
    assert log[-1]["t"] - log[0]["t"] >= 7 * interval * TOLERANCE


def test_it_is_never_faster_than_four_a_second_whatever_the_row_says(nrk):
    """Design K6, "never faster than 4". The settings row is a column a
    restore or a careless UPDATE can put anything into, so politeness cannot
    depend on the form that normally writes it."""
    client, _, limiter = client_for(nrk, rps=500.0)
    assert limiter.rate() == MAX_RPS
    for letter in "abcde":
        client.letter(letter)
    assert min(gaps(nrk.log())) >= (1 / MAX_RPS) * TOLERANCE


def test_a_changed_speed_applies_from_the_next_request(nrk):
    """Design K1: the UI writes `settings.rps`, the crawler re-reads it before
    every acquisition, so nothing is restarted (acceptance 29)."""
    client, speed, _ = client_for(nrk, rps=4.0)
    for letter in "abcd":
        client.letter(letter)
    fast = nrk.log()[-1]["t"] - nrk.log()[0]["t"]

    speed["rps"] = 1.0
    for letter in "efg":
        client.letter(letter)

    log = nrk.log()
    slow_gaps = gaps(log)[-2:]
    assert min(slow_gaps) >= 1.0 * TOLERANCE, slow_gaps
    assert fast < 1.0, "four requests at 4 r/s should take under a second"


def test_one_limiter_covers_two_clients(nrk):
    """The crawl and "Check again" are two callers of one speed (spec: "All
    requests, including nightly checks and 'Check again', SHALL together stay
    within the chosen speed")."""
    speed = {"rps": 4.0}
    limiter = Limiter(lambda: (speed["rps"], None))
    crawl = NrkClient(nrk.base_url, limiter=limiter, timeout=5.0)
    check = NrkClient(nrk.base_url, limiter=limiter, timeout=5.0)

    for i, letter in enumerate("abcdef"):
        (crawl if i % 2 == 0 else check).letter(letter)

    log = nrk.log()
    assert len(log) == 6
    assert min(gaps(log)) >= (1 / 4.0) * TOLERANCE, gaps(log)


def test_a_retry_also_passes_the_limiter(nrk):
    """A retry that skipped the limiter would be one request per failure that
    exceeds the operator's speed."""
    nrk.control(action="fail", target="/medium/tv/letters/a/", mode="error", count=1)
    client, _, _ = client_for(nrk, rps=2.0)
    client.letter("a")

    log = nrk.log()
    assert [r["status"] for r in log] == [500, 200]
    assert gaps(log)[0] >= 0.5 * TOLERANCE, gaps(log)


def test_a_stop_event_breaks_out_of_a_wait():
    """SIGTERM must not take 600 s to arrive (scripts/crawler.py)."""
    stop = threading.Event()
    until = datetime.now(timezone.utc) + timedelta(seconds=600)
    limiter = Limiter(lambda: (1.0, until), stop=stop)
    stop.set()
    with pytest.raises(Stopped):
        limiter.acquire()


# --- 429 -------------------------------------------------------------------


def test_a_429_stops_everything_and_then_continues(nrk):
    """Spec: "no request is made for 600 seconds, the crawler page says when
    it continues, and the history gains the row 'NRK asked to slow down'".
    The 600 is shortened to 1 s here; the mechanism is the same value."""
    seen = []
    speed = {"rps": 4.0, "until": None}
    limiter = Limiter(lambda: (speed["rps"], speed["until"]))

    def on_throttle(until, seconds):
        seen.append((until, seconds))
        speed["until"] = until  # what `settings.throttled_until` does

    crawl = NrkClient(nrk.base_url, limiter=limiter, timeout=5.0, on_throttle=on_throttle)
    check = NrkClient(nrk.base_url, limiter=limiter, timeout=5.0)

    nrk.control(action="throttle", count=1, retry_after=1)
    started = time.monotonic()
    crawl.letter("a")  # 429, waits, then succeeds
    # The OTHER client is held by the same throttle, not only the one that
    # was told to slow down.
    check.letter("b")
    elapsed = time.monotonic() - started

    assert len(seen) == 1
    until, seconds = seen[0]
    assert seconds == 1
    assert until > datetime.now(timezone.utc) - timedelta(seconds=5)
    assert elapsed >= 1.0 * TOLERANCE

    log = nrk.log()
    assert [r["status"] for r in log] == [429, 200, 200]
    assert gaps(log)[0] >= 1.0 * TOLERANCE, "the retry did not wait out Retry-After"


def test_a_429_without_retry_after_waits_ten_minutes(nrk):
    """Design K6: "10 minutes if absent". Observed on the limiter rather than
    by waiting for it."""
    seen = []
    limiter = Limiter(lambda: (4.0, None))
    client = NrkClient(
        nrk.base_url, limiter=limiter, timeout=5.0,
        on_throttle=lambda until, seconds: seen.append(seconds),
    )
    # `retry_after=0` makes the stand-in send `Retry-After: 0`, which is a
    # value; the DEFAULT is what a MISSING header gets, so that is checked
    # directly on the parser the client uses.
    assert retry_after_seconds(None) == DEFAULT_RETRY_AFTER == 600
    nrk.control(action="throttle", count=1, retry_after=0)
    client.letter("a")
    assert seen == [0]


def test_retry_after_reads_both_forms_and_refuses_to_read_nonsense():
    assert retry_after_seconds("600") == 600
    assert retry_after_seconds("600.7") == 600
    assert retry_after_seconds("-5") == 0
    assert retry_after_seconds(None) == 600
    assert retry_after_seconds("tomorrow") == 600
    future = datetime.now(timezone.utc) + timedelta(seconds=120)
    from email.utils import format_datetime

    assert 100 <= retry_after_seconds(format_datetime(future)) <= 130


def test_a_throttle_that_never_lifts_eventually_fails_the_programme(nrk):
    """Three full `Retry-After` waits is half an hour at NRK's own 600 s; past
    that, waiting is not going to fix it and the programme should be recorded
    as failed and tried again by the nightly check."""
    speed = {"until": None}
    limiter = Limiter(lambda: (4.0, speed["until"]))
    client = NrkClient(nrk.base_url, limiter=limiter, timeout=5.0)
    nrk.control(action="throttle", count=10, retry_after=0)
    with pytest.raises(FetchError) as exc:
        client.letter("a")
    assert "slow down" in str(exc.value)


# --- the shape of a failure ------------------------------------------------


def test_a_server_error_is_retried_once_and_then_recorded(nrk):
    nrk.control(action="fail", target="/medium/tv/letters/a/", mode="error", count=5)
    client, _, _ = client_for(nrk, rps=4.0)
    with pytest.raises(FetchError) as exc:
        client.letter("a")
    assert "twice" in str(exc.value)
    assert len(nrk.log()) == 2, "exactly one retry"


def test_a_timeout_is_retried_once_and_then_recorded(nrk):
    nrk.control(action="fail", target="/medium/tv/letters/a/", mode="timeout",
                delay=1.0, count=5)
    speed = {"rps": 4.0}
    client = NrkClient(
        nrk.base_url, limiter=Limiter(lambda: (speed["rps"], None)), timeout=0.3
    )
    with pytest.raises(FetchError) as exc:
        client.letter("a")
    assert "timed out twice" == str(exc.value)
    assert len(nrk.log()) == 2


def test_a_shape_error_is_never_retried(nrk):
    """"A `ShapeError` is a fact about the answer, not a transient": asking
    again gets the same sentence, and the run is supposed to stop with a
    history entry rather than pay double for every broken endpoint."""
    nrk.control(action="fail", target="/medium/tv/letters/a/", mode="shape", count=5)
    client, _, _ = client_for(nrk)
    with pytest.raises(shapes.ShapeError):
        client.letter("a")
    assert len(nrk.log()) == 1


def test_a_body_that_is_not_json_is_a_shape_error_and_not_a_retry(nrk):
    nrk.control(action="fail", target="/tv/catalog/series/nattskiftet",
                mode="shape", count=5)
    client, _, _ = client_for(nrk)
    with pytest.raises(shapes.ShapeError):
        client.series("nattskiftet")
    assert len(nrk.log()) == 1


def test_a_404_is_a_fact_and_is_not_retried(nrk):
    client, _, _ = client_for(nrk)
    with pytest.raises(FetchError) as exc:
        client.series("ingenting")
    assert exc.value.status == 404
    assert len(nrk.log()) == 1


# --- being a polite client -------------------------------------------------


class _Recorder(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    seen: list = []

    def do_GET(self):  # noqa: N802
        _Recorder.seen.append(dict(self.headers))
        body = b"{}"
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def test_the_client_name_on_the_wire_is_plain_and_has_no_personal_details():
    """Design K6, checked where it matters: in the header that left the
    process, not in the dictionary it was configured from."""
    _Recorder.seen = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Recorder)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        client = NrkClient(
            f"http://127.0.0.1:{server.server_address[1]}",
            limiter=Limiter(lambda: (4.0, None)),
            timeout=5.0,
        )
        client.session.get(client._url("/anything"), timeout=5)
    finally:
        server.shutdown()
        server.server_close()

    assert _Recorder.seen, "the recorder saw no request"
    agent = _Recorder.seen[0]["User-Agent"]
    assert agent == USER_AGENT == "kvern/1.0"
    for leak in ("@", "http", "operator", "nrk.no", "python-requests"):
        assert leak not in agent.lower()


def test_one_connection():
    """Design K6, "one connection". `pool_connections` counts HOSTS, so
    leaving its default would still allow ten sockets to psapi.nrk.no."""
    client = NrkClient("http://example.invalid", limiter=Limiter(lambda: (1.0, None)))
    for scheme in ("http://", "https://"):
        adapter = client.session.get_adapter(scheme + "example.invalid")
        assert adapter._pool_maxsize == 1
        assert adapter._pool_connections == 1
        assert adapter.max_retries.total == 0, "urllib3 retries would bypass the limiter"


# --- every path, every parser ----------------------------------------------


def test_every_endpoint_is_reached_through_shapes_and_parsed(nrk):
    client, _, _ = client_for(nrk)

    categories = client.categories()
    assert ("drama", "Drama") in categories

    drama = client.category_elements("drama")
    assert any(e.id == "nattskiftet" and e.kind == "series" for e in drama)

    series = client.series("nattskiftet")
    assert series.series_type == "sequential"
    assert series.episodes, "a sequential series carries its episodes"

    news = client.series("kvelden")
    assert news.series_type == "news" and news.seasons and not news.episodes
    episodes = client.season("kvelden", news.seasons[0].id)
    assert episodes and all(isinstance(e, shapes.EpisodeInfo) for e in episodes)

    available = next(e for e in series.episodes if e.availability == "available")
    manifest = client.manifest(available.id)
    assert manifest.playable
    track = shapes.choose_track(manifest.tracks)
    assert track is not None and track.all_speech

    body = client.subtitle(track.url)
    assert body.startswith(b"WEBVTT")

    paths = [r["path"] for r in nrk.log()]
    assert shapes.CATEGORIES in paths
    assert "/tv/catalog/series/nattskiftet" in paths
    assert f"/playback/manifest/program/{available.id}" in paths


def test_the_three_non_ascii_letters_are_percent_encoded(nrk):
    """`shapes.letter_path`: `http.client` raises `UnicodeEncodeError` on
    `æ`, `ø` and `å` before a request is ever sent, so those three buckets of
    the catalogue would simply never exist."""
    client, _, _ = client_for(nrk)
    for letter in ("æ", "ø", "å"):
        client.letter(letter)
    statuses = [r["status"] for r in nrk.log()]
    assert statuses == [200, 200, 200]


def test_a_standalone_title_is_read_from_the_programme_endpoint(nrk):
    client, _, _ = client_for(nrk)
    standalone = next(
        e for e in client.letter("v") if e.kind == "program"
    )
    episode, category_id, category_name, description = client.program(standalone.id)
    assert episode.id == standalone.id
    assert category_id and category_name
    assert isinstance(description, str)


# --- the settings row as the limiter's source ------------------------------


class _FakeSession:
    def __init__(self, row):
        self.row = row

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get(self, model, key):
        return self.row


class _Row:
    rps = 2.0
    throttled_until = None


def test_the_limiter_reads_the_settings_row_every_time():
    row = _Row()
    state = settings_state(session_factory=lambda: _FakeSession(row))
    assert state() == (2.0, None)
    row.rps = 0.5
    assert state() == (0.5, None)


def test_a_database_blip_never_makes_kvern_fast():
    """The one fallback that matters: an unreadable settings row must not be
    read as "no limit"."""
    def broken():
        raise RuntimeError("the database went away")

    state = settings_state(session_factory=broken)
    assert state() == (1.0, None)

    row = _Row()
    row.rps = 3.0
    good = settings_state(session_factory=lambda: _FakeSession(row))
    assert good() == (3.0, None)


def test_the_limiter_clamps_a_nonsense_speed():
    for value, expected in ((0, 0.05), (-4, 0.05), (99, MAX_RPS), ("x", 1.0)):
        limiter = Limiter(lambda value=value: (value, None))
        assert limiter.rate() == expected
