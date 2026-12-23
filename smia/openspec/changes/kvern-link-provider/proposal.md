## Why

smia's `/links` offers places to hear a word: forvo, and filmot for YouTube.
None of them covers NRK, although kvern now searches NRK's subtitles and
already answers `GET /api/links` for exactly this caller (kvern design K15).
Unlike the other providers, kvern can say whether anyone actually says the
word, so its link need only appear when it leads somewhere.

## What Changes

- **A fourth link provider, `kvern`.** smia asks kvern whether the phrase
  occurs. With at least one hit, the answer holds a link to kvern's search
  page for it. With none, or when kvern does not answer, there is no entry.
- **One named exception to "a link provider makes no network call"**: `kvern`,
  and only `kvern`. forvo and both filmot providers are unchanged.
- **kvern's answers are never cached.** smia's cache has no expiry and kvern's
  corpus grows every night, so a stored "no hits" would stay wrong for good.
- **kvern returns its public search address.** Today `search_url` is built from
  a header only the gateway sends, so an internal caller gets `/?q=…`, which
  opens nothing.

Not breaking: `/links` keeps its `{provider, url}` shape.

### Out of scope

- The number of matching lines, or the lines themselves, on the button
  (operator, 2026-12-23: "just the button"). It would need a new field in
  smia's answer and a stabbur change.
- Any stabbur change. It lists link providers from `GET /providers`, appends an
  unknown one switched on, and labels it with the provider's name.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `links-api`: `kvern` joins the link providers; the no-network rule gets its
  one exception; kvern receives the bare form, unquoted.
- `lookup-cache`: a provider may be registered as uncached.

kvern's own `kvern-links` capability also gains a requirement (the public
address). It still lives in the active root change `openspec/changes/kvern`, so
it is amended there, by task 1.3, not in this change's deltas.

## Impact

- **smia**: a new adapter; an "uncached" flag in `registry.py` and `cache.py`;
  `KVERN_BASE_URL` in `compose.yaml`; the comments in `app.py`, `registry.py`
  and `adapters/manual_link.py` that say links never make a call.
- **kvern**: `api/links_api.py` and one value in `compose.yaml`, derived from
  the root `.env`'s `TUN_PUBLIC_BASE`.
- **Dependency**: smia gains its first runtime call to another tun service. It
  is optional: no `depends_on`, and smia works unchanged without kvern.
- **Unaffected**: stabbur, hover-translate, the gateway, the device plane.
