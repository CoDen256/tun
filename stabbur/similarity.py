"""
similarity.py — the three similar-notes signals (`similar-notes-merge`
design D1): spelling via `pg_trgm`, morphology via shared inflected
surface forms, and semantics via shared normalised translations.

Each signal is its own query, run on demand for one note — not an
all-pairs precomputation (design D2). A note matched by more than one
signal is still looked up once by `find_similar` below, carrying every
reason it matched for (tasks.md 3.5).
"""

from __future__ import annotations

import os
import re

from sqlalchemy import func, select, text

from db.models import Note

# design.md's Risks/Open Questions: the 0.4 threshold was measured on the
# import candidate store, not the real `notes` table, and may need
# revisiting — configurable rather than compiled in (tasks.md 3.1).
SIMILARITY_THRESHOLD = float(os.environ.get("STABBUR_SIMILAR_NOTES_THRESHOLD", "0.4"))

# The grammatical article (en/et/ei) is excluded from the morphology
# signal — sharing it would relate thousands of unrelated nouns (design
# D1, spec requirement).
_MORPHOLOGY_EXCLUDED_KEY = "article"

_LEADING_TRANSLATION_WORDS = ("a", "an", "the", "to")


def normalized_text_expr(column):
    """Article/infinitive-stripped, lowercased form of a text expression.
    Must match the migration's GIN index expression exactly (design D2;
    see `alembic/versions/88c04d15a436_similar_notes_pg_trgm.py`), so that
    `å oppleve` and `oppleve` compare as the same string and the index can
    serve the query."""
    stripped = func.regexp_replace(column, r"^å\s+", "")
    stripped = func.regexp_replace(stripped, r"^(en|et|ei)\s+", "")
    return func.lower(stripped)


def normalize_translation(value: str) -> str:
    """Lowercase, strip a single leading a/an/the/to (tasks.md 3.4)."""
    normalized = value.strip().lower()
    for prefix in _LEADING_TRANSLATION_WORDS:
        marker = f"{prefix} "
        if normalized.startswith(marker):
            return normalized[len(marker):]
    return normalized


def spelling_matches(db, note: Note) -> dict[str, float]:
    """note id -> trigram similarity score, for notes spelled alike.
    Excludes `listening` notes (sentence-length text; design non-goal)
    and notes of a different `source_lang` (non-goal, cheap to exclude)."""
    if note.type == "listening":
        return {}

    similarity_expr = func.similarity(normalized_text_expr(Note.text), normalized_text_expr(note.text))
    stmt = select(Note.id, similarity_expr).where(
        Note.id != note.id,
        Note.source_lang == note.source_lang,
        Note.type != "listening",
        Note.deleted_at.is_(None),
        similarity_expr >= SIMILARITY_THRESHOLD,
    )
    return {row[0]: float(row[1]) for row in db.execute(stmt).all()}


def morphology_matches(db, note: Note) -> set[str]:
    """note ids sharing an inflected surface form with `note`, excluding
    the `article` key."""
    values = {
        v
        for k, v in (note.inflections or {}).items()
        if k != _MORPHOLOGY_EXCLUDED_KEY and isinstance(v, str) and v
    }
    if not values:
        return set()

    stmt = text(
        """
        SELECT DISTINCT n.id
        FROM notes n, jsonb_each_text(n.inflections) kv
        WHERE n.id != :note_id
          AND n.source_lang = :source_lang
          AND n.deleted_at IS NULL
          AND kv.key != :excluded_key
          AND kv.value = ANY(:values)
        """
    )
    rows = db.execute(
        stmt,
        {
            "note_id": note.id,
            "source_lang": note.source_lang,
            "excluded_key": _MORPHOLOGY_EXCLUDED_KEY,
            "values": list(values),
        },
    )
    return {row[0] for row in rows}


