# Design: ota-pull-ingest-robustness

Decided with the operator, 2026-12-15. Both items were found by review on
2026-11-21, measured, and deliberately deferred then; the operator chose to
include both now. Item ids (OP1, OP2) are used by `acceptance.md` and
`tasks.md`.

There is no UI in this change, so no mockup.

## OP1 — the cursor must identify the file, not the path

### What is actually wrong

```js
const prev = fileCursors.get(fullPath);
let start = prev && prev.offset <= stat.size ? prev.offset : 0;
```

The only check is `offset <= size`. The reasoning behind it — written in the
function's own header, and correct as far as it goes — is that truncation and
rolling are normal, and a file shorter than the recorded offset means start
again from zero. The gap is the case where the file is *not* shorter: Caddy
renames `ota-pulls.log` aside and opens a fresh one, and that fresh file grows
past the old offset before the next 60-second tick. Then `offset <= size`
holds, ingestion resumes mid-file, and everything before the old offset in the
**new** file is never read.

The dedup key cannot help. It is derived from the event's content and exists
so re-reading inserts no duplicate; nothing about it causes an unread byte to
be read.

### The fix

Record the file's identity alongside the offset, and treat a changed identity
as "this is a different file" — reset to zero. The inode is the direct
expression of that on Linux, and `fs.statSync` already returns it in the
`stat` this code holds.

The `.gz` branch needs nothing: it already keys on `(size, mtime)` and a
rolled compressed file never grows.

### Scope discipline

The event shape, the dedup key, the 60-second cadence and every page stay
exactly as they are. This change makes the resume point trustworthy; it does
not revisit what is recorded.

## OP2 — ingestion leaves the request path

### What is actually wrong

`server.js` awaits `maybeIngest()` inside the Publish-history and Pulls page
renders. `ingestPulls` uses `readFileSync`/`gunzipSync` and up to n/500
sequential inserts. After a hub restart the cursor map is empty, so the first
render of either page decompresses and re-parses **every** rolled `.gz`
synchronously while the operator waits.

Today this is invisible — roughly 16 OTA requests a day — which is exactly why
it was left alone in November. It is included now because the fix is small and
the coupling is the kind that becomes a mystery slow page later.

### The fix

Ingestion runs on its own cadence; the pages read the stored record. The
mechanism is the builder's judgement (a timer in hub's process is the obvious
one, and `maybeIngest`'s existing cooldown already implies a cadence rather
than a per-request call).

Two properties must hold and are specified:

- **Events arrive whether or not anyone looks.** Moving ingestion off the
  render path must not make it depend on a *different* trigger that also
  requires an operator. A page that is never opened must not mean events that
  are never ingested.
- **A failing or lagging ingest never breaks a page.** The pages render what
  the record holds. This is already how `maybeIngest` is written — it resolves
  rather than throwing, with the comment calling itself "the belt to its
  braces" — and that property has to survive the move.

### What the operator will and will not notice

Nothing, in normal operation. The Pulls page may show events a cadence-length
older than a render-triggered ingest would have, which at 16 requests a day is
not a meaningful difference. If that ever matters, it is a new backlog item,
not a reason to put ingestion back on the render path.

## Device plane

Untouched, and not merely by convention: D166 is that the device plane may be
observed but never altered, and this change only concerns how the gateway's
own access log is read after the fact. No device-facing byte, endpoint, header
or cache directive is involved, and nothing here depends on the device
reporting anything — the requirement that forbids such a dependency is in the
spec being modified.
