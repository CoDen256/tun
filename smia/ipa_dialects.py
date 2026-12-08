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

# The ONE place -> dialect table in smia (`tts-afterfixes` TA1). It started
# as kaikki's `/ipa` tag map; `/tts` reads the same table rather than keeping
# a second copy of the vocabulary — pygmalion's eight recording towns are all
# already in it, so carrying dialects on `/tts` is a lookup, not new
# linguistics. `KAIKKI_PLACE_TAGS` stays as the name kaikki's adapter uses.
PLACE_DIALECT = {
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

KAIKKI_PLACE_TAGS = PLACE_DIALECT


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


# --- phrase accent (`ipa-afterfixes` PA3) ----------------------------------
#
# No `/ipa` provider holds a multiword Norwegian entry — `nst_lexicon` and
# `nst_dialect` have ZERO wordforms containing a space, and kaikki's only
# multiword entries with `sounds` are loanwords and names (`a cappella`,
# `San Marino`). So every Norwegian phrasal verb is assembled by smia, and
# the phrase accent is smia's own derived rule, not provider data.
#
# The literature describes three real patterns — samansetjingsaksent
# (`ˈgå-ut`), partikkelaksent with a deaccented verb (`gå ˈut`), and double
# stress (`ˈgå ˈut`, when an accented word intervenes or a part is
# contrastive). The choice between the first two is DIALECTAL, and the split
# coincides with the lavtone/høytone division of Norwegian:
#
#   lavtone  — Østlandet + Trøndelag  -> samansetjingsaksent
#   høytone  — Vestlandet, Sørlandet, Nord-Norge -> partikkelaksent
#
# Sources: Tengesdal & Lundquist, "Trykkplasseringa i latinske lånord og
# partikkelverb i tre norske dialektområde" (Novus) — «I austnorsk og
# trøndsk vert verb og partikkel ofte realiserte med hovudtrykk på verbet og
# samansetjingsaksent», «den typiske samansetjingsaksenten, som vert
# realisert med tonelag 2 i austnorske og trøndske partikkelverb», and for
# Trøndelag «trykk på partikkelen er uvanleg» (~80%); Tengesdal, Larsson &
# Lundquist, "Prosodic Variation in Particle Constructions in Three
# Norwegian Dialect Areas" (Maal og Minne 2024); Kristoffersen, "The
# Phonology of Norwegian"; SNL *tonelag* / *trøndersk*.
#
# `north` gets the høytone rule rather than "no toneme": the study's
# Finnmark material lacks the tonelag distinction, but NST's `northern` data
# demonstrably has one (3 341 monosyllabic circumflex rows, PA2), so it is
# Nordland/Troms, not Finnmark.
#
# Double stress is deliberately not modelled: it arises when an ACCENTED
# word stands between verb and particle, which cannot happen here — `/ipa`
# only ever transcribes a headword, where the two are adjacent.

COMPOUND_ACCENT = "compound"   # samansetjingsaksent: the head carries it
PARTICLE_ACCENT = "particle"   # partikkelaksent: the particle carries it

DIALECT_PHRASE_ACCENT: dict[str, str] = {
    "standard": COMPOUND_ACCENT,
    "east": COMPOUND_ACCENT,
    "central": COMPOUND_ACCENT,
    "west": PARTICLE_ACCENT,
    "southwest": PARTICLE_ACCENT,
    "north": PARTICLE_ACCENT,
}
