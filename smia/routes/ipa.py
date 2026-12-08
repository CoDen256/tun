"""
routes/ipa.py — `/ipa`'s own route. It keeps its own view function (rather
than `routes/generic.py`'s factory) because one request can create several
cache resources: a phrase that no provider holds is assembled **in smia**
from its words, and each word is its own reusable cache row.

The response shape is one flat list (design P1, as amended 2026-12-06):

    {provider, query, candidates: [{ipa, dialect, notation, pos?, place?,
                                    partial?}, ...]}

- `dialect` is one of `standard, east, southwest, west, central, north`,
  and the candidates appear in that order. A dialect the provider has no
  data for contributes no candidate; dialects are never merged.
- the `mode` / `tokens` / `joined` shapes and the `variety` string are
  gone, along with `groups`. `tokens` went with `ipa-afterfixes` PA6: it
  duplicated the joined `ipa`, and a computed phrase accent would have made
  it a second thing to keep consistent with the first.

A phrase the provider has no whole entry for is assembled here, and the
assembly is NOT a concatenation of citation forms (`ipa-afterfixes` PA3):
every word's own accent is removed and exactly one computed accent is
placed, chosen by the candidate's dialect. See `ipa_dialects.py` for the
rule and its sources. The caller's `pos` hint reaches the head only (PA4),
and the head's `pos` becomes the phrase's.

Inside one dialect the order is (P2): the caller's `pos` hint first, then
phonetic before phonemic, then a main pronunciation before an alternative
one, then region-wide before place-tagged, then the provider's own order.
There is no `best` flag — the order IS the priority, and the caller takes
the first candidate of the dialect it prefers.

That order is applied **on the way out**, after the cache read (D3): what
a row holds is the provider's own answer in the canonical row shape
(`canonical_ipa_payload` — merged, hint-free), so one caller's `pos` hint
can never reach the next hint-free caller, and a word's row written by the
phrase loop is the same row a direct lookup of that word writes.

A `ProviderLookupError` at any stage propagates as a 502; an
`UnsupportedPairError` — the caller naming a language the provider does
not serve — as a 400.
"""

from __future__ import annotations

from flask import jsonify, request
from sqlalchemy.dialects.postgresql import insert as pg_insert

from cache import (
    ProviderLookupError,
    UnsupportedPairError,
    fetch_by_id,
    input_hash,
    resource_id,
    run_lookup,
)
from db.models import LookupCache
from db.session import session_scope
from ipa_dialects import (
    COMPOUND_ACCENT,
    DIALECT_PHRASE_ACCENT,
    DIALECTS,
    DIALECT_ORDER,
)
from ipa_notation import SECONDARY_STRESS, STRESS_UNKNOWN, TONE_1, TONE_2, normalise
from norwegian import parse_query, query_variants
from pos import InvalidPosHintError, parse_pos_hint
from registry import ProviderRequiredError, UnknownProviderError, registry

# PA11: every decision in `ipa-afterfixes` changes the stored string, so a
# row written before it must be unreachable. Same mechanism AF9 used for
# `/inflections` — the version is part of the cache INPUT, so the id differs
# and nothing has to be purged by hand. It is carried by the per-word rows
# too: those hold the old `'`/`"` marks as well.
IPA_CACHE_VERSION = 2


def _cache_input(query: str, lang: str, *, assembled: bool = False) -> dict:
    """The cache identity of a lookup.

    An ASSEMBLED phrase is a different artifact from the provider's own
    answer for the same string, and the two must not share an id. smia's
    assembly of `glede seg` and nst's (empty) whole-phrase answer for
    `glede seg` both key on that string; when they collided, the request's
    own assembled row was found by the next request's whole-phrase probe and
    returned as though the provider held the phrase — serving the hint-free
    assembly and losing the dialect-reduced word forms (`²gleːd` -> `²gleːdə`
    in central)."""
    key = {"query": query, "lang": lang, "v": IPA_CACHE_VERSION}
    if assembled:
        key["assembled"] = True
    return key


