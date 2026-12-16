# stabbur-ui-review

## smia dictionary adapter fixes (`smia/openspec/changes/archive/2026-12-14-dictionary-adapter-fixes`)

Verified by agents through the adapters' live answers in dev (criteria 1–6,
9–13, 15–17, 19–21, 23, 24 pass). The operator waived in-browser testing for
this package. The stabbur flows below and the stale-cache check were **not**
agent-verified, so they are yours.

### Deploy

1. Pull, then rebuild and restart `smia-backend` (smia only; stabbur needs no
   change for this package).
2. **One-time migration `a7d3c5e9f2b4`** runs automatically after boot
   (D157). It deletes the cached `/definitions` + `/expressions` answers of
   `dictcc_api`, `dictcc_static` and `ordbokene`, and the cached `/tts`
   answers of `dictcc_api`. Confirm it ran:
   `docker compose exec smia-backend alembic current` → `a7d3c5e9f2b4 (head)`.
   ElevenLabs and other `/tts` cache rows are kept, so nothing paid is
   re-synthesised.

### Test live

- [ ] **Stale cache gone:** `banne` in stabbur's definitions sheet, provider
  dict.cc, shows the new `over noen/noe` sense on the first open, not the old
  `fluchen`-only answer.
- [ ] **`å banne` (DA1):** definitions sheet, dict.cc: a separate suggestion
  with complement `over noen/noe`. Taking it stores that complement on the
  sense. The expressions sheet, dict.cc, no longer offers
  `å banne over noen/noe`.
- [ ] **`ta` (DA1):** dict.cc senses with complements `på noen/noe`, `av noe`,
  `imot noe` / `imot noen`. Nothing with `opp …` / `ned …`. Those stay in the
  expressions sheet.
- [ ] **`god` (DA2):** definitions sheet, ordbokene: an adverb group holding
  `i høy grad` and `vel; gjerne`. The text "brukt som adverb" appears nowhere.
  Also check `fast`, which should have an adverb group `som ikke kan flyttes`.
- [ ] **`banne` expressions, ordbokene (DA2):** `banne i kirken` reads
  `motsi/spotte en autoritet/noe hellig`.
- [ ] **`svær` / `et syn` (DA3):** dict.cc suggestions `uvanlig` →
  ungewöhnlich, and `evne til å se` → Sehkraft, as sense text, not labels.
- [ ] **`et gull` (DA4):** audio sheet, dict.cc: two `gull` rows (DasNi23,
  mtbboy1993). Take one, then the other: you hear two different
  recordings. The definitions sheet now offers `gold` / `Gold` (label `Au`).
- [ ] **German gender (DA5):** no `{m}`, `{f}` or `{n}` anywhere in dict.cc
  suggestions (try `en fyr`: `Typ/Kerl/Bursche`). Notes stored before this
  deploy are the `stabbur stored gender-mark cleanup` package's job.

### Follow-up: `dictionary-adapter-afterfixes` (`smia/openspec/changes/archive/2026-12-14-dictionary-adapter-afterfixes`)

Verified against the live dev adapters; no browser testing (waived).

- **One-time migration `c4e9a2f7d1b3`** runs automatically after boot, right
  after `a7d3c5e9f2b4`. It purges the cached dict.cc (`dictcc_api`,
  `dictcc_static`) `/definitions` and `/expressions` answers. Confirm:
  `docker compose exec smia-backend alembic current` → `c4e9a2f7d1b3 (head)`.
- [ ] **`ta` expressions, dict.cc:** `å ta opp` shows two senses, complement
  `noe` (`etw. aufnehmen`) and `noe (med noen)` (`bringe frem noe til
  drøfting`, `etw. (jdm. gegenüber) ansprechen/thematisieren`). No
  `å ta opp noe` row. `å ta seg` has `av noe`, and `å ta igjen` has `noen`
  (that is how dict.cc writes it).
- [ ] **No case labels:** no `Akk.`, `Dat.`, `Gen.` or `Nom.` on any dict.cc
  suggestion (try `stille opp`, `ta`). `in einer Schlange` still shows as a
  label on `å stille seg i kø`.
