"""
ordering.py — the `pos` hint orders, never filters (provider-contract-unify
D3/D4), and it is applied **after the cache read**.

That placement is the whole point: the cached payload is the provider's
answer in the provider's own order, so a different hint never re-hits the
provider and the hint is not part of the request's cache identity. What a
hint does is promote whole **groups** of candidates — a group is a run of
candidates sharing `(pos, gender)` — keeping each group contiguous (D4) so
stabbur's Prefill can take "the first candidate and every following one
with the same pos and gender".

Nothing here ever removes a candidate: the candidate list is a permutation
of the provider's, with the same length, for every hint.
"""

from __future__ import annotations

from gender import gender_matches


def _pos_list(candidate: dict) -> tuple:
    value = candidate.get("pos")
    if value is None:
        return ()
    if isinstance(value, (list, tuple)):
        return tuple(value)
    return (value,)


def _group_key(candidate: dict):
    gender = candidate.get("gender")
    if isinstance(gender, list):
        gender = tuple(gender)
    return (_pos_list(candidate), gender)


def order_candidates(candidates: list, pos_hint: list[str], article: str | None) -> list:
    """Stable, group-contiguous promotion. Runs of candidates sharing
    `(pos, gender)` are kept together; a group whose `pos` contains the
    hint sorts first, then (nouns) a group whose gender matches the article
    in `query`, then the provider's own order."""
    if not candidates or (not pos_hint and not article):
        return candidates

    groups: list[tuple] = []
    for candidate in candidates:
        if not isinstance(candidate, dict):
            return candidates
        key = _group_key(candidate)
        if groups and groups[-1][0] == key:
            groups[-1][1].append(candidate)
        else:
            groups.append((key, [candidate]))

    def rank(index_group):
        index, (key, members) = index_group
        pos_values, gender = key
        pos_match = bool(pos_hint) and any(p in pos_hint for p in pos_values)
        gen_match = gender_matches(article, list(gender) if isinstance(gender, tuple) else gender)
        return (not pos_match, not gen_match, index)

    ordered = sorted(enumerate(groups), key=rank)
    out = []
    for _index, (_key, members) in ordered:
        out.extend(members)
    return out


def order_payload(payload: dict, pos_hint: list[str], article: str | None, _body=None) -> dict:
    """Reorder a `{provider, candidates: [...]}` payload in place-safe
    fashion (a new dict; the cached one is never mutated)."""
    if not isinstance(payload, dict):
        return payload
    candidates = payload.get("candidates")
    if not isinstance(candidates, list):
        return payload
    ordered = order_candidates(candidates, pos_hint, article)
    if ordered is candidates:
        return payload
    return {**payload, "candidates": ordered}


def make_definition_blocks_contiguous(candidates: list) -> list:
    """D4's other half, applied by the provider BEFORE caching, narrowed to
    `pos` blocks by `definitions-split` DF9: candidates of one `pos` are
    made contiguous, blocks keeping the order of their first appearance in
    the provider's answer.

    `pos` ONLY — never `(pos, gender)`. Since `senses-and-expressions` SE2
    a candidate does carry one `gender`, but the article in `query` orders
    candidates WITHIN a `pos` block (`order_definitions_payload`), so the
    block stays the `pos` run.

    Called by the `/definitions` adapters that group in source order
    (`lexin`, `ordbokene`, `kaikki`, `google`). The dict.cc ones build their
    `pos` blocks while grouping, in
    `adapters/_dictcc_terms.build_definition_candidates`, where the block
    order also depends on `vt_usage`. Never applied to `/ipa` (fixed
    dialect order) or `/expressions` (SE5's own order)."""
    groups: dict = {}
    order: list = []
    for candidate in candidates:
        key = candidate.get("pos") if isinstance(candidate, dict) else id(candidate)
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(candidate)
    return [c for key in order for c in groups[key]]


# --- /inflections: the ladder (design IF3, amended by AF2-AF5, AF7) -------

_DETECTED_ORDER = ("pos", "lemma", "article", "particle", "complement")
_CANDIDATE_ORDER = ("headword", "pos", "paradigm")


def _is_same_lemma(headword: str, looked_up) -> bool:
    """"The looked-up word IS the lemma" — comparing the headword with its
    article/infinitive marker removed, since AF4 spells a noun's headword
    `en bok` and a verb's `å kaste`."""
    tokens = (headword or "").split()
    if len(tokens) > 1 and tokens[0].lower() in ("en", "ei", "et", "en/ei", "å"):
        headword = " ".join(tokens[1:])
    if isinstance(looked_up, str):
        looked_up = (looked_up,)
    return headword.casefold() in {(w or "").casefold() for w in looked_up}


