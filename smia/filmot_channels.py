"""
filmot_channels.py — the operator's YouTube channel allowlist
(`link-providers` L2/L3): its storage, the paste parsing that fills it, and
the best-effort name resolution.

filmot searches the whole of YouTube, where Norwegian learner content is a
rounding error, so the operator keeps a list of channels worth searching and
had been pasting it into the URL by hand. This module is what
`filmot_channels` (adapters/manual_link.py) scopes itself to.

**No network call happens on a `/links` lookup.** The channel list is smia's
own stored configuration, read from its own database; the one outbound
request in this module (`resolve_name`) runs when a channel is ADDED and
never again (D8).

## Paste parsing

Whatever the operator already has in the address bar works: a bare `UC…`
id, `youtube.com/channel/<id>`, a filmot search URL whose `channelID`
carries several comma-separated ids, or `youtube.com/@handle`. A handle has
no id in the text at all, so it is resolved through the same fetch that
reads the name — and a handle that cannot be resolved adds nothing, since
there is no id to store.

## Name resolution (D8)

Ten bare `UC…` strings are unreadable, which is the whole argument for
storing a name. YouTube's Data API needs a key the operator does not have,
and oEmbed 404s for channels (measured), but the channel page's `og:title`
works with no key — all ten of the operator's channels resolved first try.

It is a scrape, so it is unreliable by construction: one fetch, at add time,
and a failure leaves the name empty and **never fails the add**.
"""

from __future__ import annotations

import re

import requests

from db.models import FilmotChannel

# NO User-Agent OVERRIDE, AND THAT IS DELIBERATE — it is the opposite of
# what the usual scraping reflex does, so it is measured here rather than
# asserted. From inside the container, against the operator's ten channels:
#
#   no headers (requests' own UA)  -> 1.0-2.2 MB, og:title present, 10/10
#   User-Agent: Mozilla/5.0        -> 34 KB shell, NO og:title,    0/10
#   a full Chrome UA               -> 580 KB,      NO og:title,    0/10
#
# YouTube serves a JS-only shell to a browser-shaped UA and the plain
# server-rendered page to an obvious client. The first build sent
# `Mozilla/5.0` and resolved zero of ten names (acceptance L3.4), with the
# host NOT blocked — which is exactly the failure mode that reads as "the
# scrape does not work here" when it is the header doing it.
_UA: dict[str, str] = {}
# The channel page is 1-2 MB, so this is not a "small request" timeout. It
# does not multiply with the number of channels: `resolve_names` fetches
# them concurrently, so a ten-channel paste costs about one page, not ten.
# And a name that times out anyway is not a failure — the field is editable
# and the add succeeds regardless (D8).
_TIMEOUT = 15

# YouTube channel ids are `UC` + 22 id characters. Matched anywhere in the
# pasted text, which is what makes a filmot search URL's comma-separated
# `channelID=` list work with no URL parsing at all.
_CHANNEL_ID_RE = re.compile(r"UC[A-Za-z0-9_-]{22}")
# The `youtube.com/` prefix is optional so a bare `@handle` works, but the
# `@` must START a token — otherwise an email address anywhere in the
# pasted text would send a pointless fetch to youtube.com/@domain.
_HANDLE_RE = re.compile(r"(?:youtube\.com/|(?<![\w.@+-]))@([A-Za-z0-9._-]+)")
_OG_TITLE_RE = re.compile(
    r'<meta[^>]+property="og:title"[^>]+content="([^"]*)"', re.I
)
_OG_URL_RE = re.compile(r'<meta[^>]+property="og:url"[^>]+content="([^"]*)"', re.I)

ACCEPTED_FORMS = (
    "paste a channel URL (youtube.com/channel/UC… or youtube.com/@handle), "
    "a filmot search URL carrying channelID=, or a bare UC… id"
)


class ParsedPaste(tuple):
    """`(ids, handles)` — every channel id found in the text, in order, and
    every `@handle` that contributed no id of its own."""

    __slots__ = ()

    @property
    def ids(self) -> list[str]:
        return self[0]

    @property
    def handles(self) -> list[str]:
        return self[1]


