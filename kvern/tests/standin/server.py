"""
tests/standin/server.py — NRK, as far as kvern can tell.

WHAT THIS IS FOR. Design K16: "The tests run a stand-in for NRK that serves
the mockup's own shows, lines and pictures. The same query must then give the
same screen in both." So this serves `fixture.json` — which is the mockup's own
data, lifted out of it by `extract_fixture.mjs` — in the response shapes of
`nrk/shapes.py`. It is dependency-free `http.server` on purpose: a test process
starts it in a thread, with no container and no network.

EVERY SHAPE BELOW IS A GUESS, AND SO IS NRK'S. No request has been made to NRK
(design.md, "Context"), so these payloads come from the same second-hand
sources as `nrk/shapes.py`: yt-dlp's extractor, `davidtoska/nrk-klient` and an
older Kodi add-on. Task 8.2 — the operator-authorised trial — is what turns
them into facts. Guesses that go beyond what `shapes.py` already records are
marked GUESS in a comment where they are made. Nothing here invents a field
`shapes.py` does not read: if the stand-in and the parser agreed about a shape
neither had ever seen, every test would pass and the crawl would still fail.

THE INITIAL WORLD IS THE ONE BEFORE THE MOCKUP'S SCREEN, not the screen itself.
`loftet` is painted Expired in the mockup, and its transcript is still readable
there, which is only possible if kvern downloaded the file while it could
(spec "An expired programme keeps its subtitles"). A stand-in that started out
expired could never produce that screen. `INITIAL_OVERRIDES` is that one
difference, and `MOCKUP_WORLD` in `__init__.py` is the documented route from
here to there.

WHAT IS NOT MODELLED. Rate limiting as a behaviour (kvern's own limiter is what
is being tested, so the stand-in answers instantly and only ever says 429 when
a test asks it to), NRK's real ids (the mockup's slugs are used, which also
keeps `paths._safe` happy), and anything to do with video.
"""

from __future__ import annotations

import json
import re
import sys
import threading
import time
import unicodedata
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

# `kvern/` on the path, so `python tests/standin/server.py` works from anywhere
# and not only under `PYTHONPATH=. pytest`. The import below is the ONE reason
# this file needs it: the stand-in builds its answers against the same shape
# definitions the client parses them with, never a copy (shapes.py docstring).
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from nrk import shapes  # noqa: E402

FIXTURE_PATH = Path(__file__).with_name("fixture.json")

# --- the stand-in's modelling choices ---------------------------------------
# These are NOT in the fixture: the mockup has no notion of a seriesType, and
# NRK has no notion of the mockup. They live here so one file explains how a
# mockup show becomes an NRK title.

#: Which titles are served as series, and of which kind. `sequential` carries
#: its episodes inside the series response; `standard` and `news` need one
#: request per season (shapes.SeriesInfo.episodes). BOTH code paths have to be
#: exercised by a single crawl of this catalogue, so the split is deliberate:
#: six of the eighteen non-news series are sequential.
#:
#: `news` is for the two titles whose "seasons" are years in the mockup
#: (`kvelden`, `isbanen`) — NRK's own shape for a daily programme. `cupen` also
#: has year-seasons but is `standard`, which proves that the UI's dated labels
#: come from the EPISODES (no `episodeNumber`) and not from the series type.
SERIES_TYPE = {
    "kvelden": "news",
    "isbanen": "news",
    "nattskiftet": "sequential",
    "bjorn": "sequential",
    "havet": "sequential",
    "loftet": "sequential",
    "nordover": "sequential",
    "fjord": "sequential",
}
DEFAULT_SERIES_TYPE = "standard"

#: Titles served as standalone programmes (`/tv/catalog/programs/{id}`) instead
#: of series, so that path is crawled too. `vinteren` is two short films from
#: 1967 and 1968 under one mockup show; the stand-in serves them as two
#: programmes carrying the SAME title, which is how a crawler recovers the
#: mockup's single "Vinteren 1951" row. GUESS: NRK would more likely number the
#: parts in the title. Keeping them identical is what keeps the mockup 1-1,
#: which design K16 makes the priority over realism here.
STANDALONE = ("vinteren",)

#: Titles whose manifest offers a plain "Norsk" track BESIDE the "på all tale"
#: one, so `shapes.choose_track`'s preference is actually exercised. The plain
#: track points at a deliberately different, much shorter file: picking the
#: wrong track has to be visible, not silent.
TWO_TRACK_SHOWS = ("nattskiftet", "kvelden")

