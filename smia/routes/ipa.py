"""
routes/ipa.py — `/ipa`'s own route. It keeps its own view function (rather
than `routes/generic.py`'s factory) because one request can create several
cache resources: a phrase that no provider holds is assembled **in smia**
from its words, and each word is its own reusable cache row.

The response shape is one flat list (design P1, as amended 2026-12-06):

    {provider, query, candidates: [{ipa, dialect, notation, pos?, place?,
                                    partial?, tokens?}, ...]}

- `dialect` is one of `standard, east, southwest, west, central, north`,
  and the candidates appear in that order. A dialect the provider has no
  data for contributes no candidate; dialects are never merged.
- the `mode` / `tokens` / `joined` shapes and the `variety` string are
  gone, along with `groups`.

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

import re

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
from ipa_dialects import DIALECTS, DIALECT_ORDER
from ipa_notation import normalise, unstress
from norwegian import parse_query, query_variants
from pos import InvalidPosHintError, parse_pos_hint
from registry import ProviderRequiredError, UnknownProviderError, registry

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


# --- phrase assembly (design P3) -------------------------------------------

_SEGMENT_RE = re.compile(r"\(([^)]*)\)|([^\s()]+)")
_UNSTRESSED_LEAD = {"å", "en", "ei", "et"}


def _segments(text: str) -> list[tuple[str, bool]]:
    """`[(word, inside_parentheses)]`, following the operator's convention:
    an optional preposition is written in parentheses (`se (på noe)`) and a
    phrasal verb is written bare (`gi opp`)."""
    out: list[tuple[str, bool]] = []
    for match in _SEGMENT_RE.finditer(text or ""):
        inside, bare = match.group(1), match.group(2)
        if inside is not None:
            out.extend((word, True) for word in inside.split())
        elif bare:
            out.append((bare.strip(".,;:!?\"'"), False))
    return [(word, inside) for word, inside in out if word]


def _pick_for_dialect(candidates: list[dict], dialect: str, pos_hint: list[str], *, reduced: bool):
    """The word's first candidate in that dialect under P2's order. With
    `reduced`, the provider's own unstressed variant is preferred when it
    lists one (P3.4)."""
    pool = [c for c in candidates if c.get("dialect") == dialect]
    if not pool:
        return None
    ordered = order_ipa_candidates(pool, pos_hint)
    if reduced:
        for candidate in ordered:
            if candidate.get("unstressed"):
                return candidate
    return ordered[0]


def _assemble(word_candidates: list[tuple[str, bool, list]], pos_hint: list[str]) -> list[dict]:
    """One assembled candidate per dialect that has at least one word
    (never the cartesian product of the per-word alternatives, P3.3)."""
    assembled: list[dict] = []
    for dialect in DIALECTS:
        parts: list[str] = []
        tokens: list[dict] = []
        partial = False
        any_hit = False
        for word, inside, candidates in word_candidates:
            lead = word.lower() in _UNSTRESSED_LEAD
            picked = _pick_for_dialect(candidates, dialect, pos_hint, reduced=inside or lead)
            if picked is None:
                # P3.6: the gap is visible, the candidate is flagged, and
                # nothing is filled from another dialect or provider.
                partial = True
                parts.append("(…)" if inside else "…")
                tokens.append({"text": word, "ipa": None})
                continue
            any_hit = True
            ipa = picked["ipa"]
            if inside or lead:
                ipa = unstress(ipa)
            if inside:
                ipa = f"({ipa})"
            parts.append(ipa)
            tokens.append({"text": word, "ipa": ipa})
        if not any_hit:
            continue
        candidate = {
            "ipa": " ".join(parts),
            "dialect": dialect,
            "notation": "phonemic",
            "tokens": tokens,
        }
        if partial:
            candidate["partial"] = True
        assembled.append(candidate)
    return assembled


def _resolve(db, provider: str, text: str, lang: str, pos_hint: list[str], force_refresh: bool) -> dict:
    # 1. A whole-phrase entry from the provider is used as is, and nothing
    #    is assembled (P3.1) — crossing the norwegian-input query variants,
    #    so `en kalv` tries `en kalv` then `kalv` as a phrase.
    first_variant: list[dict] | None = None
    for index, variant in enumerate(query_variants(text)):
        payload, _rid, _cached = run_lookup(
            db, "ipa", provider, {"query": variant, "lang": lang},
            force_refresh=force_refresh, canonical_payload=canonical_ipa_payload,
        )
        candidates = payload["candidates"]
        if index == 0:
            first_variant = candidates
        if candidates:
            return {"provider": provider, "query": text, "candidates": candidates}

    segments = _segments(text)
    if len(segments) <= 1:
        # A single-token input never splits (P3): whatever the phrase
        # attempt on the caller's own text produced, including nothing.
        return {"provider": provider, "query": text, "candidates": first_variant or []}

    # 2. Per word, in each dialect independently. Each word's row is
    #    written through `canonical_ipa_payload`, so it is indistinguishable
    #    from the row a direct lookup of that word writes.
    word_candidates = []
    for word, inside in segments:
        payload, _rid, _cached = run_lookup(
            db, "ipa", provider, {"query": word, "lang": lang},
            force_refresh=force_refresh, canonical_payload=canonical_ipa_payload,
        )
        word_candidates.append((word, inside, payload["candidates"]))

    # A phrase is assembled TWICE, and the two copies have different jobs
    # (2026-12-06). P3.2 applies the caller's `pos` hint to every word so it
    # lands on the head; D3 and the candidate-contract require every cached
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
        "candidates": _assemble(word_candidates, pos_hint),
        "_canonical_candidates": _assemble(word_candidates, []),
    }


def _post():
    body = request.get_json(silent=True) or {}
    if "gender" in body:
        return jsonify({
            "error": "unknown field: gender — a gender hint is the article inside query (en/ei/et)"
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

        own_input = {"query": text, "lang": lang}
        ihash = input_hash(own_input)
        rid = resource_id("ipa", provider, ihash)

        if not force_refresh:
            cached = fetch_by_id(db, "ipa", rid)
            if cached is not None:
                # The hint is applied AFTER the cache read (D3), so a
                # different hint never re-hits the provider.
                response = jsonify(_out(cached, pos_hint, text))
                response.headers["Location"] = f"/ipa/{rid}"
                return response, 200

        try:
            result = _resolve(db, provider, text, lang, pos_hint, force_refresh)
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
    # `routes/generic.py:_get` runs its `_out` too: a GET of a resource and
    # a POST that hits it must answer the same body.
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
