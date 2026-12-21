## ADDED Requirements

### Requirement: The inflection gate is re-asked from inside the gate
The gate SHALL offer a re-run control in its footer, between Edit and the
countdown/Continue cluster. Pressing it SHALL re-ask `/inflections` across the
enabled inflections providers — and every kind configured to Stage 1 — with
the note's text **as it reads at press time**, without closing the gate and
without agreeing a headword.

The control SHALL always be enabled while the gate is on its candidate list,
including when the text has not changed, and SHALL be absent while the gate is
in its manual Edit form. While a re-ask is in flight it SHALL show as busy and
SHALL NOT start a second one.

A re-ask SHALL replace only the smia box. The `note` box — the note's stored
headword and part of speech, shown as the Used row — SHALL survive a re-ask
unchanged.

The gate SHALL NOT re-ask by itself, on a text change or otherwise.

#### Scenario: Re-asking after fixing the text
- **GIVEN** the gate is open on word note `samle`, listing smia's candidates for `samle`
- **WHEN** the operator edits the note's text to `samles` and presses the gate's re-run
- **THEN** the smia box lists candidates for `samles`, the gate is still open, and the note's headword and part of speech are unchanged

#### Scenario: The stored reading survives
- **GIVEN** the gate is open on a note whose stored headword is `å samle`, shown in the `note` box as Used
- **WHEN** the operator re-runs after changing the text to `samles`
- **THEN** the `note` box still shows `å samle` marked Used

#### Scenario: No automatic re-ask
- **WHEN** the operator changes the note's text while the gate is open and presses nothing
- **THEN** no `/inflections` request is sent and the listed candidates do not change

#### Scenario: Re-asking an unchanged text
- **GIVEN** the gate is open and the note's text has not been edited
- **WHEN** the operator presses the re-run
- **THEN** the control is enabled, the lookup is sent again, and the list is redrawn

### Requirement: The gate says when its list is older than the note's text
While the gate is showing candidates, it SHALL display the query those
candidates answered. When that query differs from the note's text as it reads
now, the gate SHALL mark it as stale, and SHALL mark the re-run control as
suggested. Both marks SHALL clear once a re-ask has answered.

#### Scenario: The text moves on
- **GIVEN** the gate is open on `samle`
- **WHEN** the operator edits the note's text to `samles`
- **THEN** the smia box shows that it is still answering for `samle`, marked stale, and the re-run control is marked suggested

#### Scenario: Cleared by the re-ask
- **WHEN** the operator then presses the re-run and it answers
- **THEN** the box shows it is answering for `samles` and neither mark is shown

### Requirement: Back to draft moves a ready note's content into a new draft
The editor SHALL offer a `Back to draft` action on a stored `ready` note, in
the note's actions menu and not in the status control. It SHALL open the
Replace picker.

Committing SHALL, in one transaction: create a new `draft` note of the ready
note's type holding the ready note's current content (unsaved edits included),
replace the ready note's content from a same-type draft the operator picked,
and delete that draft. The ready note SHALL keep its id, its type and its
`ready` status. The new draft SHALL then open.

The action SHALL NOT be offered on a note that is stored as `draft`, and SHALL
NOT set any note's status to `draft` other than the newly created one.

#### Scenario: Reworking a ready note
- **GIVEN** ready word note `samle` with headword `å samle`, and word draft `å samle` that is better
- **WHEN** the operator uses Back to draft, picks `å samle`, and confirms
- **THEN** a new word draft holding the old `samle` content is open, the note with the original id now reads `å samle` and is still ready, and the picked draft no longer exists

#### Scenario: The status control is unchanged
- **GIVEN** a stored ready note is open
- **WHEN** the operator looks at the status control
- **THEN** Draft is still disabled, and Back to draft is reachable only from the note's actions menu

#### Scenario: Not offered on a draft
- **GIVEN** a stored draft note is open
- **WHEN** the operator opens the note's actions menu
- **THEN** no Back to draft action is listed

