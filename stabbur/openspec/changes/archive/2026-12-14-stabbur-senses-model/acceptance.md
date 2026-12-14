# Acceptance criteria — stabbur-senses-model

The review contract for the build phase. Every criterion is an observable end
state in the running stabbur UI (dev compose, claude-in-chrome) or a
`GET /stabbur/api/...` response, never something read off the code. An agent
that did not write the code verifies these.

Dev setup: the stabbur and smia stacks are up. A seed of pre-migration notes
is loaded **before** the migration runs. Each pre-migration note below names
its seed.

---

## Item A — note model and fields per type (locked 2026-12-10)

- **SM-A01.** Seed a word note `bil` with translations `en:car`,
  `en:automobile`, `de:Auto` and examples `Bilen er rød.`, `Jeg kjører bil.`
  before the migration. After the migration, `GET` that note returns:
  - exactly one sense, `definition` `{en:"car / automobile", de:"Auto"}`;
  - that sense's `examples` `[{nb:"Bilen er rød."},{nb:"Jeg kjører bil."}]`;
  - `translations: []`;
  - no `examples` key.
- **SM-A02.** Seed an expression note `i det hele tatt` with translation
  `en:at all` and no examples. After the migration it has one sense with
  `definition {en:"at all"}`, no examples and `translations: []`.
- **SM-A03.** Seed a word note with no translations and no examples. After the
  migration it has `senses: []`.
- **SM-A04.** Seed a listening note with translation `en:hello` and example
  `Hei!`. After the migration it still has `translations
  [{lang:"en",text:"hello"}]`, and no example text `Hei!` appears anywhere in
  its response.
- **SM-A05.** Seed a word note with lemma `kaste`. After the migration it
  returns `headword: "kaste"` and no `lemma` key. The value is not rewritten
  to `å kaste`.
- **SM-A06.** The migration's notes count is identical before and after.
  Running `alembic downgrade -1` past it fails with an error and changes
  nothing.
- **SM-A07.** `GET /stabbur/api/notes?source_lang=no&status=ready`: every
  note in it has `headword`, `senses` and `unsorted_examples`, none has
  `lemma`, `examples` or `context_text`, and every `type=word` note has
  `translations: []`.
- **SM-A08.** Promote a capture with context text `Hun stilte opp i går.` to
  a word note. The new note's `unsorted_examples` is `[{nb:"Hun stilte opp i
  går."}]` and its `senses` is `[]`.
- **SM-A09.** Open a **word** note:
  - the Word section (part of speech, headword, inflections), IPA, Audio and
    the senses area are visible;
  - no machine Translations field and no Grammar section are visible.
  - Same check on the phone layout: no Grammar tab.
- **SM-A10.** Open an **expression** note:
  - no part-of-speech picker, no headword and no inflections grid anywhere;
    on the phone, no Word tab;
  - IPA, Audio, the senses area and Translations are visible.
- **SM-A11.** Open a **listening** note and a **pronunciation** note:
  - IPA, Audio and Translations are visible;
  - no senses area, no examples of any kind, no Word section and no Grammar
    section.
- **SM-A12.** Open a **grammar** note:
  - Audio, Translations and the grammar rule are visible;
  - no IPA field, no Word section and no senses or examples.
- **SM-A13.** On a word note with two senses and a headword, switch the type
  pill to `listening` and save: the senses area and the Word section are
  gone. Reload, switch back to `word` and save: the same two senses and the
  same headword are shown. `GET` confirms the senses are byte-identical to
  before the round-trip.

---

## Item B — inflection gate, two-phase Prefill (locked 2026-12-10)

Mockup `mockups/stabbur-gate.html` v3 is the visual reference (1-1).

- **SM-B01.** Default settings. Create a word note with text `tanken` and run
  Prefill:
  - the Word section shows one smia box with at least two inflection rows,
    `tanke` and `tank`, each `subst`, each with its paradigm table and a
    Use/Used button;
  - there is no countdown ring;
  - no heading and no "read from text" line are visible;
  - the browser's network panel shows no `/api/enrich/definitions`, `tts`
    or `expressions` request yet.
