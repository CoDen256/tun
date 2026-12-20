# Acceptance criteria — batch `refurbishing-fixes`, package "Mjolnir sync rotation & insights"

Every criterion below is checked by **observing the running UI in dev compose**
(claude-in-chrome), never by reading code and never by trusting a log line. A
criterion passes only when the described end state was seen.

**Precondition P0 — the dev fixture.** The dev cluster's `userdata` table holds
an account loaded from `tun-backup/userdata/3wEnqPaPO2cSg2WOqNt6FXuZZvC3.json`
(5,335 occurrence rows, 2.47 MB, deck C30 "Lexic" with 206 rows at `Stage 3`
and 149 at `Stage 200`). Without it nothing below can be observed and the
package is BLOCKED, not passed. The operator-plane gate is Basic Auth at the
gateway; log in manually in a plain tab first.

---

## Item 1 — bring cards back to rotation

**A1.1** On `/mjolnir/device` with the fixture account selected, the per-card
table shows a checkbox in the leftmost cell of every row and a select-all
checkbox in the header.

**A1.2** With the deck filter set to `C30` and the state filter to "retired at
ceiling", the panel reports **149** matching occurrences and the pager reads
`showing 1–50 of 149`.

**A1.3** Clicking the header checkbox in that state selects the 50 rows on the
page, and a strip appears offering to select all 149. Clicking that strip
changes the bulk bar's count from `50` to `149` and the strip changes to offer
selecting only the 50 on this page.

**A1.4** With a selection active, a bulk action bar is visible showing the
selected count, a "Bring back to rotation" button and a Clear control. With no
selection, the bar is not present.

**A1.5** Pressing "Bring back to rotation" with 149 selected opens a
confirmation step showing, as readable text: `Stage 200 → 3`, `Park true →
removed`, `AutoParkHit 2 → 1`; `CF`, `Time`, `Tag`, `AutoTagHit` and
`numberOfReschedulings` named as unchanged; the recomputation of
`archivedCards` / `inProgressCards`; and a due-date line stating how many of
the 149 are already due and how many fall due later.

**A1.6** Cancelling the confirmation leaves the table unchanged: the same
filter still reports 149, and `SELECT updated_at FROM userdata` for the fixture
is unchanged.

**A1.7** Confirming the restore returns the page with a success banner naming
the count and telling the operator to pull cloud progress on the phone.

**A1.8** After the restore, the same filter (`C30` + "retired at ceiling")
reports **0** matching occurrences, and `C30` + "in rotation" reports **355**.

**A1.9** Inspecting one restored occurrence in the raw document shows
`"Stage": 3`, `"AutoParkHit": 1`, **no `Park` key**, and `CF`, `Time`, `Tag`,
`AutoTagHit`, `numberOfReschedulings`, `D`, `DECK_ID`, `A` and `language`
holding the values they held before. Compare against a copy of the row taken
before the restore.

**A1.10** A C30 card that held one `Stage 3` occurrence and one `Stage 200`
occurrence before the restore has its previously-live occurrence byte-identical
afterwards — same `CF`, same `Time`, same `AutoParkHit`, same reschedule count.

**A1.11** The document-level counters after the restore satisfy
`archivedCards = count(Park truthy)` and `inProgressCards = count(Stage 3)`
taken directly over `totalCards`, and `archivedCards` has fallen by exactly 149
while `inProgressCards` has risen by exactly 149.

**A1.12** A Restores panel on `/mjolnir/device` lists the restore with its
date, the deck, the occurrence count and the state restored from.

**A1.13** Submitting a restore whose confirmed count no longer matches the set
the server resolves writes nothing: the account's `updated_at` is unchanged and
the operator sees a message saying the set changed. (Exercise by altering the
row count in the submitted request.)

**A1.14** Attempting to restore a selection that includes an occurrence already
at `Stage 3` leaves that occurrence untouched.

**A1.15** With backup-console stopped (`docker compose stop backup-console`),
a restore still succeeds — the banner appears, A1.8 holds — and the Restores
row shows the restore as not yet committed. The page does not show an error
page and does not return 500.

**A1.16 — device plane untouched.** `GET`, `PATCH` and `DELETE` against
`/mjolnir/userdata/<uid>` return byte-identical status, headers and bodies to
the same three calls captured before the change, including the three
unparseable error shapes (404 empty, 405, 503 empty). `git diff` touches
nothing under `mjolnir/patches/`, `mjolnir/sync/`, or `docs/11-ota-contract.md`.

---

## Item 3 — Insights

**A3.1** `/mjolnir/device/insights` with the fixture account loads with no
console error and every panel drawn.

**A3.2** "The next 45 days, day by day" shows non-zero bars on at least one
day, not an empty plot with axes.

**A3.3** Selecting deck **C30** in the page's deck filter changes the page:
the match count is non-zero, the occurrence table shows only C30 rows, and the
hero chart, the 45-day comb and the mosaic all redraw with fewer data points
than the unfiltered view. The specific failure this replaces — every panel
emptying on any deck selection — must not occur for any deck in the list.

**A3.4** "Leeches" lists at least one occurrence under the unfiltered view, and
its contents change when the deck filter changes, rather than showing the
"nothing in the current filter has been rescheduled 10+ times" placeholder.

**A3.5** "Audio coverage" shows a non-zero distribution across `N`/`E`/`X`, and
the numbers change when a deck filter is applied.

**A3.6** "Three memories per card" shows non-zero counts for `N`, `E` and `A`,
and they change under the deck filter.

**A3.7** "The whole library, one cell per occurrence" draws a populated canvas
with more than one deck band, and clicking a cell filters the page to that
cell's deck.

**A3.8** "Interval ladder" shows a column at the deck ceiling marked as such —
i.e. `maxInterval` resolved, not null.

**A3.9** No figure anywhere on the page reads `4,510`, `913`, `1,342`, `327` or
`80.5%` unless that number is genuinely the fixture's own value. Every number
in a panel heading or prose matches the corresponding chart.

**A3.10** Switching the account selector to a second account changes the
figures in panel headings and prose, not only the charts.

**A3.11 — containment.** With one renderer forced to throw (temporarily, in dev),
that panel shows a readable error and **every other panel still renders**. The
page is not blank below it.

**A3.12** Selecting an account with no stored document shows an explanatory
message and leaves the account selector usable. The page is not blank.

**A3.13** The provenance panel reports how many occurrences resolved to no
known deck (expected: 0 on the fixture).

---

## Item 4 — the raw doc

**A4.1** On `/mjolnir/device` for the fixture account, expanding "raw doc"
displays the document-level scalar fields (`dailyCards`, `archivedCards`,
`inProgressCards`, `restDays`, …) within one second.

**A4.2** `totalCards` appears as a collapsed node labelled with its length
(5335), not as 5,335 rendered entries. `decksStatus` likewise (39).

**A4.3** Expanding `totalCards` loads and displays a bounded slice, and the tab
remains responsive to scrolling and clicking throughout.

**A4.4** A download control is present and delivers the complete document as a
file whose byte length equals the stored document's.

**A4.5** With Postgres stopped, requesting the raw document yields a
machine-readable error that the expander prints as a readable reason — not the
HTML 503 shell and not the literal text `null`. Restarting Postgres and
expanding again succeeds without reloading the page.

**A4.6** Expanding a history entry's raw document and an archived commit's
document both still work as before.
