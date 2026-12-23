"""
cache.py — the shared provider-execution + cache runner (D-S3): the one
mechanism every endpoint (`/inflections`, `/ipa`, `/tts`, `/translations`,
`/stt`) builds on. Cache check on `(kind, provider, sha256(input))` → call
provider on miss → store → return. See db/models.py's LookupCache docstring
for why there are two distinct hashes.
"""

from __future__ import annotations

import hashlib
import json

from sqlalchemy.dialects.postgresql import insert as pg_insert

import health
from db.models import LookupCache
from registry import registry


def canonicalize(input_dict: dict) -> str:
    return json.dumps(input_dict, sort_keys=True, separators=(",", ":"))


def input_hash(input_dict: dict) -> str:
    return hashlib.sha256(canonicalize(input_dict).encode("utf-8")).hexdigest()


def resource_id(kind: str, provider: str, ihash: str) -> str:
    return hashlib.sha256(f"{kind}:{provider}:{ihash}".encode("utf-8")).hexdigest()


class ProviderLookupError(Exception):
    """Raised by an adapter's lookup() to signal the provider itself failed
    (network error, parse error, etc). The runner never tries another
    provider in response — that's a separate, explicit caller request
    per the 'no fallback or fan-out' requirement."""


class UnsupportedPairError(ProviderLookupError):
    """The CALLER asked a provider for a language (pair) it does not serve.

    Defined here, once, because it is not a provider failure and must not
    be answered like one: it is a 4xx (acceptance 23), and `hover-translate`
    maps any 5xx to `SmiaTransportError` and falls back locally — so
    answering 502 told a real client "lexin is down" when lexin is fine.
    It is also not recorded as a provider failure on the health page, for
    the same reason. Adapters import it from here (the three modules that
    used to declare their own keep their name as an alias)."""


def run_lookup(
    db,
    kind: str,
    requested_provider: str | None,
    input_dict: dict,
    *,
    force_refresh: bool = False,
    canonical_payload=None,
):
    """Resolves the provider, checks the cache, invokes the adapter on a
    miss, stores the result, and returns `(payload, resource_id, was_cached)`.

    `payload` always includes a top-level `provider` key (provider
    provenance requirement) in addition to whatever shape the adapter
    returns.

    `canonical_payload(payload, input_dict) -> payload` is an optional pure
    function applied to the adapter's payload **before it is written**, so
    that a row of this `(kind, provider, input)` has ONE shape whichever
    route path wrote it. It is for work a kind does to a provider answer
    that belongs to the row itself (`/ipa` merges identical transcriptions
    and stamps `query`), never for hint-dependent ordering — that is
    applied after the cache read (D3) by the route, on the way out.
    """
    provider = registry.resolve_provider(kind, requested_provider)
    ihash = input_hash(input_dict)
    rid = resource_id(kind, provider, ihash)
    health.record_request(db, kind, provider)
    cached = registry.is_cached(kind, provider)

    if cached and not force_refresh:
        row = db.get(LookupCache, rid)
        if row is not None:
            return row.payload, rid, True

    adapter = registry.adapter_for(kind, provider)
    try:
        result = adapter.lookup(input_dict)
    except UnsupportedPairError:
        # A caller error, not a provider failure: the health page must not
        # show `lexin` as failing because someone asked it for nb->en.
        raise
    except ProviderLookupError as exc:
        health.record_failure(db, kind, provider, str(exc))
        raise
    health.record_success(db, kind, provider)
    payload = {"provider": provider, **result}
    if canonical_payload is not None:
        payload = canonical_payload(payload, input_dict)
    if not cached:
        return payload, rid, False

    # UPSERT, not check-then-insert. The previous shape was
    # `db.get(...)` -> `db.add(...)`, which is a race with a loud failure
    # mode: two concurrent identical lookups both miss the cache, both call
    # the provider, and both insert. One commits, the other hits
    # `lookup_cache_pkey` and raises IntegrityError -> HTTP 500.
    #
    # Found live from the browser extension (2026-11-15): the first hover on
    # a word 500'd and the next one worked, because by then the row the
    # losing request collided with was serving as a cache hit. "Fails once,
    # then fine" is the signature.
    #
    # ON CONFLICT DO UPDATE also keeps force_refresh working: the row is
    # replaced rather than skipped, which `DO NOTHING` would not do.
    stmt = pg_insert(LookupCache.__table__).values(
        id=rid, kind=kind, provider=provider, input_hash=ihash, payload=payload
    ).on_conflict_do_update(
        index_elements=[LookupCache.__table__.c.id],
        set_={"payload": payload},
    )
    db.execute(stmt)
    db.commit()

    return payload, rid, False


def fetch_by_id(db, kind: str, rid: str):
    """GET /<kind>/{id}: cache-only, no provider invocation. Returns the
    payload or None if unknown / belongs to a different kind."""
    row = db.get(LookupCache, rid)
    if row is None or row.kind != kind:
        return None
    return row.payload
