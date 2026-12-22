"""
nrk/client.py — the only thing in kvern that talks to NRK.

BEING A POLITE CLIENT (design K6), in one place so that politeness is a
property of the system and not of each caller's memory:

  * every request goes through `nrk/limiter.py`, so crawl, nightly check and
    "Check again" share one speed;
  * ONE connection — a pool of exactly one, so kvern never opens a second
    socket to NRK however many threads exist;
  * a plain client name, `kvern/1.0`, with no personal details in it;
  * 429 stops everything for `Retry-After` (10 minutes if absent) and then
    continues at the same speed;
  * a server error or a timeout is retried ONCE and then becomes a recorded
    failure for that programme, not a dead crawl.

THE BASE URL IS INJECTED, and every path comes from `nrk/shapes.py`. Tests
point the client at `tests/standin`, which builds its answers against those
same shape definitions — so a test cannot pass because the parser and the
server agreed about a field neither has ever seen (shapes.py's docstring).

A SHAPE ERROR IS NEVER RETRIED. `requests` failing is a fact about the
network and may not be true a second later; `ShapeError` is a fact about what
NRK said, and asking again gets the same sentence. Retrying it would double
the cost of every broken endpoint and hide, behind a retry count, the one
event that is supposed to stop a run with a history entry (design, "Risks").

WHY `retryable` IS A FLAG ON THE ERROR AND NOT A DECISION AT THE CALL SITE:
the crawler records a failure reason per programme and the operator reads it
in the history, so "timed out twice" and "NRK answered 500" have to come out
of here already worded. The call sites all do the same thing with them.
"""

from __future__ import annotations

from datetime import timedelta

import requests
from requests.adapters import HTTPAdapter

from nrk import shapes
from nrk.limiter import (
    DEFAULT_RETRY_AFTER,
    Limiter,
    retry_after_seconds,
    utcnow,
)

#: Design K6, "a plain client name, with no personal details". No contact
#: address, no hostname, no operator: NRK's robots.txt blocks AI agents by
#: name (design, "Context") and kvern is a one-request-per-second reader of
#: public catalogue data, so the honest minimum is the name and the version.
USER_AGENT = "kvern/1.0"

#: Per request. NRK's catalogue answers in well under a second; this is the
#: point at which a hung connection becomes a failure worth recording rather
#: than a crawl that has silently stopped.
TIMEOUT_SECONDS = 20.0

#: Design K6: "On a server error or timeout: one retry". Two attempts, total.
ATTEMPTS = 2

#: How many times one request may be told to slow down before it gives up.
#: Each 429 costs a full `Retry-After` wait, so three of them is half an
#: hour — past that, something is wrong that waiting will not fix, and the
#: programme should be recorded as failed and retried by the nightly check.
THROTTLE_ATTEMPTS = 3


class FetchError(RuntimeError):
    """NRK could not be read. Carries the reason the history will print."""

    def __init__(self, reason: str, *, status: int | None = None, url: str | None = None):
        super().__init__(reason)
        self.reason = reason
        self.status = status
        self.url = url


