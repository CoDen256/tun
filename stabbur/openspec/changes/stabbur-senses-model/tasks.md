# Tasks — stabbur-senses-model

Grows as items are locked. Acceptance criteria are in `acceptance.md`.
Superseded changes are listed in `proposal.md`. Do not build any of them.

## 1. Item A — note model and fields per type

- [x] 1.1 Schema:
  - add `senses` (JSONB) and `unsorted_examples` (JSONB) (SM1, SM3);
  - rename `lemma` → `headword` (SM8);
  - drop `examples` after the migration moves it (SM10).
- [x] 1.2 One Alembic migration implementing SM10 exactly. `downgrade`
      refuses. Spell the one-time step out in the batch's
      OPERATOR-CHECKLIST.md, including that examples on listening,
      pronunciation and grammar notes are deleted.
- [x] 1.3 Notes API (authoring + `GET /api/notes`): new fields, no `lemma`
      or `examples`, word notes return empty `translations` (SM11).
- [x] 1.4 Capture promotion writes `context_text` to `unsorted_examples`
      (SM3). For listening, pronunciation and grammar it writes nothing.
- [x] 1.5 Import/merge paths (`scripts/import/`, `routes/notes.py` merge)
      read and write the new fields.
- [x] 1.6 Editor shows fields per type, desktop and phone (SM5). A type
      change hides fields and never deletes them (SM7).
- [x] 1.7 ADR in `docs/07-decisions.md`: stabbur's senses model and the
      accepted builder break (SM11). Update `stabbur/CLAUDE.md`
      (translations meaning, lemma → headword).

## 2. Item B — inflection gate, two-phase Prefill

- [ ] 2.1 Gate on word notes, implemented 1-1 from `mockups/stabbur-gate.html`
      v3 (SM12, SM13). Stage 2 queries the agreed headword + PoS hint, with
      a noun's article in `query` (SM14).
- [ ] 2.2 Settings → Prefill (SM15). Stored with the other operator
      settings, defaults as specified.
      *(Backend half done by implementer #1: `GET/PATCH /api/settings` key
      `prefill`; the Settings page UI is owed.)*
- [ ] 2.3 Remove provider badges and stage markers beside field labels
      everywhere (SM16).
- [x] 2.4 Verb shape + 13-value PoS vocabulary + dict.cc out of
      inflections (SM17); widen `scripts/import/normalize.py` CANONICAL_POS
      to match.
- [x] 2.5 `/inflections` requests: `{query, lang, pos?}`, reading `headword`
      and scalar `pos`; never send `lemma`.

## 3. Item C — senses editor

- [ ] 3.1 Senses field + Unsorted tray in Meaning, implemented 1-1 from
      `mockups/stabbur-senses.html` v4 (SM18).
- [ ] 3.2 Definitions sheet: hidden until the sparkle; existing sheet,
      docked on desktop; Provider | PoS grouping (SM19, SM22). Calls
      `POST /definitions` with `{query, lang:"nb", pos?}`; never
      `lang_from`/`lang_to`.
- [ ] 3.3 Use/merge/split/reorder/move gestures, desktop drag + phone
      menus, merge rule with Undo (SM20, SM21).
- [ ] 3.4 Labels on sheet rows only; complement copied and editable (SM24).
- [ ] 3.5 Settings → Definitions: order, on/off, language chips,
      grouping, N/M (SM23).
      *(Backend half done: key `definitions` + `providers.definitions`; UI owed.)*
- [ ] 3.6 Senses Prefill (SM25).
- [x] 3.7 Retire the `/examples` call, its settings
      (`examples_max_providers`, `examples_count`, `examples_sheet_count`
      and their CHECK) and the Examples sheet.

## 4. Item D — IPA, audio, links

- [ ] 4.1 IPA sheet by dialect, PoS badges, Use replaces; requests per SM14
      (SM26). Rewrite the "IPA asymmetry" section of `stabbur/CLAUDE.md`.
- [ ] 4.2 Audio sheet render order (Links, Unassigned, dialects), PoS badges,
      superset display (SM27); `/tts` fields `transcript`, `senses`,
      `dialect`, `place`, `voice`. No `context`, no `gender`.
- [ ] 4.3 Audio on demand (SM28).
- [ ] 4.4 Prefill pick order (SM29).
- [ ] 4.5 Settings → IPA / Audio / Links (SM30); `/links` replaces forvo and
      filmot as `/tts` providers.
      *(Backend half done: keys `ipa`, `audio`, `providers.links`; forvo/filmot
      excluded from `providers.tts`; `/api/enrich/links` proxied. UI owed.)*
- [ ] 4.6 Remove the client-side helpers smia now covers (`contextPosTag`,
      `POS_TAG_ALIASES`, `normalizePosTag`, `orderByPos`,
      `splitAlternatives`, `assembleFromTokens`), and rewrite
      `stabbur/CLAUDE.md` "Part of speech orders candidates": the ordering is
      smia's, and stabbur sends `pos`.

## 5. Item E — machine translations

- [x] 5.1 `/translations` requests per SM33 (machine providers only, no
      `pos`, one `{text}`); settings lists reconciled without dict.cc and
      lexin.

## 6. Item F — expressions

- [ ] 6.1 Related pill + drawer, implemented 1-1 from
      `mockups/stabbur-expressions.html` v2 (SM34). Add `expressions` to
      `ENRICHABLE_KINDS`; request `{query: headword or text, lang:"nb",
      pos?}`.
      *(`expressions` and `definitions` are in `ENRICHABLE_KINDS` — implementer #1.)*
- [ ] 6.2 ✓ for existing notes, using the identical-note normalisation (SM35).
- [ ] 6.3 Automatic cross-provider merge + Provider | Expression grouping;
      Settings → Expressions (SM36).
      *(Backend half done: key `expressions` + `providers.expressions`. UI owed.)*
- [ ] 6.4 Create popup, in-place updates only, no extra lookups; audio only
      when `audio: true` (SM37).
- [ ] 6.5 Manual merge into the popup with Undo (SM38).
- [ ] 6.6 Create → separate draft note, toast, ✓ (SM39).

## 9. Close (last)

- [ ] 9.1 After all stabbur criteria pass: archive the seven smia changes with
      spec sync in the SM32 order, checking each sync.
- [ ] 9.2 `openspec archive --skip-specs` the five superseded stabbur changes.
      Remove the empty `smia/openspec/changes/provider-unification/`.
- [ ] 9.3 Archive this change (with sync). Append the deploy steps to
      OPERATOR-CHECKLIST.md, including:
      - smia and stabbur deploy **together**;
      - the senses migration, and that it deletes examples on listening,
        pronunciation and grammar notes;
      - card building stays suspended until the builder package.
