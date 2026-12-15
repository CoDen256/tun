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