def parse_paste(raw: str) -> ParsedPaste:
    text = str(raw or "")
    ids: list[str] = []
    for match in _CHANNEL_ID_RE.finditer(text):
        if match.group(0) not in ids:
            ids.append(match.group(0))
    handles: list[str] = []
    if not ids:
        for match in _HANDLE_RE.finditer(text):
            if match.group(1) not in handles:
                handles.append(match.group(1))
    return ParsedPaste((ids, handles))


def _fetch(url: str) -> str | None:
    try:
        resp = requests.get(url, headers=_UA, timeout=_TIMEOUT)
        resp.raise_for_status()
    except requests.RequestException:
        return None
    return resp.text


def resolve_name(channel_id: str) -> str:
    """The channel's display name from its page's `og:title`, or `""`.

    Best effort by contract: every failure path — a blocked host, a timeout,
    a page with no `og:title` — returns the empty string, and the caller
    adds the channel regardless."""
    html = _fetch(f"https://www.youtube.com/channel/{channel_id}")
    if html is None:
        return ""
    match = _OG_TITLE_RE.search(html)
    return _unescape(match.group(1)) if match else ""


def resolve_names(channel_ids: list[str]) -> dict[str, str]:
    """`{id: name}` for several channels at once, each best effort.

    Concurrent on purpose: the operator's normal act is pasting ten ids in
    one go, and ten serial 1-2 MB page fetches would make a single request
    hang long enough for the browser to give up while rows were already
    being committed. Bounded to a handful of workers — this is a scrape of
    someone else's site, not a crawl."""
    if not channel_ids:
        return {}
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=min(5, len(channel_ids))) as pool:
        names = list(pool.map(resolve_name, channel_ids))
    return dict(zip(channel_ids, names))


def resolve_handle(handle: str) -> tuple[str, str]:
    """`(channel_id, name)` for a `@handle`, or `("", "")`.

    The same single fetch reads both: the channel page served for a handle
    carries the canonical `og:url` (which holds the `UC…` id) and the
    `og:title`."""
    html = _fetch(f"https://www.youtube.com/@{handle}")
    if html is None:
        return "", ""
    url_match = _OG_URL_RE.search(html or "")
    id_match = _CHANNEL_ID_RE.search(url_match.group(1)) if url_match else None
    if id_match is None:
        id_match = _CHANNEL_ID_RE.search(html)
    if id_match is None:
        return "", ""
    title = _OG_TITLE_RE.search(html)
    return id_match.group(0), (_unescape(title.group(1)) if title else "")


def _unescape(value: str) -> str:
    import html as html_module

    return html_module.unescape(value or "").strip()


# --- storage ---------------------------------------------------------------


def list_channels(db) -> list[FilmotChannel]:
    return list(
        db.query(FilmotChannel)
        .order_by(FilmotChannel.position, FilmotChannel.channel_id)
        .all()
    )


def as_dict(row: FilmotChannel) -> dict:
    return {
        "id": row.channel_id,
        "name": row.name or "",
        "enabled": bool(row.enabled),
        "position": row.position,
    }


def enabled_ids(db) -> list[str]:
    """The ids `filmot_channels` scopes itself to, in stored order. Reading
    smia's own configuration — NOT a network call, so `/links`'s no-network
    guarantee is intact."""
    return [row.channel_id for row in list_channels(db) if row.enabled]


def _next_position(db) -> int:
    rows = list_channels(db)
    return (max((r.position for r in rows), default=-1)) + 1


def add_channel(db, channel_id: str, name: str = "") -> FilmotChannel | None:
    """A new row, or `None` when the id is already listed. The name is
    stored as given — the caller decides whether to resolve one."""
    if db.get(FilmotChannel, channel_id) is not None:
        return None
    row = FilmotChannel(
        channel_id=channel_id, name=name or "", enabled=True, position=_next_position(db)
    )
    db.add(row)
    db.commit()
    return row
