# Proposal

## Why

The Sync tab reports numbers that are not true. On 2026-12-20 the oldest visible sync read `completedSessions — → 99, totalCards +5350`: the whole deck, not that sync's change. The hourly sweep had deleted the row it should have been compared with. Separately, the archived tier sometimes reports itself unavailable while the backup service is healthy, most likely because its listing re-diffs every version on each page view under a 2-second limit.

## What Changes

- The sweep keeps one extra row per account, the newest one past the cutoff, as the comparison baseline.
- A sync with no earlier row to compare with says so, instead of counting the whole document as its change.
- "merged N PATCHes" says "at least N" when the backup period reaches past the visible window.
- `backup-console` remembers each commit's summary, so a page view only diffs commits it has not seen.
- The console allows the archive listing longer, and logs the reason when it fails.
- The sweep's coverage check stops requesting per-commit diffs it never uses.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `userdata-archive`: the retention rule keeps a baseline row; deltas and merge counts must not overstate or understate what is known; a healthy archive's listing must not get slower with history on every view.

## Impact

- `mjolnir/hub/src/userdata.js`, `syncTimeline.js`, `archive.js`, and `mjolnir/hub/bin/server.js` if the coverage call changes.
- `backup/console/src/state.js`, `server.js`: summary cache and an optional listing parameter.
- No schema change and no migration. Storage grows by at most one history row per account.
- The device plane is untouched: no change to `/ota/*`, `/blob/*`, `/audio-manifest/*`, `/mjolnir/userdata/*` or `mjolnir-sync`.
