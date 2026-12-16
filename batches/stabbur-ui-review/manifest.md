# stabbur-ui-review

Batch opened 2026-12-14 from the operator's live review of
`stabbur-senses-model` (batch `shadow-smia-pronunciation`, archived
unverified 2026-12-14), the "stabbur ui review" part of the Quick Log.

## Packages

### smia dictionary adapter fixes
projects: smia

- ordbokene "brukt som" displayed falsly, i think it should be as a separate expression, or example + pos, but it just says "brukt som"
- dictionary cc, prepositions + noe/noen is a sense with complement, not expression, + plain noe/noen without preposition
- ordboka classifies banne på as Partikel not preposition
- german remove gender in {}
- dict cc no answer for "forrest" (smia problem)
- dictcc "svær" classifies ungewöhnlich "uvanlig" as label not as sense + "et syn" label but should be sense "evne til å se"
- et gull dict cc two identical audios even though two different speakers

### stabbur senses & expressions editor rehaul
projects: stabbur, smia

- add ability to add expressions as examples of senses, and their examples, if for example the expressions gets falsely classified as expression, which actually just a different sense or the same sense but can be used still as example with its own examples
- expressions and defintions suggest drawer should show the examples as well and let me pick those separately
- senses still should be added even though there is already sense and example on the note
- would be nice to see examples in the drawer and also have the ability to drag them, without dragging the whole sense
- also would be nice to drag examples out of expressions
- expressions by default are of type word, but should be expressions always
- improve defintions ui, a little hard to edit those senses on the phone and pc, rehaul the approach, it should be really easily modifieable, transferrable, everything
- make translations as pills and transfarrable/draggable, also we might split the same senses, just synonyms into separate words in a list, and not join by "/", ",", ";", a lot of stuff is doing joining differently, stabbur and smia should support it
- removiing of examples is difficult, instead of "move to new sense/unordered" it should just remove them, but allow go back in the editor, rehaul whole definition ui approach
- sense english a duck and duck is the same sense
- also a lot of expressions are quite similar, but they appear very afar and should be ideally grouped
- expressions a lot of similar but are not classified as such (falle)
- need to think through stabbur and how our new changes in model and ui are going to be done
- smia inflection suggestions go out of rahmen in stabbur, make the labels cut
- after continue on phone jump to next tab automatically (after the gate, should be toggled in settings)
- i need also to sort the cities (oslo before elenrum)
- after i press ready and next, the drawer should close on pc
- on phone the mobile panel still covers all the buttons, from time to time, i cannot esablish pattern when it works
- save and mark ready swap with delete button (put delete in tray), save and mark ready(without next) put on the panel
- stabbur note list improve search and order, i can't easily use any column as order, plus filters and sorters are different when making triage queue and just setting up note list, they should be the same, also would like to use more rich filters, like (created is from to) 
- expressions should be also queriable with prompt and editable promt per provider as before for other providers. Definitions also missing per provider prompt editing as before
- also reload/edit prompt for expression suggestions

### additional features
projects: smia, stabbur

- smia should support alternative written form, vedlegge/legge ved, lyve ljuge lyge juge, and stabbur should support alternative spellings of the same word (skåre, score, lyve, lyge). Update smia if smia can differentiate between alternative spelling, if not, then only stabbur should have option to use different spelling/headword of smia as a second option 
- smia dict_cc "ta farvel (med noen/noe)" doesn't get complement "med noen/noe"
- smia "en/ei utfordring" still doesn't get proccessed by dict.cc, since it does not ignore the articles, which it should like the other providers do. the same for links forvo and filmot, where it should ignore those articles, jut like "aa" in front of verbs, check other providers they have to properlyhandle "en/ei" "ei/en", its only for gender prioritization, but not for actual query
- stabbur ui list can't pick date in updated/created from-to, when pressed on mm/dd to write it closes
- *(Split out of `smia dictionary adapter fixes` during its design session,
  2026-12-14, on operator direction. It is the stabbur half of "german remove
  gender in {}".)* smia stops emitting `{m}`/`{f}`/`{n}` gender marks (its
  DA5). Notes already stored on the live system may still hold them in
  sense definitions (`Typ {m}`), for example from translations folded in by
  the D172 migration `5b8e2c7d1f43`. This has to be removed {}
