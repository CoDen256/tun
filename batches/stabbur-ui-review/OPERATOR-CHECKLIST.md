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

## smia synonym lists (`smia/openspec/changes/sense-synonym-lists`)

Not agent-verified live (no browser session for this package); the acceptance
scenarios were exercised through the adapters directly and the test suite,
not through stabbur's UI. This is the smia half of the package the batch
calls "stabbur senses & expressions editor rehaul"; the stabbur half (pills
UI) is `stabbur/openspec/changes/senses-editor-rehaul` and deploys together.

### Deploy

1. Pull, then rebuild and restart `smia-backend`.
2. **Cache invalidation is a version bump, not a migration this time**
   (`DEFINITIONS_CACHE_VERSION` 4→5, `EXPRESSIONS_CACHE_VERSION` 2→3 in
   `smia/app.py`): every provider of both kinds changed shape, so every
   cached `/definitions` and `/expressions` row — any provider — is simply
   unreachable under the old `v` and is never served again. Nothing to
   confirm via `alembic current`; there is no new migration for this step.

### Test live

- [ ] **`rett`, ordbokene:** definitions sheet shows the adjective sense as
  5 separate pills (`i samsvar med regler eller lover`, `riktig`, `korrekt`,
  `høvelig`, `passende`), not one joined string.
- [ ] **`rett`, lexin:** an entry's pills are `rank` / `rak` / `strak` /
  `motsatt av lut` / `bøyd`.
- [ ] **`rett`, kaikki:** the noun sense shows two pills, `dish` and
  `course (part of a meal)` — the parenthesised part stays inside its own
  pill.
- [ ] **`fyr`, dict.cc (static and live):** `Kerl` / `Typ` / `Bursche` as
  three separate pills, never one slash-joined string; `ta`, dict.cc static,
  still has a pill reading exactly `to receive sb./sth.` (the internal `/`
  is the term itself, not a joiner).
- [ ] **`heim`, google:** the synonym group shows as several pills, no pill
  containing ` / `.
- [ ] **`falle`, kaikki expressions:** no suggestion reads `fall`, `fallen`,
  `ramshackle`, `noen`, `be discontinued`, `break down`, `tumble down`,
  `fall down`, `coincide with`, `settle down`, `cease to apply` or `turn out
  well`. `forfalle`, `overfalle`, `falle bort` and `falle sammen` are still
  offered, and `falleferdig` appears with no ` = tumbledown` tail.
- [ ] **Pill editing round-trips:** on any of the above, delete one pill,
  undo it, and re-save — the note stores the same list it showed (this
  exercises stabbur's half, confirm together).