- [ ] **Long glosses:** `muggen`, dict.cc: the sense text reads
  `dekket av mugg eller som lukter mugg`, not a label.

## smia synonym lists + stabbur senses-editor-rehaul

(`smia/openspec/changes/sense-synonym-lists` + `stabbur/openspec/changes/senses-editor-rehaul`,
the two halves of the batch package "stabbur senses & expressions editor
rehaul" — they deploy together, archived 2026-12-14.)

Agent-verified at the API/DB layer, and then **live, in the rendered UI**
after the operator logged in once in a plain browser tab to seed a cached
Basic Auth credential (the automated tab hangs on the auth challenge itself,
but inherits a credential already cached in the same browser profile). Full
32-criterion live pass: **29 PASS, 3 found broken, 2 of those 3 turned out to
be automation artifacts (a hover-revealed button the synthetic mouse click
doesn't reliably hit — confirmed working via a direct DOM `.click()` and a
persisted, correct save), 1 was real and is now fixed** (commit `f0e1172cb`:
an example pulled into a sense or Unsorted could carry a stray internal `id`
field into the saved note). Items below marked **(live-confirmed)** were
observed directly in the UI this way; **(data-confirmed)** passed at the
API/DB layer only.

### Deploy

1. Pull, then rebuild and restart `smia-backend` AND `stabbur-backend`
   together (the two halves deploy together — stabbur's `_clean_senses`
   now rejects the old joined-string `definition` shape outright).
2. smia **cache invalidation is a version bump, not a migration**
   (`DEFINITIONS_CACHE_VERSION` 4→5, `EXPRESSIONS_CACHE_VERSION` 2→3 in
   `smia/app.py`): every provider of both kinds changed shape, so every
   cached `/definitions` and `/expressions` row — any provider — is simply
   unreachable under the old `v` and is never served again. Nothing to
   confirm via `alembic current` for this step.
3. stabbur **one-time migration `a3f9c2d7e1b4`** runs automatically after
   boot (D157). It splits every stored `definition[lang]` string on ` / `
   into a pill list (never on `,`/`;`, so `jdn./etw.`-style dict.cc terms
   and ordinary `,`/`;` lists like `"riktig, korrekt"` are left as one pill),
   drops empty/duplicate pills. Confirm:
   `docker compose exec stabbur-backend alembic current` → `a3f9c2d7e1b4 (head)`.

### Known deviation (not a bug, no fix needed)

- **`rett`, ordbokene, adjective sense:** the "i samsvar med regler eller
  lover" group's definition pills are **7**, not 5 —
  `i samsvar med regler eller lover`, `riktig`, `korrekt`, `høvelig`,
  `passende`, `rettferdig`, `sømmelig`. The acceptance scenario (written
  during design) only listed 5. Measured live: ordbokene actually holds two
  separate adjective senses that both start with `riktig` (one group
  `riktig, korrekt` + `høvelig, passende`, a second group `riktig,
  rettferdig` + `sømmelig`), and smia's `merge_items` has merged definitions
  transitively on any shared synonym since an operator decision on
  2026-12-09 — unchanged by this package, which only changed union-vs-join,
  not the merge trigger. Changing that would mean reopening a already-settled,
  unrelated merge-matching decision, out of this package's scope. If this
  reads wrong live, it's a request to revisit the 2026-12-09 merge-matching
  rule, not a `sense-synonym-lists` defect.

### Test live

- [x] **(live-confirmed) `rett`, ordbokene:** adjective sense renders as
  separate pills, not one joined string — 7 pills, per the known deviation
  above (not 5).
- [x] **(live-confirmed) `rett`, lexin:** pills `rank` / `rak` / `strak` /
  `motsatt av lut` / `bøyd` render separately.
- [x] **(live-confirmed) `rett`, kaikki:** the noun sense shows two pills,
  `dish` and `course (part of a meal)`.
- [x] **(live-confirmed) `fyr`, dict.cc:** `Kerl` / `Typ` / `Bursche` as
  three separate pills; `ta` keeps `to receive sb./sth.` as one pill.
- [x] **(live-confirmed) `heim`, google:** several pills, none containing
  ` / `.
- [x] **(live-confirmed) `falle`, kaikki expressions:** none of the excluded
  English glosses appear; `forfalle`/`overfalle`/`falle bort`/`falle sammen`
  do; `falleferdig` has no ` = tumbledown` tail.
- [x] **(live-confirmed) Migration round-trip:** a pre-migration-shaped row
  (`"car / automobile"`, `"riktig, korrekt"`) reads back correctly after
  `alembic upgrade head`.
- [x] **(live-confirmed) Pill editing, desktop:** click-to-edit, `+`/comma
  chaining, drag between sense lines, pill equality on add — all confirmed
  on the `fyr` fixture (guy/bloke → chap, lad+fellow added, guy dragged
  across senses, `A Guy` added nothing).
- [x] **(live-confirmed) Pill editing, phone (390px):** nothing draggable;
  tapping a pill opens Edit / Move to… / Delete; Move to → New sense works.
- [x] **(live-confirmed) Delete + undo:** × + `Deleted · Undo` toast +
  restore; two Ctrl+Z undo both a pill and example delete; one redo
  re-removes the example; works identically on phone.
- [x] **(live-confirmed) Senses sheet:** examples render as text, not a
  count; drag-one-example and sense-level merge both work; shared query + ↻
  in both groupings, ✎ per-provider only in Provider grouping, re-querying
  one provider leaves the others untouched.
  **One confirmed app bug, fixed:** pulling an example via drag into
  Unsorted could attach a stray internal `id` field to the saved example
  (commit `f0e1172cb`) — re-verify after deploy that a fresh pull produces
  a clean `{nb, en?, de?}` object.
- [x] **(live-confirmed) Related drawer:** sense lines + examples render and
  pull independently; `falle`'s variant groups merge and sort as specified;
  + on a candidate defaults the create popup to type `expression`.
- [x] **(live-confirmed) Prefill:** folds into an existing sense by pill
  union and appends new senses up to its cap; a second run is a no-op.

## stabbur editor-panel-nav (`stabbur/openspec/changes/editor-panel-nav`)

Live-verified in the rendered UI (see the note above on how the Basic Auth
gate was worked around): **11 of 12 criteria PASS**. No data migration; a
plain `git pull` + rebuild + restart `stabbur-backend` is the whole deploy.

### Test live

- [x] **(live-confirmed) Inflection labels:** `perfektum partisipp flertall`
  truncates with `…` + hover tooltip; the sheet never overflows
  horizontally.
- [x] **(live-confirmed) Settings → Prefill → "Next tab after Continue":**
  shown for Triage and Note editor, both on by default.
- [x] **(live-confirmed) Gate tab jump:** Continue (click or 3s auto) moves
  phone from Word to Sound tab when on; stays on Word when the toggle is
  off.
- [x] **(live-confirmed) Recording order:** Oslo rows render before Elverum
  within the east group.
- [ ] **Recording Prefill picks Oslo, not Elverum:** inconclusive this
  session — `POST /api/enrich/tts/use` returned 502 only while three
  browser-automation agents were hammering the dev stack concurrently;
  called standalone afterward it answered normally (400 on a bad param, as
  expected). Likely just load, not a real defect, but not independently
  re-confirmed under Prefill's exact call path — worth a quick live check.
- [x] **(live-confirmed) Ready & next closes panels:** closes the Senses
  sheet, Related drawer, and via `R`, in all cases.
- [x] **(live-confirmed) Phone bar never covered:** 3 cycles of
  open/close sheet/drawer/⋯/keyboard; every bar button stayed tappable
  (`elementFromPoint` match) afterward.
- [x] **(live-confirmed) Triage bar layout:** Save & mark ready, Skip,
  Previous, ⋯, Prefill, Ready & next, no Delete button; ⋯ → Delete and `D`
  both open the same confirm; Save & mark ready saves and keeps queue
  position.
- [x] **(live-confirmed) Note-detail bar unchanged:** Notes, Draft/Ready,
  Duplicate, ⋯, Prefill, Save — identical to before.

## stabbur note-list-filters (`stabbur/openspec/changes/note-list-filters`)

API-verified extensively (sorting, date ranges, Has/Missing, search scoping
and ranking, pager math, legacy-queue migration, rows-per-page persistence
all confirmed directly against the live API — see the package's build
record). Only pure rendering (table layout, truncation ellipsis/tooltip, the
phone Filters sheet, chip visuals) needs your live pass.

### Deploy

1. Pull, then rebuild and restart `stabbur-backend`.
2. **One-time migration `c6d2b7a94f10`** adds the `notes_rows_per_page`
   settings column (nullable, no backfill needed — NULL means the
   code-level default of 50). Confirm:
   `docker compose exec stabbur-backend alembic current` → `c6d2b7a94f10 (head)`.
3. Stored queues using the old `updated_since`/`updated_within` filter keys
   or a `complete_asc`/`complete_desc` sort are mapped automatically, once,
   the first time they're read (idempotent — confirmed by reading the same
   queue twice and seeing it stable on the second read). Nothing to run by
   hand.

