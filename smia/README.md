# smia

*Smia: the forge — where raw material gets worked.*

The **linguistics** service of the [Tun](..) ecosystem — the `smia/`
directory of the one `tun` repository since D150, not a sibling checkout. One
place for every operation of the shape *input in → enriched out, several
providers, expensive enough to cache*.

**The API, the provider catalog and the design rules live in ONE place:
[`docs/06-smia.md`](../docs/06-smia.md) at the repository root.** This file
deliberately does not restate them — an earlier version carried its own
endpoint table (`/inflect`, `/translate`, naob→espeak chains, a `/ui` path)
that drifted years behind the real service; the live catalog is always
`GET /providers`.

In one breath: `POST /inflections | /ipa | /tts | /stt | /translations |
/definitions | /expressions` (plus the provider-less `/links`; `/examples`
was removed by `senses-and-expressions`) — content-addressed create-or-fetch, the caller names exactly one
provider per call (no chains, no fallback — D-S1), every response records
which provider answered. UI at the prefix root `/smia/`.

## Running it

```sh
cd smia && docker compose --env-file ../.env up -d   # standalone, backend on 127.0.0.1:5055
docker compose up -d smia-backend                    # or from the repo root
```

Provider data under `providers/` is **tracked in git** (a clone gives a
working smia) except the archives named in `scripts/bootstrap.py` — two of
which are absent from production, making ~9M imported corpus rows
non-re-importable from a clone (see `DEPLOY.md` §7: smia is deliberately not
in the backup set, so `providers/` is the thing to keep safe).

`smia/.env` holds only `HF_TOKEN`, `DEEPL_TOKEN`, `ELEVENLABS_TOKEN` —
optional; those providers fail at call time without them.

`KVERN_BASE_URL` (set in `compose.yaml`) turns on the `kvern` link provider:
`/links` then offers kvern's search page for a word NRK's subtitles hold. It
is optional; a stopped kvern costs only that one link.

## Testing it

```sh
bin/test                      # the quick suite, under a minute
bin/test --all                # plus the slow corpus import, ~4 min more
bin/test tests/test_lexin.py  # any pytest arguments
```

Needs the running stack; one run at a time. Tests run in a throwaway container
against the `smia_test` database, which is migrated first; they refuse any
database not named `*_test`, because they empty the cache and stored audio.

**`smia_test` holds real provider imports, and migrating does not refresh
them.** After changing an importer, run it against `smia_test` too, or data
tests (`/ipa`, `nst`) fail on stale rows.

## Status

Deployed in the unified stack behind `/smia/` since D119; one shared
operator-auth check from `libs/` (D159); serves before it migrates (D157).

*Correction, 2026-11-13: this section used to read "Not implemented". That is
long false. Left recorded rather than silently replaced, per the
documentation convention.*
