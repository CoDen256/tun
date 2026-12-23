"""
nrk/shapes.py — what NRK's answers look like, and what kvern makes of them.

ONE DEFINITION, TWO USERS: `nrk/client.py` parses real answers with it, and
`tests/standin/` serves answers built to it. If the two had their own copies,
every test would pass against a stand-in that agrees with the parser about a
shape neither has ever seen.

CORRECTED 2026-12-23. The operator's first trial failed on its first request:
the A–Z listing is a BARE ARRAY, not an object with `indexElements`. Checking
this file against the responses `davidtoska/nrk-klient` recorded from NRK
showed four more wrong guesses (the series body sits under its own type, a
programme's fields under `programInformation`/`moreInformation`, the geo block
under `usageRights`, and a blocked programme's reason in `messageType`). Those
recordings, trimmed, are now `tests/recorded/` and `tests/test_recorded.py`
runs every parser over them. THE CATEGORY LIST
IS A BARE ARRAY TOO (the third trial), of `{id, displayValue}` (the Kodi add-on
`tamland/xbmc-addon-nrk`, which still reads it that way). The second trial, the same day, read all 29 letters and found that "0-9", the
digit bucket guessed here, is not one: NRK answers it with a 500.

PROVENANCE, AND THE LIMIT OF IT. **No request has been made to NRK** while
this was written (design.md, "Context"): robots.txt blocks AI agents by name,
so these shapes come from yt-dlp's NRK extractor, the community client
`davidtoska/nrk-klient` (NRK's own API schema plus recorded responses) and an
older Kodi add-on. Task 8.2 — the operator-authorised trial — exists to check
exactly this file against the real thing. Until then, every parser below
treats an unexpected shape as `ShapeError`, which the crawler records as a
failure for that programme and NEVER as "no subtitles": a wrong guess here
must look like a wrong guess, not like an answer.

THE PRICE OF A MISSING FIELD IS NOT THE SAME EVERYWHERE, and that asymmetry
is deliberate:

  * a missing TITLE is cosmetic -> a default;
  * a missing AVAILABILITY is the difference between "Norway only" and "we
    never asked" -> ShapeError;
  * an unknown nonPlayable REASON is an unknown state -> mapped to `failed`
    with the reason recorded, never to `none`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime

# --- endpoints -------------------------------------------------------------
# Hosts are not baked into the paths: tests point the client at the stand-in
# by base URL alone, and there is no second spelling of a path anywhere.
PSAPI_BASE = "https://psapi.nrk.no"
LETTERS = "/medium/tv/letters/{letter}/indexelements"
CATEGORIES = "/medium/tv/categories"
CATEGORY_ELEMENTS = "/medium/tv/categories/{category}/indexelements"
SERIES = "/tv/catalog/series/{series}"
SEASON = "/tv/catalog/series/{series}/seasons/{season}"
PROGRAM = "/tv/catalog/programs/{program}"
MANIFEST = "/playback/manifest/program/{program}"

#: NRK's A–Z listing. 29 Norwegian letters, one request each; 29
#: requests for the whole catalogue (design, "NRK facts").
#:
#: THREE OF THESE ARE NOT ASCII, and an HTTP request line cannot carry them:
#: `http.client` raises `UnicodeEncodeError` on `æ`, `ø` and `å` before the
#: request is ever sent. So the client percent-encodes every letter through
#: `letter_path()` below rather than formatting the template itself — three
#: of the catalogue's 29 requests would otherwise die on the first crawl,
#: and the titles in those buckets would simply never exist.
#:
#: THERE IS NO DIGIT BUCKET. "0-9" was a guess, and NRK answers it with a 500
#: (the operator's second trial, 2026-12-23). Where NRK files a title such as
#: "71 grader nord" is not known; the category listings may still name it.
LETTER_KEYS = list("abcdefghijklmnopqrstuvwxyz") + ["æ", "ø", "å"]

#: The one thing the operator confirmed live: this opens the player at the
#: given second (design.md).
WATCH_URL = "https://tv.nrk.no/se?v={program}&t={t}"
SERIES_URL = "https://tv.nrk.no/serie/{series}"


class ShapeError(ValueError):
    """NRK answered something this file does not describe.

    Raised instead of guessing, so the run stops with a history entry rather
    than storing nonsense (design, "Risks"). Everything already downloaded
    keeps working.
    """


# --- what the crawler gets back -------------------------------------------


@dataclass
class IndexElement:
    """One entry of a letter or category listing."""

    id: str
    title: str
    kind: str  # "series" | "program"
    image_url: str | None = None
    geo_blocked: bool = False
    has_ondemand_rights: bool = True


@dataclass
class SeasonRef:
    id: str
    title: str | None
    number: int | None
    sort_index: int


@dataclass
class SeriesInfo:
    id: str
    title: str
    series_type: str  # "sequential" | "standard" | "news"
    category_id: str | None
    category_name: str | None
    description: str = ""
    image_url: str | None = None
    original_title: str | None = None
    seasons: list[SeasonRef] = field(default_factory=list)
    #: Only `sequential` series carry their episodes in the series response;
    #: the other two need one request per season (design, "NRK facts"). An
    #: empty list here with seasons present therefore means "go and ask",
    #: never "this season is empty".
    episodes: list["EpisodeInfo"] = field(default_factory=list)


@dataclass
class EpisodeInfo:
    id: str
    title: str
    season_id: str | None = None
    season_number: int | None = None
    episode_number: int | None = None
    #: True when NRK identifies this one by date — every news programme. The
    #: UI prints "21 Dec 2024" instead of "S2 E4" off exactly this.
    dated: bool = False
    aired_on: date | None = None
    year: int | None = None
    duration_seconds: int | None = None
    original_title: str | None = None
    image_url: str | None = None
    geo_blocked: bool = False
    #: One of AVAILABILITY. Recognised here from the catalogue alone, so a
    #: Norway-only or expired episode costs no further request (design K5).
    availability: str = "available"
    available_from: datetime | None = None
    available_to: datetime | None = None


AVAILABILITY = ("available", "geo", "expired", "upcoming", "none")


@dataclass
class SubtitleTrack:
    url: str
    label: str
    language: str | None
    kind: str | None
    #: NRK's label for a track that carries ALL speech, as opposed to one
    #: that only translates foreign dialogue. K9's whole rule hangs on it.
    all_speech: bool = False


@dataclass
class Manifest:
    program_id: str
    playable: bool
    tracks: list[SubtitleTrack] = field(default_factory=list)
    duration_seconds: int | None = None
    #: `geoBlocked` / `rightsExpired` / `notYetAvailable` / … mapped into
    #: AVAILABILITY, or None when playable.
    reason: str | None = None
    #: The raw `playable.subtitles` / `nonPlayable` as served, stored beside
    #: the subtitle file so K9's rule can be re-derived without asking NRK
    #: again (design K2).
    raw: dict | None = None


# --- parsing ---------------------------------------------------------------

_ISO_DURATION = re.compile(r"^P(?:(\d+)D)?T(?:(\d+)H)?(?:(\d+)M)?(?:([\d.]+)S)?$")

#: NRK labels Nynorsk subtitles as plain Norwegian (design, "NRK facts"), so
#: the label can say which TRACK to take but never which written standard the
#: text is in. K10 settles that by reading the file.
_ALL_SPEECH = ("all tale", "alt tale", "all speech")


def _dig(obj, *path, default=None):
    for key in path:
        if not isinstance(obj, dict):
            return default
        obj = obj.get(key)
        if obj is None:
            return default
    return obj


def _require(value, what: str):
    if value is None:
        raise ShapeError(f"NRK's answer has no {what}")
    return value


def _int(value, what: str) -> int | None:
    """An integer, or a ShapeError — never a bare `ValueError`.

    `ShapeError` is a `ValueError`, and the crawler catches
    `(FetchError, ShapeError)`. A plain `int("ukjent")` therefore escaped to
    the loop's backstop, which logs and sleeps ten seconds; `_next_unit` then
    returned the same show again, for ever, with no history row and no
    progress. Found by review, reproduced with `productionYear: "ukjent"`.
    """
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ShapeError(f"{what} is not a number: {value!r}") from None


def duration_seconds(value) -> int | None:
    """`PT44M12S`, or a plain number of seconds, or nothing."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    m = _ISO_DURATION.match(str(value).strip())
    if not m:
        return None
    days, hours, minutes, seconds = (float(x) if x else 0.0 for x in m.groups())
    return int(days * 86400 + hours * 3600 + minutes * 60 + seconds)