### Test live

- [ ] **Table header:** Text, Type, Part of speech, Translation, Origin,
  Status, Audio, Created, Updated — no Complete column, no completeness bar
  anywhere.
- [ ] **Sorting:** click each of the 9 headers, confirm the row order changes
  and the direction arrow flips on a second click.
- [ ] **Long translation:** the ≥120-char note's Translation cell ends in
  `…`, full text on hover, and the table never grows wider than the page.
- [ ] **Date ranges:** Created 30d–10d window and the "7 days" quick chip
  both filter correctly and show their own chip; ×-ing a chip restores the
  full list.
- [ ] **Has/Missing:** Audio=Missing + IPA=Has together narrows to exactly
  that combination, with two chips shown.
- [ ] **Search:** `fyr` with no column sort picked ranks `fyr`, `fyre`,
  `ta fyr` in that order under "Best match"; turning off the Text scope
  still finds `fyr` via its examples; the last remaining scope chip can't be
  turned off; searching `definition` finds no note whose senses merely have
  a `definition` *key*.
- [ ] **Pager:** with 160+ notes, « and ‹ are disabled on page 1, up to 7
  page numbers show around the current page, » jumps to the last page;
  changing any filter while on page 3 returns to page 1.
- [ ] **Phone Filters sheet / queue editor:** both show the same sections in
  the same order (queue editor adds Name at the top, Delete queue/Save queue
  at the bottom); the sheet's button reads "Show N notes" and N updates live.
