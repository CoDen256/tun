# refurbishing-fixes

## Packages

### Mjolnir sync rotation & insights
projects: mjolnir

1. add feature, for mjolnir sync, where i can bring back the cards to rotation, i am not sure what exactly has to be done, just unparked or also updated the stage idk. I should be able to select in ui some cards and bring them back. The target is currently to bring all archived cards from C30 Lexic. So i overwrite existing ones and it updates it on the remote and then i do pull on my phone. and mark this commit specially somehow 
3. Mjolnir insights totally not working, some of the stuff is not displaying anything (The next 45 days, day by day) Selecting deck c30 for example doesn't change the graphics at all, leeaches stay the same, audio coverage, three memories per card, the whole library one cell per occuranc and other ones do not show up at all if filter is selected 
4. Mjolnir sync also doesn't show the raw doc, maybe its too big

### Mjolnir builder & gate fixes
projects: mjolnir

2. Measure audio existing cards in builder audio not working, not sure. Currently i am also not being able to see what cards were changed at all, from the ones in stabbur
5. Mjolnir builder refine projection: trim to only one example per sense, remove the verb additional inflections. If the sense has no examples and the sense is empty, don't display it at all.
 - examples should always start with capital letter and end with period
 - the preteritum and perfect inflections of verb: the different forms are joined with "/", so we need to catch one special case "et/a" for examle: samle: samlet/samla, har samlet/har samla, we need to always collapse the second with "a" ending to "(a)" after the "et" form, so the samle example is: samlet(-a) and har samlet(-a) this should ermove the samla. this should not touch any other inflections of preteritum and perfectum and it should detect them even if the samla appears before -et 
 - cut the number of senses per language to 1, except for nb. So for en and de, its always only the first sense

### stabbur
6. add option to reload the gate to pickup changes in the title even if i already see the suggestions. Now i have to press "continue" and then back to reload the gate for it to pickup the changes in the title, i want manual button for that.- 
7. picking up an example from example of an expression should add example to the target examples and add the sense of that expression as the new sense to the target sense, not put it in the ()
8. i should be able to put a note to draft by specifying the note that replaces it's place. currently i do "duplicate" -> creates draft and then delete, i want it to be possible if want to put a ready note to the draft status

### hover-translate & capture reliability
projects: hover-translate, mjolnir

9. hover translate is not working  after last changes
10. capture not displaying anything when selected something on page (also add only one action to the context menu, remove the display audio, only capture) on selection in the context menu on right click 
11. when pressed in the popup on "note" it just displays white box
12. when hovered over subtitles in youtube nothing is displayed
13. can we move yt-dlp to extension instead of making yt-dlp requests on smia side. currently its very long and very difficult to do it, maybe from extension it will be much faster?
14. also the feature with forvo when i play the sound file it does not copy anything, actually it doesn't do anything at all.
## Design notes — Mjolnir builder & gate fixes

Designed 2026-12-20. One change, `builder-audio-log-and-projector-refine`, in
`mjolnir/openspec/`. Mockups accepted: `mockups/card-projection-refine.html`
and `mockups/builder-audio-progress-log.html`.

**Dropped:** item 2's second half, "see what cards were changed from the ones
in stabbur" — the operator does not want another editor view; the data already
exists as `forecast.wouldUpdate` and already drives the ship-strip markers.
Replaced, at the operator's direction, by an audio change log on the Audio
page, which is what the complaint was actually about.

**Declined:** backfilling the audio change log from current `card_slots`
state. The log starts empty; past lifts are instead auditionable via the
measure pass, whose "original" control now plays stabbur's untouched source.

**Deferred to the builder's judgement** (tier 2 — decide and record one line
each, do not guess silently):
- The streaming transport for the measure pass (chunked NDJSON vs SSE).
- Table and column names for the two new tables.
- Exact wording and spacing of the progress readout, the cache summary line,
  and the change log's empty state — the mockups fix the information and
  grouping, not the prose.
- Whether the change log paginates, and at what depth, once it grows.

**Raised, deliberately out of scope:** `projector.js` no longer accepts the
legacy `'`/`"` tone spellings (commit `e5a90e73b`) but
`openspec/specs/builder-pipeline/spec.md` still documents them. Either the
spec is stale or legacy rows are rendering tone marks as literal quotes. Needs
an operator decision; filed as a new backlog item, not fixed here.

## Dependencies

None recorded — all four packages are independently implementable.

## Status

| package | status |
|---|---|
| Mjolnir sync rotation & insights | pending |
| Mjolnir builder & gate fixes | designed — `mjolnir/openspec/changes/builder-audio-log-and-projector-refine` |
| hover-translate & capture reliability | pending |
| stabbur | pending |