#: The one title whose manifest spells the address `url` instead of `webVtt`.
#: `shapes.parse_manifest` accepts `webVtt`, `url` and `src`; if no answer ever
#: used the alternatives, nobody would notice when one of them broke.
URL_KEY_SHOWS = ("bordet",)

#: The title whose availability window arrives as `{"date": "..."}` rather than
#: a bare string. `shapes.parse_datetime` handles both; same reasoning.
WRAPPED_DATE_SHOWS = ("nordlys",)

#: The title served with `status: "hasRights"` instead of `"available"`.
#: GUESS, from the community client's recorded responses — `shapes._availability`
#: maps both, and this is what keeps that mapping honest.
HAS_RIGHTS_SHOWS = ("cupen",)

#: THE WORLD BEFORE THE MOCKUP'S SCREEN (see the module docstring). `loftet-1-2`
#: is the mockup's one expired-but-readable programme; it starts available with
#: subtitles so that kvern can download them, and MOCKUP_WORLD expires it
#: afterwards. `loftet-1-1` has no lines in the mockup, so it was already
#: expired before kvern ever looked, and stays that way.
INITIAL_OVERRIDES = {"loftet-1-2": "sub"}

#: Hand-made WebVTT oddities, so the parser meets markup and entities on real
#: data rather than only in a unit test. Every one of them is LOSSLESS: strip
#: the tags, decode the entities and join the rows with a space, and the line
#: is byte-identical to the mockup's. That is the point — the oddities must
#: exercise the parser without moving the screen.
ODDITIES = {
    "nattskiftet-1-2": {
        # a numeric entity
        "Er du våken?": "Er du v&#229;ken?",
        # two rows
        "Jeg har ikke sovet siden tirsdag.": "Jeg har ikke sovet\nsiden tirsdag.",
        # an <i> tag, and two rows again
        "Du kan ikke fortsette sånn. Før eller siden går du på trynet.": (
            "<i>Du kan ikke fortsette sånn.</i>\nFør eller siden går du på trynet."
        ),
        # a voice span, on the line criterion 5 wants first in the results
        "Da får jeg gå på trynet, da.": "<v Mari>Da får jeg gå på trynet, da.",
        # named entities
        "Hør. Det står noen utenfor.": "H&oslash;r. Det st&aring;r noen utenfor.",
    }
}

#: What `publish` gives a programme that has none. Deliberately free of
#: "trynet": a control call must not move criterion 5's count of 14 by accident.
#: The tests that need matching lines (criterion 15, "2 new") pass their own.
DEFAULT_NEW_LINES = (
    {"ms": 61000, "t": "Dette er en helt ny episode."},
    {"ms": 65500, "t": "Den kom til etter at vi lastet ned resten."},
)

#: NRK's non-playable reasons, per state. `shapes._NON_PLAYABLE` maps all four.
NON_PLAYABLE_REASON = {
    "geo": "geoBlocked",
    "exp": "rightsExpired",
    "soon": "notYetAvailable",
    "gone": "noRights",
}

_NOTE = re.compile(r"^(from|until) (\d{1,2}) ([A-Za-z]{3}) (\d{4})$")
_MONTHS = {m: i + 1 for i, m in enumerate(
    "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
)}


# --- small helpers -----------------------------------------------------------


def category_id(name: str) -> str:
    """`Humour` -> `humour`. GUESS: NRK's own ids are Norwegian slugs
    (`humor`, `underholdning`). The mockup's category NAMES are what the UI
    prints, so they are the source of truth here and the id is derived from
    them — one spelling, not two."""
    return name.lower().replace(" ", "-")


_NORWEGIAN = "æøå"
_ASCII = "abcdefghijklmnopqrstuvwxyz"


def letter_bucket(title: str) -> str | None:
    """Which of `shapes.LETTER_KEYS` a title is listed under, or None.

    First character, lowercased. Æ, Ø and Å have their own buckets and must be
    checked BEFORE any accent folding, which would otherwise turn Å into A.
    A letter outside the Norwegian alphabet (É, Ü, …) falls into its nearest
    bucket, i.e. its base letter. GUESS: that is what an A–Z index has to do
    with a foreign title, but NRK's exact rule is unverified. A title that
    starts with a digit or punctuation is in no letter here, the pessimistic
    reading: NRK has no digit bucket and where it files those is unknown.
    """
    head = title.strip()[:1].lower()
    if head in _NORWEGIAN:
        return head
    if head.isdigit():
        return None
    if head in _ASCII:
        return head
    folded = "".join(
        c for c in unicodedata.normalize("NFD", head) if not unicodedata.combining(c)
    )[:1].lower()
    return folded if folded in _ASCII else None


