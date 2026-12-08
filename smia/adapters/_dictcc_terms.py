"""
adapters/_dictcc_terms.py — the ONE dict.cc term parser and candidate
builder, shared by the `dictcc_api` and `dictcc_static` **`/definitions`**
providers (design ST1: "the same code, only the row source differs") and
reused by `/tts` for its headword filter. dict.cc left `/translations`
entirely with `definitions-split` DF1.

A dict.cc term field is `phrase {gender} [label] [label] …`:

    fyr {m} [uform.] [mann]     Typ {m} [ugs.] [Kerl, Bursche]

Three kinds of bracket, and they are NOT interchangeable (T4):

- `{…}` is a **gender** mark; mapped to the article vocabulary at once
  (`{m}` → `en`, `{m/f}` → `en/ei`) because that is the only spelling the
  API reports (D2b).
- `[…]` holding one of dict.cc's **register/grammar abbreviations** is a
  register label.
- every other `[…]` is a **sense** label.

Since `definitions-split` DF5 the two land in the SAME place — one bracket
inside a `senses` member, source-side labels first — so the distinction no
longer decides whether a label is kept, only where it sits. Nothing is ever
written into the candidate's `definition`.

The register list is dict.cc's own abbreviation list, as far as it has been
observed in real payloads — the builder's judgment the design left open
(tier-2). Anything in brackets that is not on it is a sense.
"""

from __future__ import annotations

import re

from gender import article_for
from pos import canonical_pos_list

# dict.cc register / usage / grammar abbreviations, Norwegian, German and
# English sides. Not senses: they say how a word is used, not which sense
# it is. Extend freely — a wrong guess costs a label in the text, never a
# dropped candidate.
REGISTER_LABELS = frozenset(
    {
        # Norwegian
        "uform.", "ubøy.", "fig.", "også fig.", "formell", "sjelden",
        "uvanl.", "pej.", "vulg.", "idiom", "uttrykk", "best. f.",
        "ubest. f.", "spøk.", "overf.", "foreldet", "dial.", "slang",
        "muntlig", "skriftlig", "høytidelig", "nedsett.",
        # observed in the no_en dump while building `definitions-split`
        # (DF5 moved labels INTO `senses`, so the list is worth extending:
        # a wrong guess costs a label's position in the bracket, never a
        # candidate)
        "foreld.", "litt.", "best.", "ubest.", "gl.", "etterstilt",
        "attributivt", "kvinnelig", "mannlig",
        # German
        "ugs.", "fachspr.", "veraltet", "geh.", "österr.", "schweiz.",
        "südd.", "nordd.", "auch fig.", "pej.", "derb", "hum.", "regional",
        "selten", "übertr.", "scherzh.", "kurz für",
        # English
        "coll.", "fig.", "pej.", "dated", "formal", "informal", "slang",
        "archaic", "hum.", "vulg.", "Am.", "Br.", "esp. Am.", "esp. Br.",
        "sl.", "attr.", "also fig.", "postpos.", "treated as sg.", "spv.",
        "Aus.", "Can.", "NZ", "rare", "literary", "determiner",
    }
)

_BRACKET_RE = re.compile(r"\[([^\]]*)\]")
_BRACE_RE = re.compile(r"\{([^}]*)\}")


class Term:
    """One parsed dict.cc term field."""

    __slots__ = ("phrase", "gender", "senses", "registers")

    def __init__(self, phrase: str, gender: str | None, senses: list[str], registers: list[str]):
        self.phrase = phrase
        self.gender = gender
        self.senses = senses
        self.registers = registers

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Term({self.phrase!r}, {self.gender!r}, {self.senses!r}, {self.registers!r})"


def parse_term(raw: str) -> Term:
    raw = raw or ""
    genders = [g.strip() for g in _BRACE_RE.findall(raw)]
    labels = [l.strip() for l in _BRACKET_RE.findall(raw)]
    phrase = _BRACE_RE.sub(" ", raw)
    phrase = _BRACKET_RE.sub(" ", phrase)
    phrase = " ".join(phrase.split())

    gender = None
    for mark in genders:
        gender = article_for(mark) or gender

    senses, registers = [], []
    for label in labels:
        if not label:
            continue
        (registers if label in REGISTER_LABELS else senses).append(label)
    return Term(phrase, gender, senses, registers)


# Re-exported: the headword comparison form is shared by every `/tts`
# provider now (`tts-afterfixes` TA7), not dict.cc's alone, so it lives in
# `norwegian.py`. Imported here so existing callers keep working.
from norwegian import normalise_phrase  # noqa: E402,F401


def entry_pos_list(entry_type: object) -> list[str]:
    """dict.cc's `entry_type` → canonical PoS values. `adj adv` yields
    both (ST3), `''` (a sentence) yields none."""
    return canonical_pos_list(entry_type)


# --- the shared candidate builder (T1–T6, ST1–ST4) -------------------------