- and also normalize all ipas retrospectively (since we have a standard now)
- *(Split out of `smia dictionary adapter fixes` during its design session,
  2026-12-14, on operator direction. Not a Quick Log item. It is the stabbur
  half of "et gull dict cc two identical audios even though two different
  speakers".)* stabbur resolves a superset `/tts` candidate (`audio: true`,
  no `sha256`) by asking `/tts` for its transcript and taking the first hit
  (`stabbur/ui/ui.js` ~1983, also ~2335). Two speakers recording the same
  phrase therefore both play the first speaker's audio. smia's DA4 fixes the
  `gull <Au>` case that exposed it. This fixes the resolution itself
  (for example, matching the speaker as well as the transcript).
[idea] let me merge from any note even not similar in stabbur + option to migrate note to different type, which automatically requires a new note being merged to its stead to replace its slot.

#### adjustment to new api
- revise builder minting under the new stabbur api/model and adjust
1. headword + inflections + alternative spelling + complement(is in definitions)
   - headword as the first line + "[" enumerated complements.i.e 1. for 3. noen, skipping empty complements"]"
   - inflections as is, ignoring partisipp, partisipp goes as an aftersection in the X side as a table
   - alternative spelling spellings go as the table in the X
2. audio and ipa
   - audio stays the same
   - ipa stays the same, no need to map '", it already has correct tones as superscript, just put "[" and "]" (as before) and atop of the card
3. definitions and examples
   - a hard one
   - enumerate each defintion and example
   - try to join everything with "/", do not differentiate between different langs
   - each line is one defintion starts with a number
   - X side, each paragraph, starts with a number and has multiple examples

4. expressions translations vs defintions, use all, as in words (by senses), additionally in the end the pure translations withot numbers 
5. pronounciation/listening/grammar stays as is using translations
6. anything else that i forgot that was changed? Propose a mockup using our mjolnir preview editor (in the builder card browser) that displays the cards as they will appear in the phone so i can check how the proposed projections will look like after those changes for different edge cases and different types etc.

#### adjustment to new api v2
- check older builder bugs:
  [bug] builder should not build anything, unless there is new cards/occurences anything, it actually builds every day despite any need for that
  [bug] projector throws on a verb note whose `inflections` is an empty object `{}` — it enters the verb branch and `ensurePrefix` throws on undefined. `inflections: null` is the projector's own "none" input and works. Found 2026-11-16 while building flush-record-atomicity (four rollover pipeline test fixtures were failing at HEAD on any database because of it); the fixtures were corrected, the latent projector bug deliberately NOT fixed as out of that change's scope.
  [bug] builder `probeDurationMs` (`mjolnir/builder/src/audioSnapshot.js`) runs `ffprobe` with no try/catch, so ONE note with `audio_sel_ms` whose blob ffprobe cannot read fails the WHOLE publish — which contradicts D-F1 ("one bad note must not fail the whole publish"). Found 2026-11-18 by the flush-record-atomicity verification; confirmed byte-identical at pre-change commit 9ab7a814, so it is pre-existing and NOT caused by that change. Since flush-record-atomicity landed, such a failure at least consumes no occurrences.
  [bug] hub's OTA pull ingest keys its file cursor on PATH ONLY (`mjolnir/hub/src/otaPulls.js` ~131), with no inode/mtime check for the uncompressed log. `start = prev.offset <= stat.size ? prev.offset : 0`, so if Caddy rolls `ota-pulls.log` and the replacement grows PAST the previous offset before the next 60s tick, those first bytes are skipped and never re-read. The content-derived dedup key protects against double-counting, not against skipping. Found by review 2026-11-21; negligible at 8 MiB roll_size and the observed OTA volume, so deliberately NOT fixed in the `ota-pull-tracking` change. Fix would be keying the cursor on (inode, size) or re-reading from 0 when the inode changes.
  [ux] hub awaits `maybeIngest()` INSIDE the Publish-history and Pulls page renders, and `ingestPulls` uses readFileSync/gunzipSync plus up to n/500 sequential INSERT round trips. On the first render after a hub restart the cursor map is empty, so every rolled `.gz` is decompressed and re-parsed synchronously on the request path. Bounded by real OTA traffic (~16 requests/day) so currently invisible; found by review 2026-11-21 and left alone deliberately. Fix would be ingesting off the request path entirely and letting the page read whatever is already in the table.
  [bug] some of the mjolnir cards are too loud, some are too quite in relation to the stock volume. we hae to standartize it, but where and how?
  