def parse_datetime(value) -> datetime | None:
    if not value:
        return None
    if isinstance(value, dict):  # NRK wraps some dates as {"date": "...."}
        value = value.get("date")
    if not value:
        return None
    text = str(value).replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


#: The widest picture worth putting in a poster frame. NRK offers up to
#: 2000 px; the library draws them at about 300 CSS px, so anything past this
#: is bytes the operator's phone pays for and cannot see.
MAX_IMAGE_WIDTH = 960


def best_image(images) -> str | None:
    """The widest picture NRK offers, up to `MAX_IMAGE_WIDTH`.

    kvern stores the URL and nothing else — the browser loads the picture
    from NRK's own image host (design, "Where the mockup stands in"). A
    missing picture is not an error; it leaves a plain tile.

    TWO PASSES, NOT ONE, and a review found out why: seeding `best` with the
    first entry whatever its width made `[{2000}, {960}]` answer 2000, since
    `960 > 2000` is false. NRK's image arrays are not promised to be sorted,
    so the preference has to be expressed rather than assumed.
    """
    if isinstance(images, dict):  # the A–Z listing's own form
        images = images.get("webImages")
    if not isinstance(images, list):
        return None
    candidates = []
    for item in images:
        if not isinstance(item, dict):
            continue
        uri = item.get("url") or item.get("imageUrl") or item.get("uri")
        if not uri:
            continue
        try:
            width = int(item.get("width") or item.get("pixelWidth") or 0)
        except (TypeError, ValueError):
            width = 0
        candidates.append((width, uri))
    if not candidates:
        return None
    if all(width == 0 for width, _ in candidates) and len(candidates) > 1:
        # NRK offers several pictures and none of them says how wide it is:
        # that is a shape change, and quietly taking the first would both
        # bypass the cap above and re-introduce the bug the two passes below
        # exist to prevent. The caller treats a missing picture as a plain
        # tile, which is the right answer here too — but it is SAID.
        raise ShapeError("NRK offered several pictures and none carries a width")
    fits = [c for c in candidates if c[0] <= MAX_IMAGE_WIDTH]
    if fits:
        return max(fits, key=lambda c: c[0])[1]
    # Everything is oversized: take the NARROWEST of them rather than none.
    return min(candidates, key=lambda c: c[0])[1]


