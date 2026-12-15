# System-Wide Master Backlog

## Quick Log (Manual Dump)

## Triage & Planned Packages

> Last triaged 2026-12-14. The "stabbur ui review" items went to batch `stabbur-ui-review`.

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


### smia /links providers (forvo, filmot)
projects: smia

- forvo not includes "overraske" when searching for "å overraske" and vice verca, same goes with "en/ei", and it also sometimes provides examplse, where it has no pronounciation for "vilje", but there is one for "med vilje" (or similar)
- forvo add implement as seprate provider, crawl the website, or use the api, try to crawl first
- filmot include channels: https://filmot.com/search/%22straks%22/1?channelID=UCYM3pKj9tFQOXc2XcJmj8Vg%2CUCbrUYR892qBNQyY3DEqfTBg%2CUC-kvsbMKDTLfbdzmgGQ7rNQ%2CUCztnwIx2n5Emrz8czAE7IpQ%2CUCqXBQZy_jJ-o8-xTaYiB12g%2CUC581Mv3nv_E2bzHpKI-1Svw%2CUCYtPCrC03j9txRKY1Kw3EFw%2CUC9ji5i742uSV6hR4Cb7P5rQ%2CUCfkUVxHfwtQE4yN9nDsJhAQ%2CUCqWoJZtKdR5j5gC8xrQV1lQ&lang=no&hideDeleted=1&gridView=1&, let it be easily configurable in smia
- filmot and forvo should ignore the en/et/ei and complements or

### /tts and /links nrk.tv 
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