- adjust hover-translate to use new stabbur api
[idea] additional help with hover-translate extension to provide some easy buttons to copy the links from forvo, so i don't have to open the network tab everytime. Maybe just when clicked on the audio it automatically saves it in the clipboard (+ shows popup)


## Dependencies

- `smia dictionary adapter fixes` before `stabbur senses & expressions editor rehaul`.
  The rehaul's synonyms-as-a-list item changes how smia joins and merges sense
  items (`smia/senses.py`, `merge_items(joiner="/")`) and how the adapters
  emit them. The adapter package fixes those same adapters' parsing first.
- `stabbur senses & expressions editor rehaul` before `alternative spellings`.
  Both edit `stabbur/ui/ui.js`, and the rehaul rewrites the largest part of
  it. `alternative spellings` also changes the note model
  (`stabbur/db/models.py`) that the rehaul changes (D173). *(Corrected
  2026-12-14, design session. This line used to also name `stabbur
  per-provider query editing`, `stabbur editor panel & navigation` and
  `stabbur note list search, sort & filters`. The operator merged those three
  into the rehaul package before design, and they are now its changes
  `editor-panel-nav` and `note-list-filters`.)*
- Inside the rehaul package, build order: smia `sense-synonym-lists` and
  stabbur `senses-editor-rehaul` first (they deploy together), then
  `editor-panel-nav` and `note-list-filters` one at a time, in either order.
- `alternative spellings` and `smia dictionary adapter fixes` both touch smia
  lookup. Build them one at a time.
- `stabbur senses & expressions editor rehaul` before `stabbur superset audio resolution`
  (it edits `stabbur/ui/ui.js` too, so it joins the serial queue of the
  other four).
- `stabbur stored gender-mark cleanup` adds a stabbur migration. Build it one at
  a time with `stabbur senses & expressions editor rehaul` and `alternative
  spellings`, which may also touch the note model, so the Alembic chain stays
  linear.
- *(Added 2026-12-15, `additional features` design.)* Inside `additional
  features`, build smia `query-forms-and-spellings` before stabbur
  `notes-additional-features`. stabbur's NA2 cleanup runs IPA through smia's
  `/ipa/normalize` with D174's rule, NA3 does the same on save, and NA5's
  chips read QF4's `variants`. They can deploy together, but on deploy smia
  goes first and the `/ipa` cache is purged before `normalize-stored`.
- `additional features` before `adjustment to new api`: NA5 adds `variants`
  to `GET /api/notes`, and NA6 stops new tombstones. The builder revision
  should read the final API shape.
- `notes-additional-features` adds one Alembic migration (`notes.variants`,
  NA5). NA2 is a command, not a migration.
- *(Added 2026-12-15, `adjustment to new api v2` design.)* The package's three
  changes are independent of each other and may build in any order:
  `builder-audio-and-publish-fixes` (mjolnir builder), `ota-pull-ingest-robustness`
  (mjolnir hub, root spec) and `smia-api-realignment` (hover-translate). They
  share no file. `builder-audio-and-publish-fixes` and
  `ota-pull-ingest-robustness` both land in mjolnir, so run their test suites
  one at a time.
- `smia-api-realignment` is the first change in this workflow to live in the
  **`hover-translate` submodule**, which is its own repository (D154). The
  operator authorised building it there (2026-12-15): commit inside the
  submodule, push to its own remote, then commit the moved submodule pointer
  in `tun`. This does not reverse D154 — hover-translate stays an external
  client and is never deployed by this stack.