#### Scenario: Nothing to replace it with
- **GIVEN** ready word note `samle` and no other word draft
- **WHEN** the operator uses Back to draft
- **THEN** the picker shows its empty state, the commit stays disabled, and nothing changes

### Requirement: The swap's confirmation states both halves before committing
Before committing a Back to draft, the editor SHALL show a confirmation naming
separately, in plain language: what the ready note's id will hold afterwards
and that it keeps its place, and that the ready note's current content leaves
as a new draft which will open. It SHALL also state that the picked note's own
row is deleted. The commit SHALL be reachable only from that step, and the step
SHALL be able to return to the picker without committing.

#### Scenario: Reviewing the swap
- **WHEN** the operator picks a draft in the Back to draft picker and continues
- **THEN** a step is shown naming the ready slot's new content and its kept place, the new draft and what it carries, and the picked draft's deletion — each as its own statement

#### Scenario: Backing out of the review
- **WHEN** the operator returns from that step to the picker
- **THEN** nothing has changed on either note

### Requirement: A take applies the candidate the gesture was started on
A take SHALL resolve its payload when the gesture begins — the destination
menu opening, or the drag starting — and the commit SHALL apply that resolved
payload. A candidate lookup answering between the gesture's start and its
commit SHALL NOT change what is applied, and SHALL NOT prevent the take.

This SHALL hold for every take: a suggestion sense, a suggestion's own
example, a Related sense line, and a Related example, by menu or by drag.

A candidate's id MAY go stale; it SHALL be used only for the "used" marking,
never to resolve content at commit time.

#### Scenario: A lookup lands while the menu is open
- **GIVEN** the Senses sheet is open and the operator has opened a suggestion's destination menu
- **WHEN** a provider's lookup answers and rebuilds that provider's candidate list, and the operator then picks sense ①
- **THEN** ① gains exactly the suggestion the menu was opened on

#### Scenario: Continuing the gate while a drawer gesture is in flight
- **GIVEN** the operator has opened a Related example's destination menu
- **WHEN** the gate's Continue starts stage 2, which re-asks definitions and expressions, and the operator then picks a sense
- **THEN** that example is added to the picked sense

#### Scenario: The used mark may age, the content may not
- **WHEN** a take's candidate no longer exists in the refreshed list
- **THEN** the take that was already committed is unaffected and the note's content is unchanged by the refresh

### Requirement: An abandoned take says so
No take SHALL fail silently. When a take cannot be applied, the editor SHALL
show a message naming what was abandoned, and SHALL leave the note unchanged
with no dead undo step.

#### Scenario: A destination that no longer exists
- **WHEN** a take's destination sense was removed while the menu was open
- **THEN** a message says the take was not applied, and the note is unchanged

#### Scenario: Never a shrug
- **WHEN** any take is abandoned for any reason
- **THEN** something visible says so — a take that changes nothing and reports nothing is a defect

### Requirement: An empty sense is removed as soon as it is not being edited
A sense SHALL be removed when it holds no pill in any language — a blank or
whitespace-only pill counting as none — **and** has no examples. A complement
or a provider tag SHALL NOT keep such a sense. A sense that has examples SHALL
be kept however empty its definition is.

Removal SHALL be immediate, except for the sense the operator is editing: when
the sense is open and holds the active pill editor or the caret, removal SHALL
be deferred until focus leaves it. Removal SHALL participate in the senses
editor's undo.

#### Scenario: A sense emptied and left
- **GIVEN** sense ② holds one nb pill and no examples
- **WHEN** the operator deletes that pill and then clicks into sense ①
- **THEN** ② is gone and the remaining senses are renumbered

#### Scenario: Retyping a pill
- **GIVEN** sense ② holds the single pill `samles` and no examples
- **WHEN** the operator deletes it and, without leaving the row, types `samles seg`
- **THEN** ② still exists and holds the pill `samles seg`

#### Scenario: A complement is not content
- **GIVEN** sense ② holds no pills, no examples and the complement `seg`
- **WHEN** focus leaves that row
- **THEN** ② is removed

#### Scenario: Examples keep a sense alive
- **GIVEN** sense ② holds no pills and two examples
- **WHEN** focus leaves that row
- **THEN** ② is kept, with both examples

