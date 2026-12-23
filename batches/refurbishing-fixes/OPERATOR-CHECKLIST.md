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

## stabbur

Change: `stabbur/openspec/changes/archive/2026-12-21-stabbur-refurbishing-fixes`
(items 6, 7, 8, 15, 16). Agent-verified headless: every criterion in
`acceptance.md` passes after one fix round. That doesn't mean you've accepted it.

### Deploy

Standard pull / build / restart of `stabbur-backend`. **No schema change, no
migration.** Stored notes that still hold an empty sense are cleaned the next
time they are saved; opening one marks it unsaved so a Save removes it.

### Test live (desktop)

1. **Gate re-run (6).** Open a word note with the gate. Edit the Text to a
   typo-fixed form: the smia box header goes amber ("for “old”") and ↻ in
   the gate footer is highlighted. Press ↻: the list answers the new text and
   the gate stays open. With a countdown running, ↻ stops it for good.
2. **Drawer pulls (7).** Open Related on a verb such as `å samle`, Use an
   example of an expression → New sense: the new sense has the definition as
   separate pills per language, `seg`-style complement, the example, and no
   `( … )` anywhere. Use another example of the same drawer sense: the menu
   offers "Append to ③" and the line shows `→ ③`. Merging into an existing
   sense never changes its complement. Undo restores the senses and the drawer marks.
3. **Takes never silently fail (15).** Take suggestions and expressions while
   providers are still loading (right after Continue). Whatever you opened the
   menu on is what lands; anything that cannot be applied says so in a toast.
4. **Empty senses (16).** Delete a sense's last pill and click elsewhere: the
   sense disappears and the rest renumber. Delete it and retype in the same
   row: the row survives. `+ Add sense` then click away: it disappears. A sense
   with only examples stays. Save toast is unchanged.
5. **Back to draft (8).** On a ready note: `⋯` → Back to draft → pick a word
   draft → "Review the swap" shows both halves → Back to draft. The editor
   opens a new draft holding the old content (incl. audio and unsaved edits);
   the original id now holds the picked draft, still ready; the picked draft
   is gone. On the phone the card keeps its progress and shows the new content.

### Verified by agents, but worth your eye

- Phone layout was not designed or specifically tested. The menus render as
  action sheets and live empty-sense removal applies there too. On the phone,
  deleting a sense's last pill from the action sheet removes the sense at once
  (Undo brings it back).
- A gate re-run asks the Stage-1 kinds again with the new text, but only
  re-fills fields already filled from the old text if the gate was opened via
  Force prefill (review finding, accepted as designed: "the same work openGate does").
- The item-7 test data (`samle seg` with an en `gather` line) was injected by
  the tester. Real providers did not return that exact sense. The real
  nb-only line `gradvis bygge seg opp til en masse` was used for A7.10.

### Dev database leftovers

The tester left 11 **ready** test word notes in the dev database (ready notes
cannot be deleted, D176): `3daedc8d…`, `b26225b9…`, `597d880b…`, `4e7fab8b…`,
`2efc36a4…`, `8a8bb5e3…`, `5f03ebd5…`, `0a062583…`, `5a0be53c…`, `65aeef7f…`,
`9207ed05…`. Dev only. Ignore them or remove them by SQL.

### Dev stack note

smia was brought up into the `stabbur` Compose project so stabbur can reach it
standalone: `cd smia && docker compose --env-file ../.env -p stabbur up -d smia-backend`.

## Mjolnir builder & gate fixes

(Builder part only so far: `builder-audio-log-and-projector-refine`.)

1. **Expect a huge `wouldUpdate` on the first publish — that is success, not a
   fault.** The projector now drops the participle block, shows one example per
   sense, collapses `samlet/samla`, truncates en/de, drops empty senses and
   capitalises sentences. Every already-minted word and expression card is
   regenerated from the projector on each publish, so the first forecast and
   the first publish after deploy rewrite essentially the whole lexic corpus's
   card content, and the ship-strips show a very large "will update" set. It is
   an ordinary content update over the existing OTA path; nothing on the phone
   needs a migration. Sense numbers on a card can now differ from stabbur's
   (empty senses are dropped and the rest renumber).
2. **Audio page, first Measure is slow once.** Every card's clip is fetched and
   run through ffmpeg the first time; a bar and `Measuring N of M cards…` run
   while it works. Every later pass reads the stored measurements and takes
   about a second. The change log starts empty on purpose — hear any card
   against its source with **▶ original** in the Measure table.
