## Why

Three defects and one missing capability on the console's Device pages, all
reported by the operator after live use (batch `refurbishing-fixes`, package
"Mjolnir sync rotation & insights"):

1. There is no way to bring an archived occurrence back into rotation. The
   operator's immediate need is the 149 archived occurrences of deck **C30
   "Lexic"**, and the only route today is editing `userdata.doc` by hand in
   Postgres.
2. The Insights page is broken in almost every panel. One field is the cause:
   `insights.js` keys its deck lookup on `c.D`, which holds the deck *title*
   ("Lexic"), while every comparison downstream expects the deck *code*
   ("C30"). Commit `c0823c686` introduced this while fixing the opposite
   defect, measuring a 360-card account; the operator's account today carries
   **both** `D` and `DECK_ID` on all 5,335 rows.
3. The raw-doc expander on the Sync page never renders. The account document
   is **2.47 MB**; the page fetches all of it and `JSON.stringify(doc, null, 2)`
   it into one unbounded `<pre>`.

## What Changes

**Bring archived occurrences back to rotation (new)**

- The Sync page's per-card table gains a selection column, a header
  select-all, and a "select all N matching this filter" affordance, since the
  table is server-side paged and the target set spans three pages.
- A bulk action **Bring back to rotation**, with a confirmation step that
  states field by field what will be written before anything is written.
- The write is the smallest one that produces a reviewable card that is one
  good review away from being archived again: `Stage 200 → 3`, `Park` key
  removed, `AutoParkHit → 1`. `CF`, `Time`, `Tag`, `AutoTagHit`,
  `numberOfReschedulings`, `D`, `DECK_ID`, `A`, `language` are untouched.
  The doc-level counters `archivedCards` / `inProgressCards` are recomputed.
- **BREAKING (spec-level):** `userdata-console`'s "the page has no write
  actions" requirement is amended. It becomes "exactly one write action,
  confirmed, scoped to restoring archived occurrences". `device-insights`
  stays read-only, unchanged.
- Every restore is recorded and shown in a **Restores** panel, and triggers an
  immediate backup run whose commit message names the operation — so the
  restore is a distinguishable commit in the backup repository rather than
  being folded silently into the next daily `backup <timestamp>` commit.

**Insights (fix)**

- Resolve the deck of an occurrence correctly, and make the resolution robust
  rather than dependent on which fields the device happened to send.
- Replace every figure and deck name that is hard-coded from the original
  mockup dataset with the account's own numbers.
- Contain renderer failures per panel, so one throwing panel can no longer
  blank every panel after it, and a missing account document produces a
  message instead of a blank page.

**Raw doc (fix)**

- The raw-doc view renders doc-level scalars immediately and shows the large
  arrays as collapsed nodes with a count, loading a slice only when expanded.
- A download link always serves the complete document as a file.

## Capabilities

### New Capabilities
- `rotation-restore`: selecting archived occurrences on the Sync page and
  returning them to rotation — the selection model, the exact field recipe,
  the confirmation contract, the restore record, and the annotated backup
  commit that marks it.

### Modified Capabilities
- `userdata-console`: the page is no longer strictly read-only — it gains
  exactly one confirmed write action (restore to rotation) and a Restores
  panel; and the raw-document view becomes bounded rather than rendering the
  whole document at once.
- `device-insights`: an occurrence's deck SHALL be resolved by deck code with
  a defined fallback order; every figure shown SHALL be derived from the
  account being displayed; and a panel that fails SHALL NOT prevent the other
  panels from rendering.

## Impact

- `mjolnir/hub/src/server.js` — the Sync page (`renderDevicePage`), the
  `/mjolnir/device/doc` route, a new restore route, the Insights route.
- `mjolnir/hub/src/userdata.js` — the restore write (reusing `merge`), the
  restore record, counter recomputation.
- `mjolnir/hub/src/insights.js` — deck resolution; removal of mockup-derived
  constants.
- `mjolnir/hub/src/insightsPage.js` — per-renderer containment, live figures
  in panel prose, the null-document path.
- `mjolnir/hub/migrations/` — a table for the restore record.
- **Outside this change:** the annotated commit requires backup-console's
  `POST /api/run` to accept a message annotation and the scheduler to use it.
  That half is proposed separately as root `openspec/changes/annotated-backup-commit`
  and must land first; without it the restore still succeeds and the Restores
  panel simply shows no sha.
- Device plane untouched: `mjolnir-sync`, `/mjolnir/userdata/*` and the OTA
  contract (`docs/11-ota-contract.md`) are not modified. The phone adopts a
  restore through its existing, unchanged "Pull cloud progress" button.
