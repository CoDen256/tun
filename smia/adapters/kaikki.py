"""
adapters/kaikki.py — the `kaikki` /inflections provider, reading the
imported kaikki.org/Wiktionary dump (`kaikki_entry.forms`, already filtered
of `imperative`/`passive`-tagged forms at import time). Secondary to
`ordbank`; the two are never merged — the caller names one provider.

kaikki only lists `forms[]` entries that DIFFER from the headword, so the
indefinite singular / infinitive / positive / adverb base form is implicit
and defaults to the entry's own `word`.

## What this change repaired (design IF7)

- `presens` is `present` MINUS `participle` — it used to swallow
  `kastende` and report `kaster / kastende`.
- `flertall` (adjektiv) is the plural, not every `definite` form — it used
  to report `lille / vesle / små / minste` for `liten`.
- `superlativ` is the INDEFINITE superlative — it used to report
  `minst / minste`.
- `presens_partisipp` is `participle,present`, a slot that did not exist.
- A noun with no gender column is `en/ei` (kaikki's `f or m`), not the
  `en` fallback.
- **Form-of entries are redirected to their lemma**: `hus` the verb is
  "imperative of huse", `lita` is "feminine singular of liten", one `bok`
  is "alternative form of bøk". Each is looked up again under its lemma and
  merges with the real lemma's candidate (IF4).
- `prefix`, `suffix`, `symbol` and `character` entries are dropped.
"""

from __future__ import annotations

from sqlalchemy import text

from adapters._paradigms import ParadigmBuilder, collapse_candidates, gender_class
from db.session import session_scope
from norwegian import detected_from, parse_query, query_variants
from pos import canonical_pos, is_dropped_source_pos
from registry import registry

# kaikki's gender column -> the article. An empty column is kaikki's
# "f or m" noun: either article, not a masculine default (IF7).
_ARTICLE_FOR_GENDER = {"m": "en", "f": "ei", "n": "et"}
_DEFAULT_ARTICLE = "en/ei"


def _matching_forms(forms: list[dict], *, has_all=frozenset(), has_none=frozenset()) -> str | None:
    """Every form matching the tag set, joined with " / " — kaikki can
    legitimately list several surface forms under one tag set (`hus`'s
    definite plural is both `husa` and `husene`)."""
    values = []
    for form in forms:
        tags = set(form.get("tags", []))
        if has_all <= tags and not (has_none & tags):
            value = form.get("form")
            if value and value not in values:
                values.append(value)
    return " / ".join(values) if values else None


def _fill_noun(builder: ParadigmBuilder, word: str, forms: list[dict]) -> None:
    builder.add("sg_indef", _matching_forms(forms, has_all={"indefinite", "singular"}) or word)
    builder.add("sg_def", _matching_forms(forms, has_all={"definite", "singular"}, has_none={"plural"}))
    builder.add("pl_indef", _matching_forms(forms, has_all={"indefinite", "plural"}))
    builder.add("pl_def", _matching_forms(forms, has_all={"definite", "plural"}))


def _fill_verb(builder: ParadigmBuilder, word: str, forms: list[dict]) -> None:
    builder.add("infinitiv", word)
    builder.add("presens", _matching_forms(forms, has_all={"present"}, has_none={"participle"}))
    builder.add("preteritum", _matching_forms(forms, has_all={"past"}, has_none={"participle"}))
    participle = _matching_forms(forms, has_all={"participle", "past"})
    builder.add("perfektum", participle)
    # kaikki has a SINGLE past participle, so `_nøytrum`/`_flertall` stay
    # absent rather than being copied from it (IF6).
    builder.add("perfektum_partisipp", participle)
    builder.add("presens_partisipp", _matching_forms(forms, has_all={"participle", "present"}))