class NrkClient:
    """One per process. `base_url` is the only thing a test changes."""

    def __init__(
        self,
        base_url: str = shapes.PSAPI_BASE,
        *,
        limiter: Limiter | None = None,
        timeout: float = TIMEOUT_SECONDS,
        on_throttle=None,
        session: requests.Session | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        # A limiter is not optional. Defaulting to "no limit" would make a
        # forgotten argument the thing that gets kvern blocked, so the default
        # is the default SPEED, read from the settings row.
        if limiter is None:
            from nrk.limiter import settings_state

            limiter = Limiter(settings_state())
        self.limiter = limiter
        self.timeout = timeout
        #: Called with `(until, retry_after_seconds)` when NRK answers 429.
        #: The crawler writes `settings.throttled_until` and the history row
        #: from it; the limiter has already been told, so a caller that
        #: supplies nothing is still polite, only silent.
        self.on_throttle = on_throttle
        self.session = session or self._make_session()

    @staticmethod
    def _make_session() -> requests.Session:
        s = requests.Session()
        s.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})
        # ONE CONNECTION (design K6). `pool_maxsize=1` is the part that makes
        # it true: `pool_connections` only counts distinct hosts, so leaving
        # the default 10 here would let ten sockets to psapi.nrk.no exist the
        # moment anything is concurrent. `max_retries=0` because retrying is
        # this module's decision and urllib3's would be invisible to the
        # limiter — the one way a retry could skip the speed limit.
        adapter = HTTPAdapter(pool_connections=1, pool_maxsize=1, max_retries=0)
        s.mount("http://", adapter)
        s.mount("https://", adapter)
        return s

    def close(self) -> None:
        self.session.close()

    # -- the catalogue ------------------------------------------------------
    def letter(self, letter: str) -> list[shapes.IndexElement]:
        """One bucket of the A–Z listing. `letter_path` percent-encodes it:
        three of the thirty letters are not ASCII and `http.client` cannot put
        them in a request line at all."""
        return shapes.parse_index_elements(self._json(shapes.letter_path(letter)))

    def categories(self) -> list[tuple[str, str]]:
        return shapes.parse_categories(self._json(shapes.CATEGORIES))

    def category_elements(self, category_id: str) -> list[shapes.IndexElement]:
        return shapes.parse_index_elements(
            self._json(shapes.CATEGORY_ELEMENTS.format(category=_quote(category_id)))
        )

    def series(self, series_id: str) -> shapes.SeriesInfo:
        return shapes.parse_series(self._json(shapes.SERIES.format(series=_quote(series_id))))

    def season(self, series_id: str, season_id: str) -> list[shapes.EpisodeInfo]:
        payload = self._json(
            shapes.SEASON.format(series=_quote(series_id), season=_quote(season_id))
        )
        return shapes.parse_season(payload, season_id=season_id)

    def program(self, program_id: str):
        """A title that is not a series: the episode plus the category and
        description a one-programme show is built from."""
        return shapes.parse_program(self._json(shapes.PROGRAM.format(program=_quote(program_id))))

    def manifest(self, program_id: str) -> shapes.Manifest:
        return shapes.parse_manifest(
            self._json(shapes.MANIFEST.format(program=_quote(program_id)))
        )

    # -- the subtitle file --------------------------------------------------
    def subtitle(self, url: str) -> bytes:
        """The WebVTT file, EXACTLY as served.

        Bytes, not text: `subs/store.py` keeps the original unchanged and
        hashes it, so decoding here would mean the stored file and the hash
        describe something NRK never sent.
        """
        response = self._request(url if "://" in url else self._url(url))
        return response.content

    # -- plumbing -----------------------------------------------------------
    def _url(self, path: str) -> str:
        return f"{self.base_url}{path}"

    def _json(self, path: str):
        url = self._url(path)
        response = self._request(url)
        try:
            return response.json()
        except ValueError:
            # A 200 with a body nothing can read is the failure that looks
            # most like a success on the wire. It is a fact about the answer,
            # so it is a ShapeError and is never retried.
            raise shapes.ShapeError(f"NRK's answer to {path} is not JSON") from None

    def _request(self, url: str) -> requests.Response:
        attempts = 0
        throttles = 0
        while True:
            # EVERY attempt, including both retries and the request after a
            # 429, passes the limiter. A retry that skipped it would be the
            # one request per failure that exceeds the operator's speed.
            self.limiter.acquire()
            try:
                response = self.session.get(url, timeout=self.timeout)
            except requests.Timeout:
                reason = "timed out"
            except requests.RequestException as exc:
                reason = f"could not be reached: {_short(exc)}"
            else:
                status = response.status_code
                if status == 429:
                    throttles += 1
                    self._throttle(response)
                    if throttles >= THROTTLE_ATTEMPTS:
                        raise FetchError(
                            "NRK kept asking to slow down", status=429, url=url
                        )
                    continue
                if status >= 500:
                    reason = f"NRK answered {status}"
                elif status == 404:
                    # Not transient and not a shape problem: NRK says this
                    # does not exist. Recorded as the programme's reason.
                    raise FetchError("not found at NRK", status=404, url=url)
                elif status >= 400:
                    raise FetchError(f"NRK answered {status}", status=status, url=url)
                else:
                    return response

            attempts += 1
            if attempts >= ATTEMPTS:
                # The wording the history prints. "twice" because the retry
                # is part of the contract and an operator reading "timed out"
                # would reasonably ask whether kvern tried again.
                raise FetchError(f"{reason} twice", url=url)

    def _throttle(self, response: requests.Response) -> None:
        seconds = retry_after_seconds(
            response.headers.get("Retry-After"), default=DEFAULT_RETRY_AFTER
        )
        until = utcnow() + timedelta(seconds=seconds)
        # The limiter first: it is what stops the OTHER callers, and it must
        # be true before anything that can fail (a database write) is tried.
        self.limiter.note_throttle(until)
        if self.on_throttle is not None:
            self.on_throttle(until, seconds)


def _quote(value: str) -> str:
    from urllib.parse import quote

    return quote(str(value), safe="")


def _short(exc: BaseException) -> str:
    """One line for the history, not a urllib3 traceback in a table cell."""
    text = str(exc).strip().splitlines()
    return (text[0] if text else exc.__class__.__name__)[:120]