_NOTATION_RANK = {"phonetic": 0, "phonemic": 1}
_SOURCE_RANK = {"main": 0, "newwords": 1, "alt": 2}


def _pos_values(candidate: dict) -> list:
    value = candidate.get("pos")
    if value is None:
        return []
    return list(value) if isinstance(value, (list, tuple)) else [value]


def _in_dialect_key(index: int, candidate: dict, pos_hint: list[str]):
    pos_match = bool(pos_hint) and any(p in pos_hint for p in _pos_values(candidate))
    return (
        bool(candidate.get("partial")),          # a partial candidate sorts last
        not pos_match,                           # 1. the caller's hint
        _NOTATION_RANK.get(candidate.get("notation"), 2),  # 2. phonetic first
        _SOURCE_RANK.get(candidate.get("source", "main"), 3),  # 3. main before alternative
        bool(candidate.get("place")),            # 4. region-wide before place-tagged
        index,                                   # 5. the provider's own order
    )


def order_ipa_candidates(candidates: list, pos_hint: list[str]) -> list:
    """Fixed dialect order outside, P2's five keys inside each dialect."""
    indexed = list(enumerate(candidates))
    return [
        candidate
        for _index, candidate in sorted(
            indexed,
            key=lambda item: (
                DIALECT_ORDER.get(item[1].get("dialect"), len(DIALECTS)),
                _in_dialect_key(item[0], item[1], pos_hint),
            ),
        )
    ]


def order_ipa_payload(payload: dict, pos_hint: list[str], _article=None) -> dict:
    if not isinstance(payload, dict) or not isinstance(payload.get("candidates"), list):
        return payload
    return {**payload, "candidates": order_ipa_candidates(payload["candidates"], pos_hint)}


def _merge_candidates(candidates: list[dict]) -> list[dict]:
    """Identical `ipa` inside ONE dialect collapses into one candidate and
    the `pos` lists union (P2): one transcription routinely serves several
    parts of speech (`"tœmːər` is both the verb and the plural noun)."""
    merged: dict[tuple, dict] = {}
    order: list[tuple] = []
    for candidate in candidates:
        key = (candidate.get("ipa"), candidate.get("dialect"), candidate.get("place"))
        existing = merged.get(key)
        if existing is None:
            merged[key] = dict(candidate)
            order.append(key)
            continue
        if candidate.get("notation") == "phonetic":
            existing["notation"] = "phonetic"
        if _SOURCE_RANK.get(candidate.get("source", "main"), 3) < _SOURCE_RANK.get(
            existing.get("source", "main"), 3
        ):
            existing.pop("source", None)
        for value in _pos_values(candidate):
            pos_list = existing.setdefault("pos", [])
            if value not in pos_list:
                pos_list.append(value)
    return [merged[key] for key in order]


def canonical_ipa_payload(payload: dict, input_dict: dict | None = None) -> dict:
    """The ONE shape an `/ipa` cache row ever holds, whichever path wrote
    it — a direct single-word `POST /ipa`, or the per-word loop of a phrase
    that had to be assembled.

    Identical transcriptions inside a dialect are merged (P2), the
    candidates are put in the hint-FREE P2 order, and `query` is stamped
    from the row's own input. Everything here is structural; nothing here
    depends on the caller's `pos` hint, which is applied after the cache
    read (D3) on the way out.

    It is applied before anything is persisted, so a word's row written by
    the phrase path and the row written by a direct lookup of that word are
    the same row — which is what makes the phrase path's rows reusable
    (task 5.2) instead of a half-built shape poisoning later callers.
    Idempotent: merging a merged list and re-sorting a sorted one change
    nothing, so it is safe to run again on the way out.
    """
    if not isinstance(payload, dict) or not isinstance(payload.get("candidates"), list):
        return payload
    out = {**payload, "candidates": order_ipa_candidates(_merge_candidates(payload["candidates"]), [])}
    if input_dict is not None and "query" in input_dict:
        out["query"] = input_dict["query"]
    return out


