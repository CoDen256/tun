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
    order of their first appearance in the provider's answer. Used by the
    `/translations` providers whose natural answer interleaves senses of
    different parts of speech; never applied to `/ipa` (fixed dialect
    order) or `/examples` (tier order)."""
    groups: dict = {}
    order: list = []
    for candidate in candidates:
        key = _group_key(candidate) if isinstance(candidate, dict) else id(candidate)
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(candidate)
    return [c for key in order for c in groups[key]]