- Design sessions can all run in parallel. Only builds follow the order above.

## Status

| package | status |
|---|---|
| smia dictionary adapter fixes | archived: `smia/openspec/changes/archive/2026-12-14-dictionary-adapter-fixes` (DA1-DA5) + `…/2026-12-14-dictionary-adapter-afterfixes` (AF1-AF4) |
| stabbur senses & expressions editor rehaul | archived: `smia/openspec/changes/archive/2026-12-14-sense-synonym-lists`, `stabbur/openspec/changes/archive/2026-12-14-senses-editor-rehaul`, `stabbur/openspec/changes/archive/2026-12-14-editor-panel-nav`, `stabbur/openspec/changes/archive/2026-12-14-note-list-filters` |
| additional features | archived: `smia/openspec/changes/archive/2026-12-15-query-forms-and-spellings` (QF1-QF4), `stabbur/openspec/changes/archive/2026-12-15-notes-additional-features` (NA1-NA6); D174, D175, D176 |
| adjustment to new api | archived: `mjolnir/openspec/changes/archive/2026-12-15-projector-senses-model` (PS1-PS6) |
| adjustment to new api v2 | archived: `mjolnir/openspec/changes/archive/2026-12-16-builder-audio-and-publish-fixes` (AP1-AP6), `openspec/changes/archive/2026-12-16-ota-pull-ingest-robustness` (OP1-OP2), `hover-translate/openspec/changes/archive/2026-12-16-smia-api-realignment` (SA1-SA6) |

## Dropped / deferred

- *(smia dictionary adapter fixes)* "dict cc no answer for "forrest" (smia
  problem)": dropped. The empty sheet was audio, and dict.cc holds only
  German-speaker recordings of `forrest` (lid 2, measured 2026-12-14), so an
  empty Norwegian `/tts` answer is correct.
- *(smia dictionary adapter fixes)* "ordboka classifies banne på as Partikel
  not preposition": the ordbokene half is accepted as ordbokene's limitation.
  It files `banne på` as an `EXPR` sub-article with no preposition mark, so it
  stays an `/expressions` candidate (operator, 2026-12-14). The dict.cc half
  is DA1.

- *(adjustment to new api v2)* "[bug] projector throws on a verb note whose
  `inflections` is an empty object `{}`": **already fixed**, verified in the
  design session 2026-12-15. `projector.js` `formLines` now reads
  `const inf = inflections || {}` and `ensurePrefix` is gone — fixed by
  `projector-senses-model` (PS-02) in the previous package. Not re-implemented;
  `builder-audio-and-publish-fixes` AP-33 re-checks it so the item is not
  silently lost.
- *(adjustment to new api v2)* "[idea] additional help with hover-translate ...
  copy the links from forvo": kept, as `smia-api-realignment` SA6. smia's
  `/links` gives only the Forvo *page* URL, so the audio address is read from
  the page by a site adapter instead.

## Builder's judgment (tier 2): smia dictionary adapter fixes

- How stale dict.cc/ordbokene `/definitions`, `/expressions` and dict.cc
  `/tts` cache rows are invalidated on deploy (DA1-DA5). The deploy step must
  land in `OPERATOR-CHECKLIST.md`.
- The adverb-only particle list beyond the floor in design DA1.2.
- Which compound PoS words in a `brukt som …` note map to a PoS
  (`gradsadverb` → `adverb` is fixed; others are the builder's call, DA2.1).

- headword should include aa and en/et/ei
- en/et works for audio dict_cc but not for defintions and expressions
  → already fixed by `stabbur-senses-model` FIXES #4/#5 (`c39e212fd`,
  operator decision 2026-12-14). Live acceptance is in
  `batches/shadow-smia-pronunciation/OPERATOR-CHECKLIST.md`. If a live check
  fails, it comes back as a new backlog item.

## Builder's judgment (tier 2): stabbur senses & expressions editor rehaul

- `senses-editor-rehaul`: the undo history depth (≥ 50), whether opening a
  sheet is an undo step, how pills wrap on narrow screens, and the drag
  mechanics (pointer events vs HTML5).