def _out(payload: dict, pos_hint: list[str], query: str | None = None) -> dict:
    """The response, built from a payload that may have just come out of
    the cache: the canonical shape (idempotent, and it repairs a row
    written before this was applied on write), then P2's hint ordering —
    AFTER the cache read, exactly as `routes/generic.py:_out` does it."""
    out = canonical_ipa_payload(payload)
    out = order_ipa_payload(out, pos_hint)
    if query is not None:
        out = {**out, "query": query}
    return out


# --- phrase assembly (design P3, amended by `ipa-afterfixes` PA3-PA6) -----

# Reflexive pronouns are clitics, never the accent bearer. `glede seg` is a
# reflexive verb, not a particle verb: nothing in it can carry a particle
# accent, so the head keeps its own lexical accent (PA3).
_REFLEXIVES = {"seg", "meg", "deg", "oss", "dere", "hverandre"}

_PRIMARY_MARKS = (TONE_1, TONE_2, STRESS_UNKNOWN)


def _phrase_words(text: str) -> tuple[list[str], int | None]:
    """`(words, accent_index)` for a query, read exactly as `/inflections`
    reads it (PA5): the head and its particle are transcribed, while `\u00e5`, a
    leading article and a parenthesised complement are absent entirely.

    `accent_index` is the word that carries the one computed phrase accent
    (PA3), and it is `None` when NO phrase accent applies:

    - a particle verb -> the last non-reflexive particle word (`ta opp`,
      `legge seg ned`), and the dialect rule decides which end carries it;
    - a reflexive-only verb (`glede seg`) -> `0`, the head, which keeps the
      accent the provider gave it rather than being forced to `²`;
    - anything else -> `None`. PA3 is a rule about PARTICLE VERBS. A
      multi-word query that is not one (`en stor bil`, `god morgen`) has no
      phrase accent we can derive, so every word keeps its own citation
      mark and nothing is deaccented. Answering those confidently with a
      verb-shaped accent would assert prosody we have no rule for; they are
      outside the headword contract stabbur calls under (PA5)."""
    parsed = parse_query(text)
    words = parsed.base.split()
    if not words:
        return [], None
    if len(words) == 1:
        return words, None

    if not parsed.particle:
        return words, None

    accent_index = 0
    for offset, word in enumerate(words[1:], start=1):
        if word.lower() not in _REFLEXIVES:
            accent_index = offset
    return words, accent_index


def _deaccent(ipa: str) -> str:
    """Every PRIMARY accent mark removed. Secondary stress `ˌ` is kept: it
    is NOFABET-derived data about the word's internal structure (PA1), not
    the phrase accent this module computes, and a compound keeps it even
    when the phrase accent sits elsewhere (`²jɛnːɔmˌføːrə`)."""
    out = ipa or ""
    for mark in _PRIMARY_MARKS:
        out = out.replace(mark, "")
    return out


def _place_accent(ipa: str, mark: str) -> str:
    """`ipa` with its primary accent replaced by `mark`, IN PLACE — so the
    computed phrase accent lands on the syllable the provider marked as
    stressed, not at the front of the string. `ˌ` is preserved (PA1)."""
    if not ipa:
        return ipa
    kept: list[str] = []
    position: int | None = None
    for char in ipa:
        if char in _PRIMARY_MARKS:
            if position is None:
                position = len(kept)
            continue
        kept.append(char)
    bare = "".join(kept)
    index = 0 if position is None else position
    return bare[:index] + mark + bare[index:]


def _pick_for_dialect(candidates: list[dict], dialect: str, pos_hint: list[str]):
    """The word's first candidate in that dialect under P2's order."""
    pool = [c for c in candidates if c.get("dialect") == dialect]
    if not pool:
        return None
    return order_ipa_candidates(pool, pos_hint)[0]


