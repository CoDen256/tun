# Design — stabbur-senses-model

Decisions are numbered **SM*n*** and grouped by the package item that locked
them. UI and big technical direction only. Code structure is the builder's.

## Item A — note model and fields per type (locked 2026-12-10)

**SM1. Senses mirror smia's sense item, minus labels.** A note's `senses` is
an ordered list of `{definition: {nb?, en?, de?}, complement?, examples:
[{nb, en?, de?}], provider?}`. *(Amended 2026-12-10, Item C: `labels` was
dropped from the stored sense. The operator does not want labels on a sense;
they are a picking aid in the sheet only, SM24.)*
- `provider` records where the sense was taken from, for provenance only.
- A sense the operator assembles from several providers keeps the provider
  it was first taken from.
- Why: D171 shaped smia's answer as a stabbur note precisely so that taking
  a sense is a copy, not a translation between models.

**SM2. Complement is per sense only.** There is no note-level column.
- `stille opp` may have one sense taking `(for)` and another taking none.
- The inflection gate does not show `/inflections`' `detected.complement`
  (operator, 2026-12-10).

**SM3. Unsorted examples tray.** On word and expression notes,
`unsorted_examples` holds examples that belong to no sense yet. It takes:
- a promoted capture's context sentence;
- an example typed before any sense exists;
- an example removed from a sense without being deleted.

A note may be `ready` with items still in the tray.

**SM4. `translations` means machine translation of the whole text.** It is
used by expression, listening, pronunciation and grammar notes. Word notes
carry meaning only through senses (operator, 2026-12-10).

**SM5. Fields per type** (the table in `proposal.md`):
- The Word tab (headword, PoS, inflections) exists only for `word`.
- IPA exists for every type except `grammar`.
- The grammar rule exists only for `grammar`.
- Listening, pronunciation and grammar notes have **no examples at all**
  (operator, 2026-12-10).

**SM6. Particle verbs are word notes; the expression type has no paradigm.**
When a note is created from an expression candidate, the operator picks its
type. A candidate carrying a PoS suggests `word`; one without suggests
`expression`.

**SM7. A type change hides fields and never deletes them.** The stored value
survives and reappears if the type changes back. Why: a mis-click on the type
pill must not destroy senses.

