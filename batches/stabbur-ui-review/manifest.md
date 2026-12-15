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

### alternative spellings
projects: smia, stabbur

- smia should support alternative written form, vedlegge/legge ved, lyve ljuge lyge juge, and stabbur should support alternative spellings of the same word (skåre, score, lyve, lyge)

### stabbur superset audio resolution
projects: stabbur

- *(Split out of `smia dictionary adapter fixes` during its design session,
  2026-12-14, on operator direction. Not a Quick Log item. It is the stabbur
  half of "et gull dict cc two identical audios even though two different
  speakers".)* stabbur resolves a superset `/tts` candidate (`audio: true`,
  no `sha256`) by asking `/tts` for its transcript and taking the first hit
  (`stabbur/ui/ui.js` ~1983, also ~2335). Two speakers recording the same
  phrase therefore both play the first speaker's audio. smia's DA4 fixes the
  `gull <Au>` case that exposed it. This package fixes the resolution itself
  (for example, matching the speaker as well as the transcript).

### stabbur stored gender-mark cleanup
projects: stabbur

- *(Split out of `smia dictionary adapter fixes` during its design session,
  2026-12-14, on operator direction. It is the stabbur half of "german remove
  gender in {}".)* smia stops emitting `{m}`/`{f}`/`{n}` gender marks (its
  DA5). Notes already stored on the live system may still hold them in
  sense definitions (`Typ {m}`), for example from translations folded in by
  the D172 migration `5b8e2c7d1f43`. This package does a one-time cleanup of
  stored senses. It changes stored data, so its scope and dry-run need the
  operator's design sign-off. None were found in the dev database on
  2026-12-14, so the live data must be surveyed first.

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
- Design sessions can all run in parallel. Only builds follow the order above.

## Status

| package | status |
|---|---|
| smia dictionary adapter fixes | archived: `smia/openspec/changes/archive/2026-12-14-dictionary-adapter-fixes` (DA1-DA5) + `…/2026-12-14-dictionary-adapter-afterfixes` (AF1-AF4) |
| stabbur senses & expressions editor rehaul | archived: `smia/openspec/changes/archive/2026-12-14-sense-synonym-lists`, `stabbur/openspec/changes/archive/2026-12-14-senses-editor-rehaul`, `stabbur/openspec/changes/archive/2026-12-14-editor-panel-nav`, `stabbur/openspec/changes/archive/2026-12-14-note-list-filters` |
| alternative spellings | pending |
| stabbur superset audio resolution | pending |
| stabbur stored gender-mark cleanup | pending |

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
