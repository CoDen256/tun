# refurbishing-fixes

## Packages

### Mjolnir sync rotation & insights
projects: mjolnir, backup

1. add feature, for mjolnir sync, where i can bring back the cards to rotation, i am not sure what exactly has to be done, just unparked or also updated the stage idk. I should be able to select in ui some cards and bring them back. The target is currently to bring all archived cards from C30 Lexic. So i overwrite existing ones and it updates it on the remote and then i do pull on my phone. and mark this commit specially somehow 
3. Mjolnir insights totally not working, some of the stuff is not displaying anything (The next 45 days, day by day) Selecting deck c30 for example doesn't change the graphics at all, leeaches stay the same, audio coverage, three memories per card, the whole library one cell per occuranc and other ones do not show up at all if filter is selected 
4. Mjolnir sync also doesn't show the raw doc, maybe its too big

### Mjolnir builder & gate fixes
projects: mjolnir

2. Measure audio existing cards in builder audio not working, not sure. Currently i am also not being able to see what cards were changed at all, from the ones in stabbur
5. Mjolnir builder refine projection: trim to only one example per sense, remove the verb additional inflections. If the sense has no examples and the sense is empty, don't display it at all.
 - examples should always start with capital letter and end with period
 - the preteritum and perfect inflections of verb: the different forms are joined with "/", so we need to catch one special case "et/a" for examle: samle: samlet/samla, har samlet/har samla, we need to always collapse the second with "a" ending to "(a)" after the "et" form, so the samle example is: samlet(-a) and har samlet(-a) this should ermove the samla. this should not touch any other inflections of preteritum and perfectum and it should detect them even if the samla appears before -et 
 - cut the number of senses per language to 1, except for nb. So for en and de, its always only the first sense

### stabbur
projects: stabbur
change: `stabbur/openspec/changes/stabbur-refurbishing-fixes`

6. add option to reload the gate to pickup changes in the title even if i already see the suggestions. Now i have to press "continue" and then back to reload the gate for it to pickup the changes in the title, i want manual button for that.- 
7. picking up an example from example of an expression should add example to the target examples and add the sense of that expression as the new sense to the target sense, not put it in the ()
8. i should be able to put a note to draft by specifying the note that replaces it's place. currently i do "duplicate" -> creates draft and then delete, i want it to be possible if want to put a ready note to the draft status

Added by the operator during the design session (2026-12-20), verbatim:

15. there are also some problems when i add examples from suggestions, from time to time it doesn't work, it just doesn't add anything, also same for expressions, sometimes when i say add to the sense it does nothing
16. i want to add to this package automatic deletion of senses, if the definition has no senses or empty texts and no examples at all

### hover-translate & capture reliability
projects: hover-translate
change: `hover-translate/openspec/changes/capture-reliability`

*(The `projects:` line read `hover-translate, mjolnir` until 2026-12-20.
Nothing in items 9–14 touches mjolnir; that was a triage slip. Item 13 was
split out into its own package the same day — see below.)*

9. hover translate is not working  after last changes
10. capture not displaying anything when selected something on page (also add only one action to the context menu, remove the display audio, only capture) on selection in the context menu on right click 
11. when pressed in the popup on "note" it just displays white box
12. when hovered over subtitles in youtube nothing is displayed
14. also the feature with forvo when i play the sound file it does not copy anything, actually it doesn't do anything at all.

### segment recording
projects: hover-translate
change: `hover-translate/openspec/changes/segment-recording`

*(Split out of "hover-translate & capture reliability" on 2026-12-20, during
that package's design session: it is a feature rather than a fix, and far
larger than the other five items combined. The operator chose the split so
the reliability fixes are not held up behind it. The two packages are
independently implementable — see the note under Dependencies.)*

13. can we move yt-dlp to extension instead of making yt-dlp requests on smia side. currently its very long and very difficult to do it, maybe from extension it will be much faster?

## Design notes — Mjolnir sync rotation & insights

Designed 2026-12-20. Two changes, because the work has a per-project half:
`mjolnir/openspec/changes/sync-rotation-and-insights` (items 1, 3, 4) and
`openspec/changes/annotated-backup-commit` (the `backup/` half of item 1's
"mark this commit specially"). Mockup accepted:
`mockups/restore-rotation.html`. Nothing dropped or deferred — all three items
are designed and captured.

Decisions the operator made:

- **The restore recipe is three fields.** `Stage 200 → 3`, `Park` key removed,
  `AutoParkHit 2 → 1`. Everything else — `CF`, `Time`, `Tag`, `AutoTagHit`,
  `numberOfReschedulings` — untouched, on the operator's "the less edits to the
  target file the better". `AutoParkHit 1` is the operator's "last stage before
  archive": per findings R4 the next review survived at the ceiling retires it
  again.
