"""
ipa_notation.py — one notation for every `/ipa` provider (design P4).

The providers disagree about everything a transcription can disagree
about: NST writes tone as `'`/`"` and syllables as `.`, kaikki writes
`/…/` phonemic with a `¹`/`²` digit and `[…]` phonetic with a grave or
circumflex on the stressed vowel, and both mark plain stress with `ˈ`.
After this module there are exactly three primary marks:

- `'`  toneme 1, before the stressed syllable
- `"`  toneme 2, before the stressed syllable
- `ˈ`  **stressed, tone unknown** — a provider that marks stress without
       tone keeps it; the notation never asserts a tone the source did not
       give (P4, operator's option (a))

plus `ˌ` for secondary stress. No `/…/` or `[…]` delimiters, and no
syllable dots.

`POST /ipa/normalize` exposes exactly this function, so a caller holding
old stored IPA can migrate it without re-deriving the rules.
"""

from __future__ import annotations

import re
import unicodedata

# The delimiters a source wraps a transcription in. Stripped as a pair at
# the ends only — a lone bracket inside the string is a sign the source
# split something (a proverb on its comma) and is left for the caller to
# reject (P6.6).
_PHONEMIC = ("/", "/")
_PHONETIC = ("[", "]")

# Tone diacritics kaikki writes on the stressed vowel. Grave = toneme 1,
# circumflex = toneme 2; the others carry no tone information for Bokmål
# and are simply removed.
_GRAVE = "̀"
_CIRCUMFLEX = "̂"
_TONE_DIACRITICS = (_GRAVE, _CIRCUMFLEX, "́", "̌")

_STRESS = "ˈ"
_SECONDARY = "ˌ"
TONE_1 = "'"
TONE_2 = '"'
STRESS_UNKNOWN = _STRESS

_SUPERSCRIPT_TONE = {"¹": TONE_1, "²": TONE_2}


def strip_delimiters(ipa: str) -> tuple[str, str | None]:
    """`(bare string, notation)` — `"phonemic"` for `/…/`, `"phonetic"`
    for `[…]`, None when the source wrote neither."""
    text = (ipa or "").strip()
    if len(text) >= 2 and text[0] == _PHONEMIC[0] and text[-1] == _PHONEMIC[1]:
        return text[1:-1].strip(), "phonemic"
    if len(text) >= 2 and text[0] == _PHONETIC[0] and text[-1] == _PHONETIC[1]:
        return text[1:-1].strip(), "phonetic"
    return text, None


def is_balanced(ipa: str) -> bool:
    """P6.6: an IPA string with unbalanced delimiters is a source error —
    kaikki split a proverb on its comma — and is dropped."""
    text = ipa or ""
    if text.count("(") != text.count(")"):
        return False
    if text.count("[") != text.count("]"):
        return False
    return text.count("/") % 2 == 0


def normalise(ipa: str) -> str:
    """The one normaliser every adapter and `POST /ipa/normalize` runs."""
    text, _notation = strip_delimiters(ipa)
    if not text:
        return ""

    text = unicodedata.normalize("NFD", text)

    # A `¹`/`²` digit becomes the tone mark; the mark is then placed at the
    # `ˈ` position, or before the first syllable when the source wrote no
    # `ˈ` at all (P6.2).
    tone: str | None = None
    for digit, mark in _SUPERSCRIPT_TONE.items():
        if digit in text:
            tone = mark
            text = text.replace(digit, "")
    for digit, mark in (("1", TONE_1), ("2", TONE_2)):
        # Only a LEADING ASCII digit is a tone number — a digit anywhere
        # else is part of the string and is left alone.
        if text.startswith(digit):
            tone = mark
            text = text[1:]

    # A grave/circumflex on the stressed vowel is kaikki's phonetic tone
    # notation. Read it, then remove every tone diacritic (P6.2).
    if tone is None:
        if _GRAVE in text:
            tone = TONE_1
        elif _CIRCUMFLEX in text:
            tone = TONE_2
    for diacritic in _TONE_DIACRITICS:
        text = text.replace(diacritic, "")

    text = unicodedata.normalize("NFC", text)

    # No syllable dots (P4). A dot between two symbols is a syllable
    # boundary in every source this service reads.
    text = text.replace(".", "")

    if tone is not None:
        if _STRESS in text:
            text = text.replace(_STRESS, tone, 1)
        elif text.startswith(TONE_1) or text.startswith(TONE_2):
            text = tone + text[1:]
        else:
            text = tone + text
    # An existing `'`/`"` from the source (NST writes them directly) is
    # already in the target notation and is left where it is.

    return " ".join(text.split())


def unstress(ipa: str) -> str:
    """P3.4: inside parentheses a word is rendered unstressed — the tone
    and stress marks are dropped, nothing else changes."""
    out = ipa or ""
    for mark in (TONE_1, TONE_2, _STRESS, _SECONDARY):
        out = out.replace(mark, "")
    return out.strip()


_SYMBOL_ONLY_RE = re.compile(r"^[\W\d_]*$")


def looks_empty(ipa: str) -> bool:
    return not ipa or bool(_SYMBOL_ONLY_RE.match(ipa))
