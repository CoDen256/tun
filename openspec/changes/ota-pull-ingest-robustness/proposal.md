## Why

Two defects in hub's OTA-pull ingestion were found by review on 2026-11-21,
measured, judged negligible at the current traffic, and **deliberately left
unfixed** in the `ota-pull-tracking` change. They are now being closed.

1. **Rotation can silently skip events.** `ingestPulls`
   (`mjolnir/hub/src/otaPulls.js` ~131) keys its file cursor on the **path
   alone** for the live uncompressed log, with no inode or identity check:
   `start = prev.offset <= stat.size ? prev.offset : 0`. When Caddy rolls
   `ota-pulls.log` and the replacement grows past the previous offset before
   the next 60-second tick, those first bytes are never read. The
   content-derived dedup key protects against counting an event twice; it
   does nothing against never reading it. The `.gz` branch of the same
   function already keys on `(size, mtime)` and is not affected.
2. **Ingestion runs on the page-render path.** `server.js` awaits
   `maybeIngest()` inside both the Publish-history and the Pulls page render
   (~1375 and ~1748), and `ingestPulls` uses `readFileSync`/`gunzipSync` plus
   up to n/500 sequential inserts. On the first render after a hub restart the
   cursor map is empty, so every rolled `.gz` is decompressed and re-parsed
   synchronously while the operator waits.

Neither is urgent — at ~16 OTA requests a day and an 8 MiB roll size, the
first would take years to trigger and the second is milliseconds. Both are
cheap, and leaving a known skip in the record that exists to be trusted is the
reason to close them now rather than later.

This change is batch `stabbur-ui-review`, package `adjustment to new api v2`.
The package's other items are separate changes: `builder-audio-and-publish-fixes`
in `mjolnir/openspec/` and `smia-api-realignment` in `hover-translate/openspec/`.
These two items live here because their capability, `ota-pull-tracking`, is a
root spec even though the code is mjolnir's.

## What Changes

- **The cursor identifies the file, not just its path.** Ingestion keys the
  live log's cursor on the file's identity (inode) as well as its offset, and
  restarts from zero whenever the identity changes, so a rotated-and-regrown
  log is read from its beginning rather than from a stale offset.
- **Ingestion leaves the request path.** Pages read whatever the record already
  holds; ingestion runs on its own cadence. A page render never waits for a
  log file to be decompressed or parsed.
- **No change to what is recorded, how it is deduplicated, or how it is
  displayed.** This change is about not losing events and not blocking
  renders — the event shape, the dedup key and every page stay as they are.

## Capabilities

### Modified Capabilities

- `ota-pull-tracking`: the durability requirement gains the half it was
  missing — rotation must not cause an event to be *skipped*, not merely must
  already-ingested events survive — and ingestion is required to be off the
  request path.

## Impact

- `mjolnir/hub/src/otaPulls.js` — the cursor's identity and the ingest
  scheduling.
- `mjolnir/hub/src/server.js` — the two page renders stop awaiting
  `maybeIngest()`.
- **Device plane:** none. OTA pulls are observed from the gateway's own access
  log (D166); no device-facing byte, endpoint or header is touched by this
  change, and nothing here depends on the device reporting anything.
- No schema change: `ota_pulls` rows, the dedup key and the pages are
  unchanged.