def iso_duration(minutes: int) -> str:
    """`PT44M0S`, the form `shapes.duration_seconds` was written for."""
    return f"PT{int(minutes)}M0S"


def vtt_timestamp(ms: int) -> str:
    ms = max(0, int(ms))
    s, ms = divmod(ms, 1000)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"


def webvtt(lines, oddities: dict[str, str] | None = None) -> str:
    """Real WebVTT for one programme.

    A numbered cue per line. The end is the next line's start minus 80 ms —
    the gap NRK's own files leave so two cues never overlap — or 2.5 s after
    the start for the last one.
    """
    oddities = oddities or {}
    out = ["WEBVTT", ""]
    for i, line in enumerate(lines):
        start = int(line["ms"])
        if i + 1 < len(lines):
            end = int(lines[i + 1]["ms"]) - 80
            if end <= start:  # only reachable with lines a test supplied
                end = start + 500
        else:
            end = start + 2500
        out.append(str(i + 1))
        out.append(f"{vtt_timestamp(start)} --> {vtt_timestamp(end)}")
        out.append(oddities.get(line["t"], line["t"]))
        out.append("")
    return "\n".join(out)


def _note_window(note: str | None) -> tuple[str | None, str | None]:
    """The mockup prints "until 3 Mar 2027" / "from 9 Jan 2027" under an
    episode. That is an availability window, so the stand-in serves it as one
    and the UI can print the same words from NRK's own answer."""
    if not note:
        return None, None
    m = _NOTE.match(note.strip())
    if not m:
        return None, None
    kind, day, mon, year = m.groups()
    when = date(int(year), _MONTHS[mon], int(day)).isoformat() + "T23:59:00+01:00"
    return (when, None) if kind == "from" else (None, when)


# --- the world ---------------------------------------------------------------


class World:
    """The catalogue the stand-in is currently serving, plus what tests did to
    it. Everything mutable lives here so `reset` is one assignment per field
    and never leaves half the world behind."""

    def __init__(self, fixture: dict):
        self.fixture = fixture
        self._lock = threading.RLock()
        self.started = time.monotonic()
        self.log: list[dict] = []
        self.reset()

    # -- lifecycle
    def reset(self) -> None:
        with self._lock:
            f = self.fixture
            self.cats = [(category_id(n), n) for n in f["cats"]]
            self.shows = {s["id"]: dict(s) for s in f["shows"]}
            self.episodes = {}
            self.order: dict[str, list[str]] = {s: [] for s in self.shows}
            for e in f["episodes"]:
                ep = dict(e)
                ep["lines"] = [dict(l) for l in e["lines"]]
                ep["state"] = INITIAL_OVERRIDES.get(ep["id"], ep["state"])
                ep["title"] = (
                    ep["datedLabel"] if ep["dated"] else f"Episode {ep['episodeNumber']}"
                )
                self.episodes[ep["id"]] = ep
                self.order[ep["show"]].append(ep["id"])
            self.subtitle_text: dict[str, str] = {}  # `replace`, by file name
            self.throttle = 0
            self.retry_after = 600
            self.failures: list[dict] = []
            self.log = []
            self.started = time.monotonic()

    # -- the log
    def record(self, method: str, path: str, status: int) -> None:
        with self._lock:
            self.log.append(
                {
                    "t": round(time.monotonic() - self.started, 6),
                    "method": method,
                    "path": path,
                    "status": status,
                }
            )

    # -- derived views
    def eps_of(self, show_id: str) -> list[dict]:
        return [self.episodes[i] for i in self.order.get(show_id, [])]

    def seasons_of(self, show_id: str) -> list[int]:
        seen = sorted({e["seasonNumber"] for e in self.eps_of(show_id)})
        return seen

    def season_name(self, show_id: str, number: int) -> str:
        """GUESS: NRK's season links are named `sesong-1` for an ordinary
        series and by the bare year for a news series, which is how a
        `/seasons/{name}` address ends up readable. `shapes.parse_series`
        takes the number out of the digits either way."""
        if SERIES_TYPE.get(show_id) == "news":
            return str(number)
        return f"sesong-{number}"

    def season_number(self, show_id: str, name: str) -> int | None:
        digits = re.findall(r"\d+", name)
        return int(digits[0]) if digits else None

    def is_standalone(self, show_id: str) -> bool:
        return show_id in STANDALONE

    def index_elements_for(self, show_id: str) -> list[dict]:
        """One entry per title in a listing — except for a standalone title,
        which is one entry per programme because that is what it is."""
        show = self.shows[show_id]
        if self.is_standalone(show_id):
            return [
                {
                    "id": ep["id"],
                    "title": show["title"],
                    "kind": "program",
                    "geo": ep["state"] == "geo",
                    "rights": ep["state"] in ("sub", "none", "geo"),
                }
                for ep in self.eps_of(show_id)
            ]
        states = [e["state"] for e in self.eps_of(show_id)]
        return [
            {
                "id": show_id,
                "title": show["title"],
                "kind": "series",
                "geo": bool(states) and all(s == "geo" for s in states),
                "rights": any(s in ("sub", "none", "geo") for s in states),
            }
        ]