- **SM-B02.** In that gate, click Use on `tank`, then Continue. The headword
  field reads `en tank` (exactly as smia returns it, article included) and
  the PoS `substantiv`. The network panel then shows
  `/api/enrich/definitions` with a query of `en tank` (the headword as it
  stands, no article added a second time), never `tanken`, and
  `pos: "substantiv"`; definitions, expressions, IPA and audio all query
  `en tank`. The note's text still reads `tanken`. *(Amended 2026-12-14,
  fix pass #5: the headword was `tank` with the article stripped.)*
- **SM-B03.** Run Prefill on a word note `stilte opp`. A verb row with
  headword `å stille opp` is offered, and its table has no participle rows.
  Use the `å stille` row instead: the inflections grid then shows eight verb
  slots, including `presens_partisipp` `stillende` and `perfektum_partisipp`
  `stilt`.
- **SM-B04.** In the gate, click Edit:
  - a headword input, a PoS picker and editable paradigm cells appear;
  - the PoS picker lists exactly the 13 values (substantiv … uttrykk);
  - choosing `adjektiv` reshapes the cells to the five adjective slots.
- **SM-B05.** Open an existing word note with headword `tanke` and PoS
  `substantiv`, and run Prefill. The gate appears and the `tanke` row is
  shown as Used.
- **SM-B06.** Settings → Prefill shows:
  - Prefill on open with separate Triage and Note editor toggles;
  - an Inflection gate toggle;
  - two Continue automatically controls reading **Off**;
  - a Stage 1/Stage 2 choice for definitions, IPA, audio and expressions,
    all on Stage 2;
  - Inflections shown fixed at Stage 1.
- **SM-B07.** Set Triage Prefill on open = on and Triage Continue
  automatically = 5 s, then open a triage queue on a word note:
  - a countdown ring appears in Continue, and stage 2 requests start about
    5 s later without a click;
  - on the next note, click Use on another row within the 5 s: the ring
    stops and no stage-2 request is sent until Continue is clicked.
- **SM-B08.** With the same Triage settings but Note editor Prefill on open
  = off, open a word note in the plain editor and press Prefill. The gate
  shows with **no** countdown.
- **SM-B09.** Set IPA to Stage 1 and run Prefill on `tanken`. An
  `/api/enrich/ipa` request with query `tanken` is sent while the gate is
  still open, and its result fills the IPA field with no "stage 1" tag.
- **SM-B10.** Turn the Inflection gate off and run Prefill on a word note.
  No gate appears, and every kind's request is sent without a click.
- **SM-B11.** After any Prefill, no field label anywhere in the editor (Word,
  Sound, Meaning, on desktop or phone) shows a provider name such as
  `ordbank`, `nst`, `dictcc` or `ordbokene`.
- **SM-B12.** On an expression, listening, pronunciation or grammar note,
  Prefill shows no gate and fills in one pass.
- **SM-B13.** Settings → providers for inflections does not list dict.cc.

## Item C — senses editor (locked 2026-12-10)

Mockup `mockups/stabbur-senses.html` v4 is the visual reference (1-1).

Setup: a word note `stille`, PoS `verb`, agreed at the gate. Definitions
provider order: ordbokene, lexin, dictcc_api, kaikki, google, all on. Prefill
N=2, M=2.

- **SM-C01.** Run Prefill:
  - the Meaning tab's Senses field shows exactly 2 numbered rows, taken from
    ordbokene's leading verb candidate;
  - each closed row shows its nb definition and an example count;
  - no row shows a provider name, a "prefill" tag or a label;
  - `GET` the note: each sense has at most 2 examples and no `labels` key.
- **SM-C02.** Without pressing the Senses sparkle, no suggestion list is
  visible anywhere in the editor. Pressing it opens the sheet with one box
  per enabled provider, in settings order.
- **SM-C03.** Open a sense row that has ≥3 examples: every example is shown
  and there is no "more" control. Close it: a grey count is shown instead.
- **SM-C04.** In the sheet, click Use on a dict.cc sense: a menu offers Add
  as new and Merge into ① and ②. Choose Add as new: a third sense appears
  with that sense's en and de lines, and the row now reads `Used ③`.
- **SM-C05.** Desktop. With the sheet open, drag a dict.cc sense whose `en`
  differs from sense ①'s `en` onto sense ①:
  - ①'s `en` reads `<old> / <new>`;
  - ①'s nb line is unchanged;
  - a toast with Undo appears.
  Click Undo: ① is exactly as before and the dict.cc row is no longer Used.
- **SM-C06.** Drag a suggestion into the gap below the last sense: it
  becomes a new last sense.