3. **Two new tables in the builder's database** (`audio_loudness_cache`,
   `audio_lift_log`) plus a memo table (`audio_derivation_memo`), created by
   the hub's migrations 024/025 at the next hub start. Additive; nothing is
   altered.
4. **First publish after deploy also logs earlier lifts.** The change log is
   idempotent per (card, published hash): cards lifted before the log existed
   appear under the first publish's build id. Expected, not a fault.
5. **Known unrelated red test:** `deckConsolidationPipeline` "the next real
   publish produces exactly the expected decks" fails with and without this
   change (prune skips decks whose row the consolidation migration deleted).

**Live flows to test (phone/browser):**
- `/builder/audio` → *Measure existing cards*: button disables, bar and
  `Measuring N of M cards…` advance; table appears. Run again: seconds, with
  "from stored measurements" summary.
- In the table (changing AND "not changing / already lifted" rows) press
  **▶ original** vs **▶ after** — original is the quiet stabbur recording.
- Publish with a lift → change log panel shows the build group on top with
  before/gain/after and ▶ original / ▶ published per card.
- Card preview of a verb like *samle*: `samlet(-a)` / `har samlet(-a)`, one
  capitalised example with a period per sense, no participle block, empty
  senses gone and numbering consistent between E and X, only first en/de gloss.

## hover-translate & capture reliability

Change: `hover-translate/openspec/changes/archive/2026-12-21-capture-reliability`
(items 9, 10, 11, 12, 14). Agent-verified: **9 criteria PASS live, 1 FAIL →
fixed (not re-confirmed live), 20 BLOCKED by the test harness itself (not
by product behaviour) — see below.** This is a lower confidence sign-off
than the other packages in this batch; read the "not verified" section
before trusting it.

### Security — read this first

While testing this package, a tester subagent's own transcript carried a
self-reported warning that it had navigated to a URL with your live
operator Basic Auth credential embedded in plaintext
(`https://operator:<password>@...`), instead of using the sanctioned
manual-login workaround. That means the real credential may now sit in
this browser profile's history (and possibly in a tool transcript) in
plaintext. **Recommend rotating `OPERATOR_AUTH_TOKEN`** and clearing that
tab's history when convenient. This was flagged to you live during the
build; nothing else in this package relates to it.

### Deploy

Standard pull / build / restart — `npm run build && npm run stage:chrome`,
then **reload the unpacked extension from `staging/chrome`** (not
`extension/dist` directly — that directory alone is not what Chrome loads;
confirmed the hard way mid-build when a code fix didn't show up until the
staging step ran). No schema change, no migration, no stabbur change.

**New permission: `webRequest`.** The manifest now requests it (read-only
observation, no `webRequestBlocking`) so the background script can see
Forvo's audio network request directly — a content script cannot observe
it by any means (see Finding below). Chrome may show a permission-change
prompt on reload; accept it, or the Forvo surface won't resolve an address.

### Test live

1. **Settings resilience (9, 10, 11, 12).** Not verified live this round —
   see "Not verified" below. If you want to self-check: open DevTools
   console on any page with the extension active and run
   ```js
   chrome.storage.sync.set({
     settings: { sourceLanguageCode: "nb", providers: ["google"], targetLanguages: ["en"] },
     settingsVersion: 6,
   });
   ```
   then reload the *page* (not the extension), hover a Norwegian word, and
   open the popup's Quick Note / Audio / Settings pages — all four should
   render normally instead of a blank tooltip or a white popup box.
