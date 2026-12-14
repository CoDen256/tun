"""
adapters/kaikki_definitions.py — the `kaikki` /definitions and /expressions
providers (`senses-and-expressions` SE11, SE12), read from the imported
`kaikki_entry` table (`scripts/import_kaikki.py` stores the senses and
`derived` lists this reads). No network call.

## /definitions (SE11)

`lang: "nb"` only, filling `definition.en` — kaikki is the English
Wiktionary, so its glosses are English.

- **Exact word only** (no containment, no inflection resolution).
- **Each sense is one item**: `definition.en` its glosses split into a list
  on top-level `,`/`;` (`sense-synonym-lists` SY3), `examples` its
  `example`-type examples with kaikki's OWN aligned English
  (quotations dropped at import), `labels` the usage/register/topic tags as
  kaikki writes them — read off the sense's `raw_glosses` prefix
  (`(transitive, archaic, medicine) to calm; to still`), which is kaikki's
  own wording and order, falling back to `tags` + `topics` when there is no
  prefix. Gender tags become the candidate's `gender`; inflection-only tags
  (`indeclinable`) are dropped — they describe the word, not the sense.
- **`form-of` / `alt-of` senses are not senses** (`rett` the verb is "imperative
  of rette") and are dropped; an entry left with no item yields no
  candidate.
- Entries sharing word, PoS and gender merge into one candidate in dump
  order: `stille`'s two verb etymologies are one verb candidate.
- No full-text search: `Kunden har alltid rett` (filed under `kunde`) can
  never surface as a sense of `rett` again.

## /expressions (SE12)

The `derived` lists of the exact-headword entries (entry level, then sense
level) — what the word's own Wiktionary page lists. No containment search
across all headwords (`holde tunga rett i munnen` and `ta det rolig`, which
`rett`'s and `ta`'s pages do not list, are not returned).

A derived term that is a multi-word EXPRESSION of the headword (`rett og
slett`, `ta vare på`) and is itself a kaikki entry is filled from that entry
under the SE11 item rules, taking its own `pos` when canonical
(`phrase`/`proverb` give none). Every other derived term — the single-word
compounds and derivations (`loddrett`, `godta`) — is a bare candidate, as
LEXIN's compounds are (tier-2: see DECISIONS-MADE.md). Duplicates collapse.

A raw `derived` term must contain the headword, or an inflected form of it,
case-insensitively, as a word or inside a one-word compound, or it is
dropped (`sense-synonym-lists` SY4) — kaikki's own `derived` lists mix in
stray English glosses and context words that pass none of these tests. Text
from ` = ` onward (`falleferdig = tumbledown`) is removed before anything
else runs.
"""

from __future__ import annotations

import re

from sqlalchemy import text as sa_text

from db.session import session_scope
from gender import article_for
from norwegian import contains_words, normalise_phrase, parse_query
from ordering import make_definition_blocks_contiguous
from pos import canonical_pos, is_dropped_source_pos
from registry import registry
from senses import Groups, make_item, require_nb, split_values

_GENDER_TAGS = {"masculine": "en", "feminine": "ei", "neuter": "et"}
# Tags that describe the WORD's inflection rather than the sense.
_INFLECTION_TAGS = {
    "indeclinable", "form-of", "alt-of", "masculine", "feminine", "neuter",
    "common-gender", "error-unknown-tag",
}
_PREFIX_RE = re.compile(r"^\(([^()]*)\)\s")


def _labels(sense: dict) -> list[str]:
    for raw in sense.get("raw_glosses") or ():
        match = _PREFIX_RE.match(raw or "")
        if match:
            return [
                part.strip() for part in match.group(1).split(",")
                if part.strip() and part.strip() not in _INFLECTION_TAGS
            ]
    return [
        tag for tag in [*(sense.get("tags") or ()), *(sense.get("topics") or ())]
        if tag and tag not in _INFLECTION_TAGS
    ]


def _gender(entry_gender, senses: list[dict]) -> str | None:
    article = article_for(entry_gender)
    if article:
        return article
    found = []
    for sense in senses:
        for tag in sense.get("tags") or ():
            value = _GENDER_TAGS.get(tag)
            if value and value not in found:
                found.append(value)
    if set(found) == {"en", "ei"}:
        return "en/ei"
    return found[0] if found else None


def _items(senses: list[dict]) -> list[dict]:
    items = []
    for sense in senses or ():
        if sense.get("form_of"):
            continue
        item = make_item(
            {"en": split_values(sense.get("glosses") or [])},
            labels=_labels(sense),
            examples=sense.get("examples"),
        )
        if item is not None and item not in items:
            items.append(item)
    return items


def _entries(db, words: list[str]) -> list:
    return db.execute(
        sa_text(
            "SELECT word, pos, gender, senses, derived, forms FROM kaikki_entry "
            "WHERE word = ANY(:words) ORDER BY id"
        ),
        {"words": words},
    ).all()


def _pos_of(raw_pos) -> str | None:
    if is_dropped_source_pos(raw_pos):
        return None
    return canonical_pos(raw_pos)