- `sense-synonym-lists`: how stale smia `/definitions` and `/expressions`
  cache rows are invalidated on deploy. The step must land in
  `OPERATOR-CHECKLIST.md`.
- `editor-panel-nav`: the phone icon and desktop shortcut for Save & mark
  ready on the triage bar, and the root cause and fix of the phone bar being
  covered (PN5).
- `note-list-filters`: the query-param names and the relevance SQL, and how
  stored queues are mapped (`updated_since`, `complete_*` sorts), which must
  be idempotent.
- The operator noted, during design, a long translation overflowing the
  notes table. It was folded into `note-list-filters` NL6, so it is not a new
  backlog item.


## Builder's judgment (tier 2): additional features

- `query-forms-and-spellings` QF1: cache purge scope for slash-article
  queries, QF2/QF4 answers folded in. The step must land in
  `OPERATOR-CHECKLIST.md`.
- QF3: the exact vowel and nucleus symbol set used to count syllables, from
  what the `/ipa` providers emit.
- QF4.3: whether Ordbank links spelling variants (add `variants` to
  `/inflections` or record why not).
- NA1: the root cause of the date popover closing.
- NA2: dry-run output format and the dev seed contents.
- NA3: timeout for the save-time `/ipa/normalize` call.
- NA5: chip placement details beyond the mockup, and how a typed variant's
  `å` prefix is normalised.
- NA6: the HTTP status for a rejected ready `DELETE`, and endpoint shapes for
  replace and move.

## Builder's judgment (tier 2): adjustment to new api

- `projector-senses-model`: the test seed for the dev stabbur (task 3.1). It
  can reuse `mockups/notes.js` verbatim or an extended
  `stabbur/scripts/seed_*`, but it must stay out of stabbur's own code paths.
- How the pipeline fixtures are migrated (task 2.2). No behaviour change is
  allowed beyond the spec.
- Nothing else was deferred. The operator decided every visual detail against
  the mockup (2026-12-15): old superscript tones, complements as gray italic
  before their definition on E (never on N), always numbered even with one
  sense, Norwegian-only examples, `unsorted_examples` dropped, flex-row tables
  for participles and variants, and notes with no senses minted anyway.
- Live risk carried to the checklist rather than decided: on the phone, React
  Native may clip a 4-cell variant row instead of wrapping it. The operator
  chose the table knowing this; a clip comes back as a backlog item.
- *(Build session, 2026-12-15.)* PS3's "stored language-key order" turned out
  to be unexpressible — stabbur stores `definition` as JSONB, which returns
  two-letter keys alphabetically, so every mixed-language E line came out
  German-first instead of the English-first rendering the operator accepted
  on the mockup. The order is now an explicit `nb, en, de, rest` list in the
  projector, and the delta spec and design were corrected in place. See
  `DECISIONS-MADE.md`.

## Builder's judgment (tier 2): adjustment to new api v2

- `builder-audio-and-publish-fixes` 2.1: which ffmpeg loudness filter and what
  gating to use for sub-second clips. The one hard constraint is that the
  measurement must be **stable across repeated runs of the same file** — an
  unstable one would flap a card's audio hash and trigger a publish every
  night, defeating AP1.
- How the per-card published loudness/hash record (task 3.2) is stored.
- `ota-pull-ingest-robustness` 2.1: the mechanism for ingesting off the request
  path. `maybeIngest`'s existing cooldown already implies a cadence.
- `smia-api-realignment` 2.3: the exact shape of the migrated two-kind setting,
  and 5.2's method of resolving a Forvo recording's audio address from the
  page.
- The operator decided everything visual against the mockups (2026-12-15): the
  four rule defaults (−24 / −19 / +12 / −40), quiet-only lifting with the floor
  as a widenable setting, a separate `Audio` rail entry rather than extending
  Schedule, measure-then-apply with before/after playback, two distinct strip
  markers rather than reusing the one, and in the tooltip a bare coloured dot
  with no letters and no legend.
