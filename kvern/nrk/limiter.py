"""
nrk/limiter.py — the ONE speed limit, for every request kvern ever makes.

THE REQUIREMENT, VERBATIM (spec kvern-crawler): "All requests, including
nightly checks and 'Check again', SHALL together stay within the chosen
speed." So this is not a decorator on the crawl loop and not a sleep between
programmes — it is a token reservation that every single call in
`nrk/client.py` passes through, including retries, including the manifest a
"Check again" button asked for while a two-day crawl is running.

THE RATE IS RE-READ BEFORE EVERY ACQUISITION, not cached (design K1/K6). The
UI writes `settings.rps` and the crawler reads it, which is the whole reason
"doubling the speed halves the time left" happens from the next request with
nothing restarted. One SELECT of one row against a pooled connection costs
well under a millisecond; the interval it is deciding is 250 ms at the
fastest setting and 2 s at the default, so reading it every time is free and
caching it would only invent a window in which the operator's choice is not
yet true.

TWO WAITS, NOT ONE, and they compose:

  * the INTERVAL — never faster than the chosen speed, and never faster than
    `MAX_RPS` whatever the settings row says;
  * the THROTTLE — `settings.throttled_until`, written when NRK answers 429.
    It stops everything wholesale, which is what makes "no request is made
    for 600 seconds" true of the check and the recheck as well as the crawl.

A reserved slot is taken under the lock and slept for OUTSIDE it, so N
threads acquire in the order they asked and the aggregate rate is the chosen
one rather than N times it. kvern runs the crawl in a single thread today;
the lock is here because "Check again" is a second caller the moment anyone
moves it off the crawl loop, and a limiter that is only correct for one
thread is a limiter that will be wrong silently.

MEASURED FROM THE OUTSIDE. `tests/test_nrk_client.py` times the stand-in's
own request log rather than this module's arithmetic: a limiter that reports
the right interval and makes requests at the wrong one is exactly the
failure this ecosystem keeps producing.
"""

from __future__ import annotations

import threading
import time
from datetime import datetime, timezone

#: Design K6: "1 request per second by default, one connection, never faster
#: than 4." Enforced here and not only in the settings page's list of speeds,
#: because the settings row is a database column an operator or a restore can
#: put anything into, and politeness must not depend on a form.
MAX_RPS = 4.0

#: A floor, so a nonsense `rps` of 0 or a negative one cannot turn into an
#: infinite interval (a crawl that stops for ever) or a division by zero.
MIN_RPS = 0.05

#: How long a single sleep lasts. A 600 s throttle must not make SIGTERM take
#: 600 s to arrive, so the wait is sliced and the stop event is checked
#: between slices.
SLICE_SECONDS = 0.5

#: What NRK is reported to ask for when it says nothing (design, "NRK facts").
DEFAULT_RETRY_AFTER = 600


class Stopped(RuntimeError):
    """The process is shutting down; no further request will be made.

    Raised out of `acquire()` so a crawler blocked in a 600 s throttle exits
    on SIGTERM at once instead of after the throttle — the container would
    otherwise be SIGKILLed mid-programme, which is the one thing the
    per-programme transaction cannot make nicer.
    """


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def as_utc(value: datetime | None) -> datetime | None:
    """A datetime that can be compared with `utcnow()`.

    Postgres' `timestamptz` always gives an AWARE value back, so in
    production this is the identity. It is here because a database that
    stores no offset gives a NAIVE one, and comparing the two raises
    `TypeError` — which would turn "is the throttle over?" into a crashed
    step rather than an answer. Reading a stored instant as UTC is the only
    reading that can be right: every one of them was written by `utcnow()`.
    """
    if value is None or value.tzinfo is not None:
        return value
    return value.replace(tzinfo=timezone.utc)


