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
