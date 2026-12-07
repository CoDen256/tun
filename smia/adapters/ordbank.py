"""
adapters/ordbank.py — the `ordbank` /inflections provider: a reverse lookup
against the imported Norsk Ordbank tables (D-S4: a provider can be a query
against an imported dataset, not just a live call).

## Reverse lookup

A surface form (`OPPSLAG`) appears in `ordbank_fullform` under one or more
`(lemma_id, paradigme_id)` pairs — `skinner` matches a verb lemma (two
alternative paradigms) and a noun lemma (masculine/feminine gender
variants). Building a candidate fetches *every* fullform row of the pair,
not only the row the query matched, so the whole paradigm is filled.

## What this change rebuilt (design IF4-IF7)

- **Candidate identity is lemma × PoS × gender class**, not
  lemma × paradigm: a lemma's masculine and feminine paradigms merge into
  one `en/ei` candidate, alternative paradigms merge their variants into
  the slot (`kastet/kasta`), and only `et` splits off. Two different lemmas
  spelled the same stay separate — they have different `lemma_id`s.
- **Participles are kept**: `partisipp_hanhun` / `_intet` / `_flertall`
  (`_bestemt` equals `_flertall` and is dropped) and `partisipp_presens`
  fill the verb shape's new slots.
- **A non-core word class gets its canonical name** (`determinativ`,
  `pronomen`, `preposisjon`, …) instead of the raw first ORDKLASSE token,
  and an empty paradigm.

Imperative, passive and the pronoun case forms stay dropped.
"""

from __future__ import annotations

from sqlalchemy import text

from adapters._paradigms import ParadigmBuilder, collapse_candidates, gender_class
from db.session import session_scope
from norwegian import detected_from, parse_query, query_variants
from pos import canonical_pos
from registry import registry

# BOY_GRUPPE -> (pos, {ordbok_tekst: slot})
_SLOT_MAPS: dict[str, tuple[str, dict[str, str]]] = {
    "substantiv": ("substantiv", {
        "entall_ubestemt": "sg_indef",
        "entall_bestemt": "sg_def",
        "flertall_ubestemt": "pl_indef",
        "flertall_bestemt": "pl_def",
    }),
    "substantiv, ubøy": ("substantiv", {"subst": "sg_indef"}),
    "verb, normal": ("verb", {
        "infinitiv": "infinitiv",
        "presens": "presens",
        "preteritum": "preteritum",
        "supinum": "perfektum",
        "partisipp_hanhun": "perfektum_partisipp",
        "partisipp_intet": "perfektum_partisipp_nøytrum",
        "partisipp_flertall": "perfektum_partisipp_flertall",
        "partisipp_presens": "presens_partisipp",
    }),
    "verb, s-verb": ("verb", {
        "infinitiv": "infinitiv",
        "presens": "presens",
        "preteritum": "preteritum",
        "supinum": "perfektum",
    }),
    "verb, ubøy": ("verb", {"verb": "infinitiv"}),
    "adjektiv": ("adjektiv", {
        "entall_hanhun": "positiv",
        "entall_intet": "nøytrum",
        "flertall": "flertall",
        "grad_komparativ": "komparativ",
        "grad_superlativ": "superlativ",
    }),
    "adjektiv, ulik m/f": ("adjektiv", {
        "entall_han": "positiv",
        "entall_intet": "nøytrum",
        "flertall": "flertall",
        "grad_komparativ": "komparativ",
        "grad_sup": "superlativ",
    }),
    # An adjective that also functions as its own adverb, inflecting for
    # degree (`fort`/`fortere`/`fortest`).
    "adjektiv, adverbtype": ("adverb", {
        "grad_pos": "form",
        "grad_komparativ": "komparativ",
        "grad_superlativ": "superlativ",
    }),
    "adverb": ("adverb", {"adv": "form"}),
}

# ORDKLASSE substrings -> the noun's article, in priority order.
_GENDER_ARTICLES = (("mask", "en"), ("fem", "ei"), ("nøyt", "et"))