- [ ] **Rows per page:** the picker defaults to 50; choosing 100 shows up to
  100 rows, returns to page 1, and the choice survives a reload (confirmed
  server-side via Settings, not localStorage).
- [ ] **Saved queue / "Triage these":** a queue saved with a date range +
  column sort opens the triage belt over the same notes in the same order.

## Note on claude-in-chrome for this whole batch

Across all four changes above, the dev stack's operator plane is gated by
HTTP Basic Auth, and this build's claude-in-chrome session could not
complete a single request through it — navigation and even an
explicit-`Authorization`-header same-origin `fetch()` both hang the
automation session indefinitely. This reproduced consistently across
multiple attempts and multiple tester agents, so it was treated as a fixed
environment limitation for the rest of the build rather than retried per
change. Everything client-side-only (drag, undo, rendering, phone sheets)
in the checklists above is therefore unverified by an agent and is squarely
on you to walk through live — which is also just D161's normal division of
labor (archived = agent-verified against what a backend can confirm, not
operator-accepted).

## additional features (`smia/openspec/changes/archive/2026-12-15-query-forms-and-spellings` + `stabbur/openspec/changes/archive/2026-12-15-notes-additional-features`)

Agent-verified in dev: smia 15/15 by curl, stabbur 37/37 in **headless**
Chromium (Playwright) + API, then re-checked after the review fixes. Not
agent-verified: the native date-picker calendar (simulated), the real phone,
and the `et gull` two-speaker case (live dict.cc returned two plain `gull`
rows instead; those resolved to their own speakers).

