# Design

Decisions taken with the operator in the `/tun-design` session of
2026-12-15 (batch `stabbur-ui-review`, package `additional features`). Each
section is one locked item.

## NA1: the date range can be typed into

> stabbur ui list can't pick date in updated/created from-to, when pressed on
> mm/dd to write it closes

The From/To fields are native `<input type="date">` inside the Created/Updated
filter popover (`note-list-filters` NL2), shared by the notes list (ctx `n`)
and the queue editor's filter sheet (ctx `q`). Today a `change` on them
re-renders the popover, and a click on a segment closes it. The root cause
is the builder's to find. The design fixes only the end state:

1. Clicking any segment (`mm`, `dd`, `yyyy`) of either field leaves the
   popover open with the caret in that segment.
2. A date can be typed segment by segment. The list re-filters once the
   date is complete. Focus stays in the field that was typed into, and the
   popover stays open.
3. Picking from the browser's calendar control applies the date and leaves
   the popover open.
4. The popover still closes on an outside click or Esc, as today.
5. No new UI. The look is unchanged.

## NA2: one-time normalization of stored notes

> smia stops emitting `{m}`/`{f}`/`{n}` gender marks (its DA5). Notes already
> stored on the live system may still hold them in sense definitions
> (`Typ {m}`) … This has to be removed {}
>
> and also normalize all ipas retrospectively (since we have a standard now)

### Decisions

1. **What is cleaned.**
   - Every value in every note's `senses[].definition[lang]` list, in all
     languages: every `{…}` group is removed along with the space before
     it, exactly as smia's `_no_braces` does (DA5). A bracket made only of
     German case markers and connectors is removed, exactly as smia's AF1
     rule does. The operator added the case labels to scope (2026-12-15).
     Brackets with any other word are kept. Examples:
     `Typ {m}` → `Typ`; `Kerl {m}, Typ {m}` → `Kerl, Typ`;
     `sich [Akk.] verabschieden` → `sich verabschieden`.
   - Within one language list, pills that become equal by D173's pill
     comparison collapse to the first. A pill that becomes empty is dropped.
   - Every note's `transcription` is replaced by smia's
     `/ipa/normalize` answer (so D174's `¹` on monosyllables applies).
2. **Mechanism: an operator-run command, not an Alembic migration.** The IPA
   rule lives only in smia (D151), and stabbur serves before it migrates
   (D157), so a boot-time migration cannot depend on smia being up. The
   brace and case-label rule is a one-time cleanup, so it is copied into the
   command once and frozen there, citing DA5/AF1.
3. **Modes.** `--dry-run` writes nothing and prints, per affected note, its id,
   headword or text, and each changed field as before → after, then totals
   (notes, pills, transcriptions). `--apply` writes one transaction per note
   and bumps `updated_at`, so Mjølnir's changed-since pull sees the note.
   The command is **idempotent**: a second `--apply` changes nothing. If smia
   is unreachable, the IPA part fails loudly and the definition part still
   runs.
4. **Order on deploy** (`OPERATOR-CHECKLIST.md`): deploy smia with QF3 →
   purge smia's `/ipa` cache → `normalize-stored --dry-run` on live → the
   operator reads the diff → `--apply`. The live data was not surveyed at
   design time (the dev database held no marks on 2026-12-14). The dry run
   is the survey.
5. Hidden values (D172: a type change hides, never deletes) are cleaned too.
   The command reads the stored columns, not what the current type shows.

## NA3: a saved transcription is normalized

1. On save, when the transcription changed, stabbur sends it to
   `/ipa/normalize` and stores the answer. The editor shows the stored value
   after save. Pasting `/ˈkɑːlv/` and saving shows `¹kɑːlv`.
2. If smia does not answer within the client's normal timeout, the value is
   saved as typed and the save succeeds. No error toast. The next
   `normalize-stored --apply` catches it.
3. Values picked from smia's IPA sheet are already normalized, and
   normalizing them again changes nothing.

## NA4: a superset recording resolves to its own speaker

> stabbur resolves a superset `/tts` candidate (`audio: true`, no `sha256`) by
> asking `/tts` for its transcript and taking the first hit … Two speakers
> recording the same phrase therefore both play the first speaker's audio.

Observed at HEAD: `audLoad` (`ui.js` ~2297) takes the transcript match or
else `cs[0]`, and `audKey` is `sup:<provider>:<transcript>`, so two speakers
also share one cache entry.

### Decisions

1. A superset row's identity is provider + transcript + speaker. The
   speaker is `voice` where the provider gives one (dict.cc), and otherwise
   `dialect` + `place` (pygmalion). Rows of different speakers never share
   a cache entry.
2. Resolution picks the candidate with the same transcript (compared as
   today) **and** the same speaker.
3. There is no fallback to another speaker or to the first hit. If no
   candidate matches, the row fails with the existing "Could not load that
   recording" toast.
4. Every superset resolution path follows this: the Audio sheet's ▶ and
   Use, and the attach path (~3802).
5. No UI change.

## NA5: alternative spellings (D175)

> smia should support alternative written form, vedlegge/legge ved, lyve ljuge
> lyge juge, and stabbur should support alternative spellings of the same word
> (skåre, score, lyve, lyge). … only stabbur should have option to use
> different spelling/headword of smia as a second option

Accepted mockup: `mockups/spelling-variants.html` (version 2). The operator
rejected version 1, which had variants as pills: "the alternative spelling has
its own inflections, so this should be as optional additional field just below
the standard one".

### Data model

```jsonc
{
  "headword": "å lyve", "pos": "verb",
  "inflections": { "infinitiv": "å lyve", "presens": "lyver", "preteritum": "løy", "perfektum": "har løyet" },
  "variants": [
    { "headword": "å lyge",
      "inflections": { "infinitiv": "å lyge", "presens": "lyger", "preteritum": "løy", "perfektum": "har løyet" } }
  ]
}
```

1. **Storage.** `variants` is a JSONB column on `notes`, a list of
   `{headword, inflections}`, defaulting to `[]`. `inflections` has exactly
   the main field's flat, Norwegian-shaped form (a noun variant's article
   lives in its own `inflections.article`). There is no new table. The
   migration adds the column empty, and its downgrade drops it.