def _keys(payload) -> str:
    """What an unreadable answer DID contain, so its history row is enough to
    fix the parser from."""
    if isinstance(payload, dict):
        return "it has " + (", ".join(list(payload)[:8]) or "no fields")
    return f"it is a {type(payload).__name__}"


def _href_tail(node) -> str | None:
    """The last path segment of `_links.self`, where NRK names things that
    carry no id of their own."""
    href = _dig(node, "_links", "self", "href")
    return str(href).split("?")[0].rstrip("/").rsplit("/", 1)[-1] or None if href else None


def parse_index_elements(payload) -> list[IndexElement]:
    # The letters answer is the array itself (recorded). The two wrapped forms
    # are kept for the category listings, which nobody has recorded.
    items = payload if isinstance(payload, list) else _dig(payload, "indexElements")
    if items is None:
        items = _dig(payload, "_embedded", "indexElements")
    if not isinstance(items, list):
        raise ShapeError(f"title listing is not an array: {_keys(payload)}")
    out = []
    for item in items:
        if not isinstance(item, dict):
            raise ShapeError("index element is not an object")
        ident = item.get("id") or item.get("seriesId") or item.get("programId")
        if not ident:
            raise ShapeError("index element has no id")
        kind = item.get("type") or ("series" if item.get("seriesId") else "program")
        if kind == "programme":
            kind = "program"
        if kind not in ("series", "program"):
            raise ShapeError(f"unknown index element type {kind!r}")
        out.append(
            IndexElement(
                id=str(ident),
                title=str(item.get("title") or ident),
                kind=kind,
                image_url=best_image(item.get("image")),
                geo_blocked=bool(item.get("isGeoBlocked", False)),
                has_ondemand_rights=bool(item.get("hasOndemandRights", True)),
            )
        )
    return out