### Deploy — order matters

1. Pull. Rebuild and restart **`smia-backend` first**:
   `docker compose up -d --build smia-backend`.
2. **One-time migration `e8a1c3f5b7d2`** (smia) runs after boot (D157). It
   deletes every `lookup_cache` row of kind `definitions`, `expressions`,
   `tts`, `ipa`, `inflections`, `links` (`translations` and audio blobs are
   kept). This is also the `/ipa` cache purge NA2 needs. Confirm:
   `docker compose exec smia-backend alembic current` → `e8a1c3f5b7d2 (head)`, and
   `POST /smia/ipa/normalize {"ipa":"/ˈkɑːlv/"}` → `¹kɑːlv`.
3. Rebuild and restart `stabbur-backend`. **One-time migration
   `e4b8d2f6a913`** (stabbur) runs after boot: adds `notes.variants` JSONB,
   default `[]`. Confirm:
   `docker compose exec stabbur-backend alembic current` → `e4b8d2f6a913 (head)`.
4. **One-time stored-data cleanup (NA2), only after steps 1–3:**
   1. `docker compose exec stabbur-backend python -m scripts.normalize_stored --dry-run`
      — writes nothing; prints each affected note with `field: before -> after`
      and a total. Read it (it is the survey of live data). Exit status 2 = smia
      unreachable.
   2. `docker compose exec stabbur-backend python -m scripts.normalize_stored --apply`
      — strips `{m}/{f}/{n}` and case-only `[Akk.]`-style labels from every
      sense pill (hidden values too), merges pills that became identical,
      normalizes every transcription through smia, bumps `updated_at` so
      Mjølnir pulls the notes.
   3. Run `--apply` once more → `0 note(s) affected`.
5. Behaviour changes to know: `DELETE /api/notes/<ready id>` now returns
   **409**, and `PATCH` on a ready note returns **409** for `status: draft` or a
   type change (operator, during build: a ready note never goes back to
   draft). `GET /api/notes` gains `variants` on word notes; Mjølnir ignores
   it until `adjustment to new api`.
6. `scripts.seed_additional_features` is dev-only. It refuses unless
   `STABBUR_DEV_SEED=1`, which only `stabbur/compose.override.yaml` sets.
   Never run it on the VPS.

### Test live

- [ ] **Slash articles (QF1):** stabbur definitions sheet on `en/ei utfordring`
  (dict.cc) shows the `utfordring` senses. The Forvo link opens
  `forvo.com/word/utfordring`, and Filmot searches `utfordring`, not `en/ei`.
- [ ] **Optional complement (QF2):** `å ta farvel`, dict.cc: one sense with
  complement `(med noen/noe)` (verabschieden), a separate one with
  `med noen/noe` (Abschied nehmen).
- [ ] **Toneme 1 (QF3/NA3):** paste `/ˈkɑːlv/` into a note's Transcription
  and save. It shows `¹kɑːlv` after a reload.
- [ ] **Stored cleanup (NA2):** after step 4, a note that had `Typ {m}` shows
  the pill `Typ`. Spot-check a few transcriptions from the dry-run.
- [ ] **Date range (NA1):** notes list → Created → click `mm` of From, type a
  full date. The popover stays open, the list narrows, and the chip reads
  `from …`. Also pick a date from the **calendar** (not agent-tested), and do
  the same in the triage queue sheet and on the phone Filters sheet.
- [ ] **Own speaker (NA4):** a word whose dict.cc Audio sheet lists the same
  phrase by two voices. ▶ on each plays a different recording, and Use + Save
  keeps the one you picked.
