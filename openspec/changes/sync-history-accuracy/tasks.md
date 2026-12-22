# Tasks

## 1. True deltas (hub)

- [x] 1.1 Make `sweepHistory` keep the newest row older than its cutoff per account (D1). Verify in `mjolnir/hub/test/userdata.test.js` against Postgres: rows at 60/55/50/10 h leave 50 and 10; a second run deletes 0; an archive-bounded cutoff keeps the newest row before that cutoff; an uncovered account loses nothing.
- [x] 1.2 Separate `undefined` from `null` in `summarizeDelta` (D2). Verify with tests: 98 → 99 and +8 against a 50 h predecessor that is not itself listed; no `— → 99` or `+5350` without a predecessor; a recreated account is compared with empty.
- [x] 1.3 State the merge count as a minimum when the period is not fully visible (D3). Verify by rendering `renderSyncHistoryPanel` with fixtures: "at least 1 PATCH", "3 PATCHes", and the 50-row cut-off case.
- [x] 1.4 Correct the comments in `userdata.js` that describe the sweep and the baseline. Verify by reading them against the new behaviour.

## 2. Archive listing (backup-console, hub)

- [x] 2.1 Split `accountHistory` into a patch-free listing plus a bounded, shared, per-commit summary cache (D4). Verify with a `node --test` suite on a temporary git repository via `BACKUP_CLONE_DIR`: output equals the old single-call output (first commit included); a second listing runs no patch command; one new commit diffs one sha; two simultaneous listings run one patch command; a failed patch command is not cached.
- [x] 2.2 Accept `summaries=0` on `/api/exports/history` and use it in `archiveCoverage` (D6). Verify that no patch command runs, and that the coverage epoch is unchanged, including `null` for a pruned account.
- [x] 2.3 Raise the listing limit to 5 s and log failures with reason and elapsed time (D5). Verify with a stub server that a 3 s answer renders, a hung one is logged as a timeout while the recent tier still renders, and a refused connection is logged as unreachable.

## 3. Integration

- [ ] 3.1 Run the hub suite, the new backup-console suite and `bin/check-standards.sh`; all pass.
  - 2026-12-22: backup-console suite and standards check pass. Hub: 141 of 146 pass (serial, `INTERNAL_TOKEN` set). The three failing subtests (`hub.test.js` 18 and 21, `userdata.test.js` 5; five counting their parents) fail identically without this change. Left open until they are fixed or accepted.
- [ ] 3.2 With the stack running, open `/mjolnir/device` → Sync twice. Verify that the archived tier renders both times, the second no slower than the first, and that no entry claims the whole deck as its change.
  - 2026-12-22: passed with the two real services run as local processes on scratch data (60 versions, 5,350 cards): first view 0.61 s, second 0.04 s. Still to be done on the real stack.
