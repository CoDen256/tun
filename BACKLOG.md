# System-Wide Master Backlog

## Quick Log (Manual Dump)
quick feature for  smia settings: for each user add a preview example of the audio of that user. 

- mjolnir builder: `projector.js` no longer accepts the legacy `'` / `"` tone
  spellings in a note's transcription (only `¹`/`²`), but
  `mjolnir/openspec/specs/builder-pipeline/spec.md` still documents them as
  accepted. Either the spec is stale, or any stabbur row still storing `'`/`"`
  is silently rendering its tone mark as a literal quote character on the card.
  Found during the design of `builder-audio-log-and-projector-refine`
  (2026-12-20) and deliberately left out of that change.

## Triage & Planned Packages

> Last triaged 2026-12-20. The "stabbur ui review" items went to batch
> `stabbur-ui-review`; the smia /links providers package went to batch
> `smia-link-providers`.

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
6. add option to reload the gate to pickup changes in the title even if i already see the suggestions. Now i have to press "continue" and then back to reload the gate for it to pickup the changes in the title, i want manual button for that.- 
7. picking up an example from example of an expression should add example to the target examples and add the sense of that expression as the new sense to the target sense, not put it in the ()
8. i should be able to put a note to draft by specifying the note that replaces it's place. currently i do "duplicate" -> creates draft and then delete, i want it to be possible if want to put a ready note to the draft status

### hover-translate & capture reliability
projects: hover-translate, mjolnir

9. hover translate is not working  after last changes
10. capture not displaying anything when selected something on page (also add only one action to the context menu, remove the display audio, only capture) on selection in the context menu on right click 
11. when pressed in the popup on "note" it just displays white box
12. when hovered ver subtitles in youtube nothing is displayed
add settings to disable enable some of the content that we are displaying, which the builder can use.

### smia test suite safety
projects: smia

[bug] smia's pytest suite DELETES rows from the database it is pointed at,
and smia's conftest has no guard — `tests/conftest.py`'s `clean_db` wipes
`lookup_cache`, `tts_audio`, `dictcc_recording` and `provider_health`, and
`test_filmot_channels.py` wipes `filmot_channel`. Inside the smia container
`DATABASE_URL` points at the REAL `smia` database, so running the suite the
obvious way destroys dev state silently. stabbur already solved this: its
conftest refuses any database whose name does not end in `_test` and says
how to override. smia should refuse the same way (a `smia_test` database
already exists in the cluster). Found 2026-12-15 by running the suite
during a browser test session and corrupting its state.

[idea] multiple senses as separate occurances
[idea] alternate the audios when minting cards if available more audios, this should allow to support more audios per note.
[idea] how about, after the 1000 cards are minted for C30, we rethink how to create pending occurances. 
The point is, there is nothing about the content or order of currently created cards that actually influences how they appear in the resulting deck.
In theory we could mint every card there is possible to mint and assign the occurances even before the stabbur actually has those cards available.
WE could in theory create a grid of cards and their occurences before hand, with no need to calculate each time different pending count or keeping the state of staged/shipped etc.
The card is just a number, not its contents.
We could mint every C31000...C31999 card beforehand, without any content, define the order. When building just iterate over each ocuurance stop where we can't create any occurence anymore, since the content was not yet filled and that's it.
But is it worth it? is it just trying to make everything perfect? 
[idea] cut the git repo, cut the size of pygmalion audio
[idea] hover-translate help to record audio, i say what part i need to record, it will automatically start recording run the video, wait and stop recording
[idea] add different type of notes for usage (prepositions/adverbs/expressions in context)

### Pronunciation, tonelag & minimal-pair exercise notes
projects: stabbur, mjolnir
add settings to disable enable some of the content that we are displaying, which the builder can use.

[idea/rehaul] create pronounciatikn/audio for context of words (builder, but also kinda stabbur should allow attaching more audio per note)
[idea] stabbur tonelag exercises and pronounciation/hear exercises(i/y, li/ly) type (that will produce special cards in mjolnir)
a) tonelag notes: i put two identically sounding words, difference only in the tone (visible in IPA) (e.g. lyse/lyset). This is one note / might be separate entity. We might also use tone sketch, like calst does (--/) or (\\/) but make it pretty
- i can provide as many audio as i want for each of the word, selecting primary one for pronounciation cards
- produces pronounciation cards(N=read out:text, E=ipa+contour, X=translation, A=E) x 2 (N occ.) for each (use primary audio)
- produces "listening" cards (N=identify word that you hear, E=text+ipa+contour, X=translation, A=N) x 2 (N occ.) x Num of Audios for each (important to have some kind of spacing between two N's of this type)
- separate deck C21?
  b) sound traning notes: i put two contrasting sounds/words, that are easy to mix up (e.g. li/ly or sky/ski)
