# Design — senses-editor-rehaul

Decisions are numbered **SR*n***. UI and big technical direction only; code
structure is the builder's. The mockup is `mockups/stabbur-senses-rehaul.html`,
accepted by the operator 2026-12-14. Build it 1-1, except where a decision
below says otherwise.

Manifest items, numbered in package order:
1 expressions as examples · 2 drawer shows examples · 3 senses added despite
existing · 4 drag examples alone · 5 drag examples out of expressions ·
6 expressions default type · 7 rehaul editing · 8 translations as pills ·
9 removing examples · 10 `a duck` = `duck` · 11/12 similar expressions ·
13 think it through (this document) · 21/22 query editing.
Items 14–20 belong to change 2 (`editor-panel-nav`) and the note-list item to
change 3 (`note-list-filters`).

## The model

**SR1. A definition language is a list of pills** (items 8, 10).
- A sense is `{definition: {nb?: [str], en?: [str], de?: [str]}, complement?,
  examples: [{nb, en?, de?}], provider?}`. This replaces SM1's one string per
  language.
- A pill is one synonym or one explanation, never joined.
- **Pill equality:** trimmed, case-insensitive, ignoring one leading `a`,
  `an`, `the`, `to`, `der`, `die`, `das`, `ein`, `eine`. `a duck` = `duck`.
  Wherever pills are combined (merge, Prefill fold, drag), an equal pill is
  not added twice.
- A language whose last pill is removed disappears from the sense.
- Examples keep their shape. There is no nesting (operator, 2026-12-14).

**SR2. Migration** (once, in place):
- Every stored `definition[lang]` string is split on ` / ` (space, slash,
  space). Each part is trimmed, and empty parts and equal pills (SR1) are
  dropped.
- `,`, `;` and a bare `/` are NOT split (`jdn./etw.` survives).
- `downgrade` joins with ` / ` again.
- Applies to `senses` on every note, whatever its type (hidden values
  included, SM7).

**SR2a. Read API.** `GET /api/notes` returns `definition[lang]` as an array
of strings. No compatibility projection. The builder break of D172 continues,
and card building stays suspended until the builder package. ADR D173.

## Editor (items 7, 8, 9) — mockup Meaning zone

**SR3. Pills.**
- An open sense shows each language line as pills; a closed sense shows its
  first line's pills as quiet chips plus the faint language letters and the
  example count.
- **Desktop:**
  - Click a pill to edit it inline: Enter saves, Esc cancels, `,` saves and
    starts the next pill, and emptying a pill deletes it.
  - `+` at the line's end adds a pill; × on hover deletes.
  - Drag a pill: onto another sense's same-language line or onto a sense
    (it joins that language), or into a gap (it becomes a new sense).
- **Phone:** tap a pill for an action sheet: Edit · Move to ①②…/New sense ·
  Delete. There is no drag on phone (SM20 stands).
- `+ en`/`+ de`/`+ nb` adds a missing language. SM20's "drag a language line
  out to split" is superseded by pill drag.

**SR4. Delete directly, undo many.**
- × on an example (desktop) or Delete in its action sheet (phone) deletes it.
  The "move to new sense / Unsorted" detour for deletion is gone; moving
  stays available as its own action.
- Every delete shows a "Deleted · Undo" toast.
- An **undo ↶ / redo ↷** pair beside the Senses label covers every senses
  edit: pill and example edits, deletes, moves, merges, pulls and sense
  reorders. Each action is one step. The pair appears once there is history.
  Ctrl+Z and Ctrl+Shift+Z / Ctrl+Y work outside text fields.
- History lives for the open note only; saving does not clear it, and opening
  another note starts fresh. The depth limit is the builder's (≥ 50).

## Suggestions (items 2, 4)

**SR5. The Senses sheet shows examples.**
- Each suggested sense row shows its pills with its examples, muted,
  underneath. No count-only row.
- Each example can be taken alone:
  - desktop: drag it onto a sense or the Unsorted tray; or its small Use;
  - phone: its Use → ①②… / Unsorted.
- The row's Use keeps Add as new / Merge into ①②…. A taken example shows
  `Used ①` (or the tray icon), like a taken sense.

