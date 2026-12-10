# Design — stabbur-senses-model

Decisions are numbered **SM*n*** and grouped by the package item that locked
them. UI and big technical direction only. Code structure is the builder's.

## Item A — note model and fields per type (locked 2026-12-10)

**SM1. Senses mirror smia's sense item, one-to-one.** A note's `senses` is an
ordered list of `{definition: {nb?, en?, de?}, labels: [string],
complement?, examples: [{nb, en?, de?}], provider?}`.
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
`å` on verbs. Existing values are renamed, not rewritten.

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

### Carried over from the superseded changes

Nothing yet. Each later item states what it carries over.
