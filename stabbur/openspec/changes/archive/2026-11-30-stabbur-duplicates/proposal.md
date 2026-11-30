# Proposal

## Why

Duplicates accumulate in stabbur — most painfully as two `ready` notes for the
same word (`hus` / `huset`), which today cannot be merged at all, because a
ready note may already be a card on the phone and must never be tombstoned by
a merge (similar-notes-merge design D3). The operator has no list of them, no
loud signal while authoring a note that already exists, and the phone editor
shows a Grammar tab on notes that will never use it.

Batch `shadow-smia-pronunciation`, package **stabbur ui** — four backlog
items, designed 2026-11-30.

## What Changes

- **Identical-note detection** — a stricter signal than the existing
  "similar" ones: two notes of the same type and language are *identical*
  when their normalised text is equal (case, leading `å`, articles
  `en/et/ei/den/det`, trailing `seg`, punctuation ignored) or when one note's
  text is a surface form in the other's inflection table (`huset` / `hus`).
- **Editor banner** — a large warning banner at the top of the editor (triage,
  note detail, new note) naming the identical notes' texts only; clicking it
  opens a popover (desktop) / sheet (phone) with the details and Open /
  Merge… per note. Warning only — never blocks Save or Mark ready.
- **Duplicates page** — a new nav entry listing groups of identical notes,
  groups with 2+ ready notes first. Each group offers Merge…. No "not
  duplicates" dismissal.
- **Ready + ready merge by refill** — a merge may now take fields from a
  `ready` note it cannot delete: that ready note is instead **refilled** with
  the whole content of a draft the operator picks (same type only), and the
  draft is deleted. Nothing ready is ever deleted; the refilled note keeps its
  id (and so its card on the phone) and stays `ready`.
- **Phone Grammar tab** — shown only for `type=grammar` notes or notes with a
  grammar rule linked; otherwise a quiet "+ Link a rule" row sits at the
  bottom of the Meaning tab.

## Capabilities

### New Capabilities
- `duplicate-notes`: the identical-note signal, the editor duplicate banner,
  and the Duplicates page.

### Modified Capabilities
- `similar-notes`: merge gains the ready-note refill path; the "only a draft
  may be absorbed" rule is restated so a ready note may be merged away only
  by refilling, never by deletion.
- `note-editor-surface`: the phone editor's Grammar tab becomes conditional;
  Meaning gains a link-rule row.

## Impact

- stabbur only: `routes/notes.py` (merge endpoint, a duplicates endpoint),
  `similarity.py` (identical signal), `ui/ui.js` + `ui/ui.css` (banner,
  Duplicates page, merge sheet step 3, phone tabs).
- No schema change, no new table (dismissal was explicitly declined).
- Device plane untouched. Builder (mjolnir) unchanged: a refilled ready note
  is an ordinary edit of a ready note — `updated_at` bumps and the next pull
  regenerates its content (D44, D82).
- Batch ordering: this package builds **before** "smia provider data" and
  "Pronunciation", which also edit `ui/ui.js` / `db/models.py`.
