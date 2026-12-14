"""
adapters/lexin_definitions.py — the `lexin` /definitions and /expressions
providers: a live call against LEXIN's findwords API (lexin-provider design
D4/D5/D6, rebuilt on provider-contract-unify LX1–LX4, moved off
`/translations` by `definitions-split` DF1, regrouped by
`senses-and-expressions` SE9/SE10).

`lang: "nb"` only, filling `definition.nb`. LEXIN's "engelsk" dictionary is a
separate English monolingual dictionary searched by the query string, not a
translation of the Norwegian entry (LX1, re-verified live for SE9) — an id
coincides only when the English search happens to hit the same entry.

## /definitions (SE9)

Each LEXIN entry whose oppslagsord equals `headword` once every
parenthesised group is removed (DF7/LX2 — no other partial match) is ONE
item: `def` → `definition.nb` (split into a list on top-level `,`/`;`,
`sense-synonym-lists` SY3), `eks` → `examples`. Items are grouped into
`(entry, pos, gender)` candidates, so `stille opp` and `stille opp (for)`
are one `stille opp` candidate with two items, the second carrying
`complement: "for"` (SE3 — the only structural complement mark any source
has today).

Labels: the register note (`kom`, minus the `pol-N`/`hom-N` bookkeeping),
a leading `(om tid:)` usage note lifted out of the definition, and the
grammar note (`grm`). "brukes også som adverb" stays a LABEL: LEXIN does not
say which examples are adverbial, and guessing the boundary is exactly where
a split would fail.

## /expressions (SE10)

All from the one search the lookup already makes:
1. related entries — an oppslagsord that is not `headword` but contains it
   as whole words (`stille opp`, `ta av`), or whose `~`-part equals it
   (`fram~stille`); their OWN `pos`, grouped by `(expression, pos)`;
2. idioms (`idi`) of the exact-headword entries — the final balanced
   parenthesised group is the item's `definition.nb` (L4); no `pos`;
3. compounds (`sms`) of the exact-headword entries — `~` and an inflection
   tail (` -en/-a`) removed, deduplicated, bare; no `pos` (under adjective
   `stille` the list holds the noun `still~bilde`).

LEXIN returns only its first 10 entries per search and ignores `page`: for
`ta`, `ta på` and `ta igjen` are never reached (accepted, SE10).
"""

from __future__ import annotations

import re

from norwegian import normalise_phrase, parse_query, provider_headword
from ordering import make_definition_blocks_contiguous
from pos import canonical_pos
from registry import registry
from senses import Groups, make_item, require_nb, split_values

from ._lexin import entry_gender, find

# LEXIN's `kom` field is not always a register note. Alongside `uformelt`
# it carries polysemy/homograph indices (`pol-2`, `hom-1`) — a bookkeeping
# key for which reading of the headword an entry is, meaningless to a
# reader. They are dropped (builder's call, carried over from DF5).
_INDEX_NOTE_RE = re.compile(r"^(pol|hom)-\d+$")

# `(om tid:) vare, pågå` — a leading parenthesised usage note.
_USAGE_NOTE_RE = re.compile(r"^\(\s*([^()]*?)\s*:\s*\)\s*(.*)$")

_PARENS_RE = re.compile(r"\(([^()]*)\)")

# ` -en/-a`, ` -et`, ` -a` — an inflection tail after a compound.
_TAIL_RE = re.compile(r"\s+-\S.*$")


def split_idiom(text: str) -> tuple[str, str | None]:
    """`(expression, meaning)` — the text before the final balanced
    parenthesised group, and that group's content (L4).

    `stille seg (tvilende) (være (tvilende))` → `stille seg (tvilende)` /
    `være (tvilende)`: only the LAST group is the meaning, and it may
    itself contain parentheses.
    """
    stripped = text.rstrip()
    if not stripped.endswith(")"):
        return text.strip(), None
    depth = 0
    for index in range(len(stripped) - 1, -1, -1):
        char = stripped[index]
        if char == ")":
            depth += 1
        elif char == "(":
            depth -= 1
            if depth == 0:
                expression = stripped[:index].strip()
                meaning = stripped[index + 1 : -1].strip()
                if expression and meaning:
                    return expression, meaning
                return text.strip(), None
    return text.strip(), None


