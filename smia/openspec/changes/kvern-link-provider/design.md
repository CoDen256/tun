## Context

`POST /links` walks the registered link providers one after another through
`cache.run_lookup` and returns `{provider, url}` for each that answered with a
`url`. A provider with nothing to offer returns `{}` and is left out
(`link-providers` D6). A `ProviderLookupError` is also left out.

kvern's `GET /api/links?q=&limit=` answers `{q, total, search_url, links}`,
takes `Bearer INTERNAL_TOKEN`, and uses the search page's own engine, ignores
and category switches. It answers an error status, never an empty success,
when search is unavailable.

## Goals / Non-Goals

**Goals:** a kvern button in stabbur that appears only when it leads to hits;
the other three links no slower or less reliable than today.

**Non-Goals:** showing the count or the lines; opening a clip on NRK directly;
any other link provider that calls out; any change to stabbur.

## Decisions

### KL1. Ask kvern instead of building the URL blind
A blind URL would keep the no-network rule, but would often open an empty
search page. Knowing whether there are hits is the one thing kvern adds over
filmot. The exception names kvern alone, so it is no precedent for calling a
site outside the stack.

### KL2. The link opens kvern's search page, not a clip
`/links` has room for one URL per provider, and the search page shows every
hit, each with its own way to NRK. The request uses `limit=1`, since only
`total` and `search_url` are read.

### KL3. The bare form, never quoted
The query goes through the same `bare_form` as the others: no brackets, leading
article or `å`. Filmot's quoting is not applied. In kvern quotes mean "exactly
these words", while an unquoted `ta farvel` also finds `tok farvel`, with exact
matches ranked first.

*Accepted:* kvern counts a line that holds all the words in any order, so a
phrase can have a link without a close match. If that proves noisy, kvern could
report close matches separately.

### KL4. Norwegian only
For any `lang` but `nb`, the provider is withheld without a call. kvern's `nb`
search covers Nynorsk forms too.

### KL5. Never cached
`lookup_cache` has no expiry. A cached miss would hide the link after the word
is crawled, and a cached hit would survive the show being ignored. The provider
is registered as uncached, and `run_lookup` then neither reads nor writes a row.
Health is still recorded, so a broken kvern shows on smia's health page.

*Rejected:* an expiry for one provider (a new concept, to save one internal
call per lookup); caching hits only (still wrong after an ignore).

### KL6. One second, then no link
Providers run in turn, so a stuck kvern would hold back forvo and filmot. The
call gets at most 1 second, with no retry. Timeout, connection error, non-200
or an unreadable answer raise `ProviderLookupError`: recorded as a failure,
left out of the answer. Zero hits is a success that returns `{}`, so the health
page can tell "nothing said it" from "kvern is down".

*Rejected:* calling the providers in parallel. Three of the four do no I/O.

### KL7. kvern owns its public address
`_search_url` uses `X-Forwarded-Prefix`, which only the gateway sends. kvern
gets `KVERN_PUBLIC_URL`, computed in its compose file as
`${TUN_PUBLIC_BASE}/kvern`, and returns an absolute address. Without the value
it falls back to today's behaviour. smia offers only an `http(s)` address and
treats anything else as a failure, so a missing setting never becomes a dead
button.

*Rejected:* smia building the address (it would need to know kvern's prefix and
query parameter); smia sending the gateway's header (it would pose as the
gateway).

### KL8. Off when not configured
`KVERN_BASE_URL` is set in `smia/compose.yaml`, like stabbur's and shadow's
`SMIA_BASE_URL`. Without it the provider is not registered as available and is
absent from `GET /providers`. No `depends_on`: smia must boot without kvern.

## Risks / Trade-offs

- **Few words have a link until the crawl is well along** → release after the
  full crawl has fetched a good part. Nothing breaks if it ships earlier.
- **One second is too short on the VPS for very common words** → counting `det`
  took about 0.4 s on 30 million lines on the development machine. Task 4.3
  measures it on the server.
- **kvern reads `|`, `*`, quotes and `-` as operators** → a word looked up in
  stabbur rarely holds one. A test makes sure such a query never breaks
  `/links`.
- **In stabbur a missing link reads "kvern —"** → existing behaviour for every
  provider without a link; it does not say whether kvern was down.

## Migration Plan

Deploy kvern and smia together; no migration. If smia is deployed first, the
relative address counts as a failure (KL7) and no button appears. To roll back,
remove `KVERN_BASE_URL`.

## Open Questions

None.
