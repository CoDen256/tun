## Context

Three independent fixes to the note editor, settled with the operator in the
`refurbishing-fixes` batch design session (2026-12-20). The accepted mockups
are in `mockups/`; where this document and a mockup disagree, the mockup is
the reference for look and the document for behaviour.

Current state, verified in the code during the session:

- `openGate` (`ui/ui.js`) queries `/inflections` once, with `E.f.text` as
  written, and `prefill()` returns early with `toast('Continue first')` while
  the gate is open. The note's text lives in `#f_text`, in the editor's header
  band, which the gate does not cover — so the text is already editable while
  the gate is open; only the re-ask is missing.
- `pullOneItem` resolves both drawer pull kinds (`rl`, a sense line; `rex`, an
  example under one) to a flat `{nb, en?, de?}`, and `placeExample` puts it in
  a sense, a new sense or the tray. The `rl` path builds
  `` `${expr} (${def.nb.join('; ')})` `` when the line has no en/de pills.
- A ready note's Draft button is rendered disabled (`ui.js:2131`) with the
  D176 tooltip. **`POST /api/notes/<id>/move` already performs exactly the
  transaction "Back to draft" needs** — a new draft carrying the ready note's
  current content (its stored row with the open form's unsaved edits on top),
  the ready note replaced from a picked same-type draft, that draft deleted,
  all in one `session_scope`. Its only objection to being used as-is is an
  explicit guard rejecting a `type` equal to the note's own.

## Goals / Non-Goals

**Goals:**

- Let the operator correct a note's text and re-ask smia without leaving the
  gate or agreeing to a headword they do not want.
- Make a pull from the Related-expressions drawer produce the senses model's
  own shape — pills per language, a complement — instead of a string.
- Give "this ready note's content needs rework" a single verb that cannot be
  left half-done, without weakening D176.

**Non-Goals:**

- Un-readying a note. D176 is not amended, narrowed or reinterpreted.
- Any automatic re-ask of the gate. The operator chose an explicit control
  over a debounce precisely so a list cannot move under a row being picked.
- The phone layout. All three items are specified for desktop; the phone
  follows the existing per-viewport conventions and is the builder's call.
- Changing what Mjølnir pulls, the `draft`/`ready` domain, or anything on the
  device plane.

## Decisions

### D1 — The gate re-run is an explicit control, not a debounce

A re-run button in the gate footer, between `Edit` and the countdown/`Continue`
cluster. It re-runs the same work `openGate` does — `/inflections` across the
enabled providers, plus every kind configured to Stage 1 — with
`E.f.text.trim()` read at press time.

*Alternatives considered.* Re-asking automatically when the text settles was
offered and rejected by the operator: the gate's list is a pick surface, and a
list that re-orders itself while a row is being aimed at is worse than a
stale one. A combined auto-plus-force was likewise rejected as two mechanisms
where one suffices.

*Consequences.* The gate must be able to say its list is older than the text,
or an explicit control is a trap — the operator would have to remember. The
smia box header carries the query it answered, marked when
`E.f.text.trim() !== E.gate.query`.

### D2 — Re-running stops the countdown, and does not re-enter through `prefill()`

The automatic-continue countdown already stops on `Use` and on `Edit`
(`note-triage`: "SHALL stop when the operator Uses another row or presses
Edit"). A re-run is a stronger signal than either — the operator is still
deciding what the note even says — so it stops the countdown too, and the
countdown does not restart.

`prefill()`'s `toast('Continue first')` guard stays exactly as it is. The
re-run is its own path into the gate's lookup, not a relaxation of that guard:
`Prefill` while the gate is open must still be refused, or the gate's two-phase
contract (`note-triage`) has a second entrance.

### D3 — The destination decides the pull's shape; one drawer sense binds to one sense

A pull carries the drawer sense's `def` (pills per language) and a complement.
Where it lands decides what happens to them:

| destination | result |
|---|---|
| gap | a new sense: the pills, the complement, and the pulled example inside it |
| existing sense | pills union into that sense's matching language lines; the example is appended; the target's own complement is **not** touched |
| Unsorted tray | the example alone, no sense data — unchanged |

*The complement asymmetry is deliberate.* On a new sense, the complement
describes that sense and nothing else, so `seg` belongs on it. Merging into an
existing sense would make `seg` apply to every meaning already in that sense,
most of which do not take it. The target keeps its own, empty or not.

*The binding.* A drawer sense that has already made a sense on the note is
recorded (`drawer-sense key → sense id`); every later pull from it routes into
that sense, including a drag aimed at a gap, and the Use menu says so rather
than silently redirecting. Without this, pulling a drawer sense's two examples
one at a time produces two senses carrying identical pills — the exact
duplicate-sense mess the senses editor's merge gestures exist to clean up.
The binding is editor state only; nothing about it is stored on the note.

*The complement source.* The expression's words minus the note's headword's
words (`samle seg` − `å samle` → `seg`; the `å` is ignored). When that leftover
is non-empty it beats the drawer sense's own complement, because it is the
form **this note** takes; when it is empty, the drawer sense's complement is
used as-is.

### D4 — The parenthesised form is deleted, not retained as a fallback

`pullOneItem`'s `` `${nb} (${def.nb.join('; ')})` `` branch goes away
completely. There is no input for which the new pull writes parentheses. This
is a behaviour removal, specified as such, so a later reader does not restore
it as a "Norwegian-only" special case — it was never about Norwegian-only
lines, it was about having nowhere structured to put a definition.

### D5 — Back to draft is a replace plus a spill, in one transaction

The operation, stated as the data movement:

1. The ready note `R` keeps its id, its `ready` status and its slot.
2. A new draft `N` is created, carrying `R`'s content as it stands before the
   swap — every field a duplicate would copy, including `audio_blob` (blobs are
   content-addressed; sharing one is already normal).
3. `R`'s content is overwritten from the picked note `P` (same type).
4. `P`'s row is deleted, as a replace deletes the draft it replaced today.
5. The editor opens `N`.

This is D176's replace with one addition — step 2 — and so needs no new rule
about ready notes. `R` is never `draft` at any point, including inside the
transaction.

*This transaction already exists.* It is `POST /api/notes/<id>/move`, the
ready-note type change ("Changing a ready note's type moves its content",
D176/NA6), with the type left alone. Steps 1–5 above are that route's
behaviour verbatim. The only thing standing in the way is its guard
`if new_type == ready.type: 400 "already a <type> note"`, which exists to
refuse a no-op type change — and a same-type call is no longer a no-op once
this action exists.

So the server change is: **`type` becomes optional on `/move`, and a `type`
equal to the note's own is accepted**, performing the same transaction with no
type change. No new endpoint, no new mode flag, no schema change, and
`_replacement_draft_error`, `_validate_form_values` and the source-lang guard
all keep applying unchanged. "Back to draft" and "change a ready note's type"
are then visibly one operation with one optional argument, which is what they
always were.

*Why not compose it on the client.* Create-then-replace is two calls, and the
window between them is exactly the state the operator is trying to escape: a
stray duplicate next to an unchanged ready note. That window is the whole
reason `/move` was made atomic in the first place.

*Alternatives considered.* Enabling the Draft button outright (amending D176)
was offered and rejected — it orphans whatever Mjølnir already minted. A
faster `Duplicate`-and-open, leaving the replace for later, was also offered
and rejected: it is the current ritual with one step shaved off, and still
leaves the ready note holding content the operator has decided is wrong.

### D6 — The confirmation states both halves before it commits

The swap is irreversible from the UI and touches a note that may be a card on
the phone, so the Replace picker's confirm step names, separately and in plain
language, what the ready slot holds afterwards and what the new draft carries.
The disabled Draft button and its D176 tooltip stay — this action lives in the
note's `⋯` menu, not in the status control, because it is a structural move,
not a status change.

## Risks / Trade-offs

- **The operator presses re-run, gets a worse list, and has lost the old one.**
  → The `note` box (the note's stored headword, shown as the Used row) is never
  replaced by a re-run, so the note's own agreed reading always survives. The
  smia box is a lookup result and is cheap to ask for again.

- **A re-run against an unchanged text wastes a round trip.** → Accepted. The
  control is always enabled; the operator may legitimately want to re-ask after
  a provider was toggled in Settings. Enabling it only when the text differs
  would make "re-ask after changing providers" impossible.

- **Pills union across languages that mean different things** — merging a
  drawer sense into an existing sense can produce a sense whose nb pills no
  longer share one meaning. → Accepted, and chosen by the operator: the
  destination is their judgement, the merge is theirs to make, and
  `toastUndo` plus the senses editor's split gestures already exist for when
  it was wrong.

- **The binding is editor state, so closing and reopening the note forgets it**
  and a later pull from the same drawer sense can make a second sense. →
  Accepted. The alternative is storing provenance on the note, which `D43`/`D74`
  have refused for every other suggestion source and which the senses model
  deliberately does not carry (`SM16`: no provider tag on a sense).

- **The spill creates a draft the operator then abandons**, leaving a note that
  looks like the duplicate the old ritual produced. → It is a draft; deleting a
  draft is a hard delete and always allowed. This is strictly better than
  today, where abandoning mid-ritual leaves the ready note wrong as well.

- **Relaxing `/move`'s same-type guard could let a no-op type change through
  unnoticed.** → The guard is not deleted, it is relabelled: `/move` is the
  "a ready note's content leaves and something replaces it" operation, and the
  type is the optional part. Its other guards — live-and-ready only, a valid
  same-type replacement draft, an unchanged `source_lang` — are the ones doing
  the protecting, and all stay.

## Migration Plan

None. No schema change, no migration, no one-time data fix. The gate and the
drawer are client-side; the merge flag is additive and defaults off.

Rollback is a revert: nothing written by this change is in a shape the previous
code cannot read.