class Row:
    """One dict.cc row, from the live API or from the local dump, reduced
    to what the shared builder needs. `usage` is `vt_usage` for the API and
    `0` for the dump (ST2: the dump has no usage score, so dump order — the
    `order` field — carries the ranking alone)."""

    __slots__ = ("source", "target", "entry_type", "usage", "sort_num", "order", "tags")

    def __init__(self, source, target, entry_type, usage=0, sort_num=0, order=0, tags=""):
        self.source = source
        self.target = target
        self.entry_type = entry_type
        self.usage = usage or 0
        self.sort_num = sort_num or 0
        self.order = order
        self.tags = tags or ""


def _sense_labels(source: Term, target: Term, row: "Row") -> list[str]:
    """DF5: everything that goes INSIDE the one bracket, in order —
    source-side labels first, then the row's subject tags, then target-side
    ones, each set in its own order and deduplicated by the caller.

    `/tts` TA5 drops register labels; `/definitions` keeps them, because a
    register is how a caller tells `guy` from `fellow`. The subject-tag
    column (`[naut.]`, `[gastr.]`) qualifies the ROW rather than either
    side's wording, so it sits between the two sides."""
    tags = [tag.strip("[]") for tag in row.tags.split()]
    return [
        *source.senses, *source.registers,
        *(tag for tag in tags if tag),
        *target.senses, *target.registers,
    ]


def _render_sense_member(labels: list[str], article: str | None) -> str:
    """`[a / b] {en}` — the bracket optional, the article optional, never
    both absent (the caller drops an empty member)."""
    bracket = f"[{' / '.join(labels)}]" if labels else ""
    brace = f"{{{article}}}" if article else ""
    return " ".join(part for part in (bracket, brace) if part)


def build_definition_candidates(rows, query_base: str) -> list[dict]:
    """DF3-DF6: keep only EXACT headword rows, merge them by
    `(pos, definition)`, and stack each merged candidate's readings in
    `senses`.

    This replaces `build_translation_candidates`' `(pos, gender, sense)`
    key and its `/`-joining of target words: `engelsk` is one candidate
    saying `English` with two article groups, and `rett` is `right` and
    `straight` as two candidates instead of one `right/straight` string no
    caller could split safely.

    Exact headword, never a superset (DF6) — deliberately NOT `/tts`'s
    containment rule (`tts-afterfixes` TA7): a recording of `stille om`
    still teaches you how `stille` sounds, but its translation is not a
    translation of `stille`.

    No `best` and no `pick` field is ever set — the order *is* the pick,
    and the caller's `pos`/article hints are applied afterwards, in
    `ordering.py`, outside the cached payload.
    """
    wanted = normalise_phrase(query_base)

    groups: dict[tuple, dict] = {}
    for row in rows:
        source = parse_term(row.source)
        if normalise_phrase(source.phrase) != wanted:
            continue  # DF6: supersets, sentences and compounds are dropped
        target = parse_term(row.target)
        if not target.phrase:
            continue
        labels = _sense_labels(source, target, row)
        for pos in entry_pos_list(row.entry_type) or [None]:
            key = (pos, target.phrase)
            group = groups.get(key)
            if group is None:
                group = groups[key] = {
                    "entry": source.phrase,
                    "articles": [],          # first-appearance order
                    "labels": {},            # article -> deduplicated labels
                    "rank": (-row.usage, row.sort_num, row.order),
                    "order": row.order,
                }
            article = source.gender
            if article not in group["articles"]:
                group["articles"].append(article)
                group["labels"][article] = []
            for label in labels:
                if label not in group["labels"][article]:
                    group["labels"][article].append(label)
            group["rank"] = min(group["rank"], (-row.usage, row.sort_num, row.order))
            group["order"] = min(group["order"], row.order)

    candidates = []
    for (pos, definition), group in groups.items():
        candidate: dict = {"entry": group["entry"], "definition": definition}
        if pos:
            candidate["pos"] = pos  # a SCALAR here (DF3, a candidate-contract exception)
        senses = []
        for article in group["articles"]:
            member = _render_sense_member(group["labels"][article], article)
            if member and member not in senses:
                senses.append(member)
        if senses:
            candidate["senses"] = senses  # omitted entirely when empty, never []
        candidates.append((pos, group["rank"], group["order"], candidate))

    # DF9: `pos` blocks only, and CONTIGUOUS — a merged candidate can carry
    # two articles (`ball` -> `{en}` and `{et}`), so a gender-defined block
    # is not well-formed on this kind.
    blocks: dict = {}
    for pos, rank, order, candidate in candidates:
        blocks.setdefault(pos, []).append((rank, order, candidate))
    ranked_blocks = sorted(
        blocks.items(),
        key=lambda item: (min(r for r, _o, _c in item[1]), min(o for _r, o, _c in item[1])),
    )
    return [
        candidate
        for _pos, members in ranked_blocks
        for _rank, _order, candidate in sorted(members, key=lambda m: (m[0], m[1]))
    ]
