# Proposal — stabbur-senses-model

Batch `shadow-smia-pronunciation`, package **stabbur rehaul to match new smia
api** (D161 workflow). stabbur only. Designed with the operator, item by item,
starting 2026-12-10. This proposal grows as items are locked.

## Supersedes (operator, 2026-12-10)

This change **supersedes all five queued, unbuilt stabbur changes** of the
*smia provider data, PoS ownership & responses* package:
`smia-pure-client`, `stabbur-ipa-dialects`, `stabbur-inflections`,
`stabbur-examples-types`, `stabbur-tts-audio`. All five were written
against the smia contract from before the four afterfixes packages and D171,
and every one of them is stale (see the batch `OPERATOR-CHECKLIST.md`
"owed to stabbur" sections). They are marked superseded in place, never
deleted. Whatever of them still holds is carried over **explicitly** in this
change's design, item by item. Nothing is inherited implicitly.

## Why

smia now answers in the shape of a stabbur note (D171). A `/definitions`
candidate is one `(entry, pos, gender)` group holding sense items
`{definition: {nb?, en?, de?}, complement?, labels?, examples?}`.
`/inflections` returns a `headword` written with `å`. `/examples` is gone,
`/expressions` and `/links` are new, and `/ipa` and `/tts` changed shape.
stabbur still stores two unrelated flat lists, `translations [{lang,text}]`
and `examples [string]`. That loses which example illustrates which meaning,
and stabbur's enrichment calls break against the new smia (404 on
`/examples`, 400 on `lang_from`/`lang_to`).

Backlog item (verbatim, package text):

> adjust the model of the stabbur to match the new smia api:
> - notes have multiple definitions + examples per definition
> - additional inflections fields for verbs
> - lemma -> headword
> - complement as new field
> - anything else?
> - adjust the ui to make a smooth experience using the new model
> […] 2. different types of notes have different tabs and options to fill,
> grammar will only be attached to grammar, inflection + complement + pos is
> only relevant for word type, others don't need the first tab at all. ipa
> not needed for grammar, Let's discuss what types get what fields

## What changes — Item A: note model and fields per type (locked 2026-12-10)

- **Senses replace the flat meaning fields** on word and expression notes. A
  note holds `senses`, an ordered list mirroring smia's sense item:
  `{definition: {nb?, en?, de?}, complement?, examples: [{nb, en?, de?}],
  provider?}`. *(Amended by Item C: no `labels` on a stored sense.)*
- **Complement lives per sense only.** There is no note-level complement
  column.
- **Unsorted examples tray.** Word and expression notes also hold
  `unsorted_examples` (`[{nb, en?, de?}]`), for examples that no sense owns
  yet. A promoted capture's context sentence lands here.
- **`lemma` → `headword`**, stored as smia writes it (a verb with `å`).
- **Gender stays in `inflections.article`.** There is no gender column.
- **`translations [{lang,text}]` stays, and now means machine translation of
  the whole text.** Expression, listening, pronunciation and grammar notes
  use it. Word notes do not have it: their meaning is carried by senses only.
- **Fields per type** (UI shows only these):

  | | word | expression | listening | pronunciation | grammar |
  |---|---|---|---|---|---|
  | Word tab: headword, PoS, inflections | ✓ | – | – | – | – |
  | IPA | ✓ | ✓ | ✓ | ✓ | – |
  | Audio | ✓ | ✓ | ✓ | ✓ | ✓ |
  | Senses + unsorted examples | ✓ | ✓ | – | – | – |
  | Translations (machine) | – | ✓ | ✓ | ✓ | ✓ |
  | Grammar rule | – | – | – | – | ✓ |

- **Particle verbs are words.** `å ta opp` is a word note with PoS `verb`.
  The `expression` type is for fixed expressions and idioms, which have no
  paradigm. When a note is created from an expression candidate, the
  operator chooses its type.
- **Changing a note's type hides fields. It never deletes them.** Values of
  fields the new type lacks stay stored and reappear if the type changes back.
- **Migration, once, in place:**
  - **Word and expression notes:** all `translations` rows and all
    `examples` fold into **one** sense. Its `definition` holds each language's
    rows joined with ` / `, and its `examples` hold the old sentences as
    `{nb}`. `translations` is then emptied on these two types.
  - **Listening, pronunciation and grammar notes:** `examples` are
    **deleted** (operator-approved data removal, 2026-12-10). Their
    `translations` are kept unchanged.
  - `lemma` is renamed to `headword`. Values are kept as they are; adding
    `å` to old verbs is the later normalisation package's job.
- **Builder break accepted** (operator, 2026-12-10). The public read API
  `GET /api/notes` now returns `headword`, `senses` and `unsorted_examples`
  in place of `lemma` and `examples`, and word notes return no
  `translations`. The Mjølnir builder reads the old fields and is **not**
  adapted here: the operator suspends building new cards until the later
  builder package lands. No compatibility projection is added.

## What changes — Item B: the inflection gate, two-phase Prefill (locked 2026-12-10)

