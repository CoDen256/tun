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


def order_payload(payload: dict, pos_hint: list[str], article: str | None) -> dict:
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


def make_groups_contiguous(candidates: list) -> list:
    """D4's other half, applied by the provider BEFORE caching: candidates
    of one `(pos, gender)` group are made contiguous, groups keeping the
    order of their first appearance in the provider's answer.

    Called by exactly one adapter: `lexin_translate` (LX4), whose answer
    interleaves senses of different parts of speech in LEXIN's own order.
    The dict.cc `/translations` adapters do NOT call it — they build their
    (pos, gender) blocks while grouping, in
    `adapters/_dictcc_terms.build_translation_candidates`, where the block
    order also depends on `vt_usage`. Never applied to `/ipa` (fixed
    dialect order) or `/examples` (tier order)."""
    groups: dict = {}
    order: list = []
    for candidate in candidates:
        key = _group_key(candidate) if isinstance(candidate, dict) else id(candidate)
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(candidate)
    return [c for key in order for c in groups[key]]


# --- /inflections: the ladder (design IF3) ---------------------------------


def _is_same_lemma(candidate_lemma: str, looked_up: str) -> bool:
    """"The looked-up word IS the lemma" — comparing the lemma with its
    article/infinitive marker removed, since IF5 spells a noun's lemma
    `en bok` and a verb's `kaste`."""
    tokens = (candidate_lemma or "").split()
    if len(tokens) > 1 and tokens[0].lower() in ("en", "ei", "et", "en/ei", "å"):
        candidate_lemma = " ".join(tokens[1:])
    return candidate_lemma.casefold() == (looked_up or "").casefold()


def order_inflections_payload(payload: dict, pos_hint: list[str], article: str | None) -> dict:
    """`detected` + the IF3 ladder, applied after the cache read.

    The adapter caches the candidates in its own order with `detected.pos`
    read from the TEXT; the hint — which beats the text (IF2) — and the
    article in `query` are applied here, so a different hint never re-hits
    the provider.

    The ladder only ORDERS. A dimension the request gives no signal for is
    neutral: it neither promotes nor demotes.
    """
    if not isinstance(payload, dict) or not isinstance(payload.get("candidates"), list):
        return payload

    detected = dict(payload.get("detected") or {})
    if pos_hint:
        detected["pos"] = pos_hint[0]
    wanted_pos = detected.get("pos")
    looked_up = detected.get("lemma") or ""

    def rank(item):
        index, candidate = item
        values = candidate.get("pos") or []
        values = list(values) if isinstance(values, (list, tuple)) else [values]
        pos_ok = not wanted_pos or wanted_pos in values
        gender = candidate.get("gender")
        gender_ok = not article or not gender or gender_matches(article, gender)
        return (not pos_ok, not gender_ok, not _is_same_lemma(candidate.get("lemma", ""), looked_up), index)

    candidates = [c for _i, c in sorted(enumerate(payload["candidates"]), key=rank)]

    # IF3: `detected.pos` falls back to the first candidate's, and a noun's
    # `detected.lemma` carries its article — the lemma of the candidate the
    # caller is about to take, when that candidate IS the looked-up word.
    if not detected.get("pos") and candidates:
        values = candidates[0].get("pos") or []
        if values:
            detected["pos"] = values[0] if isinstance(values, (list, tuple)) else values
    if candidates and _is_same_lemma(candidates[0].get("lemma", ""), looked_up):
        detected["lemma"] = candidates[0]["lemma"]

    return {**payload, "detected": detected, "candidates": candidates}


# --- /examples: expressions lead, the hint orders inside a type ------------


def order_examples_payload(payload: dict, pos_hint: list[str], _article=None) -> dict:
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
