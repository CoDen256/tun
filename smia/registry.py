"""
registry.py — the provider registry: which provider adapters are configured
per kind (D-S7's shortlists, wired up as adapters.* modules call `register`
at import time).

This is declarative config, not code paths (per CLAUDE.md's hard boundary):
`GET /providers` (provider-catalog) reads straight off this registry, and the
lookup-cache runner uses it to resolve "which adapter answers this request"
and to enforce "provider required unless exactly one is configured".
"""

from __future__ import annotations

# `links` (tts-afterfixes TA13) is the one kind whose providers return a URL
# for a human to open rather than data: forvo and filmot have no accessible
# API and never will (D-T3), so they do not belong under `/tts`, which means
# "audio bytes exist".
#   CORRECTED 2026-12-15 (`link-providers` D1): that claim is HALF WRONG and
#   is kept above only so the original reasoning is readable. The operator
#   holds a Forvo API key, and `apifree.forvo.com` returns named
#   contributors and downloadable audio (measured), so `forvo` IS now a
#   `/tts` provider (`adapters/forvo.py`) as well as a `links` one — a name
#   serving two kinds costs nothing here, since adapters are keyed on
#   `(kind, name)`.
#   AMENDED 2026-12-23 (`kvern-link-provider` KL1): a `links` provider is no
#   longer always a URL built blind. `kvern` (`adapters/kvern_link.py`) asks
#   kvern, inside the stack, whether the phrase occurs, and is the one named
#   exception to "a link provider makes no network call".
#   For filmot the claim still holds: `filmot` and
#   `filmot_channels` are link-only, and `/tts` still means "audio bytes
#   exist".
# `definitions` (definitions-split DF1) is dictionary lookup, split off
# `/translations` because the two do unrelated jobs: one takes arbitrary
# text and returns a rendering, the other takes a citation form and returns
# several readings. A kind here is named for WHAT THE ANSWER IS, which is
# also why `links` exists.
# `expressions` (senses-and-expressions SE4) replaced `examples` (SE1): usage
# examples now live inside the sense they illustrate on `/definitions`, and
# the fixed expressions, idioms, related entries and compounds a dictionary
# prints for the word — suggestions for OTHER notes — are this kind.
KINDS = (
    "inflections", "ipa", "tts", "translations", "definitions", "expressions",
    "stt", "links",
)


class UnknownKindError(Exception):
    pass


class UnknownProviderError(Exception):
    def __init__(self, kind: str, provider: str, available: list[str]):
        self.kind = kind
        self.provider = provider
        self.available = available
        super().__init__(f"unknown provider {provider!r} for kind {kind!r}; available: {available}")


class ProviderRequiredError(Exception):
    def __init__(self, kind: str, available: list[str]):
        self.kind = kind
        self.available = available
        super().__init__(f"provider required for kind {kind!r}; available: {available}")


class ProviderRegistry:
    def __init__(self):
        self._adapters: dict[str, dict[str, object]] = {}
        self._available: dict[tuple[str, str], object] = {}
        self._count: dict[tuple[str, str], object] = {}
        self._uncached: set[tuple[str, str]] = set()

    def register(
        self, kind: str, name: str, adapter, *, available=None, count=None, uncached=False
    ) -> None:
        """`available`, if given, is a zero-arg callable re-checked on every
        listing/resolution (not just at import time) — e.g. `lambda:
        bool(os.environ.get("X_TOKEN"))` — so a provider whose required
        credential isn't configured is dynamically excluded from
        `providers_for`/`resolve_provider` without needing a code change or
        restart once the token is set. Omit for providers with no such
        precondition (always available).

        `count`, if given, is a `(db) -> int` callable re-run on every
        `/providers` call (not cached) — for a provider whose answers come
        from a local, importable table, this reports how many rows currently
        back it, so a configured-but-not-yet-imported provider is
        distinguishable from a populated one. Omit for providers with no
        meaningful record count (live API calls, manual-link adapters).

        `uncached` is for a provider whose answer can change while its input
        does not, and for which a stale answer is wrong rather than merely
        old (kvern-link-provider KL5): `cache.run_lookup` then neither reads
        nor writes a row."""
        self._adapters.setdefault(kind, {})[name] = adapter
        if available is not None:
            self._available[(kind, name)] = available
        if count is not None:
            self._count[(kind, name)] = count
        if uncached:
            self._uncached.add((kind, name))
        else:
            self._uncached.discard((kind, name))

    def is_cached(self, kind: str, name: str) -> bool:
        return (kind, name) not in self._uncached

    def providers_for(self, kind: str) -> list[str]:
        return sorted(
            name
            for name in self._adapters.get(kind, {})
            if self._available.get((kind, name), lambda: True)()
        )

    def adapter_for(self, kind: str, name: str):
        return self._adapters.get(kind, {})[name]

    def counts_for(self, db, kind: str) -> dict[str, int]:
        """Record counts for the providers of `kind` that registered a
        `count` source, keyed by provider name. Omits any provider with no
        such source — callers treat absence as "no count applies", not 0."""
        return {
            name: fn(db)
            for (k, name), fn in self._count.items()
            if k == kind
        }

    def resolve_provider(self, kind: str, requested: str | None) -> str:
        """Implements the lookup-cache 'exactly one provider per request' rule:
        required when 2+ providers are configured, optional (defaulted) when
        exactly one is."""
        available = self.providers_for(kind)
        if requested is not None:
            if requested not in available:
                raise UnknownProviderError(kind, requested, available)
            return requested
        if len(available) == 1:
            return available[0]
        raise ProviderRequiredError(kind, available)


registry = ProviderRegistry()
