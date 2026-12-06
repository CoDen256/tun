"""
adapters/_dictcc_terms.py — the ONE dict.cc term parser and candidate
builder, shared by `dictcc_api` and `dictcc_static` (design ST1: "the same
code, only the row source differs") and reused by `/tts` for its exact
headword filter (DT1).

A dict.cc term field is `phrase {gender} [label] [label] …`:

    fyr {m} [uform.] [mann]     Typ {m} [ugs.] [Kerl, Bursche]

Three kinds of bracket, and they are NOT interchangeable (T4):

- `{…}` is a **gender** mark; mapped to the article vocabulary at once
  (`{m}` → `en`, `{m/f}` → `en/ei`) because that is the only spelling the
  API reports (D2b).
- `[…]` holding one of dict.cc's **register/grammar abbreviations** is a
  register label: dropped from the text, kept in `context`.
- every other `[…]` is a **sense** label: it groups candidates and is part
  of the stored text on the target side (`Typ/Kerl [mann]`).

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
        # German
        "ugs.", "fachspr.", "veraltet", "geh.", "österr.", "schweiz.",
        "südd.", "nordd.", "auch fig.", "pej.", "derb", "hum.", "regional",
        "selten", "übertr.", "scherzh.", "kurz für",
        # English
        "coll.", "fig.", "pej.", "dated", "formal", "informal", "slang",
        "archaic", "hum.", "vulg.", "Am.", "Br.", "esp. Am.", "esp. Br.",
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

    @property
    def sense(self) -> str | None:
        return ", ".join(self.senses) if self.senses else None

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


def normalise_phrase(phrase: str) -> str:
    """T1's comparison form: the bare phrase, casefolded, with a leading
    `å`/`en`/`ei`/`et` removed. Applied to BOTH sides of the match, so
    `å stille` (dict.cc) and `stille` (the query) are the same phrase."""
    tokens = " ".join((phrase or "").split()).casefold().split(" ")
    if len(tokens) > 1 and tokens[0] in ("å", "en", "ei", "et"):
        tokens = tokens[1:]
    return " ".join(tokens).strip(" .!?")


def entry_pos_list(entry_type: object) -> list[str]:
    """dict.cc's `entry_type` → canonical PoS values. `adj adv` yields
    both (ST3), `''` (a sentence) yields none."""
    return canonical_pos_list(entry_type)


def context_from(term: Term) -> str | None:
    """What goes in `context`: the register labels of the source side and
    the gender/notes of the target side — never a `[tag]` PoS prefix (D2:
    `context` is human-readable text only)."""
    parts = [*term.registers]
    return "; ".join(dict.fromkeys(parts)) if parts else None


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


def build_translation_candidates(rows, query_base: str) -> list[dict]:
    """T1–T5: keep only exact headword rows, group them by
    (pos, gender, sense), and order the groups so each (pos, gender) block
    is contiguous.

    No `best` and no `pick` field is ever set — the order *is* the pick
    (D4), and the caller's `pos`/article hints are applied afterwards, in
    `ordering.py`, outside the cached payload.
    """
    wanted = normalise_phrase(query_base)

    groups: dict[tuple, dict] = {}
    for row in rows:
        source = parse_term(row.source)
        if normalise_phrase(source.phrase) != wanted:
            continue  # T1: sentences, phrasal verbs and compounds are dropped
        target = parse_term(row.target)
        if not target.phrase:
            continue
        pos_values = entry_pos_list(row.entry_type) or [None]
        for pos in pos_values:
            key = (pos, source.gender, source.sense)
            group = groups.get(key)
            if group is None:
                group = groups[key] = {
                    "words": [], "context": [], "order": row.order, "usage": row.usage,
                }
            group["words"].append((-row.usage, row.sort_num, row.order, target.phrase))
            # Target-side notes and gender are stripped from the words and
            # listed in `context`; so are the source side's register labels
            # and (dictcc_static) the subject-tag column (ST4).
            for note in (*target.senses, *target.registers, *source.registers):
                if note not in group["context"]:
                    group["context"].append(note)
            for tag in row.tags.split():
                if tag and tag not in group["context"]:
                    group["context"].append(tag)
            group["usage"] = max(group["usage"], row.usage)
            group["order"] = min(group["order"], row.order)

    candidates = []
    for (pos, gender, sense), group in groups.items():
        words = [w for _u, _s, _o, w in sorted(group["words"])]
        words = list(dict.fromkeys(words))
        text = "/".join(words)
        if sense:
            text = f"{text} [{sense}]"
        candidate: dict = {"text": text}
        if pos:
            candidate["pos"] = [pos]
        if gender:
            candidate["gender"] = [gender]  # a list of articles (D2b/X3)
        if sense:
            candidate["sense"] = sense
        if group["context"]:
            candidate["context"] = "; ".join(group["context"])
        candidates.append(((pos, gender), -group["usage"], group["order"], candidate))

    # (pos, gender) blocks, ordered by the block's best usage then dict.cc's
    # own order, and kept CONTIGUOUS (D4) so the caller can take "the first
    # candidate and every following one with the same pos and gender".
    blocks: dict[tuple, list] = {}
    for block_key, usage, order, candidate in candidates:
        blocks.setdefault(block_key, []).append((usage, order, candidate))
    ranked_blocks = sorted(
        blocks.items(), key=lambda item: (min(u for u, _o, _c in item[1]), min(o for _u, o, _c in item[1]))
    )
    out = []
    for _key, members in ranked_blocks:
        for _usage, _order, candidate in sorted(members, key=lambda m: (m[0], m[1])):
            out.append(candidate)
    return out
