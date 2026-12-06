"""The consonant-length derivation (design P5.5) and its agreement with
kaikki's phonemic forms (task 6.4).

NOFABET marks vowel length but never consonant length, while Norwegian's
"short vowel + long consonant" is exactly what `tømmer` /"tœmːər/ is. The
rule recovers it, and this file is the ceiling the design asked for.

The two lexica do not share a symbol inventory (`ɑ`/`a`, `ɪ`/`i`, `v`/`ʋ`,
`ɡ`/`g`, `ə`/`e`, retroflex `ɳ` vs `rn`), so the comparison folds them
first — the measurement is about LENGTH, not about transcription style.
"""

from __future__ import annotations

import unicodedata

import pytest
from sqlalchemy import text

from adapters._nofabet_conversion import convert_nofabet_with_length, long_consonant_indices
from db.session import session_scope
from ipa_notation import normalise, unstress

VOWELS = set("aeiouyæøåɑɪʊəɛœʉʏɔ")

_FOLD = {
    "ɑ": "a", "ɪ": "i", "ʊ": "u", "ʋ": "v", "ɡ": "g", "ɾ": "r", "ə": "e",
    "ɛ": "e", "ʃ": "s", "ʂ": "s", "ɖ": "d", "ʈ": "t", "ɭ": "l", "ɳ": "n",
}


def _fold(ipa: str) -> str:
    text_ = unicodedata.normalize("NFD", unstress(ipa))
    text_ = "".join(c for c in text_ if not unicodedata.combining(c))
    return "".join(_FOLD.get(c, c) for c in text_)


def _marks(ipa: str):
    """`(segments, {index of a segment followed by ː})`."""
    base, length = [], set()
    for char in ipa:
        if char == "ː":
            if base:
                length.add(len(base) - 1)
        else:
            base.append(char)
    return "".join(base), length


@pytest.mark.parametrize(
    "wordform,nofabet,expected",
    [
        # short stressed vowel + one consonant + vowel
        ("tømmer", "T OEH2 M AX0 R", '"tœ.mːər'),
        # ... + word end
        ("mann", "M AH1 N", "'mɑnː"),
        ("full", "F UH1 L", "'fʉlː"),
        # a long vowel is never followed by a long consonant
        ("hus", "H UU1 S", "'hʉːs"),
        # compound seam: the spelling doubles the consonant
        ("grillpølse", "G R IH1 L P OEH0 L S AX0", "'grɪlː.pœl.sə"),
        # the prefix guard (`sam-` + vowel) — the one wrong over-mark
        # pattern found while measuring
        ("samarbeid", "S AH1 M AA0 R B AEJ0 D", "'sɑ.mɑːr.bæ͡ɪd"),
    ],
)
def test_the_rule(wordform, nofabet, expected):
    assert convert_nofabet_with_length(nofabet, wordform) == expected


def test_a_retroflex_segment_is_never_lengthened():
    assert long_consonant_indices("B AH1 RT AX0", "bart") == set()


def test_an_unstressed_syllable_is_never_lengthened():
    assert long_consonant_indices("B AH0 M AX0", "bam") == set()


def _single_transcription(rows):
    out: dict[str, set[str]] = {}
    for word, ipa in rows:
        out.setdefault(word, set()).add(ipa)
    return {word: next(iter(v)) for word, v in out.items() if len(v) == 1}


def test_agreement_with_kaikkis_phonemic_forms():
    """Over the words both lexica hold with exactly ONE transcription, and
    where kaikki marks length at all (it often writes none — `mann /mɑnː/`
    but `sand /sɑn/`), the derived length agrees with kaikki's.

    Measured 2026-12-06 on the real dev import: 2,051 comparable words,
    **85.5% exact**, 0.34% base-rule consonant over-marks, 12.5% where we
    omit a mark kaikki writes (under-marking is acceptable to the
    operator). The thresholds below are the ceiling, not the measurement.
    """
    with session_scope() as db:
        kaikki_rows = []
        for word, sounds in db.execute(text("SELECT word, sounds FROM kaikki_entry")).all():
            forms = {
                normalise(s["ipa"])
                for s in (sounds or [])
                if s.get("ipa") and s["ipa"].startswith("/")
            }
            if len(forms) == 1:
                kaikki_rows.append((word, next(iter(forms))))
        nst_rows = [
            (word, normalise(ipa))
            for word, ipa in db.execute(
                text("SELECT wordform, ipa FROM nst_lexicon WHERE source = 'main'")
            ).all()
        ]

    kaikki = _single_transcription(kaikki_rows)
    nst = _single_transcription(nst_rows)
    shared = sorted(set(kaikki) & set(nst))
    assert len(shared) > 1000, "the comparison needs a real import of both lexica"

    comparable = exact = over = 0
    for word in shared:
        ours, theirs = _fold(nst[word]), _fold(kaikki[word])
        our_segments, our_length = _marks(ours)
        their_segments, their_length = _marks(theirs)
        if our_segments != their_segments or not their_length:
            continue
        comparable += 1
        if our_length == their_length:
            exact += 1
            continue
        # A base-rule over-mark: we wrote a long consonant where kaikki
        # marks no length anywhere around it, and the consonant is NOT at a
        # compound seam (the seam rule is deliberate — kaikki under-marks
        # `fjellrev`, `brannbil`, `abonnementspris`).
        if any(
            index in our_length
            and our_segments[index] not in VOWELS
            and index not in their_length
            and (index - 1) not in their_length
            and (index + 1 >= len(our_segments) or our_segments[index + 1] in VOWELS)
            for index in our_length
        ):
            over += 1

    assert comparable > 500
    assert exact / comparable >= 0.85, f"exact agreement {exact / comparable:.1%}"
    assert over / comparable <= 0.005, f"over-marks {over / comparable:.2%}"