2. **Word notes only.** `variants` joins `NOTE_TYPE_FIELDS["word"]` and the UI
   `TYPE_FIELDS`. A type change hides it and never deletes it (D172).
3. **Shared, note-level fields.** Part of speech, senses, unsorted examples,
   transcription and audio belong to the note and describe the **primary**
   spelling (operator, 2026-12-15). A variant is only a headword and a
   paradigm.
4. **The headword is stored as smia writes it** (`å` on verbs), for variants
   too.
5. **Read API.** `GET /api/notes` serves `variants` on word notes (`[]` when
   there are none). How Mjølnir shows them belongs to the batch's
   `adjustment to new api` package. Until then the builder ignores the field.

### Editor (per the mockup)

6. Under the main Paradigm, a quiet row reads `+ Alternative spelling`,
   followed by dashed chips of smia's `variants` (QF4) not already used as the
   headword or a variant. Tapping a chip adds a block filled with
   `å <chip>` for verbs (the headword's own prefix shape) and runs that
   block's ✨. On desktop the row is visible while no variant exists and
   smia offered chips. Otherwise it appears on hover. On the phone it is
   always visible.
7. A block is labelled **Alternative spelling**. It has a headword input,
   its own ✨ (`/inflections` for that spelling, filling its paradigm), and
   its own paradigm grid with the main one's slots. It is indented with a
   thin left rule. Hover reveals **Make primary** and ×.
8. **Make primary** exchanges `headword` + `inflections` between the main
   field and that block, and nothing else. The headword-keyed sheets (IPA,
   Audio, Definitions, Expressions) then query by the new headword, so their
   ✨ counts refresh. IPA and audio are not cleared.
9. × removes the block. It is an ordinary edit that the editor's existing
   undo covers.
10. Chips come from whatever smia answered for the note: ordbokene
    `/definitions` (prefill or the Senses sheet) and Ordbank `/inflections`
    if QF4.3 adds it. No extra lookup is made only for chips.

### Search and similarity

11. Notes-list search matches a variant's headword and paradigm forms like
    the main ones. A row found only through a variant shows that variant
    muted beside the headword (mockup frame "Search").
12. Similar notes: a note whose headword or variant equals another note's
    headword or variant (compared as the existing headword match does) is
    related, with the reason **spelling variant**. Duplicate detection
    ("identical notes") is unchanged, so a variant never makes two notes
    identical.

## NA6: a ready note is never deleted, only replaced (D176)

> [idea] let me merge from any note even not similar in stabbur + option to
> migrate note to different type, which automatically requires a new note
> being merged to its stead to replace its slot.

Accepted mockup: `mockups/merge-any-and-type-move.html` (version 2, A1-A4,
B1-B8, C1-C7). The operator's rule, given while reviewing it (2026-12-15):

> never delete the ready note. if both notes are ready, the merge should merge
> into one and the second should be replaced by the other note (as if i
> deleted it, don't use "refill" use "replace", also replacing is only by other
> drafts) if note A is ready and note B is draft, i can Merge B into A (no
> replace of B), Merge A into B (replacing A, since its ready). IF both are
> drafts i can only merge them without replacing, deleting the one that does
> not survive.

### Decisions

1. **One verb: replace.** A ready note leaves only by being *replaced*. Its
   content is overwritten from a same-type **draft**, it keeps its id,
   display number, type and `ready` status, and the draft is deleted. This
   is the existing refill mechanic, renamed in the UI, the specs, toasts and
   button labels. The commit reads e.g.
   "Merge N fields into 'hus' · replace 'huset' with 'å vaske'".
2. **The merge matrix** (unchanged in substance):

   | A | B | merge | the one that does not survive |
   |---|---|---|---|
   | ready | ready | either way | replaced by a picked draft |
   | ready | draft | B into A | B deleted |
   | ready | draft | A into B | A replaced by another picked draft |
   | draft | draft | either way | deleted |

   On A4's "This note into '…'", when the open note is ready, the replace
   step for the open note is shown (operator, 2026-12-15).
3. **Merge with any note.** The Similar notes sheet ends with a quiet
   🔍 **Merge with…** row. It opens a search over all notes (rows like the
   notes list: text, status dot, type · pos), and a pick opens the existing
   merge sheet for that pair. The desktop inline similar line gets no extra
   entry.
4. **A ready note's type change is a move.** Picking another type on a ready
   note opens **Move to <type>**: ① the new <type> draft (one summary row),
   ② replace '<note>' with the same-type draft picker. Commit → confirm →
   one transaction: a new **draft** of the new type gets the current content
   (unsaved edits included), the ready note is replaced, and the picked
   draft is deleted. The new draft opens, and a toast names the type and the
   replacement. No same-type draft means an empty state and the move cannot
   run. Draft notes switch type in place as today.
5. **Delete on a ready note = Replace.** The tray's Delete note on a ready
   note opens the **Replace** sheet (C2-C5). There is no "delete anyway".
   The operator chose "Replace only". Draft delete is unchanged (C7).
6. **Server.** `DELETE /api/notes/<id>` on a ready note is rejected (4xx)
   and changes nothing. No new tombstone is created by any path. Existing
   tombstones are left as they are and still served as today. The replace
   and move operations are server-side, atomic, and enforce "same type,
   draft only" like the merge replace step.