Backlog item (verbatim): *"inflection is now the gate before prefilling the
rest of the note, first we need to see the inflection queried, then after a
delay or a button press, i either agree with that
inflection+headword+complement+pos or not, and try to edit manually or select
different form. This should be adjustable or configurable in settings. Split
prefilling into two phases, some can be prefilled before, i can agree and
adjust and then later it's the second phase"*

- **Word notes only.** Every Prefill on a word note goes through the gate,
  including notes that already have a headword and PoS.
- **Stage 1:** `/inflections` on the text as written. The gate shows smia's
  candidates in the inflection-suggestion row layout, with **Use** or
  **Used**. **Edit** gives a manual headword, a PoS picker and editable
  paradigm cells. **Continue** starts stage 2.
- **Stage 2:** definitions, IPA, audio and expressions query the agreed
  **headword + PoS**.
- **Settings → Prefill:**
  - "Prefill on open", separately for **Triage** and **Note editor**.
  - An Inflection gate toggle.
  - "Continue automatically", per context, from Off to N seconds, default
    **Off**. It only runs where Prefill on open is on.
  - A Stage 1/Stage 2 choice per kind. Inflections is fixed at Stage 1;
    every other kind defaults to Stage 2.
- **Provider badges beside field labels are removed everywhere** (operator
  direction). There are no stage tags either.
- **Carried over from the superseded `stabbur-inflections`:**
  - the four new verb fields;
  - smia's 13-value PoS vocabulary;
  - dict.cc is no longer an inflections provider.

Accepted mockup: `mockups/stabbur-gate.html` (v3), implemented **1-1**. Its
floating MOCKUP pill and phone frame are mockup chrome only.

## What changes — Item C: the senses editor (locked 2026-12-10)

Backlog items 5–6 (verbatim): *"definitions and translations need completely
new ui, very smart and very thought through. Since we have multiple
definitions, we need a way also to merge multiple of them from different
providers/same providers, very easily, by dragging them, ordering them etc.
The ux should be not verbose not overwhelming, and very intuitive and have the
same level of freedom to configure as it is now with the suggestions etc. i
should be able to easily differentiate/separate and merge different
defitions, and each definition has its set of examples"* / *"plus all the new
labels and info that is returned by defintions should be appropriately
displayed to allow for easy select"*

- **Layout:** a Senses field inside the Meaning tab (the Word / Sound /
  Meaning layout is unchanged), with compact numbered sense rows and an
  Unsorted tray.
- **Suggestions are hidden until the sparkle is pressed.** They open in the
  existing suggestion sheet. On desktop the sheet docks to the side, so the
  senses can still take drops.
- **Gestures:**
  - Use → Add as new / Merge into ①②…
  - drag onto a sense = merge; drag into a gap = new sense;
  - reorder senses; drag a language out = split;
  - move examples between senses and the tray;
  - on the phone, action sheets instead of dragging.
- **Merge:**
  - a missing language is filled in;
  - the same language joins with ` / `;
  - examples are appended;
  - an existing complement wins over the incoming one;
  - Undo is offered.
- **Labels** show only in the sheet, as a picking aid. They are never stored
  on a sense. **Complement** is an inline editable token per sense.
- **Settings → Definitions:**
  - provider order and on/off;
  - **per-provider language chips** (which languages to keep from that
    provider);
  - **sheet grouping Provider | PoS**;
  - Prefill N senses / M examples each.
- **Prefill** takes the base provider's leading `(pos, gender)` candidate,
  up to N senses and M examples. It never merges automatically.

Accepted mockup: `mockups/stabbur-senses.html` (v4), implemented **1-1**. Its
MOCKUP chrome is mockup only, and its sense texts are invented filler.

## What changes — Item D: IPA, audio and links (locked 2026-12-10)

Backlog items 4–5 (verbatim): *"/links should be incorporated in the audio
suggestion as before, but as separate providers/separate option, also an
additional option in the settings to turn off/on order them"* / *"audio and
ipa should have their settings to order the dialects for each of them,
turn/off/on rendering +fetching of some of themf. should be implemented the
audio on demand as well."*

- **IPA sheet:**
  - grouped by dialect, in the operator's IPA dialect order; only enabled
    dialects are fetched and shown;
  - PoS badge on every row;
  - partial rows marked;
  - **Use replaces** the field (the append asymmetry is retired).
- **Audio sheet:**
  - render order: **Links** (forvo, filmot) at the very top, then
    **Unassigned** speakers, then dialects in the operator's audio dialect
    order;
  - PoS badge on every row;
  - supersets shown subtly as longer phrases.
- **Audio on demand:** only the Prefill pick is preloaded. Every other row
  fetches its audio when ▶ is clicked; a superset first fetches its
  `transcript` via `/tts`.
- **Prefill picks by configured priority, not by render order.**
  - Audio: the first exact (non-superset) recording of the first provider in
    the first dialect, with Unassigned in its configured place (default last).
  - IPA: the first non-partial candidate, walking dialects first.