def _meaning_texts(note: Note) -> list[str]:
    """Every gloss a note carries: its machine translations, plus (since
    stabbur-senses-model, amended by senses-editor-rehaul SR1: each
    `definition[lang]` is now a list of pills, not one joined string) each
    pill of every non-`nb` definition line of its senses. An `nb` definition
    is a Norwegian explanation, not a gloss, so it is not compared."""
    texts = [t.get("text") for t in (note.translations or []) if isinstance(t, dict)]
    for sense in note.senses or []:
        for lang, pills in ((sense or {}).get("definition") or {}).items():
            if lang != "nb" and isinstance(pills, list):
                texts += [p for p in pills if isinstance(p, str)]
    return [t for t in texts if t and t.strip()]


def semantic_matches(db, note: Note) -> set[str]:
    """note ids sharing a normalised gloss (translation or sense definition)
    with `note`."""
    normalized = {normalize_translation(t) for t in _meaning_texts(note)}
    if not normalized:
        return set()

    stmt = text(
        """
        SELECT DISTINCT n.id
        FROM notes n, LATERAL (
            SELECT t->>'text' AS gloss FROM jsonb_array_elements(n.translations) t
            UNION ALL
            -- senses-editor-rehaul SR1: `definition[lang]` is a JSON array of
            -- pills, not a " / "-joined string — unnest the array directly.
            SELECT btrim(pill.value)
            FROM jsonb_array_elements(n.senses) s,
                 jsonb_each(COALESCE(s->'definition', '{}'::jsonb)) d,
                 jsonb_array_elements_text(d.value) pill
            WHERE d.key <> 'nb'
        ) g
        WHERE n.id != :note_id
          AND n.source_lang = :source_lang
          AND n.deleted_at IS NULL
          AND lower(regexp_replace(g.gloss, '^(a|an|the|to)\\s+', '')) = ANY(:normalized)
        """
    )
    rows = db.execute(
        stmt, {"note_id": note.id, "source_lang": note.source_lang, "normalized": list(normalized)}
    )
    return {row[0] for row in rows}


# notes-additional-features NA5 / D175: a fourth related-notes signal.
# Two word notes are related when the headword (or, lacking one, the text)
# or a variant of one equals the headword or a variant of the other, with at
# least one VARIANT involved — compared as the spelling signal compares
# texts (`normalized_text_expr`: leading `å` and article stripped,
# lowercased). It only ever relates; `find_identical` never reads variants,
# so a shared variant cannot make two notes identical.
_SPELLING_INFINITIVE = re.compile(r"^å\s+")
_SPELLING_ARTICLE = re.compile(r"^(en|et|ei)\s+")


def spelling_form(value) -> str:
    """The Python twin of `normalized_text_expr` (plus whitespace trim)."""
    if not isinstance(value, str):
        return ""
    s = " ".join(value.split())
    s = _SPELLING_INFINITIVE.sub("", s)
    s = _SPELLING_ARTICLE.sub("", s)
    return s.lower().strip()


def _variant_forms(note: Note) -> set[str]:
    return {
        f
        for f in (spelling_form((v or {}).get("headword")) for v in (note.variants or []) if isinstance(v, dict))
        if f
    }


def variant_matches(db, note: Note) -> set[str]:
    """note ids sharing a spelling with `note` through a variant (either
    side's). Word notes only — `variants` is a word-type field, hidden (and
    so ignored here) on every other type."""
    if note.type != "word":
        return set()
    own = spelling_form(note.headword or note.text)
    mine_variants = _variant_forms(note)
    mine_all = mine_variants | ({own} if own else set())
    if not mine_all:
        return set()
    stmt = text(
        """
        SELECT n.id FROM notes n
        WHERE n.id != :note_id
          AND n.source_lang = :source_lang
          AND n.deleted_at IS NULL
          AND n.type = 'word'
          AND (
            lower(btrim(regexp_replace(regexp_replace(btrim(COALESCE(NULLIF(n.headword, ''), n.text)),
                  '^å\\s+', ''), '^(en|et|ei)\\s+', ''))) = ANY(:mine_variants)
            OR EXISTS (
              SELECT 1 FROM jsonb_array_elements(n.variants) v
              WHERE jsonb_typeof(v) = 'object'
                AND lower(btrim(regexp_replace(regexp_replace(btrim(COALESCE(v->>'headword', '')),
                      '^å\\s+', ''), '^(en|et|ei)\\s+', ''))) = ANY(:mine_all)
            )
          )
        """
    )
    rows = db.execute(
        stmt,
        {
            "note_id": note.id,
            "source_lang": note.source_lang,
            # never an empty array (its element type would be unknown);
            # "" matches nothing, as a normalised spelling is never empty.
            "mine_variants": list(mine_variants) or [""],
            "mine_all": list(mine_all),
        },
    )
    return {row[0] for row in rows}


