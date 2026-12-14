# System-Wide Master Backlog

## Quick Log (Manual Dump)

# stabbur ui review

- ordbokene "brukt som" displayed falsly, i think it should be as a separate expression, or example + pos, but it just says "brukt som"
- expressions as examples of senses
- smia inflection suggestions go out of rahmen in stabbur, make the labels cut
- after continue on phone jump to next tab automatically (after the gate, should be toggled in settings)
- dictionary cc, prepositions + noe/noen is a sense with complement, not expression, + plain noe/noen without preposition
- expressions should be also queriable with prompt and editable promt per provider as before for other providers. Definitions also missing per provider prompt editing as before
- ordboka classifies banne på as Partikel not preposition
- headword should include aa and en/et/ei
- en/et works for audio dict_cc but not for defintions and expressions
- i need also to sort the cities (oslo before elenrum)
- after i press ready and next, the drawer should close on pc
- senses still should be added even though there is already sense and example on the note
- would be nice to see examples in the drawer and also have the ability to drag them, without dragging the whole sense
- also would be nice to drag examples out of expressions
- expressions by default are of type word, but should be expressions always
- improve defintions ui, a little hard to edit those senses on the phone and pc, rehaul the approach, it should be really easily modifieable, transferrable, everything
- stabbur note list improve search and order, i can't easily use any column as order, plus filters and sorters are different when making triage queue and just setting up note list, they should be the same, also would like to use more rich filters, like (created is from to) 
- make translations as pills and transfarrable/draggable, also we might split the same senses, just synonyms into separate words in a list, and not join by "/", ",", ";", a lot of stuff is doing joining differently, stabbur and smia should support it
- on phone the mobile panel still covers all the buttons, from time to time, i cannot esablish pattern when it works
- removiing of examples is difficult, instead of "move to new sense/unordered" it should just remove them, but allow go back in the editor, rehaul whole definition ui approach
- german remove gender in {}
- smia should support alternative written form, vedlegge/legge ved, lyve ljuge lyge juge, and stabbur should support alternative spellings of the same word (skåre, score, lyve, lyge)
- dict cc no answer for "forrest" (smia problem)
- dictcc "svær" classifies ungewöhnlich "uvanlig" as label not as sense + "et syn" label but should be sense "evne til å se"
- sense english a duck and duck is the same sense
- also a lot of expressions are quite similar, but they appear very afar and should be ideally grouped
- also reload/edit prompt for expression suggestions
- expressions a lot of similar but are not classified as such (falle)
- et gull dict cc two identical audios even though two different speakers
- save and mark ready swap with delete button (put delete in tray), save and mark ready(without next) put on the panel


----
- forvo not includes "overraske" when searching for "å overraske" and vice verca, same goes with "en/ei", and it also sometimes provides examplse, where it has no pronounciation for "vilje", but there is one for "med vilje" (or similar)
- forvo add implement as seprate provider, crawl the website, or use the api, try to crawl first
- filmot include channels: https://filmot.com/search/%22straks%22/1?channelID=UCYM3pKj9tFQOXc2XcJmj8Vg%2CUCbrUYR892qBNQyY3DEqfTBg%2CUC-kvsbMKDTLfbdzmgGQ7rNQ%2CUCztnwIx2n5Emrz8czAE7IpQ%2CUCqXBQZy_jJ-o8-xTaYiB12g%2CUC581Mv3nv_E2bzHpKI-1Svw%2CUCYtPCrC03j9txRKY1Kw3EFw%2CUC9ji5i742uSV6hR4Cb7P5rQ%2CUCfkUVxHfwtQE4yN9nDsJhAQ%2CUCqWoJZtKdR5j5gC8xrQV1lQ&lang=no&hideDeleted=1&gridView=1&, let it be easily configurable in smia
- filmot and forvo should ignore the en/et/ei and complements or

if /inflections returns headword without complement, then how the mjolnir is going to display that complement, if ideally it has to take the lemma as its first headword


need to think through stabbur and how our new changes in model and ui are going to be done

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