# --- payload builders --------------------------------------------------------


def images(base: str, art: str) -> list[dict]:
    """NRK offers the same still at several widths; kvern stores the URL only
    and the browser loads it (design, "Where the mockup stands in"). Three
    widths, so `shapes.best_image`'s "widest up to 960" has something to pick
    from."""
    return [
        {"uri": f"{base}/img/{art}.svg?w={w}", "width": w} for w in (320, 640, 960)
    ]


def availability(world: World, ep: dict) -> dict:
    state = ep["state"]
    frm, to = _note_window(ep.get("note"))
    frm = frm or f"{ep['airedOn']}T20:30:00+01:00"
    if state == "exp" and not to:
        # Expired a year after it aired. Nothing reads the exact value; it is
        # here so an expired programme carries a window at all.
        to = (date.fromisoformat(ep["airedOn"]) + timedelta(days=365)).isoformat()
        to += "T23:59:00+01:00"
    status = {
        "exp": "expired",
        "soon": "comingSoon",
        "gone": "notAvailable",
    }.get(state, "available")
    if status == "available" and ep["show"] in HAS_RIGHTS_SHOWS:
        status = "hasRights"
    if ep["show"] in WRAPPED_DATE_SHOWS:
        frm = {"date": frm}
        to = {"date": to} if to else None
    return {"status": status, "onDemand": {"from": frm, "to": to}}


def episode_payload(world: World, base: str, ep: dict) -> dict:
    show = world.shows[ep["show"]]
    item = {
        "prfId": ep["id"],
        "titles": {"title": ep["title"]},
        "seasonNumber": ep["seasonNumber"],
        "firstTransmissionDate": f"{ep['airedOn']}T20:30:00+01:00",
        "productionYear": ep["year"],
        "duration": iso_duration(ep["minutes"]),
        "image": images(base, show["art"]),
        "isGeoBlocked": ep["state"] == "geo",
        "availability": availability(world, ep),
    }
    # A dated programme is one NRK identifies by date, and it says so by
    # leaving the episode number out — `shapes.parse_episode` reads exactly
    # that. The mockup says the same thing with a season above 1900.
    if not ep["dated"]:
        item["episodeNumber"] = ep["episodeNumber"]
    if show["originalTitle"]:
        item["originalTitle"] = show["originalTitle"]
    return item


def series_payload(world: World, base: str, show_id: str) -> dict:
    show = world.shows[show_id]
    kind = SERIES_TYPE.get(show_id, DEFAULT_SERIES_TYPE)
    numbers = world.seasons_of(show_id)
    links = [
        {
            "name": world.season_name(show_id, n),
            "title": (str(n) if kind == "news" else f"Sesong {n}"),
            "href": f"{base}{shapes.SEASON.format(series=show_id, season=world.season_name(show_id, n))}",
        }
        for n in numbers
    ]
    payload = {
        "id": show_id,
        "seriesType": kind,
        "series": {
            "titles": {"title": show["title"], "subtitle": show["description"]},
            "category": {"id": category_id(show["cat"]), "name": show["cat"]},
            "image": images(base, show["art"]),
        },
        "_links": {"seasons": links},
    }
    if show["originalTitle"]:
        payload["series"]["originalTitle"] = show["originalTitle"]
    if kind == "sequential":
        payload["_embedded"] = {
            "seasons": [
                {
                    "name": world.season_name(show_id, n),
                    "_embedded": {
                        "episodes": [
                            episode_payload(world, base, e)
                            for e in world.eps_of(show_id)
                            if e["seasonNumber"] == n
                        ]
                    },
                }
                for n in numbers
            ]
        }
    return payload


def season_payload(world: World, base: str, show_id: str, name: str) -> dict | None:
    number = world.season_number(show_id, name)
    eps = [e for e in world.eps_of(show_id) if e["seasonNumber"] == number]
    if number is None or not eps:
        return None
    items = [episode_payload(world, base, e) for e in eps]
    # News seasons arrive under `instalments`, ordinary ones under `episodes`.
    # GUESS, from the community client; `shapes.parse_season` reads both, and
    # serving only one of them would leave half that parser untested.
    key = "instalments" if SERIES_TYPE.get(show_id) == "news" else "episodes"
    return {
        "name": name,
        "titles": {"title": f"Sesong {number}"},
        "_embedded": {key: items},
    }