def parse_categories(payload) -> list[tuple[str, str]]:
    items = payload if isinstance(payload, list) else _dig(payload, "categories")
    if not isinstance(items, list):
        raise ShapeError(f"category listing has no categories array: {_keys(payload)}")
    out = []
    for item in items:
        ident = _dig(item, "id")
        if not ident:
            raise ShapeError(f"category has no id: {_keys(item)}")
        name = _dig(item, "displayValue") or _dig(item, "title") or _dig(item, "name")
        out.append((str(ident), str(name or ident)))
    return out


def _geo_blocked(item: dict) -> bool:
    return bool(
        _dig(item, "usageRights", "geoBlock", "isGeoBlocked", default=False)
        or item.get("isGeoBlocked", False)
    )


def _availability(item: dict) -> tuple[str, datetime | None, datetime | None]:
    """The one field whose absence is fatal (see the module docstring)."""
    av = item.get("availability")
    if not isinstance(av, dict):
        raise ShapeError("episode has no availability")
    status = str(av.get("status") or "")
    on_demand = av.get("onDemand") if isinstance(av.get("onDemand"), dict) else {}
    rights = item.get("usageRights") if isinstance(item.get("usageRights"), dict) else {}
    frm = parse_datetime(on_demand.get("from") or rights.get("from"))
    to = parse_datetime(on_demand.get("to") or rights.get("to"))
    mapped = {
        "available": "available",
        "expired": "expired",
        # Still playable, and leaving soon.
        "expires": "available",
        "coming": "upcoming",
        "comingSoon": "upcoming",
        "notAvailableOnline": "none",
        "notAvailable": "none",
        "hasRights": "available",
    }.get(status)
    if mapped is None:
        raise ShapeError(f"unknown availability status {status!r}")
    # EXPIRED BEATS GEO-BLOCKED, deliberately. A programme that is both is
    # gone for everyone, and calling it "Norway only" would put it on the
    # monthly recheck list for ever (K13) asking NRK about something that is
    # never coming back.
    if mapped == "available" and _geo_blocked(item):
        return "geo", frm, to
    return mapped, frm, to


def parse_episode(item: dict, season_id: str | None = None) -> EpisodeInfo:
    if not isinstance(item, dict):
        raise ShapeError("episode is not an object")
    ident = item.get("prfId") or item.get("id") or item.get("programId")
    if not ident:
        raise ShapeError("episode has no programme id")
    status, frm, to = _availability(item)
    aired = parse_datetime(item.get("firstTransmissionDate") or item.get("releaseDateOnDemand"))
    number = item.get("episodeNumber")
    if number is None:
        number = item.get("sequenceNumber")
    episode_number = _int(number, "episode number")
    season_number = _int(item.get("seasonNumber"), "seasonNumber")
    if season_number is None and str(season_id or "").isdigit():
        season_number = int(season_id)  # NRK names seasons "1", "2008", "201912"
    dated = episode_number is None and aired is not None
    year = aired.year if aired else _int(item.get("productionYear"), "productionYear")
    return EpisodeInfo(
        id=str(ident),
        title=str(_dig(item, "titles", "title") or item.get("title") or ident),
        season_id=season_id,
        season_number=season_number,
        episode_number=episode_number,
        dated=dated,
        aired_on=aired.date() if aired else None,
        year=year or None,
        duration_seconds=duration_seconds(item.get("durationInSeconds") or item.get("duration")),
        original_title=item.get("originalTitle") or None,
        image_url=best_image(item.get("image")),
        geo_blocked=_geo_blocked(item),
        availability=status,
        available_from=frm,
        available_to=to,
    )