def _assemble(
    word_candidates: list[tuple[str, list]],
    pos_hint: list[str],
    accent_index: int | None,
) -> list[dict]:
    """One assembled candidate per dialect that has at least one word
    (never the cartesian product of the per-word alternatives, P3.3).

    The caller's `pos` hint reaches the HEAD only (PA4) — a particle or a
    reflexive picked under a `verb` hint would otherwise resolve to the
    provider's verb-tagged row (`seg` -> `\u00b9se\u02d0g` instead of `\u00b9s\u00e6\u0361\u026a`).

    Every word's citation accent is removed and exactly ONE computed accent
    is placed, chosen by the dialect (PA3). The candidate carries the head's
    `pos`, narrowed to the hint when one was given (PA4), and no `tokens`
    (PA6)."""
    assembled: list[dict] = []
    for dialect in DIALECTS:
        # A real particle is what makes this a particle verb and triggers the
        # dialect rule. `accent_index == 0` is a reflexive-only phrase like
        # `glede seg`: the head keeps the lexical accent the provider gave
        # it (`mark = None`) and the clitic is deaccented. `accent_index is
        # None` is not a particle verb at all — no word is touched.
        if accent_index:
            if DIALECT_PHRASE_ACCENT.get(dialect, COMPOUND_ACCENT) == COMPOUND_ACCENT:
                bearer, mark = 0, TONE_2
            else:
                bearer, mark = accent_index, STRESS_UNKNOWN
        elif accent_index == 0:
            bearer, mark = 0, None
        else:
            bearer, mark = None, None

        parts: list[str] = []
        partial = False
        any_hit = False
        head_pos: list[str] = []
        for index, (word, candidates) in enumerate(word_candidates):
            picked = _pick_for_dialect(
                candidates, dialect, pos_hint if index == 0 else []
            )
            if picked is None:
                # P3.6: the gap is visible, the candidate is flagged, and
                # nothing is filled from another dialect or provider.
                partial = True
                parts.append("\u2026")
                continue
            any_hit = True
            if index == 0:
                head_pos = _pos_values(picked)
            ipa = picked["ipa"]
            if bearer is None:
                pass                      # not a particle verb: nothing computed
            elif index != bearer:
                ipa = _deaccent(ipa)
            elif mark is not None:
                ipa = _place_accent(ipa, mark)
            parts.append(ipa)
        if not any_hit:
            continue
        # F4/PA3: when the bearer word itself is the missing one, no accent
        # was placed. The candidate is already flagged `partial`, and
        # putting the mark on some other word would assert a prosody the
        # rule does not license.
        candidate = {
            "ipa": " ".join(parts),
            "dialect": dialect,
            "notation": "phonemic",
        }
        pos_values = [p for p in head_pos if not pos_hint or p in pos_hint] or head_pos
        if pos_values:
            candidate["pos"] = pos_values
        if partial:
            candidate["partial"] = True
        assembled.append(candidate)
    return assembled