- [ ] **Alternative spellings (NA5):** `å lyve` (after the Senses sheet or
  prefill) shows chips `juge ljuge lyge` under the paradigm. Tap `lyge` →
  block `å lyge` with `lyger / løy / har løyet`. Save + reload keeps it.
  Make primary swaps headword and paradigm, and keeps IPA/audio. × then
  Undo. Searching `lyge` finds `å lyve` with `å lyge` muted beside it. On
  the **phone**: the row and the block buttons are tappable.
- [ ] **Replace, never delete (NA6):**
  - Similar notes → **Merge with…** finds a note that isn't similar.
  - Two ready notes: the merge requires picking a same-type draft to
    replace the loser.
  - A ready note's type menu opens **Move to …**: a new draft of the new
    type, and the ready note is replaced by a picked draft.
  - Tray → Delete on a ready note opens **Replace**.
  - The Draft toggle is disabled on a ready note.
  - No "refill" wording anywhere.
  - After a replace, the phone pulls the replaced card's new content.

---

## Package: adjustment to new api (`mjolnir/openspec/changes/projector-senses-model`)

Card building has been **suspended since D172**. This change is what makes it
safe to turn back on: the builder now projects stabbur's post-D172/D173/D175
note shape (`senses`, `headword`, `variants`) instead of the fields stabbur
stopped serving.

### Deploy

1. Standard pull / build / restart. **stabbur must be on the
   `notes-additional-features` build** — the builder reads `variants` from
   `GET /api/notes`, which NA5 added. (The dev stack was running a pre-NA5
   stabbur image during this build; a stale image there silently drops every
   alternative-spellings table.)
2. No migration. No schema change, no config value added or moved.
3. **Re-enable card building** (the scheduler / the Publish button), which has
   been off since D172.

### Expect, and do not panic

- **The first publish rewrites nearly every word and expression card.** The
  forecast will show almost all of them as changed. Card ids, decks and
  occurrences are untouched — only the N/E/X content is regenerated. This is
  the intended effect, not a regression.

### Live flows to test

- [ ] **The run itself:** the publish completes, and its run log carries
  `senses: <k> of <n> eligible notes carry senses` and **no** `examples:`
  line. (Agent-verified on the dev stack.)
- [ ] **The card that used to crash the publish:** a verb note whose
  inflections are empty (`å ta farvel`) mints instead of throwing. Its card
  shows the headword alone on N.
- [ ] **On the phone — the variant table is the one real unknown.** Open a
  word card with alternative spellings (`å lyve`, which has three). Its X
  face ends in rows of four columns. The browser preview squeezes and wraps
  them; **React Native may clip the last cell instead**, because it does not
  shrink fixed-width children. The operator chose the table knowing this
  (design session 2026-12-15). If it clips on the real phone, that comes back
  as a new backlog item — it is not a build defect.
- [ ] **On the phone — the raised tone digits.** `[ ²lyːvə ]` must draw the
  `2` as a small raised digit, not an inline `²` character (in Poppins a
  literal `¹` reads as an apostrophe). Check a word card, a listening card
  and a pronunciation card.
- [ ] **Definition language order.** A sense with both English and German
  reads English first (`big / large / great / groß`). If you want a different
  order, say so — it is now an explicit list in the projector, not whatever
  Postgres hands back. See `DECISIONS-MADE.md`.
- [ ] **Numbering lines up.** On a card with several senses, each X example
  paragraph's number matches the E line it illustrates — including when a
  middle sense has no examples (the numbers skip, they do not shift).
- [ ] **Nothing from the old shape leaks:** no example translations on X, and
  no `unsorted_examples` anywhere on a card.

### Not verified by an agent, deliberately

- **Pixel-level rendering in the hub preview popup and on the device.** The
  gateway's operator Basic Auth hangs claude-in-chrome's automated
  navigation, so the visual checks above were deferred to you. What *was*
  verified is stronger than a screenshot in one respect: the HTML actually
  stored in `card_content` by a real dev publish is byte-identical to the
  mockup you accepted on 2026-12-15, for every one of its ten notes.

### Pre-existing dev-stack defects found while testing (NOT this change)

These broke the dev publish and were worked around to get a run; none is
caused by `projector-senses-model`, and none was fixed here. They belong in
the Quick Log:

