# Design

## Context

See proposal.md for the why. Today stabbur has three "similar" signals
(`similarity.py`: spelling via `pg_trgm`, morphology via shared inflected
forms, semantics via shared translations), a merge endpoint where a survivor
absorbs drafts (`routes/notes.py`), and a merge sheet with field takes. The
invariant from `similar-notes-merge` design D3 — *a merge never deletes a
ready note* — is what made ready+ready merges impossible.

Mockup `mockups/stabbur-duplicates.html` is **normative for everything
visible** (as in `stabbur-editor-redesign` D2): implement it 1-1. Its mockup
chrome (the floating switcher, the phone frame) is not part of the product.

## Goals / Non-Goals

**Goals:** a strict identical signal; an unmissable but uncluttered editor
warning; one page listing all identical groups; a ready+ready merge that
keeps D3's invariant; a phone tab strip without an irrelevant Grammar tab.

**Non-Goals:**
- Dismissing a group as "not duplicates" — declined by the operator; no new
  table.
- Lemma equality as an identity signal — declined (only normalised text and
  form-of).
- Blocking Save / Mark ready while a duplicate exists — declined.
- Refilling from a draft of another type, or picking which of the draft's
  fields refill — declined (whole-note refill, same type).
- Any change to mjolnir, the device plane, or the read API's shape.

## Decisions

### D1 — "Identical" is its own signal, computed on demand
Normalised key = lowercase → strip leading `å ` → strip leading
`en|et|ei|den|det ` → strip trailing ` seg` → strip punctuation → collapse
whitespace. Identical = same `type`, same `source_lang`, not deleted, and
(keys equal, or one key equals a non-`article` inflection value of the
other, both directions). It is not a threshold on the trigram score: the
operator wants a short, high-confidence list, and the existing "similar"
panel already covers fuzzy matches. Lemma equality was offered and declined.

The editor asks for one note's identical set (like `find_similar`); the
Duplicates page asks for all groups at once, grouped as connected components
of the identical relation. Both are on-demand queries — no precomputed or
stored grouping (consistent with `similar-notes-merge` D2). Whether the key
lives in SQL (expression index) or Python is the builder's call; it must be
the same normalisation in both paths. For an unsaved new note the editor
sends the typed text/type/inflections rather than an id.

### D2 — Refill keeps D3's invariant instead of relaxing it
```
ready A  keeps, takes fields from ready B   (B's values read BEFORE refill)
ready B  ← whole content of draft C         (id, seq, type, status=ready kept)
draft C  hard-deleted                       (a draft: never pulled, D44)
```
No ready note is deleted or tombstoned, so D3's chain (absorbed note is
always a draft → never pulled → hard delete, no tombstone) still holds for
the only row that is deleted. B is an ordinary edit of a ready note:
`updated_at` bumps and the builder regenerates its content on the next pull
(D82) — the operator explicitly accepts that B's existing card progress now
belongs to C's content. B **stays ready** (operator decision): reverting it to
draft would hide it from ready-only reads and orphan its card.

**Same type only** keeps B's deck family and card shape stable on the
builder's side without stabbur needing to know about decks (D43): the
server rejects a type mismatch, the picker only lists same-type drafts.

**Provenance moves with the content**: B takes C's `origin`, `capture_id`,
`import_ref`. Otherwise deleting C would make its capture show up again as
unattached (`GET /api/captures?unattached=true`, D142) and the provenance
check constraints would describe content B no longer holds. This is the one
sanctioned exception to "origin is immutable once set" — the row's content
is being replaced wholesale, which is what origin describes.

The merge request gains one optional field — the refill draft id per
merged-away ready note. Server enforces: merged-away ready ⇒ refill present,
refill is `draft`, same type, not one of the merge's other participants.

### D3 — Group merge is sequential pairwise
Merge… on a Duplicates group picks a survivor, then merges the others in one
at a time (a "Merge away" picker in the sheet for 3+ groups), each through
the same merge sheet and endpoint. No new n-way endpoint.

### D4 — The banner is deliberately thin
The banner shows texts only ("Already exists: hus, huset +1"); everything
else is in the popover/sheet, per the operator ("everything visible only if
the popup is opened… not too polluted"). It sits above the identity band in
all three editor contexts and re-evaluates when text/type/inflections change.

### D5 — Phone Grammar tab is conditional, not greyed
Tab shown iff `type=grammar` or `grammar_rule_id` set — so a linked rule is
never hidden. Linking from phone moves to a quiet row at the end of Meaning.
Desktop's single grammar line is unchanged.

## Risks / Trade-offs

- [Trailing-`seg` and form-of rules may over-match, e.g. a verb whose
  inflection table contains a form spelled like an unrelated noun] → type
  must match, so cross-PoS collisions only matter within a type; the warning
  is non-blocking and there is no dismissal by design, so an over-match costs
  a glance, not data.
- [Refill rewrites a ready note's content under an existing card] → operator
  accepted; the confirmation dialog spells it out before commit.
- [Grouping all notes on page load could be slow] → group via a single query
  on the normalised key plus the form-of join; the notes table is in the low
  thousands.

## Migration Plan

No schema migration. An expression index for the normalised key is
optional and the builder's call; if added, it is an ordinary Alembic
revision. Rollback = redeploy the previous image.
