## 1. kvern returns its public address

- [ ] 1.1 Add `KVERN_PUBLIC_URL: ${TUN_PUBLIC_BASE}/kvern` to `kvern-backend` in `kvern/compose.yaml`; `_search_url` uses it when set and falls back to the forwarded prefix (KL7). Verify: a call with `INTERNAL_TOKEN` and no gateway header returns an absolute `search_url` that opens the search.
- [ ] 1.2 Extend `kvern/tests/test_links.py`: absolute with the value set, today's behaviour without it, Norwegian letters and spaces encoded.
- [ ] 1.3 Amend `openspec/changes/kvern/specs/kvern-links/spec.md` (or the main spec, if that change is archived by then) and `kvern/API.md`: `search_url` is the public address, for internal callers too.

## 2. The provider in smia

- [ ] 2.1 An uncached flag on `registry.register`, honoured by `cache.run_lookup`: no read, no write, health still recorded (KL5).
- [ ] 2.2 `adapters/kvern_link.py`: `nb` only; `bare_form`, unquoted; `limit=1`; `Bearer INTERNAL_TOKEN`; at most 1 second, no retry; `{}` for zero hits; `ProviderLookupError` for every failure, including a non-absolute address (KL2–KL7).
- [ ] 2.3 Register `kvern` on `links`, last in order, uncached, available only with `KVERN_BASE_URL`; set that to `http://kvern-backend:5059` in `smia/compose.yaml`, without `depends_on` (KL8).
- [ ] 2.4 Annotate in place the comments that say no link provider makes a call: `app.py` (`post_links` and the filmot section), `registry.py`, `adapters/manual_link.py`.

## 3. Tests

- [ ] 3.1 The adapter against a fake kvern: hits, zero hits, 401, 503, timeout, connection refused, not JSON, relative address, `lang: de` makes no request, the phrase arrives bare and unquoted.
- [ ] 3.2 `/links`: a failing kvern leaves the other entries untouched; a miss followed by a hit shows the link without `forceRefresh`; no `lookup_cache` row for `kvern`; queries with `|`, `*`, `"` and `-` never fail.
- [ ] 3.3 `GET /providers` lists `kvern` under `links` only with `KVERN_BASE_URL` set. Run the full smia suite, kvern's quick suite and `bin/check-standards.sh`.

## 4. Docs and live check

- [ ] 4.1 Update `smia/CLAUDE.md`, `smia/README.md`, and `docs/02-services.md`'s kvern paragraph ("its own `links-api` change is written when…").
- [ ] 4.2 Add an ADR row to `docs/07-decisions.md`: smia calls kvern for `/links`, optional and uncached, the one exception to "no network call".
- [ ] 4.3 Work through `acceptance.md` on the running stack, and measure `/links` for `det` on the server against the 1 second limit.
