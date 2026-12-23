# kvern

Search what was said on NRK television.

kvern crawls NRK's public TV catalogue and downloads the **subtitles** of
every programme that has them — never video, never audio — and makes every
line searchable in all its word forms, with a link that opens NRK a few
seconds before the line. Private, personal learning and research use, with
NRK's permission (2026-12-22).

```
docker compose up -d                      # from the repository root
open https://<site>/kvern/                # operator credential
cd kvern && docker compose --env-file ../.env up -d --build   # 127.0.0.1:5059
```

Nothing is crawled until the operator presses **Start** on the Crawler page.

## The two processes

| service | does | talks to |
|---|---|---|
| `kvern-backend` | the pages and the API, read-only. Port 5059, no public port | the database, the index, the stored files |
| `kvern-crawler` | the ONLY thing that contacts NRK, and the only writer of the files and the index. No port, no gateway zone | NRK, the database, the volume |

They meet in the `settings` row: the UI writes what it wants (running,
paused, speed, category order, "check now", "back up now") and the crawler
reads it before every request. A changed setting therefore applies from the
next programme, and redeploying the UI never interrupts a two-day crawl.

## Being a polite client

One connection, one request a second by default, never faster than four, a
plain `kvern/1.0` user agent with no personal details. On `429` every request
stops for the time NRK asks (ten minutes if it does not say) and the pause is
recorded in the history. Geo blocks are respected: no proxy, no VPN, no
foreign exit — a Norway-only programme is recorded as such and rechecked
monthly.

## Where things are kept

```
/data/originals/<programme>.vtt.gz   the subtitle file EXACTLY as NRK served it
/data/tracks/<programme>.json.gz     the track list it was chosen from
/data/index/                         the Tantivy index — disposable
/data/archive/                       the yearly archives (KVERN_ARCHIVE_DIR)
```

Everything derived from a file — the lines, the written standard, whether a
programme is a translation — can be recomputed without asking NRK again.

## Commands

All of these run inside the container, from `/app`:

```sh
docker compose stop kvern-crawler
docker compose run --rm kvern-crawler python -m scripts.rebuild_index
docker compose start kvern-crawler
#   Rebuild the search index from the stored files and the database. No
#   request to NRK. The old index keeps answering until the new one is ready,
#   and the running backend picks the new one up without a restart.
#
#   STOP THE CRAWLER FIRST, and the command insists on it: the swap moves the
#   live index aside and deletes it, and a crawler still holding a writer on
#   it would go on committing into unlinked files — every programme it
#   indexed afterwards silently lost. `--force` is for a crawler that died
#   without clearing its heartbeat.

docker compose exec kvern-crawler python -m scripts.reclassify
#   Recompute Bokmål/Nynorsk and "is this a translation" from the stored
#   originals, after a rule changes. No request to NRK.

docker compose exec kvern-backend python -m scripts.import_ordbank
#   Re-import Norsk Ordbank (both written standards) into `word_forms`.
#   Runs by itself at boot; `--force` re-imports what is already there.

docker compose exec kvern-crawler python -m scripts.backup
#   Write the yearly archives. Only the years whose content changed are
#   rewritten. The Settings page's "Back up now" asks for the same thing.

docker compose exec kvern-crawler python -m scripts.restore_archives
#   Import the yearly archives into an empty kvern and rebuild the index.
#   Refuses to rebuild while the crawler runs; see "Backup and restore".
```

## Backup and restore

Two backups, because the two halves have different shapes (design K14):

- **The daily git backup** covers the `kvern` database — the settings, both
  category lists, saved and recent searches, the ignores and the crawl
  history. The rebuildable tables (the catalogue, the programmes, the word
  forms) are excluded by name, and `bin/_check_backup_sources.py` fails the
  standards check if an excluded table has no declared source.
- **The yearly archives** cover the subtitles: one compressed file per
  programme year, rewritten only when that year's content changed. They are
  NOT in the git backup — an estimated 1–2 GB of text that would be
  committed again and again.

To restore from nothing: restore the database dump as the `kvern` role, then
`python -m scripts.restore_archives`, which puts the original files back and
rebuilds the index. Ignores are keyed by NRK's own ids, so they survive.

**A copy off the server.** Settings → **Download** saves every yearly archive
as one `kvern-archive-<date>.tar`. Press **Back up now** first: the download is
what was last archived. To restore from it, from the repository root:

```sh
tar -xf kvern-archive-2026-12-23.tar
docker compose stop kvern-crawler        # the index rebuild refuses to run beside it
docker compose run --rm -v "$PWD/kvern-archive:/restore:ro" kvern-crawler \
    python -m scripts.restore_archives --dir /restore
docker compose start kvern-crawler
```

## Tests

```sh
cd kvern && PYTHONPATH=. python -m pytest            # the quick run: ~330 tests, ~25 s
cd kvern && PYTHONPATH=. python -m pytest -m heavy   # the crawler, end to end (~3 min)
cd kvern && PYTHONPATH=. python -m pytest -m slow    # 30 M lines, measured (~10 min)
cd kvern && PYTHONPATH=. python -m pytest -m ""      # all of it
```

The quick run is parallel (`-n auto`, pytest.ini) because every test has its
own temporary directory, its own SQLite file and its own stand-in on a free
port. It went from nine minutes to under thirty seconds.

**What the quick run does not cover.** `tests/test_crawler.py` is marked
`heavy` and left out of it: resume after a kill, no subtitle file fetched
twice, the one rate limiter, 429 and `Retry-After`, the three passes, pause
and the category order, the nightly check, the week-later refetch, the
monthly recheck, the trial, and failure retries. That is most of what the
crawler promises — so run `-m heavy` before a release, and whenever you
touch `crawl/`, `nrk/` or `search/`. One full crawl is 36 s, and 17 s of
that is Tantivy's `commit()` (138 ms, 130 times); there is nothing to shave
there without giving up the per-programme commit that makes a resume safe.

**The tests cannot contact NRK.** They never did — every one points the
client at the stand-in — but nothing enforced it and `scripts/crawler.py`
defaults to `https://psapi.nrk.no`, so one forgotten `KVERN_NRK_BASE` would
have been a routine `pytest` crawling a public broadcaster. `tests/conftest.py`
now refuses any connection, and any DNS lookup, outside this machine and the
compose network; `tests/test_sealed.py` proves it. The operator's permission
covers kvern crawling politely at one request a second; it does not cover a
test suite. `tests/standin/` is a stand-in that serves **the
mockup's own shows, lines and pictures** in NRK's response shapes, with
controls for the awkward answers (429, errors, timeouts, an empty file, a
changed file, a programme that expires). `tests/standin/__init__.py`'s
`MOCKUP_WORLD` documents the one sequence that turns a fresh kvern into the
screen the operator approved, so the UI tests and the acceptance run share
one definition of it.

## The links API

`GET /api/links?q=<query>&limit=<n>` answers with the number of matching
lines, the address of the full search in kvern, and up to `limit` lines from
different shows, each with an NRK address that opens at that line. It is the
search page — same parser, same ranking, same ignores — so the first link is
the line the page shows first. It takes the operator credential or
`INTERNAL_TOKEN`, and it answers with an error, never an empty success, when
search is unavailable.
