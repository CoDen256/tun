## Context

The hub console's three Device pages — Sync (`/mjolnir/device`), Pulls, and
Insights — are the only operator view onto an account's progress. All three
are read-only by construction, and `mjolnir-sync` (D158) is the sole writer of
`userdata`, on the device's PATCH.

The measurements this design rests on were taken on 2026-12-20 against the
operator's own account, `tun-backup/userdata/3wEnqPaPO2cSg2WOqNt6FXuZZvC3.json`
(the D167 export):

- 5,335 occurrence rows. **Every row carries both `D` (deck title, e.g.
  `"Lexic"`, `"INTERMEDIATE VERBS"`) and `DECK_ID` (deck code, e.g. `"C30"`,
  `"B04"`)** — 44 distinct titles, 39 distinct codes.
- `Stage` distribution: `200` → 4,078 · `3` → 661 · `150` → 339 · `100` → 257.
  `Park` is `true` on exactly the 4,674 rows with `Stage ≠ 3`, and absent
  (not `false`) on the 661 in-rotation rows.
- Deck **C30 "Lexic"**: 355 rows over 197 cards — 206 in rotation, **149
  archived** at `Stage 200`. All 149 sit at `CF 10` (C30's `MaxInterval`) with
  `AutoParkHit 2`, and their stored `Time` runs **2026-12-10 → 2026-12-28**:
  50 already due, 99 falling due within eight days.
- In-rotation rows carry `AutoParkHit 0` (404) or `1` (257). `Stage 3` with
  `AutoParkHit 2` occurs **nowhere** in the document.
- Document size 2.47 MB.

These numbers, and `mjolnir/docs/findings.md` R3/R4 (the `Stage` tiers and the
auto-retirement rule), are the whole basis for the restore recipe below.

## Goals / Non-Goals

**Goals:**

- Return a filtered set of archived occurrences to rotation from the console,
  with the smallest possible edit to the account document.
- Make the restore a distinguishable event in the backup repository's history.
- Make every Insights panel correct and filter-responsive, and make a single
  panel's failure survivable.
- Make the raw-document view usable at 2.47 MB and beyond.

**Non-Goals:**

- Any change to the device plane. `mjolnir-sync`, `/mjolnir/userdata/*`, the
  OTA contract and the on-device JS patches are untouched. The phone adopts a
  restore through the existing "Pull cloud progress" button
  (`patches/js/progress-sync-manual-companion.js`), which already does a
  wholesale `setTotalCards(doc.totalCards)`.
- Pushing from server to phone. There is no such mechanism and none is added.
- Archiving a card from the console. Only the restore direction is in scope.
- Conflict detection between an operator write and a device PATCH. See Risks.
- Restoring `Stage 100` / `Stage 150` rows is permitted by the same mechanism
  but is not the operator's stated target; the recipe below is defined for all
  three archived tiers.

## Decisions

### D1 — The restore recipe: three fields, nothing else

| field | before | after | why |
|---|---|---|---|
| `Stage` | 200 / 150 / 100 | `3` | the only value meaning "in rotation" (findings R3) |
| `Park` | `true` | **key removed** | `Park` is redundant with `Stage` (R3); native in-rotation rows have no `Park` key at all, so removing it reproduces the real shape rather than inventing `false` |
| `AutoParkHit` | 2 | `1` | see below |
| `CF`, `Time`, `Tag`, `AutoTagHit`, `numberOfReschedulings`, `D`, `DECK_ID`, `A`, `language`, `Type`, `Graduated`, `Postponed` | — | **untouched** | operator direction: "the less edits to the target file the better" |

**`AutoParkHit → 1`, not 0 and not left at 2.** Per R4, `AutoParkHit` counts
reviews survived *at* the deck's `MaxInterval`, and the occurrence retires when
it reaches `AutoHammerCount` (2 in every deck). `1` is therefore exactly the
operator's stated target — "the last stage before archive", one good review
from retiring again — and it is an attested, native state (257 live rows).
Leaving it at `2` would probably produce the same behaviour but creates a
`Stage 3` / `AutoParkHit 2` combination that exists nowhere in the real
document; `0` would grant two more ceiling reviews, which is not what was
asked for.

**`Time` is kept, and this is a deliberate load decision, not laziness.** The
149 C30 rows carry due dates spread across 2026-12-10 → 2026-12-28, so keeping
`Time` delivers 50 cards today and the rest as a drip over eight days. Setting
`Time = now` would stack all 149 on one day. The confirmation dialog states the
resulting distribution before the operator commits.

**Alternative rejected:** a full restart (`CF 0`, `Time = now`). It discards
the interval the card had earned and creates exactly the pile-up above.

### D2 — Archived rows only, never a whole card

An occurrence (`{ID, language}`) is scheduled independently of its siblings. In
C30, 206 rows of the very same cards are already in rotation with live
progress. A restore therefore operates on **occurrence rows whose `Stage ≠ 3`**
and never touches a sibling row that is already in rotation. Selecting "a card"
in the UI selects that card's archived rows only.

### D3 — The selection is a filter, not a list of ids

The per-card table is server-side paged (50 rows), and the target set is 149
rows over three pages. Shipping 149 ids from the browser would make the
operation depend on what the browser happened to have loaded. Instead the
restore request carries **the same filter parameters the table is showing**
plus an explicit expected row count, and the server re-runs the filter inside
the write transaction. The UI makes the distinction visible: ticking the header
checkbox selects the page, and an accent strip then offers "select all N
matching this filter".

The expected count is a guard, not decoration: if the server's own count
differs from what the operator confirmed, the restore is refused rather than
applied to a different set.

### D4 — One transaction, reusing `merge`

`userdata.doc` is a single JSONB document and `merge` (`hub/src/userdata.js:72`)
already does `SELECT … FOR UPDATE` → shallow spread → upsert → `userdata_history`
row, all in one transaction. The restore reads the document, rewrites the
matching entries of `totalCards`, recomputes `archivedCards` /
`inProgressCards` with the phone's own formula
(`totalCards.filter(c => 1 == c.Park).length`), and writes the whole
`totalCards` array back through `merge`. The `FOR UPDATE` is what makes a
second writer safe against a concurrent device PATCH.

Hub writing a table `mjolnir-sync` also writes is acceptable and not a zone
breach: both processes share one database by design, hub already owns the
migrations, and nothing about the device-facing request path changes.

### D5 — Provenance: a restore record in hub, and an annotated backup commit

`userdata_history` has no event-type column and is swept to 48 hours (D167), so
it cannot be the record. A dedicated `userdata_restores` table holds one row per
restore — when, which account, the filter that selected the set, the row count,
the tiers restored, and the resulting backup commit sha once known — and the
Sync page renders it as a **Restores** panel.

The commit itself is produced by the backup service, which per D164 is the only
writer of the git clone and per D167 is the only process that may export. Hub
therefore **requests** a run through backup-console's existing `POST /api/run`,
passing an annotation; the scheduler performs its ordinary export-and-commit
with that annotation in the subject. Hub never writes the clone.

**Alternative rejected:** hub writing a marker file into the backup volume —
forbidden by the single-writer rule the backup service enforces.

**Degradation:** backup-console being unreachable is a normal condition the Sync
page already designs around (`hub/src/archive.js`). The restore is already
committed to Postgres by then; a failed run request leaves the Restores row with
no sha and a visible "not yet committed" state. It never rolls the restore back
and never 500s the page.

### D6 — Insights: resolve the deck by code, with a defined fallback order

The single cause of the broken page. `insights.js:128` does
`byCode.get(c.D)` and `:140` sets `dk: c.D`, where `byCode` is keyed on the deck
code and `c.D` is the title. Downstream, `r.dk[0]` is compared against the deck
families `Z/A/B/C`, `r.dk === d.code` builds every deck aggregate, and
`dk.maxInterval` drives the ceiling logic — so a title breaks the hero chart,
the 45-day comb, the mosaic, the deck table, the heatmap, the timeline, the
interval ladder, every ceiling/leech flag, and the deck filter (whose
`<option value>` is a code).

Resolution order, first hit wins:

1. `c.DECK_ID`, when it is a known deck code.
2. `c.ID.slice(0, 3)` — the card id's own deck prefix, which is structurally
   guaranteed by the 6-character id scheme (`docs/03-data-model.md`) and is
   already the robust pattern used by `hub/src/deckPullEvidence.js:65`.
3. `c.D` matched case-insensitively against deck **titles**.

A row that resolves to no known deck is counted and reported in the page's
provenance panel rather than silently dropped or allowed to throw.

**Why a fallback chain and not simply `DECK_ID`:** the field set the device
sends has already changed once under us, which is how `c0823c686` came to be
written. Step 2 depends only on the id scheme, which is non-negotiable and
cannot drift.

### D7 — Insights: every figure derived, and failures contained per panel

Panel prose currently carries constants from the original mockup dataset —
"Where your 4,510 occurrences sit", "Only 913 of my 4,510 cards are live",
"Of the 1,342 cards holding both an N and an E side", "B04 alone holds 327 of
your…", "N 80.5% · E 18.3% · X 1.2%". Next to corrected charts these read as
authoritative and are wrong. Every such figure and deck name becomes a
placeholder filled from the payload at render time.

`renderAll()` calls eighteen renderers in a fixed sequence inside one
unguarded IIFE, so one throw blanks every panel after it — the amplifier that
turned a single bad field into "the whole page is empty", twice. Each renderer
is wrapped so a failure marks that panel with a readable error and the others
still render. Separately, `buildInsights` returns `null` for an account with no
document and the client dereferences `D.meta` immediately; that path gets a
message instead of a blank page.

### D8 — Raw doc: bounded by default, complete on demand

The server is not the problem; a 2.47 MB response is fine and the gateway
gzips it. The fix is what the page does with it. Doc-level scalars render
immediately; `totalCards` (5,335) and `decksStatus` (39) render as collapsed
nodes labelled with their length and load a bounded slice when expanded. A
download link serves the whole document as a file with
`Content-Disposition`, so nothing becomes unreachable.

Two defects in the existing expander are fixed in passing: `dataset.loaded` is
set before the fetch and is not cleared on a 2xx response of unexpected shape,
so a `{doc: null}` renders the literal text `null` and never retries; and
`/mjolnir/device/doc` is in `DB_BACKED` but fails `wantsJson()` (which matches
only `/api/` or `.json`), so a database outage answers this JSON endpoint with
the 503 **HTML** shell.

### D9 — A real document must exist in dev, or none of this is testable

The dev cluster holds twelve synthetic accounts of roughly 1 KB each;
`insights.json` answers `no such account` for anything real. No acceptance
criterion about charts, deck filtering or a 2.47 MB document can be observed
against that. The change therefore seeds one dev account from the committed
export `tun-backup/userdata/3wEnqPaPO2cSg2WOqNt6FXuZZvC3.json` — already in the
repository — as a developer-only fixture, loaded by an explicit script and
never by a migration.

## Risks / Trade-offs

- **The phone overwrites the restore.** `totalCards` is replaced wholesale in
  both directions and there is no version check anywhere: if the phone pushes
  before it pulls, its stale array wins and the restore is silently undone.
  → The success banner states the required next action ("pull cloud progress on
  the phone to apply"), and the Restores panel keeps the record so a lost
  restore is visible and repeatable. A version check is a device-plane change
  and is explicitly out of scope.
- **A restore applied to the wrong set.** → The confirmed row count is sent
  with the request and re-verified inside the transaction; a mismatch refuses.
- **The fallback chain masks a future field change.** A document that stops
  sending `DECK_ID` would silently fall through to the id prefix and keep
  working. → Which step resolved each row is counted and surfaced in the
  provenance panel, so a drift is visible rather than invisible.
- **Counter recomputation diverges from the device's.** → The formula used is
  the device's own, copied from
  `patches/js/progress-sync-manual-companion.js:193`.
- **`userdata-console`'s read-only guarantee is deliberately broken.** → It is
  narrowed rather than dropped: exactly one write action, confirmed, scoped to
  restoring archived occurrences. `device-insights` stays fully read-only.