def parse_series(payload: dict) -> SeriesInfo:
    if not isinstance(payload, dict):
        raise ShapeError("series answer is not an object")
    series_type = payload.get("seriesType")
    if series_type not in ("sequential", "standard", "news"):
        raise ShapeError(f"unknown seriesType {series_type!r}")
    # The body sits under its own type. ITS `id` IS A HASH, not the id every
    # other endpoint takes; that one is `urlFriendlySeriesId`.
    body = payload
    for key in (series_type, "series"):
        if isinstance(payload.get(key), dict):
            body = payload[key]
            break
    ident = _require(body.get("urlFriendlySeriesId") or payload.get("id"), "series id")

    seasons: list[SeasonRef] = []
    links = _dig(payload, "_links", "seasons")
    if links is None:
        # `SeriesInfo.episodes` is documented as "empty WITH seasons present
        # means go and ask". With neither, `_read_series` would mark the show
        # fully read, with zero episodes, and never ask again — a whole show
        # silently absent from kvern. A `sequential` series carries its
        # episodes inline and may legitimately have no season links.
        if series_type == "sequential":
            links = []
        else:
            raise ShapeError(f"a {series_type} series has no season links")
    if not isinstance(links, list):
        raise ShapeError("series _links.seasons is not an array")
    for i, link in enumerate(links):
        name = _dig(link, "name")
        if not name:
            raise ShapeError("season link has no name")
        title = _dig(link, "title")
        number = None
        digits = re.findall(r"\d+", str(name))
        if digits:
            number = _int(digits[0], "season number")
        seasons.append(SeasonRef(id=str(name), title=title, number=number, sort_index=i))

    episodes: list[EpisodeInfo] = []
    if series_type == "sequential":
        # The whole point of `sequential` is that the episodes are HERE. If
        # they are not where this expects them, saying so beats reporting a
        # series with no episodes at all.
        embedded = _dig(payload, "_embedded", "seasons")
        if not isinstance(embedded, list):
            raise ShapeError("a sequential series has no _embedded.seasons array")
        for season in embedded:
            sid = str(_dig(season, "name") or _href_tail(season) or _dig(season, "id") or "")
            found = _dig(season, "_embedded", "episodes")
            if found is None:
                found = _dig(season, "_embedded", "instalments")
            if not isinstance(found, list):
                raise ShapeError("a sequential season has no episodes array")
            for ep in found:
                episodes.append(parse_episode(ep, season_id=sid or None))

    return SeriesInfo(
        id=str(ident),
        title=str(_dig(body, "titles", "title") or body.get("title") or ident),
        series_type=series_type,
        category_id=(_dig(body, "category", "id") or None),
        category_name=(_dig(body, "category", "name") or None),
        description=str(_dig(body, "titles", "subtitle") or body.get("description") or ""),
        image_url=best_image(body.get("image") or body.get("backdropImage")),
        original_title=body.get("originalTitle") or None,
        seasons=seasons,
        episodes=episodes,
    )


def parse_season(payload: dict, season_id: str | None = None) -> list[EpisodeInfo]:
    if not isinstance(payload, dict):
        raise ShapeError("season answer is not an object")
    items = _dig(payload, "_embedded", "episodes")
    if items is None:
        items = _dig(payload, "_embedded", "instalments")
    if not isinstance(items, list):
        raise ShapeError("season answer has no episodes array")
    sid = season_id or str(_dig(payload, "name") or _dig(payload, "id") or "") or None
    return [parse_episode(item, season_id=sid) for item in items]


