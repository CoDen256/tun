# Acceptance — stabbur-duplicates

Batch `shadow-smia-pronunciation`, package **stabbur ui**. Every criterion is
observed in dev compose (`cd stabbur && docker compose up`) with
claude-in-chrome, at desktop width (≥960px) unless "phone" (≤400px) is
stated. Visible layout follows `mockups/stabbur-duplicates.html` 1-1.

Seed data used below (create via the UI or API): word notes **"hus"** (ready,
inflections include bestemt entall "huset", translation "house"), **"huset"**
(ready, translation "the house"), **"et hus"** (draft), **"å vaske"** (draft,
word, translation "to wash"), **"vaske seg"** (draft, word), expression note
**"hus"** (draft), word note **"en stol"** (draft), grammar note **"Jeg har
ikke tid"**, word note **"å glede seg"** with a grammar rule linked.

## A1 — Editor duplicate banner

- **A1.1** Opening word draft "et hus" shows a warning banner above the fields reading "Already exists:" followed by "hus" (and further texts / a "+N" pill if more than fit); the banner shows no status, POS, translation or reason text.
- **A1.2** Clicking the banner opens a popover listing each identical note with text, status pill, type, POS, first translation, a plain-words reason, and "Open" and "Merge…" buttons. On "huset" the reason for "hus" reads that "huset" is a form of "hus".
- **A1.3** At phone width the same click opens a bottom sheet with the same content.
- **A1.4** "Open" opens that note's editor in a new tab; the original tab still shows the original note unchanged.
- **A1.5** "Merge…" opens the merge sheet with that note as the other party.
- **A1.6** With the banner showing, toggling Ready and pressing Save saves the note as ready (reload confirms status ready).
- **A1.7** Opening "en stol" shows no banner.
- **A1.8** On New note, typing word text "vaske seg" (before saving) makes the banner appear naming "å vaske"; clearing the text removes it.
- **A1.9** Expression note "hus" shows no banner referring to the word notes "hus"/"huset"/"et hus".
- **A1.10** The banner appears in triage too when the presented draft has an identical note.

## A2 — Duplicates page

- **A2.1** The top nav shows "Duplicates" between "Notes" and "Grammar"; clicking it opens the page.
- **A2.2** The header shows the group count and the count of groups with 2+ ready notes (with seed data: the "hus" group counts as ready-duplicate).
- **A2.3** The "hus" group (hus, huset, et hus) is under "Ready duplicates"; the "vaske" group (å vaske, vaske seg) is under "With drafts", below it.
- **A2.4** Each group card shows key, type, "N notes · M ready", and a "Merge…" button; each member row shows text, status pill, POS, translations, audio indicator, IPA, updated date and an Open link (phone: compact two-line rows with an open icon).
- **A2.5** No control on the page dismisses or hides a group.
- **A2.6** After merging the "vaske" group down to one note, reloading Duplicates no longer shows that group.
- **A2.7** With no identical notes in the database, the page reads "No duplicates found."

## A3 — Ready + ready merge with refill

- **A3.1** From the "hus" group's Merge…, choosing to keep "hus" and merge away "huset" shows the take rows (text, lemma, part of speech, inflections, audio with play, IPA, translations, examples) and a third step stating "huset" can't be deleted because it may already be a card on the phone, with a draft picker.
- **A3.2** The picker lists only word drafts (e.g. "å vaske", "vaske seg", "en stol", "et hus" if not in this merge), never expression "hus" or the grammar note; a hint says drafts of other types are hidden; the search box filters the list.
- **A3.3** Before a draft is picked, the commit button is disabled with a reason line.
- **A3.4** Picking "å vaske" shows a summary of the three effects and the commit button reads "Merge N fields into 'hus' · refill 'huset' from 'å vaske'".
- **A3.5** Committing shows a confirmation dialog listing the effects; Cancel leaves everything unchanged (reload confirms).
- **A3.6** After confirming with translations taken: "hus" lists "the house" in addition to "house"; the note that was "huset" — opened via its previous URL `#/notes/<id>` — now reads "å vaske", translation "to wash", status ready; searching notes for "å vaske" finds exactly one note (the refilled one).
- **A3.7** When the merged-away note is a ready word and no word drafts exist, the picker shows an empty state explaining the merge can't run, and commit stays disabled.
- **A3.8** In the note editor for ready "huset", the merge sheet for related "hus" offers "This note into 'hus'" enabled, and choosing it shows the refill step.
- **A3.9** A merge request sent directly to the API that merges away a ready note with no refill draft, or with a refill draft of another type, returns an error and both notes are unchanged on reload.
- **A3.10** Refilling from a draft that was promoted from a capture: afterwards that capture does not appear in `GET /api/captures?unattached=true`.
- **A3.11** Existing draft-into-ready merge from the editor ("huset"-style draft into ready) behaves exactly as before: no third step, button "Merge N fields · keep '<survivor>'".

## A4 — Phone Grammar tab

- **A4.1** Phone: "en stol" shows tabs Word / Sound / Meaning only; the Meaning tab ends with a "No grammar rule · + Link a rule" row.
- **A4.2** Phone: linking a rule from that row makes the Grammar tab appear.
- **A4.3** Phone: grammar note "Jeg har ikke tid" shows Word / Sound / Meaning / Grammar.
- **A4.4** Phone: "å glede seg" (word, rule linked) shows the Grammar tab; unlinking the rule there removes the tab.
- **A4.5** Desktop: the grammar line of every note is unchanged from today.
