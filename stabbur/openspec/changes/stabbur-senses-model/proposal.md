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
  `{definition: {nb?, en?, de?}, labels: [string], complement?, examples:
  [{nb, en?, de?}], provider?}`.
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

## Out of scope (operator, package text: "later, not in this package")

- hover-translate rehaul to the new smia API.
- Builder adjustments to the new stabbur model.
- Retrospective normalisation of notes: IPA, inflections, headword +
  complement, examples/definitions, maybe a new queue.

## Capabilities

### Modified Capabilities
- `notes-schema`: senses, unsorted examples, headword; translations become
  machine translation; examples column removed; per-type fields; migration.
- `notes-read-api`: response shape changes (builder break accepted).
- `notes-authoring`: "the public read API's contract is unchanged" no longer
  holds for this change.
- `note-editor`: sections shown per note type.

## Impact

- `stabbur/db/models.py`, one Alembic migration, `stabbur/routes/notes.py`,
  `stabbur/routes/captures.py` (promotion → unsorted tray), the
  import/merge paths (`stabbur/scripts/import/`), `stabbur/ui/ui.js`.
- **Mjølnir builder breaks**, which is accepted (above). Card building is
  suspended by the operator until the builder package lands.
- `docs/07-decisions.md`: a new ADR recording the senses model on stabbur's
  side and the accepted builder break.
- Device plane: untouched.