- **Keeping `Time` was measured, not assumed.** C30's 149 archived rows carry
  due dates 2026-12-10 → 2026-12-28, so keeping `Time` gives 50 cards today and
  the rest over eight days instead of a 149-card pile-up.
- **Archived rows only.** A restore never touches a sibling occurrence of the
  same card that is already in rotation (206 of C30's 355 rows).
- **The commit is marked by an immediate, annotated backup run**, requested
  through backup-console's existing `POST /api/run`. Hub never writes the git
  clone (D164).
- **Insights figures become live and renderers are contained**, both on the
  operator's explicit instruction.
- **The raw doc becomes a lazy tree plus a download link.**

Things found during design that the build phase must honour:

- The Insights breakage is a **regression from commit `c0823c686`**, which
  switched the deck lookup to `c.D` after measuring a 360-card account. The
  operator's document today carries **both** `D` (deck title) and `DECK_ID`
  (deck code) on all 5,335 rows. The fix is a resolution order ending in the
  card id's own deck prefix, which cannot drift.
- `userdata-console`'s "no write actions" requirement is **amended, not
  dropped** — exactly one confirmed write. `device-insights` stays read-only.
- **Dev has no real account.** Twelve synthetic rows of ~1 KB. The change seeds
  a dev fixture from `tun-backup/userdata/3wEnqPaPO2cSg2WOqNt6FXuZZvC3.json`;
  without it no acceptance criterion here is observable and the package is
  BLOCKED rather than passed.

Deferred to the builder's judgement (tier 2):

- The slice size and paging idiom for an expanded array in the raw-doc tree.
- The shape of the `userdata_restores` row beyond the fields the spec names.
- How the restore route encodes the table filter it re-resolves server-side.
- Where exactly the Restores panel sits on the Sync page.

## Design notes — Mjolnir builder & gate fixes

Designed 2026-12-20. One change, `builder-audio-log-and-projector-refine`, in
`mjolnir/openspec/`. Mockups accepted: `mockups/card-projection-refine.html`
and `mockups/builder-audio-progress-log.html`.

**Dropped:** item 2's second half, "see what cards were changed from the ones
in stabbur" — the operator does not want another editor view; the data already
exists as `forecast.wouldUpdate` and already drives the ship-strip markers.
Replaced, at the operator's direction, by an audio change log on the Audio
page, which is what the complaint was actually about.

**Declined:** backfilling the audio change log from current `card_slots`
state. The log starts empty; past lifts are instead auditionable via the
measure pass, whose "original" control now plays stabbur's untouched source.

**Deferred to the builder's judgement** (tier 2 — decide and record one line
each, do not guess silently):
- The streaming transport for the measure pass (chunked NDJSON vs SSE).
- Table and column names for the two new tables.
- Exact wording and spacing of the progress readout, the cache summary line,
  and the change log's empty state — the mockups fix the information and
  grouping, not the prose.
- Whether the change log paginates, and at what depth, once it grows.

**Raised, deliberately out of scope:** `projector.js` no longer accepts the
legacy `'`/`"` tone spellings (commit `e5a90e73b`) but
`openspec/specs/builder-pipeline/spec.md` still documents them. Either the
spec is stale or legacy rows are rendering tone marks as literal quotes. Needs
an operator decision; filed as a new backlog item, not fixed here.

## Dependencies

Between packages: none — all five remain independently implementable.

"hover-translate & capture reliability" and "segment recording" both carry a
delta against the same capability, `hover-translate`'s `stabbur-capture`, but
they modify **different requirements** within it (the context-menu item vs.
the capture surface carrying audio), so neither blocks the other and the two
deltas merge cleanly at sync time whichever archives first. This is the only
point of contact between them; no source file is owned by both.

Within "Mjolnir sync rotation & insights": `annotated-backup-commit` (root
`openspec/`, the `backup/` half) **before**
`sync-rotation-and-insights` (`mjolnir/openspec/`). The mjolnir half degrades
if the backup half is missing — the restore still applies and the Restores row
simply shows no commit sha — so this is an ordering preference, not a hard
block.

## Status

| package | status |
|---|---|
| Mjolnir sync rotation & insights | building — `mjolnir/openspec/changes/sync-rotation-and-insights` + `openspec/changes/annotated-backup-commit` |
| Mjolnir builder & gate fixes | archived — `mjolnir/openspec/changes/archive/2026-12-21-builder-audio-log-and-projector-refine` |
| hover-translate & capture reliability | archived — `hover-translate/openspec/changes/archive/2026-12-21-capture-reliability` |
| segment recording | archived — `hover-translate/openspec/changes/archive/2026-12-23-segment-recording` |
| stabbur | archived — `stabbur/openspec/changes/archive/2026-12-21-stabbur-refurbishing-fixes` |