**SM8. `lemma` → `headword`.** smia's term, stored as smia writes it, with
`å` on verbs. Existing values are renamed, not rewritten. A noun's headword
includes its article, exactly as smia returns it (`en tank`); the gate never
strips or derives anything, and the headword never follows later text edits
(fix pass #1–#5, operator directive 2026-12-14).

**SM9. Gender stays in `inflections.article`.** smia's `/definitions` gender
is an ordering signal for which candidate to take. It is not a second place
to store the note's gender.

**SM10. Migration** (once, in place, `downgrade` refuses):
- **Word and expression notes:** one sense per note. For each language
  present, `definition[lang]` is that language's translation rows joined
  ` / ` in stored order. The note's `examples` become that sense's examples
  as `{nb: sentence}`, and `translations` is then emptied.
- **Exception:** a note with no translations and no examples gets no sense.
- **Listening, pronunciation and grammar:** `examples` deleted
  (operator-approved), `translations` untouched.
- The `examples` column is dropped after the move.

**SM11. The public read API changes shape; the builder break is accepted.**
- `GET /api/notes` returns `headword`, `senses` and `unsorted_examples`, and
  no longer returns `lemma` or `examples`.
- Word notes return no `translations`.
- No compatibility projection is added. The operator suspends card building
  until the builder package (out of scope) adapts.
- stabbur still knows nothing about Mjølnir (D43/D74). This is a contract
  change that a consumer must follow, not a coupling.

## Item B — inflection gate, two-phase Prefill (locked 2026-12-10)

Mockup: `mockups/stabbur-gate.html` (v3), implemented 1-1.

**SM12. Only word notes have the gate, and every Prefill on one goes through
it.** That includes a note that already has a headword and PoS. Its stored
value shows as the **Used** row, beside smia's other candidates. Other types
prefill in one phase from their text.

**SM13. Stage 1 queries `/inflections` with the text as written.** Any kind
the operator moved to Stage 1 also queries the text as written: it runs
before a headword exists, which is the price of putting it there.
- Candidates are drawn as the existing inflection-suggestion row (`.cd.inf`:
  headword + PoS badge, the paradigm table, Use/Used). There is no heading,
  no "read from text" line and no explanatory copy.
- **Edit** opens a manual headword, a PoS picker and editable paradigm cells
  shaped by the PoS.
- **Continue** (or Enter) starts stage 2.
- The complement is not shown (SM2).

**SM14. Stage 2 queries the agreed headword with the PoS hint.** This covers
definitions, IPA, audio and expressions. The headword already carries a
noun's article (`en tank`), so it is the `query` as it stands — nothing is
added. The note's text stays as written.

**SM15. Settings → Prefill.**
- **Prefill on open** is set separately for Triage and for the Note editor.
- An **Inflection gate** toggle: off means the single-phase Prefill.
- **Continue automatically** is always visible, per context, Off or 1–30 s,
  **default Off**. It runs only where that context's Prefill on open is on.
  Using another row or pressing Edit stops it.
- A **Stage 1 / Stage 2** choice per kind (definitions, IPA, audio,
  expressions), default Stage 2. Inflections is fixed at Stage 1.

**SM16. No provider badges beside field labels, anywhere.** This removes
`note-triage` "A prefilled field shows which provider supplied its value"
(operator direction, 2026-12-10, outranking that spec). Provenance is still
stored where the model has it (a sense's `provider`). It is just not drawn.

**SM17. Carried over from `stabbur-inflections` (superseded):**
- the verb shape gains `presens_partisipp`, `perfektum_partisipp`,
  `perfektum_partisipp_nøytrum` and `perfektum_partisipp_flertall`, in
  smia's canonical slot order;
- participle slots smia omits (a carried particle) stay empty;
- the PoS picker lists smia's 13 values, and only substantiv, verb, adjektiv
  and adverb have paradigm fields;
- dict.cc is no longer an inflections provider;
- slot values are stored as smia sends them.

## Item C — senses editor (locked 2026-12-10)

Mockup: `mockups/stabbur-senses.html` (v4), implemented 1-1.

**SM18. The Senses field lives inside the Meaning tab.** The accepted Word /
Sound / Meaning layout is unchanged.
- Each sense is a compact numbered row. Closed, it shows the definition, the
  complement token if set, faint letters for its other languages and a small
  grey example count (`+3`).
- Clicking opens the row in place: every language line, **every** example
  (never collapsed), and "+ en/de" and "+ Example".
- × and drag handles appear only on hover.
- There are no provider or prefill tags.

**SM19. Suggestions are hidden until the Senses sparkle is pressed.** The
sparkle shows the count of unused candidates.
- They open in the existing suggestion sheet.
- On desktop it docks to the side with no scrim, so the senses stay visible
  and accept drops.

**SM20. Gestures.**
- **Use** opens Add as new / Merge into ①②…
- Dropping a suggested sense **onto** a sense merges it; dropping it in a
  **gap** makes a new sense.
- Senses reorder by drag. Dragging a language line out splits it into a new
  sense (or into another sense).
- Examples drag between senses and the Unsorted tray.
- **Phone:** no drag. An action sheet offers Add as new / Merge into…, and
  ⋯ menus offer move, split, delete and move-example.
- A taken suggestion shows **Used ①** (its target).

**SM21. Merge rule.**
- A missing language is filled in.
- A language already present **joins** with ` / ` and stays editable inline.
- Examples are appended.
- The complement is kept if the sense has one, otherwise taken from the
  incoming sense.
- A toast offers Undo.

**SM22. Sheet grouping is a setting:**
- **Provider** (default): one box per provider, as today.
- **PoS:** one box per PoS·gender, the note's own PoS first, each row with a
  tiny provider mark.

It is switchable in Settings → Definitions and in the sheet header.

**SM23. Per-provider language retention.** Each provider row in Settings →
Definitions has language chips for the languages it returns:
- ordbokene nb, lexin nb, dict.cc en/de, kaikki en, google nb/en/de.

An unticked language is neither shown in that provider's sheet box nor
taken (Use, merge or Prefill). The same row also holds drag order, on/off
and the base marker.

**SM24. Labels are a picking aid only.** smia's sense `labels` show subtly on
sheet rows and are never copied into a sense. A suggestion's `complement` is
copied.

**SM25. Senses Prefill.**
- The base provider is the first enabled provider in Definitions order that
  answers.
- It takes the senses of smia's leading `(pos, gender)` candidate, up to N
  senses and M examples each, keeping only that provider's ticked languages.
- It never merges across providers.
- It skips a note that already has senses unless Force is used.

## Item D — IPA, audio, links (locked 2026-12-10)

Mockup: `mockups/stabbur-sound.html` (v2), implemented 1-1.

**SM26. IPA sheet.**
- One box with a collapsible sub-header per dialect, in the IPA dialect
  order. Only enabled dialects are requested and drawn.
- Within a dialect, providers come in their configured order.
- Each row shows the transcription with no `/…/`, a PoS badge from the
  candidate's `pos` list (highlighted when it matches the note's PoS, absent
  when there is none), and place · provider muted.
- Partial rows (`…`) are greyed.
- **Use replaces** the field. This supersedes `stabbur-triage-queues` D6 and
  the "IPA asymmetry" section of `stabbur/CLAUDE.md`: smia assembles phrases
  now, so appending tokens is gone (the merge's Take IPA still replaces).
- Requests send `{query: headword, lang, pos}` (SM14) and never `lemma`.

**SM27. Audio sheet render order** (render only):
1. Links box, when any link provider is on.
2. Unassigned speakers.
3. Dialect groups in the audio dialect order.

Each row shows ▶, the `transcript` once as its headline, a PoS badge as in
SM26, and `senses` (subtle) · place/voice muted. A superset shows the query in
normal ink inside a greyed longer phrase.

**SM28. Audio on demand.**
- Only the Prefill pick's audio is fetched when the sheet loads (to preview
  it).
- Every other row fetches its audio when its ▶ is clicked, with a small
  loading state.
- A superset (`audio: true`, no `sha256`) first calls `/tts` with its own
  `transcript`, then plays.
- Use on a row that hasn't loaded yet waits for the load, then attaches.

**SM29. Prefill picks by configured priority, never by render order.**
- **Audio:** walk the audio dialect list (Unassigned at its configured place,
  default last) → providers in order, and take the first **exact**
  (non-superset) recording. Supersets are never auto-picked.
- **IPA:** walk the IPA dialect list → providers, and take the first
  non-partial candidate.

Carried over from the superseded `stabbur-ipa-dialects`: the dialect-major
walk.

**SM30. Settings → IPA and Settings → Audio.** Each list is drag-ordered with
on/off per row; an off dialect is neither fetched nor drawn.
- **IPA:** the six dialects (default order standard, east, southwest, west,
  central, north) and the providers.
- **Audio:** the six dialects + Unassigned (default last), the providers, and
  the link providers (forvo, filmot).

`/links` is one smia call with no provider. stabbur filters and orders its
result by these settings.

**SM31. Old transcriptions are not rewritten here.** The `'`/`"` → `¹`/`²`
rewrite is the later normalisation package's job (operator, package text).

## Item E — machine translations (locked 2026-12-10)

**SM33. Today's Translations UI and Prefill are kept.**
- Settings keep a drag-ordered provider list with on/off per target
  language, holding only the `/translations` providers (google, bing, deepl).
- A stored order that still names dict.cc or lexin is read without them.
- The query is the note's full text, and no `pos` is sent (smia refuses it).
- Each provider yields one candidate `{text}`.
- Prefill takes, per target language, the first provider that answers.
- No mockup: the UI is unchanged apart from the shorter provider list.

## Item F — expressions (locked 2026-12-10)

Mockup: `mockups/stabbur-expressions.html` (v2), implemented **1-1**.

**SM34. Placement.** The note header of word and expression notes gets a
**Related** pill with a count. It opens a drawer: on the side on desktop, a
bottom sheet on phone. The editor itself is unchanged. Expressions are
fetched when the drawer opens; a stage-2 Prefill fetches the count only.

**SM35. Nothing is stored on the note.**
- A row whose normalised text equals an existing note's shows ✓ and opens
  that note. The normalisation ignores leading `å`, an `en/ei/et` article,
  case and final punctuation, the same rule as the identical-note check.
- Every other row shows **+**.

**SM36. Automatic merge and grouping.**
- Identical expressions (same normalisation) from several providers are
  **one** popup: senses concatenated in provider order, never merged into
  each other; `pos` from the first provider having one; audio if any has
  `audio: true`.
- A grouping toggle sets how rows are listed:
  - **Provider:** one group per provider.
  - **Expression:** merged rows, each with tiny provider marks.
- The toggle is in the drawer header. Its default is set in Settings →
  Expressions, alongside the drag-ordered provider list with on/off.

**SM37. The create popup is filled only from `/expressions`.**
- It holds:
  - text (editable);
  - type: word or expression; the default is word when a PoS is known;
  - a **PoS picker, always shown**, with 13 values and empty allowed, even
    when the candidate has no PoS;
  - the candidate's senses as sense rows, **always unfolded** with every
    example;
  - the complement token;
  - labels, shown only as a faint picking aid and never copied;
  - an audio row with ▶ and "No audio", **only when `audio: true`**, its
    bytes fetched from `/tts` for that expression.
- No `/ipa`, `/inflections`, `/translations` or `/definitions` call is made
  from the popup. Prefill and the gate run later, on the new note.
- Every edit (text, sense or example removal, type, PoS, audio toggle, play,
  merge, undo) updates the popup in place. There is no re-render or reload,
  and scroll and focus are kept.

**SM38. Manual merge into the popup.**
- **Desktop:** the drawer stays visible beside the popup. Each row has ⤵
  and can be dragged onto the popup.
- **Phone:** "+ from…" in the popup opens a picker of the other expressions.
- A merge appends the row's senses and fills `pos` or audio only if the
  popup has none. A toast offers Undo.

**SM39. Create.**
- It makes a separate draft note of the chosen type, with origin `manual`.
- The current note is unchanged.
- A toast shows "Created · Open", and the row becomes ✓.
- An identical-note banner shows live in the popup if the edited text
  matches an existing note.

## Build order and archiving (locked 2026-12-10)

**SM32.** The stabbur work is built and verified first. Then:
- the seven smia changes are archived with spec sync, in dependency order
  (proposal), each sync checked;
- the five superseded stabbur changes are archived with `--skip-specs`;
- `smia/openspec/changes/provider-unification/` (an empty leftover) is
  removed;
- this change is archived last.

### Carried over from the superseded changes

- From `stabbur-tts-audio`: the two-stage Prefill idea, reworked as Item B.
- From `stabbur-inflections`: SM17.
- From `stabbur-ipa-dialects`: the dialect-major Prefill walk (SM29).