def parse_program(payload: dict) -> tuple[EpisodeInfo, str | None, str | None, str]:
    """A title that is not a series. Returns the programme plus the category
    and the description a one-programme show is built from."""
    if not isinstance(payload, dict):
        raise ShapeError("programme answer is not an object")
    ident = (payload.get("programId") or payload.get("prfId") or payload.get("id")
             or _href_tail(payload))
    if not ident:
        raise ShapeError(f"programme has no id: {_keys(payload)}")
    # Two halves, flattened into the shape an episode has. `payload` may still
    # be flat already, which is what the stand-in serves.
    item = dict(payload)
    for half in ("moreInformation", "programInformation"):
        if isinstance(payload.get(half), dict):
            item.update(payload[half])
    if isinstance(item.get("duration"), dict):
        item["duration"] = item["duration"].get("seconds")
    payload = item
    item.setdefault("prfId", ident)
    episode = parse_episode(item)
    return (
        episode,
        _dig(payload, "category", "id") or None,
        _dig(payload, "category", "name") or _dig(payload, "category", "displayValue") or None,
        str(_dig(payload, "titles", "subtitle") or payload.get("description") or ""),
    )


_NON_PLAYABLE = {
    "geoblocked": "geo",
    "georestricted": "geo",
    "rightsexpired": "expired",
    "expired": "expired",
    "notyetavailable": "upcoming",
    "comingsoon": "upcoming",
    "norights": "none",
    "notavailable": "none",
    # NRK's own vocabulary: `reason` is only ever "blocked", and `messageType`
    # says why.
    "programisgeoblocked": "geo",
    "programrightshasexpired": "expired",
    "programrightshasnotstarted": "upcoming",
    # Exists, but the video is not ready. `upcoming` is what keeps the nightly
    # check asking; "no subtitles" would be a guess stored as a fact.
    "programisnottranscoded": "upcoming",
    "programisinlivebuffer": "upcoming",
    "programunavailable": "none",
}


def parse_manifest(payload: dict) -> Manifest:
    if not isinstance(payload, dict):
        raise ShapeError("manifest is not an object")
    program_id = str(payload.get("id") or payload.get("programId") or "")
    playability = payload.get("playability")
    if playability not in ("playable", "nonPlayable"):
        raise ShapeError(f"unknown playability {playability!r}")

    if not program_id:
        # Symmetry with `_availability`: an answer that cannot say WHICH
        # programme it describes is not an answer kvern can store against one.
        raise ShapeError("manifest has no programme id")

    if playability == "nonPlayable":
        mapped = None
        reason = ""
        for key in ("messageType", "reason"):
            said = str(_dig(payload, "nonPlayable", key) or "")
            reason = reason or said
            mapped = mapped or _NON_PLAYABLE.get(
                said.replace("-", "").replace("_", "").lower())
        if mapped is None:
            # An unknown block is an unknown state. Mapping it to "no
            # subtitles" would record a guess as a fact and stop kvern ever
            # asking again.
            raise ShapeError(f"unknown nonPlayable reason {reason!r}")
        return Manifest(
            program_id=program_id,
            playable=False,
            reason=mapped,
            raw={"nonPlayable": payload.get("nonPlayable")},
        )

    playable = payload.get("playable")
    if not isinstance(playable, dict):
        # THE ONE THAT GOT AWAY. `_dig` returns its default on any non-dict
        # step, so an absent `playable`, a `playable: null`, or subtitles
        # moved one level deeper all resolved to "no tracks" — which
        # `crawl/states.py` stores as the FACT "no subtitles", with no
        # history entry and no retry, and which a resume re-derives from the
        # stored empty track list without ever asking NRK again. A review
        # proved it end to end: nesting the subtitles one level deeper in the
        # stand-in turned 20 subtitled programmes into 25 "no subtitles" and
        # the crawl reported zero failures.
        #
        # The branch above, for `nonPlayable`, was always strict. This one
        # now is too.
        raise ShapeError("a playable manifest has no playable object")

    subtitles = playable.get("subtitles")
    if subtitles is None:
        # AN ABSENT LIST IS AMBIGUOUS, and this is the only place in the file
        # where that is true. "This programme has no subtitles" is a real and
        # common answer — 7 of 17 in the design's own sample — and NRK says
        # it by leaving the list out. A subtitle list that MOVED looks
        # identical from here, and a review proved what that costs: nesting
        # it one level deeper turned 20 subtitled programmes into 25 "no
        # subtitles", with zero failures in the history.
        #
        # So the two are told apart by the one thing that distinguishes them:
        # whether the payload mentions subtitles ANYWHERE ELSE. Nothing is
        # guessed — if the word is in the answer but not where this reads it,
        # that is a shape change and it is said.
        stray = _find_subtitle_key(payload, skip=id(subtitles))
        if stray:
            raise ShapeError(
                f"a playable manifest has no playable.subtitles, but does have {stray} "
                "— NRK's shape has changed and nothing was stored"
            )
        subtitles = []
    if not isinstance(subtitles, list):
        raise ShapeError("playable.subtitles is not an array")
    tracks = []
    for item in subtitles:
        url = _dig(item, "webVtt") or _dig(item, "url") or _dig(item, "src")
        if not url:
            raise ShapeError("subtitle track has no WebVTT address")
        label = str(_dig(item, "label") or "")
        tracks.append(
            SubtitleTrack(
                url=str(url),
                label=label,
                language=(_dig(item, "language") or None),
                kind=(_dig(item, "type") or None),
                all_speech=any(marker in label.lower() for marker in _ALL_SPEECH),
            )
        )
    return Manifest(
        program_id=program_id,
        playable=True,
        tracks=tracks,
        duration_seconds=duration_seconds(playable.get("duration")),
        raw={"subtitles": subtitles},
    )