- the same concept as (a) actually, same mjolnir pronounciation and listening cards with the same stuff, just no contour, the concept is the same
  so a type of tricky phonetic words, minimal pair which are hard to distinguish (either by toneme, or vowel/consonant), create cards for pronounciation of those and create cards for identifying those,
  -> actually ignore the pair, let's do any tuple of hard to distinguish sounds, so listening cards are created for each distinct sound x for each audio, pronounciation cards are created for each distinct sound.
  -> For example ultimate disambiguation tuple(toneme(1/2),vowel(i/y),length(v,v:)): sinet/sine/sinnet/sinne/synet/syne/syndet/sydne
  [content] y/i listening pairs, use calst for generating pronounciation/listening exercises notes, using existing pygmalion/calst data
  [idea] prepositions and other types of PoS should be done in expressions/sentences, expressions as well, everything except adj/noun/verbs, maybe redone in adifferent fasion


### /tts and /links nrk.tv 
> Designed 2026-12-22 as the new project **kvern**: `openspec/changes/kvern`
> (D179). The text below is the original item; where they differ, the change
> wins. `/tts` from NRK audio is not part of it.

separate service that indexes and let's search through nrk.tv corpus
what about nrk tv only, how hard would it be to index everything?

Indexing NRK TV alone is much easier than YouTube. It's a small, well-structured catalog with professional subtitles. I'd expect about 1–2 weekends to a working version.

Why it's easier
Clean API. The site runs on NRK's own API (psapi.nrk.no). It lets you list categories, series, seasons and episodes, and each programme has a playback manifest at psapi.nrk.no/playback/manifest/program/{id} that links its WebVTT subtitle files. yt-dlp already has an NRK extractor, and there are community wrappers such as nrk-api and nrk-psapi.
No scale problems. The catalog is roughly tens of thousands to low hundreds of thousands of episodes, not millions, and you only download small text files. Polite crawling (1–2 requests a second) gets through all of it in a day or two, with no proxies.
Better subtitles. They're made by people, with accurate timing and correct spelling.
Problems to handle
Foreign-language programmes. NRK also adds Norwegian subtitles to English, Swedish and other foreign shows, which is the same trap as YouTube's translated tracks. Filter on the programme metadata (production country, original title, category). As a backstop, drop programmes whose subtitles are marked as translations, or check the original audio language where the manifest exposes it.
Subtitles aren't word-for-word. Subtitles for Norwegian speech are often shortened to fit reading speed, and dialect speech is usually written in standard Bokmål. A phrase you search for may not be exactly what's said. Live broadcasts (news, sport) have live subtitles that lag a few seconds behind the speech. For learning, this matters more than any technical issue.
Geoblocking. Many programmes are Norway-only, and their manifests fail from a German IP. The simplest fix is to run the crawler on a server hosted in Norway (Oslo VPS providers exist). Programmes marked available worldwide work from anywhere.
Programmes expire. A lot of content has a limited availability window, so the catalog changes every day. Re-crawl nightly and mark expired programmes as unavailable rather than deleting them. Search results linking to dead programmes are the main thing that would annoy you.
Jumping to the timecode. You can't legally re-stream NRK video in your own player, so results have to link back to tv.nrk.no at the right time. NRK's player has a "share from timestamp" feature. Check which URL format it currently produces before building around it.
Legal. For personal use, this is fine. A public site would be republishing NRK's copyrighted subtitle text as search snippets, so I'd contact NRK first. They are a public broadcaster and sometimes cooperate on things like this.
Storage and server
About 100k episodes × ~40 KB of VTT ≈ 4 GB raw, or around 10 GB with the search index. 50 GB of disk leaves lots of room.
A 2–4 vCPU, 8 GB RAM VPS is enough, for about €5–15 a month. PostgreSQL full-text search or Meilisearch both work fine at this size.
Suggested build
Walk the catalog through the API and save programme metadata: ID, series, title, language and country fields, and the availability window.
Fetch each programme's manifest, save its VTT subtitles, and parse them into cues (programme_id, start_ms, end_ms, text).
Index the cues, including overlapping 2–3 cue windows so phrases that cross a subtitle line still match.
Run a nightly job that picks up new programmes and flags expired ones.
Build a simple UI: search box → list of hits with context → link to tv.nrk.no at that time.


### Assembly tab
projects: mjolnir

[ux] assembly update patches to be more standartized (do not hardcode endpoint for both, let audio url endpon also be specified ), infer fillable envs from the patches.
[ux] assembly when picking bundle from catalogue its not obvious if its loading or anything, there is no progress marker
[ux] assembly compare doesn't work at all, when loading two files it just thinks a lot and then not displaying anything
[ux] assembly also include our custom companions in the explore tab, so that i can actually inspect all the contents of the bundle