def _article_for(ordklasse: str) -> str:
    for marker, article in _GENDER_ARTICLES:
        if marker in ordklasse:
            return article
    # Unspecified/common gender (plain `subst appell`, `subst prop`).
    return "en"


def _pos_for(ordklasse: str) -> str | None:
    """A word class with no inflection shape (pronomen, determinativ,
    preposisjon, …) still gets its canonical name (IF8) — the raw first
    ORDKLASSE token is ordbank's spelling, not the API's."""
    return canonical_pos(ordklasse.split(" ")[0])


class OrdbankAdapter:
    def lookup(self, input_dict: dict) -> dict:
        parsed = parse_query(input_dict["query"])
        # A particle verb is looked up on its head verb and the particle is
        # carried through every form (IF2) — unless the provider holds the
        # multi-word headword itself, which is tried first.
        head, particle = parsed.base, None
        with session_scope() as db:
            if parsed.particle and not self._has_form(db, parsed.base):
                head, particle = parsed.head, parsed.particle

            variants = query_variants(head)
            pairs = db.execute(
                text(
                    """
                    SELECT DISTINCT lemma_id, paradigme_id
                    FROM ordbank_fullform
                    WHERE oppslag = ANY(:variants)
                    """
                ),
                {"variants": variants},
            ).all()

            builders: dict[tuple, ParadigmBuilder] = {}
            order: list[tuple] = []
            for lemma_id, paradigme_id in pairs:
                self._collect(db, builders, order, lemma_id, paradigme_id)

        candidates = collapse_candidates([builders[key].candidate(particle) for key in order])
        return {"detected": detected_from(parsed), "candidates": candidates}

    def _has_form(self, db, word: str) -> bool:
        return bool(
            db.execute(
                text("SELECT 1 FROM ordbank_fullform WHERE oppslag = ANY(:v) LIMIT 1"),
                {"v": query_variants(word)},
            ).first()
        )

    def _collect(self, db, builders, order, lemma_id, paradigme_id) -> None:
        lemma_row = db.execute(
            text("SELECT grunnform FROM ordbank_lemma WHERE lemma_id = :id"), {"id": lemma_id}
        ).first()
        paradigme_row = db.execute(
            text("SELECT boy_gruppe, ordklasse FROM ordbank_paradigme WHERE paradigme_id = :id"),
            {"id": paradigme_id},
        ).first()
        if lemma_row is None or paradigme_row is None:
            return
        grunnform = lemma_row[0]
        boy_gruppe, ordklasse = paradigme_row

        mapping = _SLOT_MAPS.get(boy_gruppe)
        if mapping is None:
            pos, slot_to_key = _pos_for(ordklasse), {}
        else:
            pos, slot_to_key = mapping

        article = _article_for(ordklasse) if pos == "substantiv" else None
        key = (lemma_id, pos, gender_class(article))
        builder = builders.get(key)
        if builder is None:
            builder = builders[key] = ParadigmBuilder(grunnform, pos)
            order.append(key)
        builder.add_article(article)

        if not slot_to_key:
            return

        form_rows = db.execute(
            text(
                """
                SELECT b.ordbok_tekst, ff.oppslag
                FROM ordbank_fullform ff
                JOIN ordbank_boying b ON b.boy_gruppe = :boy_gruppe AND b.boy_nummer = ff.boy_nummer
                WHERE ff.lemma_id = :lemma_id AND ff.paradigme_id = :paradigme_id
                """
            ),
            {"boy_gruppe": boy_gruppe, "lemma_id": lemma_id, "paradigme_id": paradigme_id},
        ).all()
        for ordbok_tekst, oppslag in form_rows:
            slot = slot_to_key.get(ordbok_tekst)
            if slot is not None:
                builder.add(slot, oppslag)


def _ordbank_count(db) -> int:
    return db.execute(text("SELECT count(*) FROM ordbank_fullform")).scalar()


registry.register("inflections", "ordbank", OrdbankAdapter(), count=_ordbank_count)
