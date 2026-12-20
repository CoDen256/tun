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
- A take is resolved at commit, not at gesture start: `sPerform` calls
  `sugById(d.a)` and `xPerformPull` calls `pullOneItem` only after the
  destination is chosen, against positional ids that `fetchKind` reassigns on
  every provider answer. Six failure paths return silently (D7 below).
- Nothing removes an empty sense. `_clean_senses` deliberately accepts an
  empty `definition` (SM10's migrated examples-only senses) and has no rule
  about a sense that is empty of everything.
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
- Make a take apply what the operator was looking at when they started it,
  and make every abandoned gesture say so.
- Stop empty senses accumulating, without the editor eating a row mid-edit.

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

### D7 — A take resolves when the gesture starts, not when it commits

The reported symptom — "from time to time it just doesn't add anything", for
both suggestion examples and expressions — is one defect with two surfaces,
and it is not random.

*The mechanism.* Candidate ids are positional: `` `${p}-${ci}-${si}` `` for
definitions (`ui.js:1032`), `` `${p}-${i}` `` for expressions (`ui.js:1056`).
`fetchKind` replaces a provider's whole slot on every answer
(`st.P[p] = { ...res, loading: false, query: q }`), so each answer reassigns
every id in that list. A take, though, resolves **at commit**: `sPerform`
calls `sugById(d.a)` after the destination is picked, and `xPerformPull`
calls `pullOneItem` → `xUnion(rowKey)` the same way. Any lookup that lands in
the window between opening the destination menu and clicking a sense
invalidates the key the menu is holding.

The window is wide and routinely open: the gate's Continue starts Stage 2,
which re-asks **both** definitions and expressions with the agreed headword;
a per-provider re-run does it; `swapVariant` re-asks every headword-keyed
kind; a slow provider simply finishes late. More enabled providers, wider
window — which is what makes it feel intermittent rather than structural.

*Why it is silent.* All six failure paths are
`{ E.sx.undo.pop(); return; }` — `ui.js:1615, 1629, 1637, 1652, 1664, 3165`.
They drop the undo snapshot and return with no toast, no log and no visible
change. The operator's "it does nothing" is literally what the code does.

*The worse case this also closes.* When the refreshed list has a different
length, a stale positional id can resolve to a **different** candidate. Today
that take succeeds and quietly writes the wrong content — a failure the
operator would have no way to attribute.

**The fix.** Resolve the payload when the gesture *begins* and carry it:

- opening a destination menu (`s-exuse`, `x-pull`, the sense `⋯` menus) and
  starting a drag (`dragstart`) resolve the candidate **once**, and store the
  resolved `{def, complement, examples}` / `{nb, en?, de?}` alongside the key;
- the commit applies that held payload and never re-resolves;
- the key is kept only for the `Used ②` marking, which is allowed to go stale
  — a mark pointing at a candidate that no longer exists is cosmetic.

*Alternatives considered.* Content-addressed candidate ids (hash the
candidate instead of its position) would also survive a refresh, but they fix
only the lookup, not the window — a candidate genuinely gone from the new
answer still cannot be resolved, and the gesture still has to fail. Holding
the payload makes the question moot. Freezing lookups while a menu is open was
rejected outright: it makes correctness depend on suppressing work the
operator asked for.

**And no bail-out may be silent.** Every remaining
`E.sx.undo.pop(); return;` gets a message naming what was abandoned. This is
not polish: a silent no-op is indistinguishable from a click that missed, so
the class of defect cannot be reported accurately, which is why this one
survived as "sometimes". A wrong toast is a bug report; no toast is a shrug.

### D8 — An empty sense is removed live, except the one being edited

A sense is **empty** when no language line holds a pill — a blank or
whitespace-only pill counting as none — **and** it has no examples. A
complement and a provider tag do not keep it alive: a complement with no
meaning behind it says nothing. A sense with examples and an empty
`definition` is **kept**, which is both the operator's call and the shape
`notes-schema` SM10 describes for migrated notes; `_clean_senses`'s comment
explaining why an empty definition is accepted stays true.

*Live, with one exception.* The row disappears as soon as it becomes empty —
except while it is the sense the operator is working in. "Working in" means
the sense is open and holds the active pill editor or the caret
(`E.sx.edit.c === sense._id`, or focus inside that row). Removal for that row
is deferred until focus leaves it. Without the exception the editor eats
in-progress work: deleting a pill and adding its replacement are two separate
gestures in this editor, so retyping `samles` as `samles seg` passes through
an empty row every time.

The operator chose live over on-save with the trade-off stated, and then chose
the guard. Both are recorded because the first is the surprising one.

*Server-side too, silently.* The same rule goes into `_clean_senses`, which
every write path already passes through — save, merge, replace, move, import,
and the API. That closes the paths the editor never sees and cleans stored
notes as they are rewritten. **The save toast is not changed** (operator,
explicitly): the removal is not news, and with live removal in the editor the
server's count is normally zero anyway.

*Undo.* Live removal participates in the senses editor's existing undo
(`sSnap`/`toastUndo`) like any other mutation, so a row removed by this rule
comes back with the gesture that emptied it.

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

- **A held payload can be stale in a different way**: the operator opens a
  menu, a refresh brings a *better* answer, and the commit still applies the
  one they were looking at. → Correct, and the point. The gesture commits what
  the operator saw when they started it; anything else is the UI changing its
  mind mid-click.

- **Live removal fights an editing idiom somewhere not yet found.** The guard
  covers the known one (delete-then-retype a pill). Another could exist — a
  drag that empties a sense on pickup, say. → The rule participates in the
  editor's undo, so the cost of being wrong is one `Undo`, and `acceptance.md`
  tests the drag case explicitly.

- **Dropping empty senses server-side rewrites stored notes on an unrelated
  save.** → Intended, and the removal is of rows that carry nothing. The
  examples-only shape the migration created is explicitly kept, so no migrated
  content is at risk.

## Migration Plan

None. No schema change, no migration, no one-time data fix — stored notes
holding an empty sense are cleaned the next time they are written, not swept
in advance. The gate and the
drawer are client-side; the merge flag is additive and defaults off.

Rollback is a revert: nothing written by this change is in a shape the previous
code cannot read.