def _resolve(db, provider: str, text: str, lang: str, pos_hint: list[str], force_refresh: bool,
             words: list[str] | None = None, accent_index: int | None = None) -> dict:
    # 1. A whole-phrase entry from the provider is used as is, and nothing
    #    is assembled (P3.1) — crossing the norwegian-input query variants,
    #    so `en kalv` tries `en kalv` then `kalv` as a phrase.
    #    The query is read with the shared `parse_query` first (PA5), so the
    #    provider is asked for the head and its particle only — `\u00e5`, a leading
    #    article and a parenthesised complement never reach it.
    if words is None:
        words, accent_index = _phrase_words(text)
    lookup_text = " ".join(words) or text

    first_variant: list[dict] | None = None
    for index, variant in enumerate(query_variants(lookup_text)):
        payload, _rid, _cached = run_lookup(
            db, "ipa", provider, _cache_input(variant, lang),
            force_refresh=force_refresh, canonical_payload=canonical_ipa_payload,
        )
        candidates = payload["candidates"]
        if index == 0:
            first_variant = candidates
        if candidates:
            return {"provider": provider, "query": text, "candidates": candidates}

    if len(words) <= 1:
        # A single-token input never splits (P3): whatever the phrase
        # attempt on the caller's own text produced, including nothing.
        return {"provider": provider, "query": text, "candidates": first_variant or []}

    # 2. Per word, in each dialect independently. Each word's row is
    #    written through `canonical_ipa_payload`, so it is indistinguishable
    #    from the row a direct lookup of that word writes.
    word_candidates = []
    for word in words:
        payload, _rid, _cached = run_lookup(
            db, "ipa", provider, _cache_input(word, lang),
            force_refresh=force_refresh, canonical_payload=canonical_ipa_payload,
        )
        word_candidates.append((word, payload["candidates"]))

    # A phrase is assembled TWICE, and the two copies have different jobs
    # (2026-12-06). PA4 applies the caller's `pos` hint to the head; D3 and
    # the candidate-contract require every cached
    # row to be hint-free; and `lookup-cache` requires the request's own
    # assembled result to be cached and retrievable by `GET`. All three hold
    # only if the row and the response are assembled separately:
    #
    #   `_canonical_candidates` — assembled with NO hint, and persisted.
    #   `candidates`            — assembled with the caller's hint, returned.
    #
    # Re-assembling per request costs no provider call: the per-word rows
    # above are themselves cached.
    return {
        "provider": provider, "query": text,
        "candidates": _assemble(word_candidates, pos_hint, accent_index),
        "_canonical_candidates": _assemble(word_candidates, [], accent_index),
    }