def find_similar(db, note: Note) -> list[dict]:
    """Every note related to `note` by at least one signal, each appearing
    once with every signal that matched it (tasks.md 3.5/3.6)."""
    spelling = spelling_matches(db, note)
    morphology = morphology_matches(db, note)
    semantic = semantic_matches(db, note)
    variant = variant_matches(db, note)

    signals_by_id: dict[str, dict] = {}
    for note_id, score in spelling.items():
        signals_by_id.setdefault(note_id, {})["spelling"] = score
    for note_id in morphology:
        signals_by_id.setdefault(note_id, {})["morphology"] = True
    for note_id in semantic:
        signals_by_id.setdefault(note_id, {})["semantic"] = True
    for note_id in variant:
        signals_by_id.setdefault(note_id, {})["variant"] = True

    if not signals_by_id:
        return []

    matched_notes = db.scalars(select(Note).where(Note.id.in_(signals_by_id.keys()))).all()
    by_id = {n.id: n for n in matched_notes}

    return [
        {"note": by_id[note_id], "signals": signals}
        for note_id, signals in signals_by_id.items()
        if note_id in by_id
    ]


# ------------------------------------------------------------ identical --
# stabbur-duplicates design D1: "identical" is a fourth, strict signal —
# not a threshold on the spelling score. Two notes are identical when they
# share type and source_lang, are not deleted, and either their normalised
# texts are equal ("same text") or one's normalised text equals a non-article
# inflection value of the other ("form of").
#
# The normalisation lives in Python ONLY, and both paths — one note's
# identical set (the editor banner) and every group at once (the Duplicates
# page) — call it, so the two can never disagree. The notes table is in the
# low thousands; loading (id, text, inflections) for one type is cheap, so no
# expression index and no stored key (design D1: on demand, like D2 of
# similar-notes-merge).

_IDENTITY_INFINITIVE = re.compile(r"^å\s+")
_IDENTITY_ARTICLE = re.compile(r"^(en|et|ei|den|det)\s+")
_IDENTITY_REFLEXIVE = re.compile(r"\s+seg$")
# Punctuation = anything that is neither a word character nor whitespace
# (Unicode-aware, so æ/ø/å survive); the underscore counts as punctuation.
_IDENTITY_PUNCT = re.compile(r"[^\w\s]|_")
_WS = re.compile(r"\s+")


def identity_key(value) -> str:
    """lowercase -> strip punctuation -> collapse whitespace -> strip a
    leading `å` -> strip a leading article -> strip a trailing `seg`.
    Punctuation goes first so "Det går bra!" and "vaske seg." reach the
    prefix/suffix rules in their bare form. Returns "" for nothing usable."""
    if not isinstance(value, str):
        return ""
    s = value.lower()
    s = _IDENTITY_PUNCT.sub("", s)
    s = _WS.sub(" ", s).strip()
    s = _IDENTITY_INFINITIVE.sub("", s)
    s = _IDENTITY_ARTICLE.sub("", s)
    s = _IDENTITY_REFLEXIVE.sub("", s)
    return s.strip()


def identity_forms(inflections) -> dict[str, str]:
    """normalised surface form -> the first inflection key holding it,
    excluding the `article` entry (as the morphology signal does). Values
    are normalised with `identity_key` too, so a stored `å vaske` / `har`
    prefix never hides a match."""
    forms: dict[str, str] = {}
    for key, value in (inflections or {}).items():
        if key == _MORPHOLOGY_EXCLUDED_KEY:
            continue
        form = identity_key(value)
        if form and form not in forms:
            forms[form] = key
    return forms