def program_payload(world: World, base: str, ep: dict) -> dict:
    show = world.shows[ep["show"]]
    item = episode_payload(world, base, ep)
    item.pop("prfId")
    item["programId"] = ep["id"]
    item["titles"] = {"title": show["title"], "subtitle": show["description"]}
    item["category"] = {"id": category_id(show["cat"]), "name": show["cat"]}
    # A standalone programme reports plain seconds rather than ISO 8601 — the
    # other half of `shapes.duration_seconds`.
    item.pop("duration")
    item["durationInSeconds"] = ep["minutes"] * 60
    # Kept even though a standalone programme has no series: without them
    # `shapes.parse_episode` would call it dated and the UI would print a date
    # where the mockup prints "S1 E1".
    item["episodeNumber"] = ep["episodeNumber"]
    return item


def tracks_payload(world: World, base: str, ep: dict) -> list[dict]:
    show = world.shows[ep["show"]]
    pid = ep["id"]
    key = "url" if ep["show"] in URL_KEY_SHOWS else "webVtt"
    sub = f"{base}/subtitles"

    def track(name: str, label: str, language: str, kind: str) -> dict:
        return {"id": f"{pid}-{kind}", "label": label, "language": language,
                "type": kind, key: f"{sub}/{name}.vtt"}

    if show["tr"]:
        # A foreign title: a plain "Norsk" track that translates the dialogue
        # and NO "på all tale" track. That absence plus a foreign original
        # title is the whole of K9's translated rule, so it has to be
        # reproducible here.
        return [
            track(pid, "Norsk", "nb", "translated"),
            track(f"{pid}.en", "English", "en", "subtitles"),
        ]
    if ep["show"] in TWO_TRACK_SHOWS:
        return [
            track(f"{pid}.plain", "Norsk", "nb", "translated"),
            track(pid, "Norsk – på all tale", "nb", "ttv"),
        ]
    return [track(pid, "Norsk – på all tale", "nb", "ttv")]


def manifest_payload(world: World, base: str, ep: dict) -> dict:
    state = ep["state"]
    if state in NON_PLAYABLE_REASON:
        return {
            "id": ep["id"],
            "playability": "nonPlayable",
            "nonPlayable": {
                "reason": NON_PLAYABLE_REASON[state],
                "endUserMessage": "Ikke tilgjengelig",
            },
        }
    subtitles = tracks_payload(world, base, ep) if state == "sub" else []
    return {
        "id": ep["id"],
        "playability": "playable",
        "playable": {
            "duration": iso_duration(ep["minutes"]),
            "subtitles": subtitles,
        },
    }


# --- the HTTP surface --------------------------------------------------------

_ROUTES = [
    ("GET", re.compile(r"^/_standin/log$"), "log"),
    ("POST", re.compile(r"^/_standin/control$"), "control"),
    ("GET", re.compile(r"^" + shapes.CATEGORIES + r"$"), "categories"),
    ("GET", re.compile(r"^/medium/tv/categories/([^/]+)/indexelements$"), "cat_index"),
    ("GET", re.compile(r"^/medium/tv/letters/([^/]+)/indexelements$"), "letter_index"),
    ("GET", re.compile(r"^/tv/catalog/series/([^/]+)/seasons/([^/]+)$"), "season"),
    ("GET", re.compile(r"^/tv/catalog/series/([^/]+)$"), "series"),
    ("GET", re.compile(r"^/tv/catalog/programs/([^/]+)$"), "program"),
    ("GET", re.compile(r"^/playback/manifest/program/([^/]+)$"), "manifest"),
    ("GET", re.compile(r"^/subtitles/(.+)\.vtt$"), "subtitles"),
    ("GET", re.compile(r"^/img/([^/]+)\.svg$"), "image"),
]