class Limiter:
    """One per process. Give it a way to read the wanted speed, and nothing
    else.

    `state()` returns `(rps, throttled_until)`. It is a callable rather than a
    session or a settings row so that this module imports nothing from the
    database layer: the crawler passes `settings_state(...)` below, and the
    tests pass a two-line function that needs no Postgres to measure a rate.
    """

    def __init__(
        self,
        state,
        *,
        max_rps: float = MAX_RPS,
        monotonic=time.monotonic,
        sleep=time.sleep,
        now=utcnow,
        stop: threading.Event | None = None,
    ):
        self._state = state
        self._max_rps = float(max_rps)
        self._monotonic = monotonic
        self._sleep = sleep
        self._now = now
        self._stop = stop
        self._lock = threading.Lock()
        #: The monotonic instant the next request may leave. Reserved under
        #: the lock, waited for outside it.
        self._next_at = 0.0
        #: A throttle this process learned about from a 429 it just received,
        #: before the settings row it wrote has been read back. Belt and
        #: braces: the DB value is the one that survives a restart, this one
        #: is the one that is true in the microsecond after the 429.
        self._throttled_until: datetime | None = None
        #: Purely for the crawler page's own sanity and for tests.
        self.acquired = 0

    # -- what the client calls ---------------------------------------------
    def acquire(self) -> None:
        """Block until this process may make one request to NRK."""
        while True:
            self._check_stop()
            rps, throttled_until = self._wanted()

            pause = self._throttle_seconds(throttled_until)
            if pause > 0:
                # Not a reserved slot: a throttle is "nobody goes", so the
                # interval clock is not advanced by waiting it out.
                self._wait(pause)
                continue

            wait = self._reserve(rps)
            if wait > 0:
                self._wait(wait)
                # A 429 can land on another thread while this one sleeps out
                # its slot. Re-reading is one row; going anyway would be the
                # single request that breaks "no request is made for 600
                # seconds".
                _, throttled_until = self._wanted()
                if self._throttle_seconds(throttled_until) > 0:
                    continue
            self._check_stop()
            with self._lock:
                self.acquired += 1
            return

    def note_throttle(self, until: datetime) -> None:
        """NRK just said 429. Stop this process now, without waiting for the
        settings row to be written and read back."""
        with self._lock:
            if self._throttled_until is None or until > self._throttled_until:
                self._throttled_until = until

    def throttled_until(self) -> datetime | None:
        """The later of what this process knows and what the row says."""
        _, from_db = self._wanted()
        from_db = as_utc(from_db)
        with self._lock:
            mine = self._throttled_until
        if mine is None:
            return from_db
        if from_db is None:
            return mine
        return max(mine, from_db)

    def rate(self) -> float:
        """The speed in force right now, clamped. The crawler page's finish
        time divides by this."""
        rps, _ = self._wanted()
        return rps

    # -- plumbing -----------------------------------------------------------
    def _wanted(self) -> tuple[float, datetime | None]:
        rps, until = self._state()
        try:
            rps = float(rps)
        except (TypeError, ValueError):
            rps = 1.0
        return max(MIN_RPS, min(rps, self._max_rps)), until

    def _throttle_seconds(self, from_db: datetime | None) -> float:
        with self._lock:
            mine = self._throttled_until
            if mine is not None and mine <= self._now():
                self._throttled_until = None
                mine = None
        candidates = [as_utc(u) for u in (mine, from_db) if u is not None]
        if not candidates:
            return 0.0
        return max(0.0, (max(candidates) - self._now()).total_seconds())

    def _reserve(self, rps: float) -> float:
        interval = 1.0 / rps
        with self._lock:
            now = self._monotonic()
            slot = max(now, self._next_at)
            self._next_at = slot + interval
            return slot - now

    def _wait(self, seconds: float) -> None:
        deadline = self._monotonic() + seconds
        while True:
            self._check_stop()
            left = deadline - self._monotonic()
            if left <= 0:
                return
            self._sleep(min(left, SLICE_SECONDS))

    def _check_stop(self) -> None:
        if self._stop is not None and self._stop.is_set():
            raise Stopped("the crawler is shutting down")


def settings_state(session_factory=None, fallback_rps: float = 1.0):
    """The `state` callback the crawler uses: `settings.rps` and
    `settings.throttled_until`, read fresh.

    A DATABASE BLIP MUST NOT MAKE kvern FAST. If the row cannot be read the
    last value this process saw is reused, and the very first read falls back
    to the default 1 r/s — never to "no limit", which is the only answer that
    could get kvern blocked by NRK while nobody was looking.
    """
    last = {"rps": float(fallback_rps), "until": None}

    def state():
        from db.models import Setting

        factory = session_factory
        if factory is None:
            from db.session import get_sessionmaker

            factory = get_sessionmaker()
        try:
            with factory() as session:
                row = session.get(Setting, 1)
                if row is not None:
                    last["rps"] = float(row.rps or fallback_rps)
                    last["until"] = row.throttled_until
        except Exception:  # noqa: BLE001 — see the docstring
            pass
        return last["rps"], last["until"]

    return state


def retry_after_seconds(header: str | None, default: int = DEFAULT_RETRY_AFTER) -> int:
    """`Retry-After`, which is either a number of seconds or an HTTP date.

    Both forms are accepted because NRK is reported to send the first and the
    RFC allows the second; an unreadable value falls back to design K6's "10
    minutes if absent" rather than to zero, which would turn a 429 into a
    tight retry loop against a server that has just asked for quiet.
    """
    if header is None:
        return default
    text = str(header).strip()
    try:
        seconds = int(float(text))
    except ValueError:
        pass
    else:
        return max(0, seconds)
    try:
        from email.utils import parsedate_to_datetime

        when = parsedate_to_datetime(text)
    except (TypeError, ValueError):
        return default
    if when is None:
        return default
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return max(0, int((when - utcnow()).total_seconds()))
