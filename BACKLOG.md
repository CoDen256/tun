# System-Wide Master Backlog

## Quick Log (Manual Dump)
smia
smia playground try it yourself should prefill "pos" field and provide some dropdown for me to select or remove
- examples pos list makes no sense, its always one PoS
-kaikii: "rett" gives senses with no noun as examples, but what about other types, it should have some other type like occurence or sentence i guess? like free text search, should propbably not give out sense, since the sense is for the headword, not the
- it gives "examples" for Opplysningene satte politiet på rett spor., no PoS, sense is wrong ( "sense": "to lead, guide, or direct someone to a particular place, path, subject, occupation, or target"), i mean the sense is right probably for "sett paa rett spur", but not for "rett", or idk, what was the headword, it actually fills like expression and not occurence(sentence)
- same goes for {"example": "Kunden har alltid rett.","sense": "a customer","translations": {"en": "the customer is always right"},"type": "example"},, which has correct translation and example is fine, but it was probably free text search, where it got the sense, but the sense has nothing to do with "rett"
- dict_cc examples are way long loading
- dict_cc query:lys, no example "stille sitt lys under en skjeppe"
- all expressions should be without dot at the end and starting with small letter
- also for"stille" there is no "stille om til noe", also "stille vann har dypest grup", also "a sta stille i lufta"

lexin
eksempel - example (no sense)
utrykk - expression
revise difference between translations/sense and context
[idea] additional endpoint for expressions (include  sammensetning of lexin), those are displayed in stabbur in the meaning tab as related words/expressions, not just usage or example, but actually different meaning, most likely an idiom or a fixed expression
those are needed not to provide context and eaxpmles of uses but to understand that there are simial expressions and i can create notes from them.


if /inflections returns headword without complement, then how the mjolnir is going to display that complement, if ideally it has to take the lemma as its first headword

/translations
- pos and gender doesn't make sense to be a list, maybe encode gender somewhere else? like what exactly is being translated
- revise difference between sense, context and the original, what is being translated, rename "text"?
- somehow we need to not ask large text for dict_cc if we know that it's for machine translation. Like there is a difference between translating an idiom or phrase or word and translating live speech and we can ignore some providers
- maybe additional endpoint for machine translation vs /dictionary lookup?
  lexin  forklaring -> nb always, match only the same headword, not inflected, ignoring å/en/ei/et, take hint from gender (derived from en/et/ei) and PoS to sort, strip away anything that doesn't match, ignore the parenthesis in oppslagsord, "stille opp (for)", so it matches "å stille opp" query, but ignore all other partial matches, particle included
- check google api



## Triage & Planned Packages

> Last triaged 2026-11-24.

[idea] alternate the audios when minting cards if available more audios, this should allow to support more audios per note.
[idea] how about, after the 1000 cards are minted for C30, we rethink how to create pending occurances. 
The point is, there is nothing about the content or order of currently created cards that actually influences how they appear in the resulting deck.
In theory we could mint every card there is possible to mint and assign the occurances even before the stabbur actually has those cards available.
WE could in theory create a grid of cards and their occurences before hand, with no need to calculate each time different pending count or keeping the state of staged/shipped etc.
The card is just a number, not its contents.
We could mint every C31000...C31999 card beforehand, without any content, define the order. When building just iterate over each ocuurance stop where we can't create any occurence anymore, since the content was not yet filled and that's it.
But is it worth it? is it just trying to make everything perfect? 
[bug] fix filmot youtube clip parsing shadow/phonexa lab works somehow?, why not filmot?, btw shadow yt-dlp not working currently, but it did work properly before.
[idea] cut the git repo, cut the size of pygmalion audio
[bug] builder should not build anything, unless there is new cards/occurences anything
[idea] let me merge from any note even not similar in stabbur + option to migrate note to different type, which automatically requires a new note being merged to its stead to replace its slot.
[idea] additional help with hover-translate extension to provide some easy buttons to copy the links from forvo, so i don't have to open the network tab everytime. Maybe just when clicked on the audio it automatically saves it in the clipboard (+ shows popup)
[idea] hover-translate help to record audio, i say what part i need to record, it will automatically start recording run the video, wait and stop recording
[idea] add different type of notes for usage (prepositions/adverbs/expressions in context)
[idea] do not show form tab when the type of note is other than word

### Builder bugs, not manually added
projects: mjolnir

[bug] projector throws on a verb note whose `inflections` is an empty object `{}` — it enters the verb branch and `ensurePrefix` throws on undefined. `inflections: null` is the projector's own "none" input and works. Found 2026-11-16 while building flush-record-atomicity (four rollover pipeline test fixtures were failing at HEAD on any database because of it); the fixtures were corrected, the latent projector bug deliberately NOT fixed as out of that change's scope.
[bug] builder `probeDurationMs` (`mjolnir/builder/src/audioSnapshot.js`) runs `ffprobe` with no try/catch, so ONE note with `audio_sel_ms` whose blob ffprobe cannot read fails the WHOLE publish — which contradicts D-F1 ("one bad note must not fail the whole publish"). Found 2026-11-18 by the flush-record-atomicity verification; confirmed byte-identical at pre-change commit 9ab7a814, so it is pre-existing and NOT caused by that change. Since flush-record-atomicity landed, such a failure at least consumes no occurrences.
[bug] hub's OTA pull ingest keys its file cursor on PATH ONLY (`mjolnir/hub/src/otaPulls.js` ~131), with no inode/mtime check for the uncompressed log. `start = prev.offset <= stat.size ? prev.offset : 0`, so if Caddy rolls `ota-pulls.log` and the replacement grows PAST the previous offset before the next 60s tick, those first bytes are skipped and never re-read. The content-derived dedup key protects against double-counting, not against skipping. Found by review 2026-11-21; negligible at 8 MiB roll_size and the observed OTA volume, so deliberately NOT fixed in the `ota-pull-tracking` change. Fix would be keying the cursor on (inode, size) or re-reading from 0 when the inode changes.
[ux] hub awaits `maybeIngest()` INSIDE the Publish-history and Pulls page renders, and `ingestPulls` uses readFileSync/gunzipSync plus up to n/500 sequential INSERT round trips. On the first render after a hub restart the cursor map is empty, so every rolled `.gz` is decompressed and re-parsed synchronously on the request path. Bounded by real OTA traffic (~16 requests/day) so currently invisible; found by review 2026-11-21 and left alone deliberately. Fix would be ingesting off the request path entirely and letting the page read whatever is already in the table.

### Assembly tab
projects: mjolnir

[ux] assembly update patches to be more standartized (do not hardcode endpoint for both, let audio url endpon also be specified ), infer fillable envs from the patches.
[ux] assembly when picking bundle from catalogue its not obvious if its loading or anything, there is no progress marker
[ux] assembly compare doesn't work at all, when loading two files it just thinks a lot and then not displaying anything
[ux] assembly also include our custom companions in the explore tab, so that i can actually inspect all the contents of the bundle

### Card audio loudness normalization
projects: mjolnir, stabbur

[bug] some of the mjolnir cards are too loud, some are too quite in relation to the stock volume. we hae to standartize it, but where? 