## Design notes — stabbur (2026-12-20)

All five items locked in, none dropped or deferred. Items 15 and 16 were added
by the operator mid-session and captured into the same change. Change:
`stabbur/openspec/changes/stabbur-refurbishing-fixes` (one change, one project).

- **Item 6** — an explicit re-run control in the gate footer, not an automatic
  re-ask on text change: the operator rejected the debounce because the gate's
  list is a pick surface and must not move under a row being aimed at.
- **Item 7** — the destination decides the shape (gap → new sense, existing
  sense → pill union, tray → example only), and the expression's leftover
  against the headword becomes the new sense's complement. Operator's wording:
  *"sense of the drawer should go to the selected sense"*.
- **Item 8** — NOT an un-readying. D176 stands unamended; the action is the
  existing `POST /api/notes/<id>/move` transaction with the type left alone.
  The server change is that `type` becomes optional there.

- **Item 15** — the "sometimes it does nothing" is one defect with two
  surfaces, found by reading: candidate ids are positional, `fetchKind`
  reassigns them on every provider answer, and a take resolves at *commit*,
  so any lookup landing while a destination menu is open voids the key — and
  all six failure paths return with no toast. Fix: resolve the payload when
  the gesture starts, and no bail-out may be silent. `acceptance.md` A15.5
  requires reproducing it on the pre-change build first.
- **Item 16** — empty = no pills (blank pills count as none) and no examples;
  complement and provider do not keep a sense alive; an examples-only sense is
  kept (the SM10 migration shape). Removal is **live**, which the operator
  chose over on-save with the retype hazard stated, plus a guard: the row the
  caret is in waits until focus leaves. The save toast is explicitly NOT
  changed. The same rule goes server-side in `_clean_senses`, silently.
- **No mockups for 15 and 16** — agent's call, operator informed: 15 adds no
  UI beyond messages on paths that are silent today, and 16's behaviour is
  exactly the two cases the operator picked between.

Left to the builder's judgement (tier 2, decide and log one line):

- The phone layout for all three items — the design covers desktop only.
- The exact icon and copy of the gate's re-run control and the drawer's
  binding mark; the mockups show one tasteful option, not a locked one.
- Whether the Back-to-draft confirmation is a step inside the Replace sheet or
  a separate dialog, as long as both halves are stated separately before the
  commit and it can be backed out of.
- The exact wording of the abandoned-take messages (item 15), as long as each
  names what was not applied.
- How "the row the caret is in" is detected for item 16's guard — `E.sx.edit`,
  DOM focus, or both — as long as A16.2 passes.

Conflicts with settled decisions: none. Device plane (`docs/11`) untouched.

## Design notes — hover-translate & capture reliability (2026-12-20)

Change: `hover-translate/openspec/changes/capture-reliability` (items 9, 10,
11, 12, 14). Item 13 was split into its own package. Nothing dropped.
Mockup accepted: `mockups/forvo-audio-surface.html`.

**Items 9, 10, 11 and 12 are one defect, not four.** `smia-api-realignment`
reshaped stored settings into `machineTranslation{}`/`dictionary{}`, but that
reshape happens only in a one-shot `onInstalled → "update"` migration
(`settingsService.ts:40`), and every reader dereferences the result unguarded:
`tooltipService.ts:104-106` (items 9 and 12 — throws on every hover),
`inlineCaptureSurfaceService.ts:237` (item 10), `QuickNotePage.tsx:82` (item
11 — the render throws, hence the white box). `stateManager` assigns the
stored object raw on both its read paths. Whenever the migration does not
land, all four surfaces die at once.

The fix is **normalise on read, not migrate on an event** — one shared
`normalizeSettings()` at every read point, mirroring the `normalizeTooltipTheme()`
precedent already in this codebase one line away. Plus a popup error boundary,
so the next unguarded dereference is reported rather than silent.

Decisions the operator made:

- **Heal silently.** No banner, no "settings were repaired" notice. The only
  observable guarantee is that nothing is blank or dead. A visible notice was
  offered and declined.
- **One context-menu item, rendered flat.** Chrome renders a single
  contributed item at top level and auto-groups two or more under the
  extension's name. The operator wanted no submenu hop, so the recording-pill
  entry goes; `Alt+Shift+R` keeps the capability. *The builder must confirm
  this Chrome behaviour empirically before relying on it* — if two items do
  render flat, the operator's preference was both ungrouped and the removal is
  void.
- **Forvo: diagnose before choosing a mechanism.** The clipboard write sits in
  a `play` handler with no user activation, so Chrome drops it. A second cause
  may be stacked behind it (a detached `new Audio()` never reaches a
  document-level listener). The design fixes the *outcome*; the mechanism is
  evidence-led, and establishing which cause it is is the first build task.