- **Explicitly constrained, not deferred:** the hover-translate tooltip must
  NOT be rebuilt from its mockup. Only the kind dot and pos/gender in the
  existing gloss are in scope; a word header and tooltip buttons appeared in an
  early mockup draft and contradict recorded `tooltip-surface` requirements.
  See `smia-api-realignment` design SA4.
- Live risk carried to the checklist rather than decided: whether to run the
  loudness retrospective pass on the live system at all. Applying it causes a
  one-off re-download of exactly the lifted clips.

## Build notes: stabbur senses & expressions editor rehaul (2026-12-14)

- **claude-in-chrome's own automated navigation cannot complete the gateway's
  operator HTTP Basic Auth challenge** — it hangs indefinitely on both
  top-level navigation and an explicit-header same-origin `fetch()`, so it is
  not specific to navigation. **Workaround that works:** have the operator
  log in once, manually, in an ordinary (non-automated) tab in the same
  Chrome profile — Chrome then caches that Basic Auth credential at the
  profile level, and a fresh automated tab navigating to the same origin
  inherits it without its own challenge. Once unblocked this way, full live
  UI verification worked normally for `senses-editor-rehaul` (32 criteria)
  and `editor-panel-nav` (12 criteria) — see `OPERATOR-CHECKLIST.md`.
  **Caveat found the hard way:** claude-in-chrome does not isolate separate
  concurrent agent sessions from each other on the same browser profile/tab
  group — running 3 testers in parallel caused them to click/navigate on top
  of each other and pollute the dev DB. Run claude-in-chrome-driven testers
  **serially**, never in parallel, within one browser session. Also:
  CSS hover-revealed buttons (e.g. the Senses sheet's per-example "Use") are
  often not reliably clickable via the `computer` tool's synthetic mouse
  click/hover sequence even when they work correctly for a real user —
  confirm via a direct `element.click()` through `javascript_tool` before
  concluding a click-to-reveal interaction is actually broken.
- **Known, accepted deviation** (not a `sense-synonym-lists` bug): `rett`
  ordbokene's adjective sense shows 7 definition pills, not the 5 the
  acceptance scenario named, because smia's `merge_items` has merged
  definitions transitively on any shared synonym since an operator decision
  on 2026-12-09 — unchanged by this package. See
  `OPERATOR-CHECKLIST.md` for detail. Revisiting it means reopening that
  2026-12-09 decision, out of scope here.
- One build session hit its token/usage limit mid-task on `note-list-filters`
  after completing solid backend work but before the frontend, tests, or a
  commit; a fresh agent resumed from the uncommitted state rather than
  restarting the change.
- `editor-panel-nav`'s `tasks.md` originally claimed (task 7) that every
  acceptance criterion was observed live; only 1 of 12 actually was. Corrected
  in place before archiving (commit `0e07f2bcf`) rather than archived as
  written — see CLAUDE.md's note on corrected findings.


## Build notes: adjustment to new api (2026-12-15)

- The dev stack's stabbur image was **pre-NA5** at the start of the session
  and its `GET /api/notes` served no `variants` at all, silently. A rebuild
  fixed it. Worth remembering: a stale dev image makes a dependency look
  implemented when it is not.
- Four **pre-existing** dev-environment defects had to be worked around before
  any dev publish could complete (dangling `logic_bundles.file_path` rows, a
  `card_slots` row with no `card_content`, fixture slots with fake
  `audio_sha256`, and `TUN_PUBLIC_BASE` being http so `POST
  /builder/api/publish` is rejected by D53 *after* committing content). None
  is caused by this change and none was fixed here; all are in
  `OPERATOR-CHECKLIST.md` for the Quick Log.
- The claude-in-chrome operator-Basic-Auth block is unchanged from the
  `senses-editor-rehaul` session. Live UI verification was therefore replaced
  by reading the HTML a real publish stored in `card_content` and comparing it
  to the accepted mockup byte for byte. Pixel-level checks went to the
  checklist rather than being claimed as passed.
- The reviewer caught that `projector.test.js` imported its reference
  implementation from the change folder, which `opsx:archive` moves — the
  suite would have broken permanently at archive time. The mockup's
  `notes.js` and `projectorAfter.js` are now vendored into
  `builder/test/fixtures/`.
