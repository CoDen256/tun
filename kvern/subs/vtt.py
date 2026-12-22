"""
subs/vtt.py — one WebVTT file in, one list of searchable lines out (design K4).

A "line" is ONE CUE with its rows joined by a space and its markup removed.
That is the unit the index stores, the unit a result shows, and the unit the
browser highlights inside, so it is defined exactly once — here.

WHY THE TOKENISER LIVES IN THIS FILE. The mockup highlights a hit by
re-tokenising the stored line in the browser with `/[\\p{L}\\d]+/gu` and
painting the matched spans yellow. The index tokenises the SAME string on
this side. If the two disagree about where a word starts, the yellow marks
land on the wrong characters — a visible, silent, data-dependent bug. So
`TOKEN_RE` below is built to be character-for-character equivalent to the
mockup's regex, and `tests/test_subtitles.py` re-derives it from
`unicodedata` and fails if the two ever drift apart.

WHAT IS AN ERROR HERE AND WHAT IS NOT. An EMPTY file is not an error: the
test stand-in serves one, and NRK serves one for a programme whose subtitle
track exists but carries nothing. The spec's "Unexpected answer" is about a
SHAPE failure, so only a body that is not WebVTT at all — no `WEBVTT`
header and not one parsable timestamp in it — raises `SubtitleError`. The
difference matters because the crawler records a `SubtitleError` as a
failure to retry.

(The crawler goes further and treats an EMPTY file as a failure too — see
`crawl/runner.py`'s "subtitle file was empty" — on the grounds that NRK
serving nothing for a programme it says is playable is more likely a
transient than a fact. That is its decision to make; this parser's job is
only to say what the bytes contained.)
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass

__all__ = ["Cue", "SubtitleError", "parse_vtt", "line_texts", "tokens", "TOKEN_RE", "TOKEN_CHARS"]


class SubtitleError(ValueError):
    """The body is not a WebVTT file.

    Deliberately NOT raised for an empty file or a file whose cues are all
    blank — see the module docstring. The crawler turns this into a failed
    programme with a reason, never into "no subtitles".
    """


@dataclass(frozen=True)
class Cue:
    """One cue: when it appears, when it goes, and the single line it shows.

    `text` is already cleaned and joined — there is no second representation
    of a cue anywhere, so nothing downstream can re-derive it differently.
    """

    start_ms: int
    end_ms: int
    text: str


# --- the tokeniser ---------------------------------------------------------
# The mockup's `/[\p{L}\d]+/gu` means: Unicode letters (\p{L}) plus the ASCII
# digits 0-9 — in a JavaScript `u` regex, `\d` is ASCII-only.
#
# Python's `re` has no `\p{L}` and no character-class set operations, and the
# `regex` module is deliberately not a dependency. The closest built-in,
# `[^\W_]`, is "anything str.isalnum() accepts, minus underscore", which is
# WIDER than the mockup's class by exactly 1821 code points: every non-ASCII
# decimal digit (Nd) plus every numeric-but-not-a-letter character (Nl, No).
# Three of those are ordinary in Norwegian subtitles — `½` in "1½ time", `²`
# in "20 m²", `¼` — and on them the browser and the index would disagree
# about word boundaries.
#
# A negated class is the one place `re` does support subtraction: inside
# `[^...]` every member is removed from the complement, so `[^\W_<excess>]`
# is exactly "word character, not underscore, not one of the excess". The
# 136 ranges below are that excess, GENERATED from `unicodedata` over the
# whole code space (1821 code points, max U+1FBF9) rather than hand-written.
# `test_token_re_matches_the_mockups_class` regenerates them and asserts
# equality, so a future Unicode version cannot silently widen the class.
# Measured: generating this at import instead costs 84 ms, which is why it
# is a literal.
_NOT_A_MOCKUP_TOKEN_CHAR = (
    r"²-³¹¼-¾٠-٩۰-۹"
    r"߀-߉०-९০-৯৴-৹੦-੯"
    r"૦-૯୦-୯୲-୷௦-௲౦-౯"
    r"౸-౾೦-೯൘-൞൦-൸෦-෯"
    r"๐-๙໐-໙༠-༳၀-၉႐-႙"
    r"፩-፼ᛮ-ᛰ០-៩៰-៹᠐-᠙"
    r"᥆-᥏᧐-᧚᪀-᪉᪐-᪙᭐-᭙"
    r"᮰-᮹᱀-᱉᱐-᱙⁰⁴-⁹"
    r"₀-₉⅐-ↂↅ-↉①-⒛⓪-⓿"
    r"❶-➓⳽〇〡-〩〸-〺"
    r"㆒-㆕㈠-㈩㉈-㉏㉑-㉟㊀-㊉"
    r"㊱-㊿꘠-꘩ꛦ-ꛯ꠰-꠵꣐-꣙"
    r"꤀-꤉꧐-꧙꧰-꧹꩐-꩙꯰-꯹"
    r"０-９\U00010107-\U00010133\U00010140-\U00010178"
    r"\U0001018a-\U0001018b\U000102e1-\U000102fb\U00010320-\U00010323"
    r"\U00010341\U0001034a\U000103d1-\U000103d5\U000104a0-\U000104a9"
    r"\U00010858-\U0001085f\U00010879-\U0001087f\U000108a7-\U000108af"
    r"\U000108fb-\U000108ff\U00010916-\U0001091b\U000109bc-\U000109bd"
    r"\U000109c0-\U000109cf\U000109d2-\U000109ff\U00010a40-\U00010a48"
    r"\U00010a7d-\U00010a7e\U00010a9d-\U00010a9f\U00010aeb-\U00010aef"
    r"\U00010b58-\U00010b5f\U00010b78-\U00010b7f\U00010ba9-\U00010baf"
    r"\U00010cfa-\U00010cff\U00010d30-\U00010d39\U00010e60-\U00010e7e"
    r"\U00010f1d-\U00010f26\U00010f51-\U00010f54\U00010fc5-\U00010fcb"
    r"\U00011052-\U0001106f\U000110f0-\U000110f9\U00011136-\U0001113f"
    r"\U000111d0-\U000111d9\U000111e1-\U000111f4\U000112f0-\U000112f9"
    r"\U00011450-\U00011459\U000114d0-\U000114d9\U00011650-\U00011659"
    r"\U000116c0-\U000116c9\U00011730-\U0001173b\U000118e0-\U000118f2"
    r"\U00011950-\U00011959\U00011c50-\U00011c6c\U00011d50-\U00011d59"
    r"\U00011da0-\U00011da9\U00011f50-\U00011f59\U00011fc0-\U00011fd4"
    r"\U00012400-\U0001246e\U00016a60-\U00016a69\U00016ac0-\U00016ac9"
    r"\U00016b50-\U00016b59\U00016b5b-\U00016b61\U00016e80-\U00016e96"
    r"\U0001d2c0-\U0001d2d3\U0001d2e0-\U0001d2f3\U0001d360-\U0001d378"
    r"\U0001d7ce-\U0001d7ff\U0001e140-\U0001e149\U0001e2f0-\U0001e2f9"
    r"\U0001e4f0-\U0001e4f9\U0001e8c7-\U0001e8cf\U0001e950-\U0001e959"
    r"\U0001ec71-\U0001ecab\U0001ecad-\U0001ecaf\U0001ecb1-\U0001ecb4"
    r"\U0001ed01-\U0001ed2d\U0001ed2f-\U0001ed3d\U0001f100-\U0001f10c"
    r"\U0001fbf0-\U0001fbf9"
)

#: ONE token character class, equivalent to the mockup's `/[\p{L}\d]+/gu`
#: (proven character-for-character in tests/test_subtitles.py). Exported as
#: the class ITSELF, not only as the compiled `TOKEN_RE`, because two other
#: places have to build on exactly it and must not re-derive it:
#:
#:   search/parser.py   the same class plus `*`, for a wildcard in a query;
#:   search/matcher.py  the same class, for the Python side of a wildcard.
#:
#: The index is the third tokeniser and agrees by a different route — it is
#: Tantivy's `regex` tokeniser over `[\p{L}0-9]+`, which Rust spells
#: natively (search/schema.py). All three therefore split a line in the same
#: place, which is what keeps a yellow mark on the word it belongs to.
TOKEN_CHARS = r"[^\W_" + _NOT_A_MOCKUP_TOKEN_CHAR + r"]"
TOKEN_RE = re.compile(TOKEN_CHARS + r"+")


def tokens(text: str) -> list[str]:
    """The words of a line, lowercased, exactly as the browser splits them.

    `str.lower()` and JavaScript's `toLowerCase()` agree on every case
    mapping that reaches a Norwegian subtitle (both expand `İ` to two code
    points and both leave `ß` alone), so the pair stays symmetric.
    """
    return [m.group(0).lower() for m in TOKEN_RE.finditer(text)]


# --- parsing ---------------------------------------------------------------

#: `hh:mm:ss.ttt` or `mm:ss.ttt`. The comma is tolerated because an SRT-ish
#: separator costs nothing to accept and losing a whole programme's
#: subtitles to one punctuation mark is not worth the purity.
_TS = r"(?:(\d+):)?(\d{1,2}):(\d{2})(?:[.,](\d{1,3}))?"

#: The timings line, with the cue settings (`align:start line:90%`) captured
#: only so they can be thrown away explicitly rather than by accident.
_TIMINGS = re.compile(rf"^\s*{_TS}\s*-->\s*{_TS}\s*(?:\s(?P<settings>.*))?$")

#: Any WebVTT span: `<i>`, `</b>`, `<c.yellow>`, `<v Narrator>` and the
#: inline karaoke timestamps `<00:00:01.000>`. A literal `<` in cue text
#: must be written `&lt;` by the format, so stripping every `<...>` cannot
#: eat real dialogue.
_MARKUP = re.compile(r"<[^>]*>")

#: `{\an8}`-style positioning, which arrives in files NRK has passed through
#: a converter. The backslash is required so that ordinary braces in
#: dialogue survive.
_POSITIONING = re.compile(r"\{\\[^}]*\}")

_BLANK_LINE = re.compile(r"\n[^\S\n]*\n")

#: Blocks that are not cues (WebVTT "NOTE", "STYLE", "REGION").
_NOT_A_CUE = re.compile(r"^(?:NOTE|STYLE|REGION)(?:\s|$)")


def _milliseconds(hours, minutes, seconds, fraction) -> int:
    # A 1- or 2-digit fraction is tenths/hundredths, so it is padded on the
    # RIGHT: `.5` is 500 ms, not 5 ms.
    millis = int((fraction or "").ljust(3, "0") or 0)
    return ((int(hours or 0) * 60 + int(minutes)) * 60 + int(seconds)) * 1000 + millis


def _clean(row: str) -> str:
    """One displayed row, stripped of everything that is not words.

    ORDER IS LOAD-BEARING: markup goes before entity decoding, so a line that
    literally shows `<i>` (written `&lt;i&gt;` in the file) keeps its angle
    brackets instead of being eaten as a tag.
    """
    row = _MARKUP.sub("", row)
    row = _POSITIONING.sub("", row)
    return html.unescape(row)


def parse_vtt(text: str) -> list[Cue]:
    """Every cue of a WebVTT file, in start order.

    Leading `-` dialogue dashes are KEPT: they are what was written on the
    screen, and a learner reading a result should see the line as it aired.

    Overlapping cues are kept as they are — two speakers talking over each
    other are two lines, and dropping either would lose dialogue. Equal
    starts keep their file order, because the sort is stable.
    """
    if text.startswith("﻿"):  # NRK's files are served with a BOM
        text = text[1:]
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    if not text.strip():
        return []  # an empty file is an empty programme, not a failure

    has_header = text.lstrip().startswith("WEBVTT")

    cues: list[Cue] = []
    for block in _BLANK_LINE.split(text):
        stripped = block.strip()
        if not stripped or _NOT_A_CUE.match(stripped):
            continue
        _collect(block.split("\n"), cues)

    if not cues and not has_header:
        # Nothing that looks like WebVTT anywhere in a non-empty body. This
        # is the shape failure the spec means, and the only one this parser
        # can tell apart from "NRK had nothing to say".
        raise SubtitleError("body is not a WebVTT file: no header and no timings line")

    # Stable, so cues that start together stay in the order NRK wrote them.
    cues.sort(key=lambda cue: cue.start_ms)
    return cues


def _collect(lines: list[str], out: list[Cue]) -> None:
    """Pull every cue out of one block.

    A block normally holds exactly one cue, optionally preceded by a cue
    identifier, which is ignored — numeric or not, it is never shown.

    A block holding SEVERAL timings lines is malformed (a file written
    without the blank lines between cues). Each timings line still starts a
    new cue and every other row is kept as text, so a stray identifier may
    end up appended to the previous line. That is the deliberate direction to
    err in: a spurious "2" in one line is recoverable, a silently dropped
    line of dialogue is not.
    """
    pending: re.Match | None = None
    rows: list[str] = []

    def flush() -> None:
        if pending is None:
            return
        text = " ".join(_clean(row) for row in rows)
        text = " ".join(text.split())  # collapse what markup removal left
        if not text:
            # A cue with no words after cleaning (`<i></i>`, a lone `&nbsp;`)
            # is not a searchable line, and keeping it would make
            # `line_count` promise hits it can never produce.
            return
        g = pending.groups()
        out.append(
            Cue(
                start_ms=_milliseconds(*g[0:4]),
                end_ms=_milliseconds(*g[4:8]),
                text=text,
            )
        )

    for line in lines:
        match = _TIMINGS.match(line) if "-->" in line else None
        if match is not None:
            flush()
            pending, rows = match, []
        elif pending is not None:
            rows.append(line)
    flush()


def line_texts(cues: list[Cue]) -> list[str]:
    """Just the lines — what the classifier counts and the index stores."""
    return [cue.text for cue in cues]