- **Both Forvo destinations kept** — Copy the URL (stabbur's editor already
  fetches a pasted audio link, so this works end-to-end with no stabbur
  change) *and* Send to stabbur for a sha256. Repeated sends are
  content-addressed, so duplicates are a non-issue.
- **No contributor name** on the Forvo surface, at the operator's instruction:
  reading Forvo's row markup is what the current adapter deliberately refuses
  to do, and the pointer notch already disambiguates the row.
- **No outbox for Forvo sends.** The bytes live behind a stable remote URL, so
  queuing would duplicate megabytes to save one GET. Copy is the recovery.

Corrected during the session: an unattached blob is **not** in a queryable
pool. `stabbur/routes/blobs.py:23-32` — `POST /blobs` writes a file and
returns a sha256 with **no database row**; nothing lists it. (The `unattached`
query covers *captures*, not bare blobs.) Hence the hash gets its own copy
control rather than a passing mention.

Deferred to the builder's judgement (tier 2 — decide and log one line each):

- Where the popup's error boundary sits in the router tree and what it renders.
- Whether stabbur will accept its own `/blob/<sha256>` URL pasted into the
  note editor's link input, given its private/loopback host check. **Verify,
  do not assume** — if refused, show the bare hash; no acceptance criterion
  depends on it.
- Which module the shared `normalizeSettings()` lives in.

Conflicts with settled decisions: none. Device plane (`docs/11`) untouched.
D154 holds — hover-translate remains an external client; nothing here
deploys it from this stack.

## Design notes — segment recording (2026-12-20)

Change: `hover-translate/openspec/changes/segment-recording` (item 13).
Mockup accepted: `mockups/segment-recording.html`.

**The item as written is not buildable and was re-scoped with the operator.**
`yt-dlp` is a Python program; nothing runs it in a browser. It is also not on
the smia side — it lives in **stabbur** (`/api/enrich/manual-link/filmot`) and
**shadow**, and the root change `openspec/changes/ytdlp-client-unification` is
actively rewriting that path right now.

What makes the operator's instinct right anyway: the extension **already owns
every piece** of a browser-side audio path — `tabAudioRecorderService` plus an
offscreen document, `recordingPillService`, `AttachAudioPage`'s trim,
`audioOutboxService`, and `videoController` — and is missing only the
automation. The operator's own description was the design: *"open page on this
second, press start and then press stop"*, automated. A six-second clip costs
six seconds of real time instead of a whole-video download plus a bot-check
fight.

Decisions the operator made:

- **The segment is the hovered subtitle cue**, and must be *easily* adjustable
  — their explicit requirement, which is why the panel carries four
  affordances rather than one.
- **Keep both extend-by-cue affordances** (clicking the neighbour on the strip
  *and* the `add prev` / `add next` buttons). The redundancy is wanted.
- **Trigger from the inline capture surface**, which already carries the cue
  timecode and provenance — one flow, one send.
- **Restore the player's position and paused/playing state** on every exit
  path, including cancel and failure.
- **Cut faster-than-real-time recording.** Drawn in the mockup; tab capture
  records what the element plays, so a 2× take lands pitch-shifted and is
  unusable for a pronunciation note. Do not ship the control.
- **Split this item into its own package**, so the four reliability fixes are
  not held behind a feature of this size.

The load-bearing design call, accepted: **record a pad, select the cue.**
Recording is real-time, so widening after a take is expensive and trimming is
free. Recording the cue plus a pad and defaulting the selection to the cue
exactly makes the common repair ("300 ms more at the end") one drag inside
audio already captured.

Deliberately out of scope: **stabbur's and shadow's `yt-dlp` paths are not
removed.** This adds a browser-side path for "I am on the page right now";
the server still needs extraction for a pasted link. Keeping both is also what
keeps this change clear of `ytdlp-client-unification`.

Deferred to the builder's judgement (tier 2 — decide and log one line each):

- The record shortcut. `Ctrl+R` as drawn **collides with browser reload** and
  must be replaced.
- Re-record semantics. The mockup reopens the pre-take panel using the current
  trim as the new cue, which overwrites the displayed cue while provenance
  keeps the original. Not settled; default to the less surprising reading
  (reopen with the original cue).
- Whether `tabCapture` can be muted to the operator while still capturing. If
  it cannot, drop that setting rather than shipping a dead control.
- Whether a second capture refusal on a page collapses the panel for that
  page's lifetime.

Note for the build phase: `CaptureService.buildSource()` currently sets
`cueStartMs` and `cueEndMs` to the **same** `currentTimeMs` — there is no real
cue span in the code today. Exposing the cue's true end, and its neighbours,
is task 1 and everything else depends on it.

Conflicts with settled decisions: none. Device plane (`docs/11`) untouched.