def split_complement(headword: str) -> tuple[str, str | None]:
    """`stille opp (for)` → (`stille opp`, `for`). The group leaves the
    entry and becomes the item's `complement` (SE3)."""
    groups = [g.strip() for g in _PARENS_RE.findall(headword) if g.strip()]
    entry = " ".join(_PARENS_RE.sub(" ", headword).split())
    return entry, (" ".join(groups) or None)


def _usage_note(definition: str) -> tuple[str | None, str]:
    match = _USAGE_NOTE_RE.match(definition.strip())
    if match and match.group(1) and match.group(2):
        return match.group(1), match.group(2)
    return None, definition


def _entry_item(entry, complement: str | None) -> dict | None:
    labels: list[str] = []
    if entry.register and not _INDEX_NOTE_RE.match(entry.register):
        labels.append(entry.register)
    texts = []
    for definition in entry.definitions:
        note, text = _usage_note(definition)
        if note:
            labels.append(note)
        if text:
            texts.append(text)
    labels.extend(entry.grammar)
    return make_item(
        {"nb": split_values(texts)} if texts else None,
        complement=complement,
        labels=labels,
        examples=entry.examples,
    )


def _words(text: str) -> list[str]:
    return [t for t in normalise_phrase(text).split(" ") if t]


def _contains_whole_words(hay: str, needle: str) -> bool:
    h, n = _words(hay), _words(needle)
    if not n or len(n) > len(h):
        return False
    return any(h[i:i + len(n)] == n for i in range(len(h) - len(n) + 1))


def _compound(raw: str) -> str:
    return _TAIL_RE.sub("", raw.strip()).replace("~", "").strip()


class LexinDefinitionsAdapter:
    def lookup(self, input_dict: dict) -> dict:
        require_nb("lexin", input_dict)
        query = input_dict["query"]
        # The article (and `å`) is a HINT, never part of what is searched
        # for (D2b/T2): LEXIN's search is literal, so `et fyr` passed
        # through would make the provider itself filter.
        base = parse_query(query).base or query
        wanted = provider_headword(base)

        groups = Groups("entry")
        for entry in find(base, "bokmål"):
            if provider_headword(entry.headword) != wanted:
                continue  # LX2 — the entry must BE the queried word
            pos = canonical_pos(entry.pos)
            gender = entry_gender(entry) if pos == "substantiv" else None
            text, complement = split_complement(entry.headword)
            groups.add(text, pos, gender, _entry_item(entry, complement))

        # DF9 — `pos` blocks contiguous, in LEXIN's own order.
        return {"candidates": make_definition_blocks_contiguous(groups.candidates())}


class LexinExpressionsAdapter:
    def lookup(self, input_dict: dict) -> dict:
        require_nb("lexin", input_dict)
        query = input_dict["query"]
        base = parse_query(query).base or query
        wanted = provider_headword(base)

        groups = Groups("expression")
        for entry in find(base, "bokmål"):
            own = provider_headword(entry.headword)
            if own == wanted:
                for idiom in entry.idioms:
                    expression, meaning = split_idiom(idiom)
                    if not expression:
                        continue
                    groups.add(
                        expression, None, None,
                        make_item({"nb": split_values(meaning)}) if meaning else None,
                    )
                for raw in entry.compounds:
                    compound = _compound(raw)
                    if compound and normalise_phrase(compound) != wanted:
                        groups.ensure(compound)
                continue

            parts = [normalise_phrase(p) for p in entry.lemma.split("~")]
            related = _contains_whole_words(own, wanted) or (
                len(parts) > 1 and wanted in parts
            )
            if not related:
                continue
            text, complement = split_complement(entry.headword)
            groups.add(text, canonical_pos(entry.pos), None, _entry_item(entry, complement))

        return {"candidates": groups.candidates(keep_bare=True)}


registry.register("definitions", "lexin", LexinDefinitionsAdapter())
registry.register("expressions", "lexin", LexinExpressionsAdapter())