_BAD_SHAPE = {"unexpectedShape": True, "note": "the stand-in was asked to break"}


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "nrk-standin/1.0"

    # -- plumbing
    @property
    def world(self) -> World:
        return self.server.world  # type: ignore[attr-defined]

    def log_message(self, *args):  # noqa: D401 - silence the stderr access log
        """A test's output is the test's; the request log is `/_standin/log`."""

    def base(self) -> str:
        host = self.headers.get("Host") or "%s:%d" % self.server.server_address[:2]
        return f"http://{host}"

    def send_json(self, payload, status: int = 200, headers: dict | None = None) -> None:
        self.send_bytes(
            json.dumps(payload).encode("utf-8"), "application/json", status, headers
        )

    def send_text(self, text: str, content_type: str, status: int = 200) -> None:
        self.send_bytes(text.encode("utf-8"), content_type, status)

    def send_bytes(self, body: bytes, content_type: str, status: int = 200,
                   headers: dict | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (headers or {}).items():
            self.send_header(k, str(v))
        self.end_headers()
        self.wfile.write(body)
        self._status = status

    # -- dispatch
    def do_GET(self):  # noqa: N802
        self._dispatch("GET")

    def do_POST(self):  # noqa: N802
        self._dispatch("POST")

    def _dispatch(self, method: str) -> None:
        path = unquote(urlparse(self.path).path)
        self._status = 200
        for verb, pattern, name in _ROUTES:
            if verb != method:
                continue
            m = pattern.match(path)
            if not m:
                continue
            if name in ("log", "control"):
                # The control surface is the TEST talking, not kvern. It is
                # never logged and never throttled, or "the rate was never
                # exceeded" would be measuring the test harness.
                getattr(self, f"_{name}")()
                return
            try:
                self._guarded(name, m, path, method)
            except (BrokenPipeError, ConnectionResetError):
                pass  # a client that gave up on a `timeout` rule
            return
        self.send_json({"error": "no such endpoint", "path": path}, 404)
        self.world.record(method, path, 404)

    def _guarded(self, name: str, m: re.Match, path: str, method: str) -> None:
        world = self.world
        with world._lock:
            if world.throttle > 0:
                world.throttle -= 1
                retry = world.retry_after
            else:
                retry = None
        if retry is not None:
            # Design K6: "On 429: stop everything for Retry-After". 600 s is
            # what NRK is reported to send.
            self.send_json(
                {"error": "slow down"}, 429, {"Retry-After": retry}
            )
            world.record(method, path, 429)
            return

        rule = self._take_failure(path)
        if rule is not None:
            mode = rule["mode"]
            if mode == "error":
                self.send_json({"error": "internal"}, 500)
                world.record(method, path, 500)
                return
            if mode == "timeout":
                # Recorded before the sleep: the client will have given up and
                # the write below may never land, but the request DID arrive
                # and a test counting requests has to see it.
                world.record(method, path, 504)
                time.sleep(rule.get("delay", 30))
                self.send_json({"error": "too late"}, 504)
                return
            if mode == "empty":
                # An empty subtitle file: the one failure that reads like a
                # success unless it is checked for (spec "Subtitle files that
                # cannot be read").
                self.send_text("WEBVTT\n\n", "text/vtt; charset=utf-8")
                world.record(method, path, 200)
                return
            if mode == "shape":
                # A 200 with a body nothing can read — the failure that looks
                # most like a success on the wire. For a subtitle address that
                # means text that is not WebVTT; everywhere else, JSON that is
                # not the documented shape.
                if path.startswith("/subtitles/"):
                    self.send_text("<html>beklager</html>", "text/html; charset=utf-8")
                else:
                    self.send_json(_BAD_SHAPE)
                world.record(method, path, 200)
                return
            raise ValueError(f"unknown fail mode {mode!r}")

        getattr(self, f"_{name}")(*m.groups())
        world.record(method, path, getattr(self, "_status", 200))

    def _take_failure(self, path: str) -> dict | None:
        world = self.world
        with world._lock:
            for rule in world.failures:
                if rule["target"] not in path:
                    continue
                if rule["count"] is not None:
                    if rule["count"] <= 0:
                        continue
                    rule["count"] -= 1
                return rule
        return None

    # -- endpoints
    def _categories(self) -> None:
        self.send_json(
            [{"id": i, "displayValue": n} for i, n in self.world.cats]
        )

    def _cat_index(self, category: str) -> None:
        world = self.world
        names = {i: n for i, n in world.cats}
        if category not in names:
            self.send_json({"error": "no such category"}, 404)
            return
        base = self.base()
        items = []
        for show_id, show in world.shows.items():
            # THE WHOLE CATALOGUE, whichever category was asked for. That is
            # what NRK does, and what a filter here once hid.
            items.extend(self._index_items(base, show_id, explicit_type=True))
        # A bare array like the letters', which is how the Kodi add-on reads it.
        self.send_json(items)

    def _letter_index(self, letter: str) -> None:
        letter = letter.lower()
        if letter == "0-9":
            self.send_json({"error": "internal"}, 500)  # what NRK does
            return
        if letter not in shapes.LETTER_KEYS:
            self.send_json({"error": "no such letter"}, 404)
            return
        base = self.base()
        items = []
        for show_id, show in self.world.shows.items():
            if letter_bucket(show["title"]) != letter:
                continue
            items.extend(self._index_items(base, show_id, explicit_type=False))
        self.send_json(items)  # a bare array, as recorded from NRK

    def _index_items(self, base: str, show_id: str, explicit_type: bool) -> list[dict]:
        show = self.world.shows[show_id]
        out = []
        for el in self.world.index_elements_for(show_id):
            item = {
                "title": el["title"],
                "image": images(base, show["art"]),
                "isGeoBlocked": el["geo"],
                "hasOndemandRights": el["rights"],
            }
            if explicit_type:
                item["id"] = el["id"]
                item["type"] = el["kind"]
            else:
                # The A–Z listing as recorded from NRK (tests/recorded/).
                item["id"] = el["id"]
                item["type"] = "series" if el["kind"] == "series" else "programme"
                item["image"] = {"webImages": [
                    {"imageUrl": i["uri"], "pixelWidth": i["width"]} for i in item["image"]]}
            out.append(item)
        return out

    def _series(self, show_id: str) -> None:
        world = self.world
        if show_id not in world.shows or world.is_standalone(show_id):
            self.send_json({"error": "no such series"}, 404)
            return
        self.send_json(series_payload(world, self.base(), show_id))

    def _season(self, show_id: str, name: str) -> None:
        world = self.world
        if show_id not in world.shows or world.is_standalone(show_id):
            self.send_json({"error": "no such series"}, 404)
            return
        payload = season_payload(world, self.base(), show_id, name)
        if payload is None:
            self.send_json({"error": "no such season"}, 404)
            return
        self.send_json(payload)

    def _program(self, program_id: str) -> None:
        world = self.world
        ep = world.episodes.get(program_id)
        if ep is None or not world.is_standalone(ep["show"]):
            self.send_json({"error": "no such programme"}, 404)
            return
        self.send_json(program_payload(world, self.base(), ep))

    def _manifest(self, program_id: str) -> None:
        world = self.world
        ep = world.episodes.get(program_id)
        if ep is None:
            self.send_json({"error": "no such programme"}, 404)
            return
        self.send_json(manifest_payload(world, self.base(), ep))

    def _subtitles(self, name: str) -> None:
        world = self.world
        with world._lock:
            text = world.subtitle_text.get(name)
        if text is None:
            pid = name
            variant = ""
            for suffix in (".plain", ".en"):
                if name.endswith(suffix):
                    pid, variant = name[: -len(suffix)], suffix
                    break
            ep = world.episodes.get(pid)
            if ep is None or ep["state"] != "sub":
                self.send_json({"error": "no such subtitle file"}, 404)
                return
            lines = ep["lines"]
            if variant == ".plain":
                # The track that only translates foreign dialogue: two cues,
                # obviously not the transcript. Choosing it instead of "på all
                # tale" must be loud.
                lines = [
                    {"ms": lines[0]["ms"], "t": "Oversatt av NRK."},
                    {"ms": lines[0]["ms"] + 4000, "t": "(på fremmedspråk)"},
                ] if lines else []
            text = webvtt(lines, ODDITIES.get(pid) if variant == "" else None)
        self.send_text(text, "text/vtt; charset=utf-8")

    def _image(self, name: str) -> None:
        svg = self.world.fixture["art"].get(name)
        if svg is None:
            self.send_json({"error": "no such picture"}, 404)
            return
        self.send_text(svg, "image/svg+xml; charset=utf-8")

    # -- control surface
    def _log(self) -> None:
        world = self.world
        with world._lock:
            self.send_json({"requests": list(world.log)})

    def _control(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except ValueError as exc:
            self.send_json({"error": f"bad control body: {exc}"}, 400)
            return
        try:
            self.send_json(apply_control(self.world, body))
        except ValueError as exc:
            self.send_json({"error": str(exc)}, 400)


def apply_control(world: World, body: dict) -> dict:
    """The control surface, as a function, so tests can drive a World without
    HTTP and the handler stays thin."""
    action = body.get("action")
    with world._lock:
        if action == "reset":
            world.reset()
            return {"ok": True, "action": action}

        if action == "throttle":
            world.throttle = int(body.get("count", 1))
            world.retry_after = int(body.get("retry_after", 600))
            return {"ok": True, "action": action, "count": world.throttle,
                    "retry_after": world.retry_after}

        if action == "fail":
            target = body.get("target") or body.get("program") or body.get("path")
            mode = body.get("mode", "error")
            if not target:
                raise ValueError("fail needs a target (a programme id or a path)")
            if mode not in ("error", "timeout", "empty", "shape"):
                raise ValueError(f"unknown fail mode {mode!r}")
            rule = {
                "target": target,
                "mode": mode,
                "count": body["count"] if "count" in body else 1,
                "delay": float(body.get("delay", 30)),
            }
            world.failures.append(rule)
            return {"ok": True, "action": action, "rule": rule}

        if action in ("expire", "block", "publish"):
            return _move(world, action, body)

        if action == "replace":
            pid = body.get("program")
            ep = world.episodes.get(pid)
            if ep is None:
                raise ValueError(f"no such programme {pid!r}")
            name = body.get("file", pid)
            if "text" in body:
                world.subtitle_text[name] = body["text"]
            else:
                lines = body.get("lines")
                if lines is None:
                    raise ValueError("replace needs `lines` or `text`")
                world.subtitle_text[name] = webvtt(lines)
            return {"ok": True, "action": action, "file": name}

        raise ValueError(f"unknown action {action!r}")


def _move(world: World, action: str, body: dict) -> dict:
    """`expire` / `block` / `publish` — the three things the nightly check is
    supposed to notice (spec `kvern-crawler`, acceptance 24 and 32)."""
    pid = body.get("program")
    if not pid:
        raise ValueError(f"{action} needs a programme id")
    ep = world.episodes.get(pid)

    if ep is None:
        if action != "publish":
            raise ValueError(f"no such programme {pid!r}")
        ep = _add_episode(world, pid, body)

    ep["state"] = {"expire": "exp", "block": "geo", "publish": "sub"}[action]
    if action == "publish":
        lines = body.get("lines")
        if lines is None and not ep["lines"]:
            # A programme that was Norway-only has no lines yet; without these
            # "the row becomes subtitled and its lines are searchable"
            # (acceptance 24) could not be observed at all.
            lines = [dict(l) for l in DEFAULT_NEW_LINES]
        if lines is not None:
            ep["lines"] = [dict(l) for l in lines]
        world.subtitle_text.pop(pid, None)
    return {"ok": True, "action": action, "program": pid, "state": ep["state"],
            "lines": len(ep["lines"])}


def _add_episode(world: World, pid: str, body: dict) -> dict:
    """A brand-new episode of an existing show (acceptance 32). It joins the
    show's season, and a season that did not exist appears with it — which is
    the case a crawler is most likely to get wrong."""
    show_id = body.get("show")
    if show_id not in world.shows:
        raise ValueError(f"publish of a new programme needs a known show, got {show_id!r}")
    season = int(body.get("seasonNumber", 1))
    number = body.get("episodeNumber")
    dated = bool(body.get("dated", season > 1900))
    if number is None:
        number = 1 + max(
            (e["episodeNumber"] for e in world.eps_of(show_id)
             if e["seasonNumber"] == season),
            default=0,
        )
    year = int(body.get("year", season if dated else date.today().year))
    aired = body.get("airedOn") or date(
        year, 1 + (number * 7) % 12, 1 + (number * 5) % 28
    ).isoformat()
    month = datetime.fromisoformat(aired).strftime("%b")
    ep = {
        "id": pid,
        "show": show_id,
        "seasonNumber": season,
        "episodeNumber": number,
        "dated": dated,
        "year": year,
        "minutes": int(body.get("minutes", 30)),
        "state": "sub",
        "note": None,
        "airedOn": aired,
        "datedLabel": f"{int(aired[8:10])} {month} {year}",
        "lines": [],
    }
    ep["title"] = ep["datedLabel"] if dated else f"Episode {number}"
    world.episodes[pid] = ep
    # Newest first, as the mockup sorts a show's episodes.
    world.order[show_id].insert(0, pid)
    return ep


# --- running it --------------------------------------------------------------


def load_fixture(path: Path | None = None) -> dict:
    return json.loads((path or FIXTURE_PATH).read_text(encoding="utf-8"))


class _Server(ThreadingHTTPServer):
    daemon_threads = True  # a `timeout` rule must never hold up shutdown
    allow_reuse_address = True

    def __init__(self, address, handler, world: World):
        self.world = world
        super().__init__(address, handler)


def make_server(world: World | None = None, port: int = 0) -> _Server:
    """Bound and ready, but not serving: the caller owns the thread."""
    return _Server(("127.0.0.1", port), _Handler, world or World(load_fixture()))


if __name__ == "__main__":  # a stand-in you can curl, for a human
    import argparse

    ap = argparse.ArgumentParser(description="serve the mockup's catalogue as NRK")
    ap.add_argument("--port", type=int, default=8088)
    args = ap.parse_args()
    srv = make_server(port=args.port)
    print(f"NRK stand-in on http://127.0.0.1:{srv.server_address[1]}")
    srv.serve_forever()