class KaikkiDefinitionsAdapter:
    def lookup(self, input_dict: dict) -> dict:
        require_nb("kaikki", input_dict)
        base = parse_query(input_dict["query"]).base or input_dict["query"]
        with session_scope() as db:
            rows = _entries(db, [base])

        groups = Groups("entry")
        for word, raw_pos, gender, senses, _derived, _forms in rows:
            if is_dropped_source_pos(raw_pos):
                continue
            pos = canonical_pos(raw_pos)
            items = _items(senses)
            if not items:
                continue  # a form-of-only entry yields no candidate
            gender = _gender(gender, senses or []) if pos == "substantiv" else None
            for item in items:
                groups.add(word, pos, gender, item)
        return {"candidates": make_definition_blocks_contiguous(groups.candidates())}


def _is_expression_of(term: str, headword: str) -> bool:
    words = normalise_phrase(term).split(" ")
    wanted = normalise_phrase(headword).split(" ")
    if len(words) < 2 or words == wanted:
        return False
    return any(words[i:i + len(wanted)] == wanted for i in range(len(words) - len(wanted) + 1))


# SY4: kaikki's `derived` lists mix genuine Wiktionary derived terms with
# stray English glosses and context words (`falle` -> 12 of 29 raw rows are
# `ramshackle`, `be discontinued`, `noen` and the like) — a data defect the
# design chose to filter at serving time rather than at import.

_GLOSS_TAIL = " = "
_MIN_COMPOUND_REMAINDER = 2  # a one-letter remainder is an inflectional
# ending (English `fallen` = `falle` + `n`), never a Norwegian compound's
# second half (`falleferdig` = `falle` + `ferdig`).


def _strip_gloss_tail(term: str) -> str:
    """`falleferdig = tumbledown` -> `falleferdig` (SY4: text from ` = `
    onward is not part of the term)."""
    index = term.find(_GLOSS_TAIL)
    return (term[:index] if index >= 0 else term).strip()


def _headword_forms(rows) -> set[str]:
    """Every surface form kaikki stores for the queried word's own VERB
    entries, normalised — an inflected form counts alongside the headword
    itself for SY4's containment test (`faller` inside `ta noe som det
    faller seg`). Restricted to the verb reading on purpose: a homograph
    NOUN's case endings are one or two letters and collide with stray
    English words far too easily (`falle` the noun's definite singular
    `fallen` is, letter for letter, the stray English past participle that
    SY4 exists to drop) — the compound-remainder rule below is this
    heuristic's real defence, and a one-letter noun ending would defeat it
    by matching as a WHOLE token instead of a compound."""
    forms: set[str] = set()
    for _word, raw_pos, _gender, _senses, _derived, entry_forms in rows:
        if canonical_pos(raw_pos) != "verb":
            continue
        for form in entry_forms or ():
            value = form.get("form") if isinstance(form, dict) else None
            if value:
                forms.add(normalise_phrase(value))
    return forms


def _contains_headword(term: str, headword: str, forms: set[str]) -> bool:
    """SY4: `term` must contain `headword`, or one of its inflected `forms`,
    case-insensitively, as a whole word or inside a one-word compound."""
    hay = normalise_phrase(term)
    candidates = {c for c in ({normalise_phrase(headword)} | forms) if c}
    if any(contains_words(hay, candidate) for candidate in candidates):
        return True
    tokens = hay.split(" ")
    if len(tokens) == 1:
        token = tokens[0]
        for candidate in candidates:
            index = token.find(candidate)
            if index >= 0 and len(token) - len(candidate) >= _MIN_COMPOUND_REMAINDER:
                return True
    return False


class KaikkiExpressionsAdapter:
    def lookup(self, input_dict: dict) -> dict:
        require_nb("kaikki", input_dict)
        base = parse_query(input_dict["query"]).base or input_dict["query"]
        with session_scope() as db:
            own = _entries(db, [base])
            headword_forms = _headword_forms(own)
            derived: list[str] = []
            for _word, raw_pos, _gender, senses, entry_derived, _forms in own:
                if is_dropped_source_pos(raw_pos):
                    continue
                for raw_term in [
                    *(entry_derived or ()),
                    *(t for s in senses or () for t in (s.get("derived") or ())),
                ]:
                    if not raw_term:
                        continue
                    term = _strip_gloss_tail(raw_term)
                    if (
                        term
                        and term not in derived
                        and normalise_phrase(term) != normalise_phrase(base)
                        and _contains_headword(term, base, headword_forms)
                    ):
                        derived.append(term)
            expressions = [t for t in derived if _is_expression_of(t, base)]
            filled = _entries(db, expressions) if expressions else []

        by_word: dict[str, list] = {}
        for row in filled:
            by_word.setdefault(row[0], []).append(row)

        groups = Groups("expression")
        for term in derived:
            chosen_pos = None
            items: list[dict] = []
            for _word, raw_pos, _gender, senses, _d, _f in by_word.get(term, ()):
                entry_items = _items(senses)
                if not entry_items:
                    continue
                pos = _pos_of(raw_pos)
                pos = None if pos == "uttrykk" else pos
                if items and pos != chosen_pos:
                    continue  # duplicates collapse onto the first rich entry
                chosen_pos = pos
                items.extend(i for i in entry_items if i not in items)
            if items:
                for item in items:
                    groups.add(term, chosen_pos, None, item)
            else:
                groups.ensure(term)
        return {"candidates": groups.candidates(keep_bare=True)}


def _kaikki_count(db) -> int:
    return db.execute(sa_text("SELECT count(*) FROM kaikki_entry")).scalar()


registry.register("definitions", "kaikki", KaikkiDefinitionsAdapter(), count=_kaikki_count)
registry.register("expressions", "kaikki", KaikkiExpressionsAdapter(), count=_kaikki_count)