**SR7. Merge unions pills** (replaces SM21's ` / ` join): missing languages
are filled, existing languages gain only pills not already equal (SR1),
examples are appended unless an equal `nb` sentence is already there, the
complement rule of SM21 stands, and a toast offers Undo.

## Related drawer (items 1, 5, 6, 11, 12)

**SR6. Pull an expression into a sense** (operator: flat, stabbur-only,
2026-12-14). Each drawer row shows the expression, each of its sense lines,
and each sense line's examples. A **sense line** or an **example** can be
pulled into a sense or into Unsorted. On desktop you drag it, or press its
small Use; on phone, Use → ①②… / Unsorted.
- A pulled **example** lands as itself, `{nb, en?, de?}`.
- A pulled **sense line** becomes an example:
  - `nb` = the expression, plus ` ` + its complement if it has one;
  - when the line has only a Norwegian explanation, its pills joined with
    `; ` are appended in brackets: `i fyr og flamme (sterkt oppglødd)`,
    `i fyr og flamme (i full fyr; overtent)`;
  - `en`/`de` = the line's `en`/`de` definition pills joined with `, `.
    Example: `Har du fyr?` → `{nb:"Har du fyr?", en:"Have you got a light?",
    de:"Hast du ein Feuerzeug?"}`.
- A pulled item shows `Used ①`. Nothing about expressions is stored on the
  note (SM35 stands), and smia still keeps expressions separate (D171).

**SR9. A note created from the drawer defaults to type `expression`**,
whether or not the candidate has a PoS (replaces SM37's "word when a PoS is
known" and SM6's suggestion). The type picker can still switch it.

**SR10. Variant merge and adjacent order.**
- **Same expression → one row.** Two candidates are the same when their
  comparison forms match. To build a comparison form:
  - lower-case it; drop a leading `å` and final punctuation;
  - drop pronoun/object slot words: `man`, `en`, `noen`, `noe`, `ens`,
    `meg`, `deg`, `seg`, `sin`;
  - give each parenthesised group two variants, removed and unwrapped.
  Two candidates are the same if ANY of their variants match.
  On `falle`, that gives:
  - lexin `falle så lang man er` + dict.cc `å falle så lang en er` + kaikki
    `falle så lang en er` → one row;
  - `falle i god jord` + `å (ikke) falle i god jord` → one row;
  - `å falle i smak (hos noen)` + `å falle i smak hos en` +
    `å falle i ens smak` → one row;
  - `falle for` + `falle for noe` → one row.
  A merged row follows SM36: senses concatenated in provider order, tiny
  provider marks, and its text from the first provider in order.
- **Similar → adjacent.** In Expression grouping, rows are sorted by their
  comparison form with the note's headword words removed. `falle for`,
  `falle for fristelsen` and `falle noen i ryggen` then sit near their
  neighbours. Provider grouping keeps provider order inside each box.
- This applies to the drawer only. The ✓ existing-note match keeps SM35's
  rule.

## Prefill (item 3)

**SR8. Senses Prefill adds, folding duplicates** (replaces SM25's "leave a
note that already has senses alone unless Force").
- The base provider and caps are unchanged (SM25).
- Each incoming sense that shares at least one equal pill (SR1) with an
  existing sense merges into it (SR7). Every other incoming sense is
  appended.
- Running Prefill twice adds nothing the second time.
- Force keeps its meaning for other fields. For senses it behaves the same
  as a normal Prefill.

## Query editing (items 21, 22)

**SR11.** The Senses sheet and the Related drawer both get:
- the **shared query** field and **↻** in the header, visible in every
  grouping (Provider and PoS for Senses, Provider and Expression for
  Related);
- a **✎ query** button on each provider box header, exactly as the IPA and
  audio sheets have it (`note-editor` "Each provider row's query is
  independently editable and retriable"). It shows only in Provider
  grouping. An override still applies after switching to a merged grouping.
- Opening the drawer queries the headword as SM34 does. The Related count
  pill reflects the last query.

## Deferred to the builder (tier 2)

- Undo history depth (≥ 50) and whether opening a sheet is an undo step
  (it is not, in the mockup).
- How pills wrap on narrow screens.
- Pointer-event vs HTML5 drag mechanics.
