# Batch: kvern

Opened 2026-12-22 by `/tun-build` (the change was designed by `/tun-design`
straight into `openspec/changes/kvern` on the same day; this directory is the
batch wrapper the build phase needs for its checklist and decision log).

## Packages

### `kvern` — search over NRK's subtitles

Projects touched: **`kvern/` (new)**, plus the one-line joins every new
project makes — `compose.yaml`, `postgres/init/bootstrap.sh`,
`grind/caddy/Caddyfile`, `grind/caddy/status/index.html`,
`libs/jsservice/layout.js`, `libs/icons/`, `backup/entrypoint.sh`,
`bin/_check_backup_sources.py`, `docs/`.

Backlog item, verbatim (`BACKLOG.md`, "/tts and /links nrk.tv"):

> separate service that indexes and let's search through nrk.tv corpus
> what about nrk tv only, how hard would it be to index everything?

OpenSpec change: `openspec/changes/kvern` (root — cross-cutting: it adds a
project, a database and a gateway zone).

No other package: nothing else in this batch, so no dependency direction.

## Status

| package | status |
|---|---|
| `kvern` | building |

## Deferred, by the design itself

- **Tasks 8.1–8.3 (trial against NRK)** — `tasks.md` requires the operator's
  explicit go-ahead before any request leaves the server. Not run here; the
  steps are in `OPERATOR-CHECKLIST.md`.
- **The smia companion change** (`links-api`'s "no network call") — written
  when the operator starts that stage, per `design.md` K15.