def identical_reason(a_text, a_inflections, b_text, b_inflections) -> dict | None:
    """Why note A and note B are identical, from A's point of view, or None.
    Type/source_lang equality is the caller's job.
      {"kind": "same_text", "key": k}
      {"kind": "form_of", "form": <text of the inflected note>,
       "of": <text of the note whose table holds it>, "slot": <inflection key>}"""
    ka, kb = identity_key(a_text), identity_key(b_text)
    if not ka or not kb:
        return None
    if ka == kb:
        return {"kind": "same_text", "key": ka}
    slot = identity_forms(b_inflections).get(ka)
    if slot:
        return {"kind": "form_of", "form": a_text, "of": b_text, "slot": slot}
    slot = identity_forms(a_inflections).get(kb)
    if slot:
        return {"kind": "form_of", "form": b_text, "of": a_text, "slot": slot}
    return None


def _identity_candidates(db, type_: str, source_lang: str):
    """(id, text, inflections) of every live note of that type/language —
    only the columns the match needs; full rows are loaded for matches only."""
    stmt = select(Note.id, Note.text, Note.inflections).where(
        Note.type == type_,
        Note.source_lang == source_lang,
        Note.deleted_at.is_(None),
    )
    return db.execute(stmt).all()


def find_identical(db, *, text: str, type_: str, source_lang: str, inflections=None, exclude_id=None) -> list[dict]:
    """Every note identical to the given values — a stored note's, or an
    unsaved form's (design D1: a new note sends its typed values). Each
    match is {"note": Note, "reason": {...}} with the reason worded from
    the given values' side."""
    if not identity_key(text):
        return []
    reasons = {}
    for other_id, other_text, other_inflections in _identity_candidates(db, type_, source_lang):
        if exclude_id is not None and other_id == exclude_id:
            continue
        reason = identical_reason(text, inflections, other_text, other_inflections)
        if reason:
            reasons[other_id] = reason
    if not reasons:
        return []
    rows = db.scalars(select(Note).where(Note.id.in_(reasons.keys()))).all()
    return [{"note": n, "reason": reasons[n.id]} for n in rows]


def identical_groups(db) -> list[dict]:
    """Every group of mutually identical notes: connected components of the
    identical relation (design D1), computed in one pass per
    (type, source_lang). Each group is {"key", "type", "source_lang",
    "notes": [Note, ...]} with at least two notes."""
    notes = list(db.scalars(select(Note).where(Note.deleted_at.is_(None))).all())
    parent = {n.id: n.id for n in notes}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    by_bucket: dict[tuple, list[Note]] = {}
    for n in notes:
        by_bucket.setdefault((n.type, n.source_lang), []).append(n)

    keys = {n.id: identity_key(n.text) for n in notes}
    for bucket in by_bucket.values():
        by_key: dict[str, list[str]] = {}
        for n in bucket:
            if keys[n.id]:
                by_key.setdefault(keys[n.id], []).append(n.id)
        for ids in by_key.values():
            for other in ids[1:]:
                union(ids[0], other)
        for n in bucket:
            if not keys[n.id]:
                continue  # as identical_reason: an empty key matches nothing
            for form in identity_forms(n.inflections):
                for other in by_key.get(form, ()):
                    if other != n.id:
                        union(n.id, other)

    members: dict[str, list[Note]] = {}
    for n in notes:
        members.setdefault(find(n.id), []).append(n)

    groups = []
    for group in members.values():
        if len(group) < 2:
            continue
        # The group's key: the most common normalised text among its
        # members, ties broken by the shortest (the base form, "hus" over
        # "huset"), then alphabetically — stable across reloads.
        counts: dict[str, int] = {}
        for n in group:
            if keys[n.id]:
                counts[keys[n.id]] = counts.get(keys[n.id], 0) + 1
        key = sorted(counts, key=lambda k: (-counts[k], len(k), k))[0]
        groups.append({"key": key, "type": group[0].type, "source_lang": group[0].source_lang, "notes": group})
    return groups
