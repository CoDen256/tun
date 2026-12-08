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

    `pos` ONLY — never `(pos, gender)`. A `/definitions` candidate carries
    no `gender`, and a merged dict.cc candidate can hold two articles in
    `senses` (`ball` -> `{en}` and `{et}`), so a gender-defined block is not
    well-formed on this kind.

    Called by exactly one adapter: `lexin_definitions`, whose answer
    interleaves senses of different parts of speech in LEXIN's own order.
    The dict.cc `/definitions` adapters do NOT call it — they build their
    `pos` blocks while grouping, in
    `adapters/_dictcc_terms.build_definition_candidates`, where the block
    order also depends on `vt_usage`. Never applied to `/ipa` (fixed
    dialect order) or `/examples` (tier order)."""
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


# --- /examples: expressions lead, the hint orders inside a type ------------


def order_examples_payload(payload: dict, pos_hint: list[str], article: str | None, _body=None) -> dict:
    """The `pos` hint orders `/examples` too, but it never breaks the two
    structural rules the caller depends on: **every `expression` leads**
    (the operator: "expressions are much more valuable than
    examples/quotations"), and quotations stay last.

    Inside each of those bands the hint promotes candidates whose `pos`
    contains it, stably, leaving the provider's own tier order otherwise.
    Applied after the cache read, so the adapter caches the hint-free
    ranking and no hint ever re-hits the provider.
    """
    if not isinstance(payload, dict) or not isinstance(payload.get("candidates"), list):
        return payload
    candidates = payload["candidates"]
    if not pos_hint or not candidates:
        return payload

    band = {"expression": 0, "quotation": 2}

    def rank(item):
        index, candidate = item
        if not isinstance(candidate, dict):
            return (1, 1, index)
        values = candidate.get("pos") or []
        values = list(values) if isinstance(values, (list, tuple)) else [values]
        return (band.get(candidate.get("type"), 1), not any(p in pos_hint for p in values), index)

    return {**payload, "candidates": [c for _i, c in sorted(enumerate(candidates), key=rank)]}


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


# --- /definitions (definitions-split DF9) ----------------------------------

def _definition_articles(candidate: dict) -> tuple:
    """`/definitions` emits no `gender` field (DF3), so the ordering key is
    derived from what the candidate does show: the `{article}` marks inside
    `senses`. Same derivation `/tts` makes, minus the transcript fallback —
    a `definition` is a target-language word and never carries a Norwegian
    article."""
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
    return tuple(found)


_DEFINITION_TOP_ORDER = ("provider", "headword", "candidates")
_DEFINITION_CANDIDATE_ORDER = ("entry", "definition", "pos", "senses")


def _canonical_definition(candidate: dict) -> dict:
    if not isinstance(candidate, dict):
        return candidate
    out = {k: candidate[k] for k in _DEFINITION_CANDIDATE_ORDER if k in candidate}
    out.update({k: v for k, v in candidate.items() if k not in out})
    return out


def order_definitions_payload(
    payload: dict, pos_hint: list[str], article: str | None, _body=None
) -> dict:
    """DF9: the `pos` hint, then the article inside `query`, then the
    provider's own ranking — applied after the cache read.

    Contiguity is `pos` blocks ONLY (DF9 reverses provider-contract-unify's
    `(pos, gender)` guarantee for this kind): a merged candidate can carry
    two articles, so a gender-defined block is not well-formed. The hint
    therefore promotes whole `pos` runs, and the article orders candidates
    WITHIN a run — which is what makes `et fyr` answer `lighthouse` first
    without tearing the substantiv block apart.

    Nothing is ever removed; the candidate list is a permutation.

    KEY ORDER is re-imposed here, on every way out — hit, miss and
    `GET /definitions/{id}` alike — exactly as `/inflections` does it
    (AF7). The cache column is JSONB and keeps no key order, so without
    this a cold response and its cached replay are byte-different while
    carrying identical data; `headword` is written into the row, so it is
    the top-level order that drifts as well as the candidates'.
    """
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
            articles = _definition_articles(candidate)
            return (not any(gender_matches(article, a) for a in articles), index)

        ordered = []
        for _index, (_pos, members) in sorted(enumerate(blocks), key=block_rank):
            ordered.extend(c for _i, c in sorted(enumerate(members), key=member_rank))
        candidates = ordered

    out = {k: payload[k] for k in _DEFINITION_TOP_ORDER if k in payload}
    out.update({k: v for k, v in payload.items() if k not in out})
    out["candidates"] = [_canonical_definition(c) for c in candidates]
    return out
