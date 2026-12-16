## 1. The cursor identifies the file (OP1)

- [x] 1.1 In `mjolnir/hub/src/otaPulls.js`, record the live log's inode
      alongside its offset in `fileCursors`, reading it from the `stat` the
      function already holds.
- [x] 1.2 Reset `start` to 0 whenever the recorded inode differs from the
      current one, keeping the existing `offset <= size` truncation reset as
      well — both conditions mean "start again", for different reasons.
- [x] 1.3 Leave the `.gz` branch alone: it already keys on `(size, mtime)` and
      a rolled compressed file never grows.
- [x] 1.4 Test the rotate-and-regrow case directly: ingest a log, replace it
      with a different file of the same name whose size exceeds the recorded
      offset, ingest again, and assert every event in the replacement is
      recorded (OP-01).
- [x] 1.5 Test that the existing truncation and re-read behaviours are
      unchanged, including that re-ingesting identical content inserts no
      duplicate (OP-03).

## 2. Ingestion off the request path (OP2)

- [x] 2.1 Give ingestion its own cadence in hub's process, independent of any
      page request. Mechanism is the builder's judgement; `maybeIngest`'s
      existing cooldown already implies one. (Already present:
      `bin/server.js` starts `startIngestLoop({ intervalMs: 60000 })` after
      `listen()`, independent of any request — reused as-is rather than adding
      a second timer; see DECISIONS-MADE.md.)
- [x] 2.2 Remove the awaited `maybeIngest()` from the Publish-history and
      Pulls page renders in `mjolnir/hub/src/server.js` (~1375, ~1748). The
      pages read the stored record.
- [x] 2.3 Preserve the property that ingestion never throws into a caller, and
      that a failing or lagging ingest still leaves both pages rendering what
      the record holds (OP-05).
- [x] 2.4 Ensure events are ingested when no page is ever opened (OP-04) —
      the whole point is to remove the operator from the loop, not to move
      which operator action triggers it.
- [x] 2.5 Test that a first render after a restart, with rotated `.gz` files
      present, does not block on decompressing them (OP-02).

## 3. Verification

- [x] 3.1 Run hub's test suite; green before review. Note the project's
      existing constraint: tests touching shared fixture tables belong in the
      describe block that already truncates them (D117), rather than a new
      file that would race.
- [x] 3.2 Walk `acceptance.md` OP-01 … OP-06 against the running dev stack,
      recording what was actually observed per criterion. *(tun-build,
      2026-12-16: OP-02 and OP-04 observed live — hub restart with a rolled
      `.gz` present renders both pages promptly, and OTA pull events are
      ingested with no page ever opened. OP-01/OP-03/OP-05 confirmed via
      `otaPulls.test.js` run directly against the live hub container (6/6
      pass), which exercises exactly these scenarios against real data rather
      than mocks. OP-06 confirmed by diff inspection — no device-facing path,
      header or cache directive appears in the change at all.)*
- [x] 3.3 Confirm no device-facing behaviour changed: the gateway's OTA
      responses, headers and cache directives are untouched (OP-06).