#### Scenario: An unfilled new sense
- **WHEN** the operator presses "+ Add sense" and clicks elsewhere without typing
- **THEN** that sense is removed

#### Scenario: Emptied by a drag
- **WHEN** the operator drags the last pill out of a sense that has no examples, into another sense
- **THEN** the emptied sense is removed, and Undo restores both it and the pill

## MODIFIED Requirements

### Requirement: Expression sense lines and examples are pulled into senses as examples
Each sense line of a Related-drawer candidate, and each of its examples, SHALL
be pullable into a sense, a gap between senses, or the Unsorted tray
(desktop: drag or Use; phone: Use). A pull SHALL carry the drawer sense's
**meaning as sense data** — its definition pills per language, and a
complement — and SHALL NOT render any part of a definition into a
parenthesised string. A pulled sense line carries no example.

The destination SHALL decide the shape:

- a **gap** SHALL create a new sense holding the drawer sense's pills per
  language, its complement, and the pulled example if there is one;
- an **existing sense** SHALL union the drawer sense's pills into that sense's
  matching language lines, appending only pills it does not already hold, and
  SHALL append the pulled example if there is one. It SHALL NOT change that
  sense's own complement;
- the **Unsorted tray** SHALL take the pulled example alone, with no sense
  data, and SHALL NOT accept a sense line.

A new sense's complement SHALL be the expression's words that the note's
headword does not account for (ignoring a leading `å`); when that leftover is
non-empty it SHALL be used in place of the drawer sense's own complement, and
when it is empty the drawer sense's complement SHALL be used.

A drawer sense that has already produced a sense on the note SHALL be bound to
it: every later pull from that drawer sense SHALL go into that sense, including
one aimed at a gap, and the pull's destination menu SHALL name that sense
rather than offering a new one. Each pull SHALL show where it went.

#### Scenario: An example carries the meaning with it
- **GIVEN** word note `å samle`, and the drawer's `samle seg` with the sense nb `samles` · `møtes`, en `gather`, and the example `Vi samler oss i gangen.`
- **WHEN** the operator pulls that example into a gap
- **THEN** a new sense holds the pills `samles` and `møtes` on its nb line, `gather` on its en line, the complement `seg`, and that one example

#### Scenario: A Norwegian-only sense line
- **WHEN** a Norwegian-only drawer sense line `sterkt oppglødd` of `i fyr og flamme` is pulled into a gap
- **THEN** a new sense holds the pill `sterkt oppglødd` with the complement from the leftover, and no example containing `(` is created anywhere

#### Scenario: Merging into an existing sense
- **GIVEN** sense ① of `å samle` holds nb `innsamle` · `sanke` with no complement
- **WHEN** the example `Vi samler oss i gangen.` is pulled onto ①
- **THEN** ① holds nb `innsamle` · `sanke` · `samles` · `møtes` as four separate pills, gains an en line `gather`, has that example appended last, and still has no complement

#### Scenario: A second example of the same drawer sense
- **GIVEN** the drawer sense of `samle seg` already made sense ③
- **WHEN** the operator pulls that drawer sense's second example and the destination menu is opened
- **THEN** the menu offers appending to ③ instead of a new sense, and committing appends the example to ③, leaving the number of senses unchanged

#### Scenario: A sense line cannot go to Unsorted
- **WHEN** the operator opens the destination menu for a drawer sense line
- **THEN** Unsorted is not an available destination

#### Scenario: A translated sense line
- **WHEN** dict.cc's `Har du fyr?` line (en `Have you got a light?`, de `Hast du ein Feuerzeug?`) is pulled into a gap
- **THEN** a new sense holds `Have you got a light?` as a pill on its en line and `Hast du ein Feuerzeug?` on its de line, with no example, and nothing is added to Unsorted

#### Scenario: A translated example into Unsorted
- **WHEN** an example `{nb:"Har du fyr?", en:"Have you got a light?"}` is pulled into Unsorted
- **THEN** the tray gains exactly that example and no sense is created or changed