2. **One context-menu item (10b).** Right-click any page — confirmed live
   during the build: exactly one flat entry ("Capture selection to
   stabbur…"), no submenu. `Alt+Shift+R` should still toggle the recording
   pill — not independently re-confirmed this round, worth a quick check.
3. **Forvo audio surface (14).** Open a Forvo word page (e.g.
   `forvo.com/word/uvanlig/`) and click a pronunciation.
   - A small surface should appear beside the row with the word and the
     resolved mp3 address — **confirmed live**.
   - **Copy** should put the full address on the clipboard — **confirmed
     live**.
   - **Send to stabbur** should fetch the audio and return a sha256 —
     **this is the one criterion that failed during the build** (a CORS
     error, always) **and was fixed** by moving the fetch into the
     background script, but the fix was never re-confirmed live: forvo.com
     started serving a Cloudflare "verify you are human" challenge to the
     test browser partway through the build (almost certainly from the
     volume of automated clicking), and solving that is something this
     build does not do under any circumstance. **Please try Send yourself**
     — if it still fails, it's a live finding, not something silently
     swept under the rug.
   - Clicking a second pronunciation while a surface is open should move
     and refill it (never two at once); Esc / outside click / scrolling
     away should dismiss it; waiting 30 seconds should not — all
     **confirmed live**.
   - A pronunciation that genuinely can't resolve an address should still
     open a surface saying so, with no Copy/Send buttons — **confirmed
     live** (happened naturally on one of three test pronunciations).

### Not verified — check these yourself

Most of this package's acceptance criteria came back **BLOCKED**, not
pass or fail, because the browser-automation tool used to test it has hard
limits unrelated to this product:
- It cannot run JavaScript in the content script's isolated world, so the
  "stale settings shape" fixture above could never actually be written —
  **items 9, 11, 12 and most of 10 are unverified this round**, not because
  anything failed, but because the setup step for testing them never landed.
- It cannot open `chrome-extension://` pages at all, so the popup's Quick
  Note / Audio / Settings pages (item 11, the white-box fix) were never
  opened.
- It cannot dispatch native context-menu clicks or OS-level keyboard
  shortcuts (`Alt+Shift+R`, `Alt+Shift+C`), so the menu-grouping behaviour
  itself (R-14, confirmed) was checkable but the shortcut-driven criteria
  around it were not.
- Pasting the Forvo URL into stabbur's note editor, and confirming a
  capture still reaches stabbur as a draft (no regression), sit behind the
  gateway's Basic Auth, which is a known issue for this automation tool.

None of this means those four fixes are broken — `normalizeSettings()` has
six passing unit tests covering exactly these shapes (null, `{}`, the
pre-v7 shape, a partial object, identity on a valid object), and the error
boundary's placement was reviewed and reasoned through, just never clicked.
It means this is the first package in this batch where "agent-verified"
should be read as "code-reviewed and partially browser-tested," not
"walked end to end."

### New backlog items found during this build

- None beyond what's listed above as "not verified" — no new defects found
  outside this package's own scope.

## segment recording

Change: `hover-translate/openspec/changes/archive/2026-12-23-segment-recording`
(item 13). The final build was tested in a throwaway Chrome with a stand-in
YouTube page and stabbur. **It has not run on real YouTube yet**: that, and
listening with your own ears, is what this list is for.

### Deploy

No migration, no schema change, no server change. `staging/chrome` is already
built.

1. `chrome://extensions` → reload hover-translate (from `staging/chrome`).
2. Reload the YouTube tab.
3. Click the extension's toolbar icon once on that tab. Chrome only allows tab
   recording after that; without it you get "Extension has not been invoked".
4. Popup → Settings: **check the backend host.** It was switched to
   `http://localhost:8080` for testing on 2026-12-21. Set it back to your
   production host for real use, or every capture goes to the dev stack.

### Test live (about 10 minutes)

Use a video with real Norwegian subtitles, and one with auto-generated ones.

1. **Main flow.** Let a few lines play, go back to one, click a word, press
   *Record segment*. The video jumps, plays the line, stops by itself, and
   returns to where it was. *Play selection*: is it exactly that line, with
   no clipped first or last sound?
2. **Send it**, open the note in stabbur, play the audio there. Same line?
3. **Adjust.** `add next` (needs the next line watched once), drag a handle,
   `Reset to cue`. The time, the cost and the mark on YouTube's bar move
   together. Then try the same in fullscreen: is the mark visible there?
4. **Widen after recording.** Drag a handle outward: longer, no new recording.
5. **Cancel** a take, and press **Esc** during another. The video returns to
   where it was both times.
6. **Speed.** Set 1.5x and record: the clip is normal speed, and the video
   goes back to 1.5x.
7. **Offline.** With stabbur unreachable, send one with audio: the toast says
   "queued, will retry". Bring stabbur back and send another: both arrive.
8. **Recording pill.** `Alt+Shift+R`, record, stop: still lands in the Audio
   tab.
9. **A protected site** (Netflix, or NRK if it refuses): the panel gives a
   reason, and *Send capture* still works without audio.

### Verified by agents, but worth your eye

- Auto-generated captions type out word by word and are now treated as one
  line. Tested on simulated captions only.
- The panel now also appears on the other supported subtitle sites.
- If the page keeps stuttering, a take fails with "the video stalled" rather
  than giving you a clip with a hole in it.

### Dev leftovers

Two test drafts in the **dev** stabbur, safe to delete: `qa-r4-2023kontinent…`
and `qa-r4-race-Asolnedgangen`.

### New backlog item found during this build

- Clearing the source on the capture surface and sending queues a capture that
  stabbur rejects on every retry (by code reading; it predates this package).