- `POST /builder/api/publish` **cannot succeed in the dev stack at all**:
  `TUN_PUBLIC_BASE=http://localhost:8080` is rejected by the OTA publisher
  (`publicBase must be https`, D53) — and it fails *after* the content has
  already been committed. Production is https, so this is dev-only.
- Runs started via `bin/run-pipeline.js` write **no** `job_logs` rows (the
  CLI never passes `makeDbLogger`), so a CLI-triggered publish has an empty
  run log.
- Every row in the dev `logic_bundles` table points at a deleted `/tmp`
  directory, so a dev publish dies in the pull phase with ENOENT until one is
  repointed.

## Package: adjustment to new api v2 (`mjolnir/openspec/changes/archive/2026-12-16-builder-audio-and-publish-fixes` + `openspec/changes/archive/2026-12-16-ota-pull-ingest-robustness` + `hover-translate/openspec/changes/archive/2026-12-16-smia-api-realignment`)

Three independent changes, built and reviewed together. Two live bugs you
found after archiving are already fixed (commit `5ff0d23c9`) — see below.

### Deploy

1. Standard pull / build / restart for `mjolnir-hub` and `mjolnir-builder`.
   New migration `022_card_audio_loudness.sql` runs automatically (D157).
2. `hover-translate`: update the extension from its own repo (D154, not part
   of this stack's deploy). **Open Settings once after updating** — the
   stored provider selection is reshaped into two independent selections
   (Translation, Dictionary); anything the service no longer offers (e.g.
   `deepl`) is dropped on first save. Dictionary starts **off**, so your
   tooltip looks exactly as before until you turn it on.

### Fixed after you reported them

- **No Audio tab on `/mjolnir`:** the Audio page only existed at builder's
  own standalone `/builder/audio`, never wired into hub's `/mjolnir/builder/*`
  nav — the URL you actually use. Now mirrored in; **Audio** sits between
  Schedule and Run log.
- **Hover on ship-strips cells stopped working:** an unescaped apostrophe in
  the new drawer code was a client-side JavaScript syntax error, which
  silently killed every script on the page — not just the audio parts. Fixed.
- The "audio tab not responding to clicks" report was the same root cause as
  the missing tab: the page didn't exist at your URL to click anything on.

### Live flows to test

- [ ] **Audio tab.** Open `/mjolnir`, click **Audio** in the rail (between
  Schedule and Run log). Change a number in the rule, Save, reload — it
  stuck. Press **Measure existing cards** — a listing appears.
- [ ] **Ship-strips hover.** Open `/mjolnir`, hover any cell in the strip —
  the tooltip appears, and the partner cell highlights.
- [ ] **One-time decision: run the retrospective loudness pass?** On the
  Audio page, press Measure, then Apply. Each lifted card's clip gets
  re-downloaded by every device on its next pull — a bandwidth/timing call,
  not a bug. Decide whenever convenient.
- [ ] **Forvo click-to-copy** (hover-translate). On a Forvo word page with
  several recordings, click one — it plays as always, and that recording's
  own audio address lands on the clipboard (paste to confirm it's not always
  the first one). A toast confirms and fades on its own.
- [ ] **Tooltip kind dot** (hover-translate). With Translation and Dictionary
  both enabled and `google` selected in each, hover a word — two separate
  `google` rows appear, one with a small blue dot, one with a small yellow
  dot, neither overwriting the other.

### Known, not this change's fault

- A dev-only publish can't fully complete: `TUN_PUBLIC_BASE=http://localhost:8080`
  is rejected by D53's https guard at the final OTA-bundle-write step, after
  content is already committed. Production is https, so this doesn't happen
  there. It's why the Apply flow's before/after and the ship-strips cell
  marker (not the drawer row, which is already confirmed correct) couldn't be
  fully exercised in dev.
- `/mjolnir/builder/logs` doesn't show the "nothing published" quiet-tick
  rows that `/builder/logs` does — cosmetic, a cleanup item for later.