def _canonical_candidate(candidate: dict) -> dict:
    """AF7: a candidate's keys and its paradigm's slots in canonical order.
    The cache column is JSONB and keeps no key order, so this runs on every
    way out (hit or miss); the response is not key-sorted by Flask."""
    from adapters._paradigms import canonical_paradigm

    out = {k: candidate[k] for k in _CANDIDATE_ORDER if k in candidate}
    out.update({k: v for k, v in candidate.items() if k not in out})
    if isinstance(out.get("paradigm"), dict):
        out["paradigm"] = canonical_paradigm(out.get("pos"), out["paradigm"])
    return out


def order_inflections_payload(
    payload: dict, pos_hint: list[str], article: str | None, _body=None
) -> dict:
    """The IF3 ladder, applied after the cache read, plus the AF7 key order.

    The adapter caches the candidates in the provider's order with
    `detected` read from the TEXT only (AF5). The hint and the article in
    `query` are applied here, so a different hint never re-hits the
    provider — and neither is ever written into `detected`.

    The ladder only ORDERS. A dimension the request gives no signal for is
    neutral: it neither promotes nor demotes. The gender class the ladder
    uses is the candidate's `paradigm.article` (AF3: no `gender` key).
    """
    if not isinstance(payload, dict) or not isinstance(payload.get("candidates"), list):
        return payload

    detected = dict(payload.get("detected") or {})
    wanted_pos = pos_hint[0] if pos_hint else detected.get("pos")
    lemma = detected.get("lemma") or ""
    # a particle query matches the bare head or head + particle (`ta opp`)
    looked_up = [lemma]
    if lemma and detected.get("particle"):
        looked_up.append(f"{lemma} {detected['particle']}")

    def rank(item):
        index, candidate = item
        pos_ok = not wanted_pos or candidate.get("pos") == wanted_pos
        cand_article = (candidate.get("paradigm") or {}).get("article")
        gender_ok = not article or not cand_article or gender_matches(article, cand_article)
        return (
            not pos_ok,
            not gender_ok,
            not _is_same_lemma(candidate.get("headword", ""), looked_up),
            index,
        )

    candidates = [
        _canonical_candidate(c) for _i, c in sorted(enumerate(payload["candidates"]), key=rank)
    ]
    detected = {k: detected[k] for k in _DETECTED_ORDER if k in detected}
    return {**payload, "detected": detected, "candidates": candidates}


# --- /tts (tts-afterfixes TA9) ---------------------------------------------

def _tts_headword(text: str | None) -> str:
    """The comparison form TA7 defines: `å` and a leading article removed,
    the particle KEPT, casefolded. `stille` != `stille om`."""
    from norwegian import normalise_phrase

    return normalise_phrase(text or "")


def _tts_derived_gender(candidate: dict) -> tuple:
    """`/tts` emits no `gender` field (TA6), so the ordering key is derived
    from what the candidate does show: the `{article}` marks inside
    `senses`, or the article leading `transcript`."""
    from gender import ARTICLES

    found = []
    for member in candidate.get("senses") or ():
        if not isinstance(member, str):
            continue
        start = member.find("{")
        end = member.find("}", start + 1)
        if start != -1 and end != -1:
            value = member[start + 1:end].strip()
            if value in ARTICLES and value not in found:
                found.append(value)
    if not found:
        first = (candidate.get("transcript") or "").split(" ")[:1]
        if first and first[0].lower() in ARTICLES:
            found.append(first[0].lower())
    return tuple(found)


def order_tts_payload(payload: dict, pos_hint: list[str], article: str | None, body=None) -> dict:
    """TA9: part of speech, then headword, then gender — major key first.

    Unlike `order_payload` this does NOT group by `(pos, gender)`: a `/tts`
    candidate has no `gender` field, and the second key is a property of the
    candidate against the QUERY, which a group key cannot express. Nothing
    is ever removed; the result is a permutation."""
    if not isinstance(payload, dict):
        return payload
    candidates = payload.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        return payload

    wanted = _tts_headword((body or {}).get("query"))
    if not pos_hint and not article and not wanted:
        return payload

    def key(item):
        index, candidate = item
        if not isinstance(candidate, dict):
            return (1, 1, 1, index)
        pos_values = _pos_list(candidate)
        pos_miss = bool(pos_hint) and not any(p in pos_hint for p in pos_values)
        headword_miss = bool(wanted) and _tts_headword(candidate.get("transcript")) != wanted
        genders = _tts_derived_gender(candidate)
        gender_miss = bool(article) and not any(gender_matches(article, g) for g in genders)
        return (pos_miss, headword_miss, gender_miss, index)

    ordered = [c for _i, c in sorted(enumerate(candidates), key=key)]
    if ordered == candidates:
        return payload
    return {**payload, "candidates": ordered}