#: Any key NRK might plausibly keep a subtitle list under. Used ONLY to tell
#: "no subtitles" apart from "the subtitles moved" — never to read one.
_SUBTITLE_KEYS = ("subtitles", "subtitletracks", "subtitlelist", "captions", "texttracks")


def _find_subtitle_key(node, path: str = "", depth: int = 0, skip=None) -> str | None:
    """Where, if anywhere, this answer mentions subtitles. Bounded depth: the
    point is to notice a field one or two levels from where it was, not to
    search an arbitrary document."""
    if depth > 4:
        return None
    if isinstance(node, dict):
        for key, value in node.items():
            here = f"{path}.{key}" if path else key
            if key.lower() in _SUBTITLE_KEYS and here != "playable.subtitles":
                return here
            found = _find_subtitle_key(value, here, depth + 1)
            if found:
                return found
    elif isinstance(node, list):
        for item in node[:8]:
            found = _find_subtitle_key(item, f"{path}[]", depth + 1)
            if found:
                return found
    return None


def choose_track(tracks: list[SubtitleTrack]) -> SubtitleTrack | None:
    """Which track to download (design K9).

    "If several Norwegian tracks exist, the 'all speech' one is used." A
    foreign documentary carries only the plain track, which is precisely the
    signal K9 reads to call it translated — so preferring `all_speech` here
    is what makes the classification downstream possible at all.
    """
    if not tracks:
        return None
    norwegian = [t for t in tracks if _is_norwegian(t)]
    pool = norwegian or tracks
    for track in pool:
        if track.all_speech:
            return track
    return pool[0]


def _is_norwegian(track: SubtitleTrack) -> bool:
    language = (track.language or "").lower()
    if language in ("nb", "nn", "no", "nor"):
        return True
    return "norsk" in (track.label or "").lower()


def letter_path(letter: str) -> str:
    """The letters endpoint with the letter percent-encoded. See LETTER_KEYS."""
    from urllib.parse import quote

    return LETTERS.format(letter=quote(letter, safe=""))


def watch_url(program_id: str, seconds: int) -> str:
    """`https://tv.nrk.no/se?v=MUHU09005017&t=1t20m4s` — hours `t`, minutes
    `m`, seconds `s`, confirmed live by the operator. Never before the start."""
    seconds = max(0, int(seconds))
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    stamp = f"{hours}t" if hours else ""
    stamp += f"{minutes}m" if minutes else ""
    stamp += f"{secs}s"
    return WATCH_URL.format(program=program_id, t=stamp)