- **SM-C07.** Drag sense ② above sense ①: the numbering swaps, and after a
  save and reload the order persists.
- **SM-C08.** Open a sense with nb and en lines and drag its en line out
  below the list. A new sense appears holding only that en line, and the
  original keeps only nb.
- **SM-C09.** Drag an example from sense ① into the Unsorted tray, then from
  the tray into sense ②. After a reload it is in ②, and in neither ① nor the
  tray.
- **SM-C10.** Click a sense's complement placeholder, type `for` and save.
  The closed row shows the `(for)` token and `GET` returns `complement:
  "for"`. Clear it: the key is absent.
- **SM-C11.** Use a lexin suggestion carrying a complement as a new sense:
  the new sense shows its complement. Merge a suggestion carrying a
  different complement into a sense that already has one: the existing
  complement is kept.
- **SM-C12.** A sheet row whose smia sense has labels shows them. After
  taking it, the note (UI and `GET`) contains none of that label text.
- **SM-C13.** Settings → Definitions:
  - each provider row has a drag handle, an on/off switch and language
    chips (ordbokene `nb`, lexin `nb`, dictcc_api `en` `de`, kaikki `en`,
    google `nb` `en` `de`);
  - untick dict.cc `de`: the dict.cc box shows no German, and a dict.cc
    sense then taken (by Use or by Prefill) has no `de`.
- **SM-C14.** Set grouping to PoS: the sheet shows one box per PoS·gender
  with `verb` first, each row with a provider mark. Switch it back to
  Provider from the sheet header: one box per provider again, and Settings
  reads Provider.
- **SM-C15.** Phone layout (≈390 px):
  - tapping a sheet row opens an action sheet with Add as new and Merge into
    ①②;
  - each sense's ⋯ menu offers move up/down, split a language out and
    delete;
  - no drag is required to do any of them.
- **SM-C16.** Run Prefill again (not Force) on the note: the senses are
  unchanged. Force Prefill: the senses are replaced by the base provider's
  leading group under the caps.
- **SM-C17.** No request to `/api/enrich/examples` is sent anywhere in the
  app, and Settings has no "Sentences per provider" / "Providers to ask"
  examples controls.

## Item D — IPA, audio, links (locked 2026-12-10)

Mockup `mockups/stabbur-sound.html` v2 is the visual reference (1-1).

- **SM-D01.** On a word note `tanken` agreed as `tanke`/substantiv, open the
  IPA sheet:
  - one sub-header per enabled dialect in the configured order;
  - every transcription is shown without slashes;
  - every row with a `pos` shows a PoS badge, highlighted for `substantiv`.
- **SM-D02.** Use a candidate while the field already holds a different
  transcription: the field holds only the used candidate's text.
- **SM-D03.** Switch `north` off in Settings → IPA and reopen the sheet: no
  north group, and the `/api/enrich/ipa` request(s) carry no north result
  into the sheet.
- **SM-D04.** On a word note `ta opp` (verb), Prefill fills IPA with the
  first non-partial candidate of the first enabled dialect, and the field
  shows `¹`/`²` marks, never `'` or `"`.
- **SM-D05.** On a word note `rett` (adjektiv) with forvo and filmot enabled,
  open the audio sheet:
  - the first box is Links (forvo, filmot), then the Unassigned group, then
    the dialect groups in the configured order;
  - each Links row opens a new tab.
- **SM-D06.** In that sheet:
  - every recording row with a `pos` shows a PoS badge, and rows whose list
    contains `adjektiv` are highlighted;
  - a superset such as `rett og slett` is drawn as a longer phrase and is
    visibly different from exact rows.
- **SM-D07.** When the audio sheet opens, the network panel shows exactly one
  audio-bytes fetch: the Prefill pick's. Pressing ▶ on another exact row
  makes one fetch for that row only. Pressing ▶ on a superset row first makes
  an `/api/enrich/tts` request whose query is that row's transcript, then one
  bytes fetch, then it plays.
- **SM-D08.** With default settings, Prefill on `rett` attaches a recording
  from the first enabled dialect that has an exact recording (e.g. an east
  pygmalion take). It is never the Unassigned dict.cc row and never a
  superset, even though the Unassigned row is drawn higher.
- **SM-D09.** Move Unassigned to the top of the audio dialect list, then
  Force-Prefill: the attached recording is now the Unassigned dict.cc exact
  `rett` recording.