# --- /definitions and /expressions (senses-and-expressions SE2, SE5) ------

_TOP_ORDER = ("provider", "headword", "candidates")


def _limited(candidates: list, body) -> list:
    """SE5's `limit`: applied after ordering and after the cache read, so it
    is never part of the cache identity. The route has already validated it
    (a positive integer); absent means every candidate."""
    limit = (body or {}).get("limit")
    if isinstance(limit, int) and not isinstance(limit, bool) and limit > 0:
        return candidates[:limit]
    return candidates


def _top_level(payload: dict, candidates: list) -> dict:
    out = {k: payload[k] for k in _TOP_ORDER if k in payload}
    out.update({k: v for k, v in payload.items() if k not in out})
    out["candidates"] = candidates
    return out


def order_definitions_payload(
    payload: dict, pos_hint: list[str], article: str | None, body=None
) -> dict:
    """DF9, kept by SE5: the `pos` hint (or the text's own PoS signal), then
    the article inside `query`, then the provider's own order — applied
    after the cache read, then `limit`.

    Candidates of one `pos` stay contiguous: the hint promotes whole `pos`
    runs, and the article orders candidates WITHIN a run by their scalar
    `gender` (SE2 — gender is a field of the candidate again, since a
    candidate is one `(entry, pos, gender)` group). That is what makes
    `et fyr` answer the `gender: "et"` candidate first without tearing the
    substantiv block apart.

    Nothing is ever removed except by an explicit `limit`.

    KEY ORDER is re-imposed here on every way out — hit, miss and
    `GET /definitions/{id}` alike (AF7's reason: the cache column is JSONB
    and keeps no key order)."""
    from senses import canonical_definition_candidate

    if not isinstance(payload, dict):
        return payload
    candidates = payload.get("candidates")
    if not isinstance(candidates, list):
        return payload

    if candidates and all(isinstance(c, dict) for c in candidates) and (pos_hint or article):
        blocks: list[tuple] = []
        for candidate in candidates:
            pos = candidate.get("pos")
            if blocks and blocks[-1][0] == pos:
                blocks[-1][1].append(candidate)
            else:
                blocks.append((pos, [candidate]))

        def block_rank(item):
            index, (pos, _members) = item
            return (not (bool(pos_hint) and pos in pos_hint), index)

        def member_rank(item):
            index, candidate = item
            return (not gender_matches(article, candidate.get("gender")), index)

        ordered = []
        for _index, (_pos, members) in sorted(enumerate(blocks), key=block_rank):
            ordered.extend(c for _i, c in sorted(enumerate(members), key=member_rank))
        candidates = ordered

    candidates = [canonical_definition_candidate(c) for c in _limited(candidates, body)]
    return _top_level(payload, candidates)


def _richness(candidate: dict) -> int:
    """SE5's third key: examples, then definitions only, then bare."""
    items = candidate.get("definitions") or []
    if any(isinstance(i, dict) and i.get("examples") for i in items):
        return 0
    if items:
        return 1
    return 2


def order_expressions_payload(
    payload: dict, pos_hint: list[str], article: str | None, body=None
) -> dict:
    """SE5, major key first:

    1. PoS tier — with a hint: matching `pos`, then NO `pos`, then another
       `pos`. Without a hint the key is inert.
    2. Gender — a candidate whose `gender` matches the article in `query`.
       (No provider sets `gender` on an expression today; the key is kept
       so the order is the one the design wrote.)
    3. Richness — examples, then definitions only, then bare.
    4. Fewer words beyond the headword.
    5. Source order.

    Never filters; `limit` applies after ordering and after the cache read."""
    from senses import canonical_expression_candidate, words_beyond

    if not isinstance(payload, dict):
        return payload
    candidates = payload.get("candidates")
    if not isinstance(candidates, list):
        return payload
    headword = payload.get("headword") or ""

    def key(item):
        index, candidate = item
        if not isinstance(candidate, dict):
            return (3, 1, 3, 0, index)
        pos = candidate.get("pos")
        if pos_hint:
            tier = 0 if pos in pos_hint else (1 if not pos else 2)
        else:
            tier = 0
        gender_miss = bool(article) and not gender_matches(article, candidate.get("gender"))
        return (
            tier,
            gender_miss,
            _richness(candidate),
            words_beyond(candidate.get("expression") or "", headword),
            index,
        )

    ordered = [c for _i, c in sorted(enumerate(candidates), key=key)]
    ordered = [canonical_expression_candidate(c) for c in _limited(ordered, body)]
    return _top_level(payload, ordered)