def _fill_adjektiv(builder: ParadigmBuilder, word: str, forms: list[dict]) -> None:
    builder.add("positiv", word)
    builder.add("nøytrum", _matching_forms(forms, has_all={"neuter"}, has_none={"definite"}))
    # IF7: the PLURAL, not every `definite` form — it used to report
    # `lille / vesle / små / minste` for `liten`. `små` itself carries
    # `definite` AND `indefinite`, so `definite` cannot be excluded here;
    # the degree tags can.
    builder.add(
        "flertall",
        _matching_forms(forms, has_all={"plural"}, has_none={"comparative", "superlative"}),
    )
    builder.add("komparativ", _matching_forms(forms, has_all={"comparative"}))
    builder.add("superlativ", _matching_forms(forms, has_all={"superlative"}, has_none={"definite"}))


def _fill_adverb(builder: ParadigmBuilder, word: str, forms: list[dict]) -> None:
    builder.add("form", word)
    builder.add("komparativ", _matching_forms(forms, has_all={"comparative"}))
    builder.add("superlativ", _matching_forms(forms, has_all={"superlative"}, has_none={"definite"}))


_FILLERS = {
    "substantiv": _fill_noun,
    "verb": _fill_verb,
    "adjektiv": _fill_adjektiv,
    "adverb": _fill_adverb,
}

_SELECT = """
    SELECT e.word, e.pos, e.gender, e.forms, e.form_of
    FROM kaikki_entry e
    WHERE e.word = ANY(:variants)
       OR EXISTS (
           SELECT 1 FROM jsonb_array_elements(e.forms) f
           WHERE f->>'form' = ANY(:variants)
       )
"""

_SELECT_BY_WORD = """
    SELECT e.word, e.pos, e.gender, e.forms, e.form_of
    FROM kaikki_entry e WHERE e.word = ANY(:variants)
"""


class KaikkiAdapter:
    def lookup(self, input_dict: dict) -> dict:
        parsed = parse_query(input_dict["query"])
        head, particle = parsed.base, None

        with session_scope() as db:
            rows = db.execute(text(_SELECT), {"variants": query_variants(head)}).all()
            if not rows and parsed.particle:
                head, particle = parsed.head, parsed.particle
                rows = db.execute(text(_SELECT), {"variants": query_variants(head)}).all()

            builders: dict[tuple, ParadigmBuilder] = {}
            order: list[tuple] = []
            for row in rows:
                self._collect(db, builders, order, row, depth=0)

        candidates = collapse_candidates([builders[key].candidate(particle) for key in order])
        return {"detected": detected_from(parsed), "candidates": candidates}

    def _collect(self, db, builders, order, row, depth: int) -> None:
        word, raw_pos, gender, forms, form_of = row
        if is_dropped_source_pos(raw_pos):
            return
        if form_of and depth < 2:
            # IF7: a form-of entry is not a lemma. Look its lemma up and
            # let the real entry answer instead; the redirected candidate
            # then merges with it per IF4.
            targets = db.execute(
                text(_SELECT_BY_WORD), {"variants": [form_of]}
            ).all()
            if targets:
                for target in targets:
                    self._collect(db, builders, order, target, depth + 1)
                return
        pos = canonical_pos(raw_pos)
        filler = _FILLERS.get(pos or "")
        article = None
        if pos == "substantiv":
            article = _ARTICLE_FOR_GENDER.get(gender, _DEFAULT_ARTICLE)

        key = (word, pos, gender_class(article))
        builder = builders.get(key)
        if builder is None:
            builder = builders[key] = ParadigmBuilder(word, pos)
            order.append(key)
        builder.add_article(article)
        if filler is not None:
            filler(builder, word, forms or [])


def kaikki_entry_count(db) -> int:
    """Shared record-count source for every `kaikki` adapter — they all
    read the one imported `kaikki_entry` table (D-S4)."""
    return db.execute(text("SELECT count(*) FROM kaikki_entry")).scalar()


registry.register("inflections", "kaikki", KaikkiAdapter(), count=kaikki_entry_count)
