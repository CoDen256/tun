"""
subs/classify.py — the two rules that read a programme instead of asking NRK
(design K9 and K10).

BOTH RULES READ ONLY STORED DATA. `written_standard` reads the subtitle file
on `kvern_data`, `translation_state` reads the track list stored beside it
plus the titles already in the catalogue. Neither can make a request, which
is the whole point of the spec requirement "Language and translation are
derived and can be re-derived": a rule that turns out wrong against the real
corpus (task 8.2) is corrected by re-running `scripts/reclassify.py` over
files that are already on disk, not by crawling 150,000 programmes again.

THE ASYMMETRY BETWEEN THE TWO ANSWERS AND "I DO NOT KNOW". Only `translated
== "yes"` is hidden from default results (K9), and the language is only ever
a filter and a tag. So the cost of a wrong confident answer is a programme
the operator can never find, while the cost of `None`/`"unknown"` is a
missing tag. These functions therefore refuse to guess: `written_standard`
returns `None` and `translation_state` returns `"unknown"` wherever the
evidence is thin, and the spec scenario "Unknown is not hidden" is satisfied
by construction rather than by a filter remembering to be careful.
"""

from __future__ import annotations

from nrk.shapes import SubtitleTrack, parse_manifest
from subs.vtt import tokens

__all__ = [
    "NYNORSK_MARKERS",
    "BOKMAL_MARKERS",
    "MIN_MARKERS",
    "MARGIN",
    "written_standard",
    "translation_state",
    "tracks_from_raw",
]


# --- K10: Bokmål or Nynorsk ------------------------------------------------

#: The marker words of design K10. Sets, not lists, because the design's own
#: list writes `ikkje` twice and a double weight for one pronoun is not a
#: decision anyone made.
NYNORSK_MARKERS = frozenset(
    {"eg", "ikkje", "ein", "kva", "korleis", "me", "dykk", "nokon", "berre"}
)
BOKMAL_MARKERS = frozenset(
    {"jeg", "ikke", "en", "hva", "hvordan", "vi", "dere", "noen", "bare"}
)

# MEASURED, against the two Norsk Ordbank full-form lists themselves
# (617,139 Bokmål forms, 413,736 Nynorsk forms, 2026-12-22): 14 of these 18
# markers exist in exactly one standard's dictionary, and FOUR exist in both
# — `dykk` (Nynorsk "you", Bokmål "dive!"), `en`, `vi` and `bare` (Nynorsk
# admits all three, `vi` beside `me` and `bare` as a form of `bar`).
#
# That measurement is the whole argument for the two numbers below. A single
# marker decides nothing, because a quarter of them are legal in the other
# standard; but real text is lopsided, because the other three quarters are
# not. A Nynorsk programme carries its `vi`, `bare` and `en` and still runs
# several times as many `ikkje`/`eg`/`ein`, so a margin separates the two
# standards cleanly while leaving genuinely mixed text undecided.
#
#: Below this much evidence in total there is no majority worth taking — a
#: trailer with one `ikke` in it is not a Bokmål ruling. Three is the lowest
#: value that still satisfies the spec scenario "Nynorsk is recognised",
#: whose example text carries exactly `eg`, `ikkje` and `ein`.
MIN_MARKERS = 3

#: The winner must be at least twice the loser, i.e. hold two thirds of the
#: evidence. Anything closer is a text that quotes the other standard, or a
#: text carrying only the four shared markers, and NULL is the honest answer.
MARGIN = 2

# Task 8.2 re-checks both numbers against the trial's 200 real programmes
# before the full crawl, and `scripts/reclassify.py` re-applies whatever they
# become without a single request.


def written_standard(lines: list[str]) -> str | None:
    """`"nn"`, `"nb"`, or `None` when the text does not say (design K10).

    Counts whole words, case-insensitively, using the SAME tokeniser as the
    index — so "marker word" means exactly what "searchable word" means, and
    a hyphen or a full stop cannot hide an `ikkje` from the count while
    leaving it findable.

    `None` is stored as NULL rather than as a coin flip. NRK labels Nynorsk
    subtitles as plain Norwegian, so this file is the only evidence there is;
    when it is thin, saying so is better than putting a wrong "Nynorsk" tag
    on a show and mis-filtering it forever.
    """
    nynorsk = bokmal = 0
    for line in lines:
        for word in tokens(line):
            if word in NYNORSK_MARKERS:
                nynorsk += 1
            elif word in BOKMAL_MARKERS:
                bokmal += 1

    if nynorsk + bokmal < MIN_MARKERS:
        return None
    if nynorsk >= MARGIN * bokmal and nynorsk > bokmal:
        return "nn"
    if bokmal >= MARGIN * nynorsk and bokmal > nynorsk:
        return "nb"
    return None


# --- K9: Norwegian speech, translated, or unknown --------------------------


def translation_state(
    tracks: list[SubtitleTrack], original_title: str | None, title: str
) -> str:
    """`"no"`, `"yes"` or `"unknown"` (design K9).

    The rule, in NRK's terms: a track labelled "Norsk - på all tale" subtitles
    ALL the speech, which only makes sense when the speech is Norwegian, so
    its presence settles the question. A foreign documentary carries only the
    plain "Norsk" track, which translates the dialogue — so the ABSENCE of an
    all-speech track plus a foreign original title is the evidence that the
    programme is translated.

    Absence alone is not enough, which is why the original title has to
    disagree with the Norwegian one. A Norwegian programme whose track list
    is simply missing an all-speech label would otherwise be hidden from
    every default search, and `"yes"` is the only answer that hides anything.

    Titles are compared case- and whitespace-insensitively: "Skam " and
    "Skam" are the same programme, and a stray space is not evidence of a
    translation.
    """
    if any(track.all_speech for track in tracks):
        # K9 reads the label alone. `choose_track` has already preferred a
        # Norwegian track, and NRK does not label a foreign track "all tale".
        return "no"

    original = " ".join((original_title or "").split()).casefold()
    norwegian = " ".join((title or "").split()).casefold()
    if original and original != norwegian:
        return "yes"

    return "unknown"


def tracks_from_raw(raw: object, programme_id: str = "stored") -> list[SubtitleTrack]:
    """The stored track list, back as `SubtitleTrack`s.

    `paths.tracks_path()` holds `Manifest.raw` — the `playable.subtitles`
    array exactly as NRK served it — so that K9 can be re-derived from disk.
    Reading it back goes through `parse_manifest` rather than through a
    second copy of the same field names: one definition of NRK's shape
    (`nrk/shapes.py`), one place that can be wrong, and task 8.2 corrects
    both at once.

    A track list that is missing or non-playable yields no tracks, which
    `translation_state` then resolves on the titles alone.

    `programme_id` is only there to satisfy `parse_manifest`, which insists
    an answer says which programme it describes. The stored file holds the
    `subtitles` array alone, so the caller supplies the id it read the file
    under.
    """
    if isinstance(raw, dict):
        subtitles = raw.get("subtitles")
    elif isinstance(raw, list):
        subtitles = raw
    else:
        subtitles = None
    if not isinstance(subtitles, list):
        return []
    return parse_manifest(
        {
            "id": programme_id,
            "playability": "playable",
            "playable": {"subtitles": subtitles},
        }
    ).tracks