def _post():
    body = request.get_json(silent=True) or {}
    if "gender" in body:
        return jsonify({
            "error": "unknown field: gender — a gender hint is the article inside query (en/ei/et)"
        }), 400
    if "lemma" in body:
        # PA8: homographs `pos` cannot separate are returned as they are. No
        # lemma filter exists, and accepting the field silently would let a
        # caller believe it had narrowed the answer.
        return jsonify({
            "error": "unknown field: lemma — /ipa does not filter by lemma; query the headword instead"
        }), 400
    if "query" not in body or "lang" not in body:
        return jsonify({"error": "query and lang are required"}), 400
    text, lang = body["query"], body["lang"]
    try:
        pos_hint = parse_pos_hint(body.get("pos"))
    except InvalidPosHintError as exc:
        return jsonify({"error": str(exc)}), 400
    # The text's own PoS signal (`å stille` is a verb) backs the explicit
    # hint up, exactly as /inflections reads it (IF2).
    if not pos_hint:
        text_pos = parse_query(text).pos
        pos_hint = [text_pos] if text_pos else []

    requested_provider = body.get("provider")
    force_refresh = bool(body.get("forceRefresh", False))

    with session_scope() as db:
        try:
            provider = registry.resolve_provider("ipa", requested_provider)
        except ProviderRequiredError as exc:
            return jsonify({"error": "provider is required", "available": exc.available}), 400
        except UnknownProviderError as exc:
            return jsonify({"error": "unknown provider", "available": exc.available}), 400

        # The cache identity is the PARSED query, not the caller's spelling:
        # `å ta opp`, `ta opp` and `Ta opp` are one lookup (PA5), so they
        # share one row. Keying on the raw text let the whole-phrase probe
        # for `ta opp` persist its empty result under the very id a plain
        # `ta opp` request reads from, and an `å ta opp` request then left
        # that empty row behind for every later caller.
        words, accent_index = _phrase_words(text)
        lookup_text = " ".join(words) or text
        own_input = _cache_input(lookup_text, lang, assembled=len(words) > 1)
        ihash = input_hash(own_input)
        rid = resource_id("ipa", provider, ihash)

        # A MULTI-WORD query is always re-assembled, never served from its
        # own stored candidates. Which candidate each word contributes
        # depends on the caller's `pos` hint (PA4), and a stored row is
        # required to be hint-free (D3) — so a stored assembly has one
        # caller's hint baked into a per-word CHOICE that no later reorder
        # can undo. `glede seg` with `pos:"verb"` picked central `²gleːd`
        # cold and `²gleːdə` from the cache. Re-assembling costs no provider
        # call: the per-word rows are themselves cached. The row is still
        # written, so `GET /ipa/<rid>` keeps working.
        if not force_refresh and len(words) <= 1:
            cached = fetch_by_id(db, "ipa", rid)
            if cached is not None:
                # The hint is applied AFTER the cache read (D3), so a
                # different hint never re-hits the provider.
                response = jsonify(_out(cached, pos_hint, text))
                response.headers["Location"] = f"/ipa/{rid}"
                return response, 200

        try:
            result = _resolve(
                db, provider, text, lang, pos_hint, force_refresh, words, accent_index
            )
        except UnsupportedPairError as exc:
            # 4xx: the caller asked a provider for a language it does not
            # serve. Before the 502 — it is a ProviderLookupError subclass.
            return jsonify({"error": str(exc)}), 400
        except ProviderLookupError as exc:
            return jsonify({"error": str(exc)}), 502

        # What is PERSISTED is the provider's own answer in the canonical
        # row shape — never the hint-ordered one (candidate-contract: "the
        # cached payload is the provider's unordered answer"). Ordering is
        # applied below, on the way out.
        # A phrase carries a second, hint-free assembly for the row (see
        # `_resolve`); every other path's answer is already hint-free.
        canonical = result.pop("_canonical_candidates", None)
        stored = canonical_ipa_payload(
            result if canonical is None else {**result, "candidates": canonical},
            own_input,
        )

        # Same upsert as cache.py, for the same reason: check-then-insert
        # is a race, and two concurrent identical lookups made one of them
        # 500 on `lookup_cache_pkey`.
        db.execute(
            pg_insert(LookupCache.__table__)
            .values(id=rid, kind="ipa", provider=provider, input_hash=ihash, payload=stored)
            .on_conflict_do_update(
                index_elements=[LookupCache.__table__.c.id],
                set_={"payload": stored},
            )
        )
        db.commit()

        # The RESPONSE is the caller's own assembly, hint and all; the row
        # stays hint-free. For a non-phrase both are the same object.
        response = jsonify(_out(
            stored if canonical is None else canonical_ipa_payload(result, own_input),
            pos_hint, text,
        ))
        response.headers["Location"] = f"/ipa/{rid}"
        return response, 200


def _get(rid):
    with session_scope() as db:
        payload = fetch_by_id(db, "ipa", rid)
    if payload is None:
        return jsonify({"error": "not found"}), 404
    # `routes/generic.py:_get` runs its `_out` too, and like every kind a
    # GET applies NO `pos` hint. So a GET matches a hint-free POST exactly;
    # against a HINTED POST of an assembled phrase it can differ, because
    # the hint there changes which candidate each word contributes (PA4) and
    # the stored row is required to be hint-free (D3). The hint is a
    # property of the request, not of the resource.
    return jsonify(_out(payload, [])), 200


def _normalize():
    """`POST /ipa/normalize {ipa} -> {ipa}` (design P4/P6, task 13.1): the
    SAME normaliser the adapters run, exposed so a caller holding IPA
    stored before this change can migrate it without re-deriving the
    rules. No provider, no cache."""
    body = request.get_json(silent=True) or {}
    if "ipa" not in body or not isinstance(body["ipa"], str):
        return jsonify({"error": "ipa is required"}), 400
    return jsonify({"ipa": normalise(body["ipa"])}), 200


def register_ipa_routes(app):
    app.add_url_rule("/ipa", endpoint="post_ipa", view_func=_post, methods=["POST"])
    app.add_url_rule(
        "/ipa/normalize", endpoint="post_ipa_normalize", view_func=_normalize, methods=["POST"]
    )
    app.add_url_rule("/ipa/<rid>", endpoint="get_ipa", view_func=_get, methods=["GET"])