- **Settings:**
  - IPA: dialect list and provider list, each drag-ordered with on/off.
  - Audio: dialect list including Unassigned, provider list and link
    providers, each drag-ordered with on/off.

Accepted mockup: `mockups/stabbur-sound.html` (v2), implemented **1-1**.

## What changes — Item E: machine translations (locked 2026-12-10)

- The Translations field (expression, listening, pronunciation and grammar
  notes) keeps today's sheet, Prefill and settings.
- **Settings:** per target language, a drag-ordered provider list with
  on/off. The list now holds only the machine providers google, bing and
  deepl; dict.cc and lexin moved to Definitions.
- **Lookups:** `POST /translations` takes `{query: text, lang_from, lang_to,
  provider}`, sends no `pos`, and reads one `{text}` candidate.
- **Prefill:** fills one row per target language from the first provider
  that answers.

## What changes — Item F: expressions (locked 2026-12-10)

Backlog item 7 (verbatim): *"last but not least the /expressions endpoint as
a completely new tab i guess or a new button, and also an easy way to create
notes, with popup preview where i can edit it before and check it out, with
audio fetching and then i can create it as a new note of some type,
prefilled with examples and defintions provided"*

- **Where:** a **Related** pill in the note header (word and expression
  notes) opens a drawer: a side drawer on desktop, a bottom sheet on phone.
  Nothing about expressions is stored on the note.
- **Rows:** expression, PoS badge, first definition muted, and **+**. A row
  matching an existing note shows **✓**, which opens that note.
- **Automatic merge:** identical expressions across providers merge (ignoring
  `å`, articles, case and final punctuation). Their senses are concatenated
  in provider order, with the first PoS and any audio.
- **Grouping toggle** Provider | Expression, in the drawer header and as a
  default in Settings → Expressions, with the provider order and on/off.
- **Create popup:** filled **only** from the `/expressions` data. There are
  no other lookups, no Prefill and no gate.
  - text, type (word or expression);
  - a PoS picker, always available;
  - senses, always unfolded with all their examples;
  - audio only when the candidate has `audio: true`.
- **Manual merge** from any other expression into the open popup (⤵, drag
  on desktop, "+ from…" on phone), with Undo.
- **Create** makes a separate draft note; the current note is unchanged.
  Every edit inside the popup updates in place: no re-render, no reload.

Accepted mockup: `mockups/stabbur-expressions.html` (v2), implemented
**1-1** (operator: "this should 1-1 implemented"). Its yellow mockup chrome
is mockup only.

## Build order and archiving (locked 2026-12-10)

Backlog (verbatim): *"archive all the changes for smia api and stabbur api
afterwards"*

- **At the end of this build**, after the stabbur work is verified, the
  builder archives the seven unarchived smia changes **with spec sync, in
  dependency order**:
  1. `smia-provider-unification`
  2. `provider-contract-unify`
  3. `definitions-split`
  4. `ordbokene-definitions`
  5. `ipa-afterfixes`, `tts-afterfixes`, `inflections-afterfixes`
  6. `senses-and-expressions`

  It checks each sync before the next. Then it archives this change.
- The five superseded stabbur changes are archived with **`--skip-specs`**,
  so nothing of them is synced.
- The empty leftover `smia/openspec/changes/provider-unification/` is
  removed.

## Out of scope (operator, package text: "later, not in this package")

- hover-translate rehaul to the new smia API.
- Builder adjustments to the new stabbur model.
- Retrospective normalisation of notes: IPA, inflections, headword +
  complement, examples/definitions, maybe a new queue. This includes the
  notation-only rewrite of stored transcriptions (`'`/`"` → `¹`/`²`) that the
  superseded `stabbur-ipa-dialects` S6 planned; old notes show the old marks
  until then.

## Capabilities

### Modified Capabilities
- `notes-schema`: senses, unsorted examples, headword; translations become
  machine translation; examples column removed; per-type fields; migration.
- `notes-read-api`: response shape changes (builder break accepted).
- `notes-authoring`: "the public read API's contract is unchanged" no longer
  holds for this change.
- `note-editor`: sections shown per note type; the senses editor; the
  inflection gate.
- `note-triage`: two-phase Prefill; senses prefill; the provider badge on
  prefilled fields is removed.
- `operator-settings`: Prefill (gate, per-context auto-continue, stages),
  Definitions (languages per provider, grouping, N/M).

## Impact

- `stabbur/db/models.py`, one Alembic migration, `stabbur/routes/notes.py`,
  `stabbur/routes/captures.py` (promotion → unsorted tray), the
  import/merge paths (`stabbur/scripts/import/`), `stabbur/ui/ui.js`.
- **Mjølnir builder breaks**, which is accepted (above). Card building is
  suspended by the operator until the builder package lands.
- `docs/07-decisions.md`: a new ADR recording the senses model on stabbur's
  side and the accepted builder break.
- Device plane: untouched.
