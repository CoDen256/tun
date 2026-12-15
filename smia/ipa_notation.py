"""
ipa_notation.py — one notation for every `/ipa` provider (design P4).

The providers disagree about everything a transcription can disagree
about: NST writes tone as `'`/`"` and syllables as `.`, kaikki writes
`/…/` phonemic with a `¹`/`²` digit and `[…]` phonetic with a grave or
circumflex on the stressed vowel, and both mark plain stress with `ˈ`.
After this module there are exactly three primary marks:

- `¹`  toneme 1, before the stressed syllable
- `²`  toneme 2, before the stressed syllable
- `ˈ`  **stressed, tone unknown** — a provider that marks stress without
       tone keeps it; the notation never asserts a tone the source did not
       give (P4, operator's option (a)) — EXCEPT on a one-word, one-nucleus
       transcription, where a missing tone is toneme 1 (QF3, D174)

plus `ˌ` for secondary stress. No `/…/` or `[…]` delimiters, and no
syllable dots.

`¹`/`²` replaced the ASCII `'`/`"` in `ipa-afterfixes` (PA1): `"` had to be
JSON-escaped in every payload and `'` reads as an apostrophe, while `¹`/`²`
are the Norwegian dictionary convention and are precomposed BMP characters.
An ASCII mark from a source (NST stores them) is translated **in place**, so
a mark the source already put on the right syllable does not move.

A ONE-SYLLABLE transcription keeps whatever tone the source gives it (PA2).
Toneme 1 on a monosyllable is the correct neutralised realisation, and
toneme 2 on a monosyllable is the apocope dialects' circumflex (`å sôl seg`,
`å vís`) — 6 499 real rows in `nst_dialect`. Since QF3 (D174) a one-word
transcription with ONE nucleus and no tone at all gains `¹` (`ˈkɑːlv` ->
`¹kɑːlv`): the circumflex is always marked by the sources, so an unmarked
monosyllable is toneme 1, not unknown. `nucleus_count` is the one place
syllables are counted.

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
SECONDARY_STRESS = _SECONDARY
TONE_1 = "¹"
TONE_2 = "²"
STRESS_UNKNOWN = _STRESS

# The ASCII marks this notation retired. A source that still writes them
# (NST's stored strings, and any IPA a caller held before `ipa-afterfixes`)
# has them ON the stressed syllable already, so they are translated in place
# rather than extracted and re-placed.
_LEGACY_TONE = {"'": TONE_1, '"': TONE_2}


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

    # A LEADING tone digit — kaikki's `/¹ʋatnə/`, superscript or ASCII — is
    # lifted out and re-placed at the `ˈ` position below, or before the first
    # syllable when the source wrote no `ˈ` at all (P6.2).
    #
    # Only a leading one. A superscript already sitting mid-string is on its
    # own stressed syllable (`ɑ¹geːnɑ`), and lifting it would move the mark
    # to the wrong syllable.
    tone: str | None = None
    for digit, mark in ((TONE_1, TONE_1), (TONE_2, TONE_2), ("1", TONE_1), ("2", TONE_2)):
        if text.startswith(digit):
            tone = mark
            text = text[len(digit):]
            break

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

    # Counted BEFORE the dots go: a dot is a syllable boundary the source
    # wrote, and it splits two vowels that would otherwise read as one run.
    one_nucleus = nucleus_count(text) == 1

    # No syllable dots (P4). A dot between two symbols is a syllable
    # boundary in every source this service reads.
    text = text.replace(".", "")

    # A retired ASCII mark the source still writes (NST stores `'`/`"`) is
    # translated WHERE IT STANDS — the source already put it on the stressed
    # syllable, and `ɑ'geːnɑ` must not become `¹ɑgeːnɑ` (PA1).
    for legacy, mark in _LEGACY_TONE.items():
        text = text.replace(legacy, mark)

    if tone is not None:
        # Only a `ˈ` in the FIRST word takes the lifted tone: a multi-word
        # transcription keeps each word's marks as given (QF3, D174), so
        # `¹hus ˈbiːl` must not hand hus's tone to bil.
        first_word = text.split()[0] if text.split() else ""
        if _STRESS in first_word:
            text = text.replace(_STRESS, tone, 1)
        elif text.startswith(TONE_1) or text.startswith(TONE_2):
            text = tone + text[1:]
        else:
            text = tone + text

    text = " ".join(text.split())

    # QF3 (D174): a one-word, one-nucleus transcription with no toneme is
    # toneme 1 — on a single syllable outside the circumflex, which every
    # source marks, `¹` is the only realisation. `ˈ` becomes `¹` in place;
    # an unmarked one gains `¹` at its start. An explicit `¹`/`²`, a
    # polysyllable and a multi-word transcription are never touched.
    if one_nucleus and text and " " not in text and TONE_1 not in text and TONE_2 not in text:
        if _STRESS in text:
            text = text.replace(_STRESS, TONE_1, 1)
        else:
            text = TONE_1 + text

    return text


# QF3: the vowel symbols the providers actually emit (NST, `nst_dialect`,
# kaikki — collected from the imported data on 2026-12-15), compared on the
# NFD base letter so `à`, `ǿ`, `ÿ` count as their vowel. `ɥ`/`ɰ`/`j`/`w`
# are approximants, not nuclei.
_VOWELS = frozenset("aeiouyæøœɑɒɔəɛɪʉʊʏɐɘɚɜɞɤɯɵɨɶʌ")
# A combining mark or a length mark continues the current symbol (`ɑː`,
# `ɪ̯`, the tie bar in `æ͡ɪ`); the syllabic marks make a consonant a nucleus.
_LENGTH = frozenset("ːˑ")
_SYLLABIC = frozenset("\u0329\u030d")


def nucleus_count(ipa: str) -> int:
    """Syllable nuclei in a transcription (QF3). A run of vowel symbols,
    with their length marks, diacritics and non-syllabic marks, is ONE
    nucleus, so a diphthong (`æɪ`, `œʏ`, `ɑʉ`) counts once. A consonant
    carrying the syllabic mark (U+0329/U+030D) is a nucleus of its own.
    Anything else — a consonant, a stress or tone mark, a syllable dot —
    ends the run."""
    count = 0
    in_run = False
    for ch in unicodedata.normalize("NFD", ipa or ""):
        if ch.casefold() in _VOWELS:
            if not in_run:
                count += 1
                in_run = True
        elif ch in _SYLLABIC:
            if not in_run:
                count += 1
        elif unicodedata.combining(ch) or ch in _LENGTH:
            continue
        else:
            in_run = False
    return count


def unstress(ipa: str) -> str:
    """Every accent mark removed, nothing else changed. Used by the phrase
    assembler (PA3) to clear each word's citation accent before placing the
    one computed phrase accent."""
    out = ipa or ""
    for mark in (TONE_1, TONE_2, _STRESS, _SECONDARY):
        out = out.replace(mark, "")
    return out.strip()


_SYMBOL_ONLY_RE = re.compile(r"^[\W\d_]*$")


def looks_empty(ipa: str) -> bool:
    return not ipa or bool(_SYMBOL_ONLY_RE.match(ipa))
