# refurbishing-fixes

## Mjolnir sync rotation & insights

Changes: `mjolnir/openspec/changes/sync-rotation-and-insights`,
`openspec/changes/annotated-backup-commit`.
Agent-verified: **41 of 42 criteria PASS, 1 BLOCKED, 0 FAIL.**

### Deploy

Standard pull / rebuild / restart, plus:

1. **One schema migration, `023_userdata_restores.sql`.** It runs itself at
   hub boot (D157 — hub serves first, migrates after). Confirm it landed:
   ```sh
   docker compose exec -T postgres psql -U tunadmin -d mjolnir \
     -c "\d userdata_restores"
   ```
   If the table is absent, hub reports **degraded** rather than failing to
   boot, and the Sync page's Restores panel is the only thing that breaks.
2. **Rebuild `backup` and `backup-console` too** — this package changes both.
   The mjolnir half degrades gracefully against an un-rebuilt backup service
   (the restore applies, the Restores row shows "not yet committed"), so the
   order does not matter, but both are needed for the marked commit.
3. No new environment variable, no compose change, no new volume.

### Test live

**The restore — do this with a real pull on the phone.**

1. `/mjolnir/device`, select your account, filter deck **C30 Lexic** + state
   **retired at ceiling**. Expect ~149 matching.
2. Tick the header checkbox → the strip offers "select all N matching this
   filter". Take it, and check the bulk bar count jumps to the full set.
3. Press **Bring back to rotation** and *read the confirm dialog before
   confirming*. It must show `Stage 200 → 3`, `Park true → key removed`,
   `AutoParkHit 2 → 1`, the unchanged fields, and the due-date split
   ("N already due; the remaining M fall due between …"). **Cancel once** and
   confirm nothing changed.
4. Confirm for real. Expect the banner, the filter to report 0, and
   C30 + "in rotation" to report ~355.
5. **On the phone: account screen → "Pull cloud progress".** This is the only
   way the restore reaches the device — there is no server push. Then check
   the restored cards actually appear in review.
6. **The thing to watch for:** if the phone *pushes* before it pulls, its
   stale local array overwrites the restore and your work is silently undone.
   `totalCards` is replaced wholesale in both directions with no version
   check. Pull first, always.
7. Back on `/mjolnir/device`, the **Restores** panel should list the restore
   with a commit sha chip. Verify that commit exists:
   ```sh
   git -C <backup repo> log --oneline -5
   ```
   The subject is `userdata: restore #<id> <uid> — <n> occurrences of <deck> to rotation`.

**Insights.** Open `/mjolnir/device/insights`. Every panel should be
populated. Select several decks in the filter — the hero chart, the 45-day
comb, the mosaic, Leeches, Audio coverage and Three memories per card must
all change, and the numbers written in each panel's prose must match its own
chart. Nothing should read `4,510`, `913`, `1,342`, `327` or `80.5%` unless
that is genuinely your number.

**Raw doc.** On `/mjolnir/device`, expand "raw doc". Scalars should appear
immediately, `totalCards` should be a collapsed node labelled with its count,
and the download link should give you the whole document.

### Verified by agents, but worth your eye

- The restore wrote exactly three fields: a positional diff of all 5,335 rows
  showed 149 changed, none outside C30, every one differing only in
  `Stage`/`Park`/`AutoParkHit`. Siblings already in rotation were
  byte-identical.
- The device plane is untouched — `bin/device-baseline.sh` re-run gave zero
  diff across all 238 lines of the `/mjolnir/userdata/` section.

### NOT verified — check these yourself

- **A4.6, archived-commit raw doc.** Could not be tested: every version in the
  dev backup clone was ~10 hours old against the hard-coded 48 h
  `HISTORY_RETENTION_HOURS`, so no archived row existed to expand. On the live
  system you have real archived commits. Expand one on the Sync page and
  confirm its document and diff still open.
- **A1.1 wording deviation (needs your call, not a defect).** Rows already in
  rotation deliberately render no checkbox, because they are ineligible. The
  written criterion says a checkbox appears on *every* row. The implementation
  is coherent with the design's "archived rows only"; the criterion is too
  broad. Say whether you want the criterion reworded or the checkbox shown
  disabled instead.

### Traps for anyone working in this area later

- **`mjolnir/hub/test/*.test.js` truncate `userdata` and `userdata_history`
  on the live dev database.** Running hub tests destroys the dev fixture.
  Reload with
  `docker compose exec -T mjolnir-hub node bin/load-dev-fixture.js --apply - < tun-backup/userdata/<uid>.json`.
- **`npm test` in `mjolnir/hub` is not trustworthy** — every file runs in
  parallel against one shared database and they truncate each other
  (19 failures on one run, 30 on the next). Judge a file on its own:
  `node --test test/restore.test.js`. Pre-existing, not introduced here.
- Dev's `BACKUP_REPO_URL` is a local bare repo, so test runs never touch the
  real backup remote. The dev backup repo now contains several test commits,
  including one annotated `userdata: probe from hub, ignore`.

### New backlog items found during this build

- **Bundle card content stores HTML entities and they render literally.**
  `mjolnir/data/logic/1.5.12-patch42-….js` holds card B01030's E side as
  `&#230;`; every consumer strips tags then escapes, so the Sync table,
  Leeches and insights tooltips show `t au , s au &#230; &#649;` and
  `[&ensp; 1 po:`. Pre-existing, deliberately not fixed here. Fix by decoding
  entities once in the card-content path.
- `mjolnir/hub` tests need isolation from the live dev database (see traps).
