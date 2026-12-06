"""
ipa_dialects.py — the six dialect values of an `/ipa` candidate and the
one mapping table every provider's tags/places go through (design P1, as
amended 2026-12-06 to a flat candidate list).

`/ipa` answers `{provider, candidates: [...]}`; each candidate carries
`dialect`, and the candidates appear in the fixed order below. A dialect
the provider has no data for contributes **no candidate** — there are no
empty groups any more, and dialects are never merged even when two are
identical.

A place (Fredrikstad, Stavanger, Tromsø…) is a `place` field on the
candidate, never a dialect of its own: no source has finer data than these
six.
"""

from __future__ import annotations

DIALECTS: tuple[str, ...] = ("standard", "east", "southwest", "west", "central", "north")

DIALECT_ORDER = {name: index for index, name in enumerate(DIALECTS)}

# NST's own dialect-area prefixes (`e`, `sw`, `w`, `t`, `n`) and the area
# names the importer writes.
NST_AREA_DIALECT = {
    "eastern": "east",
    "southwestern": "southwest",
    "western": "west",
    "central": "central",
    "northern": "north",
}

# kaikki's `sounds[].tags`. A region tag names the dialect; a place tag
# names the dialect AND becomes `place`.
KAIKKI_REGION_TAGS = {
    "standard": "standard",
    "Standard-East-Norwegian": "standard",
    "Standard": "standard",
    "Eastern": "east",
    "Western": "west",
    "Northern": "north",
}

KAIKKI_PLACE_TAGS = {
    "Oslo": "east",
    "Elverum": "east",
    "Fredrikstad": "east",
    "Stavanger": "southwest",
    "Bergen": "west",
    "Trondheim": "central",
    "Malm": "central",
    "Tromsø": "north",
    "Sandnessjøen": "north",
}


def dialect_for_tags(tags) -> tuple[str, str | None]:
    """`(dialect, place)` for a kaikki sound item's tags. An untagged
    candidate is `standard` — `unspecified` does not exist (P1)."""
    dialect, place = "standard", None
    for tag in tags or ():
        if tag in KAIKKI_PLACE_TAGS:
            dialect, place = KAIKKI_PLACE_TAGS[tag], tag
        elif tag in KAIKKI_REGION_TAGS:
            dialect = KAIKKI_REGION_TAGS[tag]
    return dialect, place