- **SM-D10.** Turn Unassigned off: the Unassigned group disappears from the
  sheet. Turn forvo off: the Links box shows only filmot. Turn both link
  providers off: there is no Links box.
- **SM-D11.** Settings → IPA and Settings → Audio each have their own dialect
  list. Reordering one leaves the other unchanged after a reload.
- **SM-D12.** No `/api/enrich/tts` request names `forvo` or `filmot` as a
  provider. Links come from one `/api/enrich/links` request.

## Item E — machine translations (locked 2026-12-10)

- **SM-E01.** Settings → Translations: each target language's provider list
  offers exactly the machine providers smia's catalogue lists for
  `/translations` (google, bing, plus deepl when configured), each
  drag-ordered with on/off. Neither dict.cc nor lexin appears.
- **SM-E02.** On an expression note `i det hele tatt` with target languages
  en and de, Prefill adds one `en` and one `de` row, from the first enabled
  provider that answers. The `/api/enrich/translations` request bodies carry
  `query: "i det hele tatt"` and no `pos`.
- **SM-E03.** Move bing above google for `en`, then Force-Prefill: the `en`
  row now comes from bing. After a reload, the order is still bing first.
- **SM-E04.** On a word note, no Translations field and no
  `/api/enrich/translations` request appear.

## Item F — expressions (locked 2026-12-10)

Mockup `mockups/stabbur-expressions.html` v2 is the visual reference, to be
implemented **1-1**. Setup: a word note `ta` (verb), all expressions
providers on, grouping Provider.

- **SM-F01.** The note header shows a **Related** pill with a number.
  Opening it shows a side drawer on desktop and a bottom sheet at ≈390 px,
  and the editor behind is unchanged. No Expressions tab or field exists
  anywhere.
- **SM-F02.** The drawer lists the expressions grouped by provider. Each row
  shows the expression, a PoS badge when smia gave one (e.g. `ta opp` →
  verb), the first definition muted, and **+**.
- **SM-F03.** Create a note `å ta igjen` first. In the drawer, `ta igjen`'s
  row shows ✓ instead of +, and clicking ✓ opens the `å ta igjen` note.
- **SM-F04.** Switch grouping to **Expression**:
  - an expression returned by two providers (e.g. kaikki `ta feil` and
    dict.cc `å ta feil`) is one row with two provider marks;
  - switching back gives one row per provider.
  - Set the default to Expression in Settings → Expressions and reload: the
    drawer opens grouped by Expression.
- **SM-F05.** Click + on the merged `ta feil` row. The popup holds:
  - the senses of both providers, in provider order;
  - every sense unfolded with all its examples;
  - the first available PoS;
  - an audio row if either provider had `audio: true`.
- **SM-F06.** Click + on `ta opp`, where smia gave no PoS for this candidate
  or any other: the PoS picker is visible, lists 13 values plus empty, and
  is settable.
- **SM-F07.** While the popup is open, the network panel shows **no**
  `/api/enrich/ipa`, `inflections`, `translations` or `definitions`
  request. For a candidate without `audio: true` there is no audio section
  and no `/api/enrich/tts` request. For one with it, there is one `tts`
  request for that expression, and ▶ plays.
- **SM-F08.** In the popup, edit the text, remove an example, change the
  type, change the PoS, and toggle No audio. After each action:
  - the popup does not close, flash or reset;
  - earlier edits are still there;
  - the scroll position is unchanged;
  - no new network request is made.
- **SM-F09.** Desktop: with the popup open, click ⤵ on another row. Its
  senses are appended to the popup and a toast with Undo shows. Undo
  restores the popup exactly. Dragging a row onto the popup does the same.
- **SM-F10.** Phone: the popup's "+ from…" opens a picker of the other
  expressions. Choosing one appends its senses, with Undo.
- **SM-F11.** Labels on a candidate's senses appear faintly in the popup, but
  are absent from the created note (UI and `GET`).
- **SM-F12.** Click Create with type `word`:
  - a new **draft** word note exists with the popup's text, PoS and senses
    (examples inside them);
  - the `ta` note is unchanged;
  - a "Created · Open" toast shows, and the row now shows ✓.
  - Opening the new note and pressing Prefill shows the inflection gate.
- **SM-F13.** Typing, in the popup, the text of an existing note shows the
  identical-note banner inside the popup.
