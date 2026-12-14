# shadow-smia-pronunciation

Batch opened 2026-11-24 from three triaged packages.

## Dependencies

- *CALST clone*, internally: `smia/…/calst-intonation-trials` before `ore-calst-clone`'s intonation UI (Øre reads the `calst_intonation.json` the smia change commits). It touches only `smia/scripts/crawl_calst.py` and `providers/calst/`, so it is disjoint from the *smia provider data…* package's files. The package has no dependency on any other package.
- `smia provider data, PoS ownership & responses` before `Pronunciation, tonelag & minimal-pair exercise notes` — both change stabbur's note/import path (`stabbur/scripts/import/merge.py`, `stabbur/ui/ui.js`, `stabbur/db/models.py`), so the smia package's provider/PoS contract lands first.
- **Inside *smia provider data…*, build in this order** (2026-12-06): the two
  smia changes first (`smia-provider-unification`, `provider-contract-unify` —
  they share the cross-kind contract and must land together), then the stabbur
  halves `smia-pure-client` → `stabbur-ipa-dialects` → `stabbur-inflections` →
  `stabbur-examples-types` → **`stabbur-tts-audio` last** (all five edit the
  same `ui.js` regions, and the last one deletes the helpers the others stop
  using and rewrites `stabbur/CLAUDE.md`'s PoS section). `hover-translate`'s
  `smia-request-rename` builds any time after the smia pair; it must be
  deployed after smia, never before.
- **`stabbur rehaul to match new smia api` (`stabbur-senses-model`, designed
  2026-12-10) replaces the five stabbur halves listed above** — do not build
  them. It builds after every smia change of this batch is built (all are),
  and **archives them at its end**, in dependency order with spec sync. Deploy
  smia and stabbur **together**. `Pronunciation, tonelag & minimal-pair
  exercise notes` now builds after this package (same `ui.js`, `models.py`).
  hover-translate `smia-request-rename` and the Mjølnir builder are out of
  scope ("later" in the package text).
- `smia afterfixes /tts` (`tts-afterfixes`) builds **after** the smia pair and **before** `stabbur-tts-audio`. It adds a **new `links` kind** and removes `forvo`/`filmot` from `/tts`; **reverses `provider-contract-unify`'s DT1** (exact-headword-only becomes containment: supersets offered, subsets never); renames `context`→`transcript` and `sense`→`senses` (a list of `[sense] {article}`, registers dropped, identical collapsed); **drops the `gender` field** from `/tts`; adds `dialect`/`place` from `/ipa`'s shared table plus a `speaker_dialect` table and a `/smia/` page to assign dict.cc contributors a dialect; lists superset recordings without downloading them (`audio: true`, no `sha256`); orders by pos→headword→gender; reads the text's own PoS signal; rejects `lemma`; and removes pygmalion's tier-3 particle-stripping match. **`stabbur-tts-audio` must be amended to that contract before it builds** — not done here (operator: smia only, 2026-12-08); see OPERATOR-CHECKLIST.md. Shares `parse_query` with the other two afterfixes packages.
- `smia afterfixes /ipa` (`ipa-afterfixes`) builds **after** the smia pair and **before** `stabbur-ipa-dialects`. It changes the `/ipa` response that `stabbur-ipa-dialects` was written against (`¹`/`²` replace `'`/`"`, `tokens` removed, `pos` present on assembled phrase candidates, a parenthesised complement absent from the transcription, and a computed per-dialect phrase accent instead of concatenated citation marks). **`stabbur-ipa-dialects`' proposal/specs/acceptance must be amended to that contract before it builds** — the operator kept this package smia-only (2026-12-08), so the amendment is **NOT** made here and nothing under `stabbur/` is touched; what it needs is written up in OPERATOR-CHECKLIST.md under "owed to stabbur" (task 8.3, deferred). It is independent of `inflections-afterfixes` except that both touch `parse_query`'s callers.
- `smia afterfixes /inflections` (`inflections-afterfixes`) builds **after** the smia pair (`smia-provider-unification`, `provider-contract-unify`) and **before** `stabbur-inflections`. It changes the `/inflections` response that `stabbur-inflections` was written against (`lemma`→`headword` with `å`, `pos` scalar, no `gender`, text-only `detected` with `particle`/`complement`, `har`/`å` in perfektum/infinitiv, no participles on carried particle verbs, `presens_partisipp` moved up). **`stabbur-inflections`' proposal/specs/acceptance must be amended to that contract before it builds** — the operator kept this package smia-only (2026-12-07), so the amendment is the *smia provider data…* package's job (tier 1 from `inflections-afterfixes/design.md`, not a guess).
- `smia afterfixes /examples` (`senses-and-expressions`) builds **after** the
  smia pair (`smia-provider-unification`, `provider-contract-unify`),
  `definitions-split` and `ordbokene-definitions`. It amends all of them, so it
  also **archives after them** (the same spec-sync hazard as `/ipa`, `/tts`,
  `/translations`). It is independent of `/ipa`, `/tts` and `/inflections`
  except where they share `parse_query`.
  **BREAKING for stabbur:**
  - `/examples` is gone.
  - `/definitions` changes shape, and `lang_from`/`lang_to` → 400.
  - `stabbur-examples-types` was written against `/examples` and must be
    **redesigned, not amended**.
  - `smia-pure-client` and `stabbur-tts-audio` read `/definitions` and must
    be amended.
  - stabbur's note model wants senses (`translations` + `examples` →
    per-sense items) plus an Expressions source for new notes.

  None of that is done here (operator: smia only); deploy smia and stabbur
  together.
  - **Also owed:** Mjølnir card fields that read a note's translation and
    context, and the stale corpus-table comments in `backup/entrypoint.sh`.
  - **Not affected:** hover-translate (it does not call `/definitions`).
- `stabbur ui` before `smia provider data, PoS ownership & responses` and before `Pronunciation, tonelag & minimal-pair exercise notes` (operator decision, 2026-11-30 design) — all three edit `stabbur/ui/ui.js`; the UI package lands first and the other two rebase on it.
- `stabbur small fixes` — edits `stabbur/ui/ui.js` and the merge in `stabbur/routes/notes.py`; build it on its own (not in parallel with the smia or Pronunciation packages), ideally before them.
- `Shadow playback, splitting & chapter reading` — no dependency; shadow-only, parallel-safe with both.

## Status

| package | status |
|---|---|
| smia provider data, PoS ownership & responses | **smia built, tested, reviewed, fixed — awaiting operator review** (2026-12-07). smia: `smia-provider-unification` + `provider-contract-unify` implemented in 9 commits, 13 review/test findings fixed in 5 more; 438 pytest pass; NOT archived, deliberately — the operator reviews the contract before the five stabbur halves and hover-translate build on it. ~~Queued, in order: `smia-pure-client` → `stabbur-ipa-dialects` → `stabbur-inflections` → `stabbur-examples-types` → `stabbur-tts-audio`~~ — **superseded 2026-12-10 by the *stabbur rehaul* package's `stabbur-senses-model`; do not build them.** hover-translate `smia-request-rename` remains queued (out of the rehaul's scope). One tier-3 open (N07 over-mark ceiling, below) |
| stabbur rehaul to match new smia api | **archived (2026-12-14), built but NOT agent-verified (operator: archive unverified)** — `stabbur-senses-model` + five superseded stabbur changes (`--skip-specs`) + all eight smia changes archived with spec sync; no browser test ran and the fix pass has no pytest run; review of c39e212fd found nothing blocking; see OPERATOR-CHECKLIST 'Fix pass'. Was: building (fix pass resumed 2026-12-14) — was: **built, NOT verified, NOT archived — fixes owed** (2026-12-14): Items A–F implemented (143be1007, 95a19d515, 91ff8c0a3, 5e6a0eb58); review done, acceptance test run incomplete; build paused by the operator — see `stabbur-senses-model-FIXES.md`. **Ready to resume (2026-12-14):** #6 done (test DB recreated), #11 dropped (no capture/hover-translate change), re-test scoped to fix-touched criteria only; two backlog lines folded into #4/#5. Resume prompt: `/tun-build batch shadow-smia-pronunciation, package stabbur rehaul to match new smia api` — apply FIXES #1–#5, #8–#10, #12–#15, run the scoped test, then archive. Was: **designed** (2026-12-10) — `stabbur/openspec/changes/stabbur-senses-model`, stabbur only, 72 acceptance criteria (SM-A01…SM-F13), four mockups to implement **1-1** (`stabbur-gate.html` v3, `stabbur-senses.html` v4, `stabbur-sound.html` v2, `stabbur-expressions.html` v2). Items: A note model + fields per type + migration; B inflection gate / two-phase Prefill; C senses editor; D IPA/audio/links; E machine translations; F expressions (Related drawer + create popup). **Supersedes all five queued stabbur halves** of *smia provider data…* (`smia-pure-client`, `stabbur-ipa-dialects`, `stabbur-inflections`, `stabbur-examples-types`, `stabbur-tts-audio` — marked superseded; the builder archives them `--skip-specs`, never builds them). **Builder break accepted** (operator suspends card building until the later builder package). Closes by archiving the seven smia changes with sync, in dependency order. Build prompt: `/tun-build batch shadow-smia-pronunciation, package stabbur rehaul to match new smia api` |
| smia afterfixes /examples | **built, agent-verified (33/35 criteria, 3 of them as corrected in place; 2 BLOCKED: SX25/SX35, no dev gateway for the `/smia/` try-it page), NOT archived (spec-sync hazard)** (2026-12-09) — `smia/openspec/changes/senses-and-expressions`, smia only. 2 commits: implementation (a7b2c4ef0), a fix round for 1 major + 5 minor review findings and 1 tester finding (54bd9fd89). 593 pytest pass (9 NST/IPA failures pre-existing, dev data). Archive only after the smia pair, `definitions-split` and `ordbokene-definitions`. **BREAKING for stabbur — deploy together**; owed amendments in OPERATOR-CHECKLIST.md. Was: **designed** (2026-12-09) — `smia/openspec/changes/senses-and-expressions`, smia only, 35 acceptance criteria (SX01–SX35), mockup `mockups/smia-tryit-pos.html`. `/examples` removed (and tatoeba + leipzig with their data); a `/definitions` candidate is `{entry, pos, gender, definitions:[{definition:{nb,en,de}, complement, labels, examples:[{nb,en?,de?}]}]}`; new `/expressions` kind in the same item shape (+ `audio`); `lang` replaces `lang_from`/`lang_to` (nb only); ordbokene, lexin, kaikki, dictcc_api, dictcc_static on both kinds, google on `/definitions`; try-it PoS hint dropdown. Build prompt: `/tun-build batch shadow-smia-pronunciation, package smia afterfixes /examples` |
| smia afterfixes /translations | **built, agent-verified (46/48 criteria; 2 BLOCKED on the operator), NOT archived (spec-sync hazard)** (2026-12-08) — `smia/openspec/changes/definitions-split`, smia only. 2 commits: implementation, then a fix round for 4 reviewer findings. 626 pytest pass. Splits `/translations` in two: a new **`POST /definitions`** kind (`dictcc_api`, `dictcc_static`, `lexin`, `google`) and `/translations` reduced to machine translation (`google`, `bing`, `deepl`, one `{text}` candidate, `pos` refused). Candidate is `{entry, definition, pos (scalar), senses}` — no `gender`, no `context`, no `[sense]` inside the text; dict.cc entries merge by `(pos, definition)`; contiguity narrows to `pos` blocks only; a top-level `headword` says what was actually looked up. **BLOCKED: DS44/DS45** (the `/smia/` try-it page) — the running gateway's `OPERATOR_HASH` predates the current `OPERATOR_AUTH_TOKEN`, so `/smia/` answers 401 to the credential on file and the page could not be driven; restart `caddy` and check it by hand (OPERATOR-CHECKLIST.md). **Deliberately not archived**, same reason as `/ipa` and `/tts`: this change MODIFIES/REMOVEs `translate-api` requirements that the unarchived `provider-contract-unify` ADDs, and MODIFIES a `candidate-contract` capability absent from `smia/openspec/specs/` entirely. Archive only after the smia pair is archived. The stabbur and hover-translate amendments are **owed, not done** (operator: smia only) — see OPERATOR-CHECKLIST.md |
| smia afterfixes /tts | **built, agent-verified (36/36 criteria), NOT archived (spec-sync hazard)** (2026-12-08) — `smia/openspec/changes/tts-afterfixes`, smia only (api + ui). 3 commits: implementation, a fix round for 1 tester + 4 reviewer findings, and the batch files. 610 pytest pass; `pygmalion_audio` restored to 33 350. Adds the **new `/links` kind** (forvo + filmot leave `/tts`), reverses DT1 to containment **for every provider** (pygmalion offers supersets too), and brings `/tts` onto `/ipa`'s dialect vocabulary with a `speaker_dialect` table and a `/smia/` Speakers page. **Deliberately not archived**, same reason as `/ipa`: this change MODIFIES `/tts` requirements that the unarchived `provider-contract-unify` ADDs (DT1 among them), which are absent from `smia/openspec/specs/tts-api/` — a delta sync would leave the superseded requirements standing. Archive only after the smia pair is archived. Builds **before** `stabbur-tts-audio`, whose amendment is **owed, not done** (operator: smia only) — see OPERATOR-CHECKLIST.md |
| smia afterfixes /ipa | **built, agent-verified (37/37 criteria), NOT archived (operator direction + blocked)** (2026-12-08) — `smia/openspec/changes/ipa-afterfixes`, smia only. 4 commits: implementation, a fix round for 2 tester + 6 reviewer findings, and 2 criterion corrections. 591 pytest pass. **Deliberately not archived:** archiving syncs delta specs, and this change MODIFIES requirements that the unarchived `smia-provider-unification` ADDs — they are absent from `smia/openspec/specs/ipa-api/`, so a sync would corrupt them. Archive only after the smia pair is archived. Builds before `stabbur-ipa-dialects`, whose amendment is **owed, not done** (see OPERATOR-CHECKLIST.md) |
| smia afterfixes /inflections | **built, agent-verified (20/20 criteria; AF18 reworded by the operator 2026-12-07), NOT archived (operator direction)** — review findings fixed (720761360, 0d97eedbc); see OPERATOR-CHECKLIST.md. Was: designed the same day — `smia/openspec/changes/inflections-afterfixes`. smia only, by operator choice; it amends the unarchived `smia-provider-unification` /inflections contract (IF2/IF3/IF5/IF6) and must build **before** `stabbur-inflections` |
| Pronunciation, tonelag & minimal-pair exercise notes | pending |
| stabbur small fixes | archived — `stabbur/openspec/changes/archive/2026-12-01-stabbur-small-fixes` (pytest-verified only, no browser check by operator direction; operator acceptance pending, see OPERATOR-CHECKLIST.md) |
| stabbur ui | archived — `stabbur/openspec/changes/archive/2026-11-30-stabbur-duplicates` (agent-verified; operator acceptance pending, see OPERATOR-CHECKLIST.md) |
| CALST clone  | archived — `openspec/changes/archive/2026-12-01-ore-calst-clone` + `smia/openspec/changes/archive/2026-12-01-calst-intonation-trials` (agent-verified; operator acceptance pending, see OPERATOR-CHECKLIST.md — root `up`, backup run and zone switcher unverifiable in dev) |
| Øre progress per dialect | archived — `openspec/changes/ore-progress-per-dialect` |
| Shadow playback, splitting & chapter reading | archived — `shadow/openspec/changes/archive/2026-11-24-shadow-playback-chapter-reading` (agent-verified; operator acceptance pending, see OPERATOR-CHECKLIST.md) |

## Packages

### stabbur rehaul to match new smia api
- adjust the model of the stabbur to match the new smia api:
-  notes have multiple definitions + examples per definition
-  additional inflections fields for verbs
-  lemma -> headword
-  complement as new field
-  anything else?
- adjust the ui to make a smooth experience using the new model
1. more settings per each endpoint, order of dialects etc
2. different types of notes have different tabs and options to fill, grammar will only be attached to grammar, inflection + complement + pos is only relevant for word type, others don't need the first tab at all. ipa not needed for grammar, Let's discuss what types get what fields
2. inflection is now the gate before prefilling the rest of the note, first we need to see the inflection queried, then after a delay or a button press, i either agree with that inflection+headword+complement+pos or not, and try to edit manually or select different form. This should be adjustable or configurable in settings. Split prefilling into two phases, some can be prefilled before, i can agree and adjust and then later it's the second phase
3. differentiation between /translations and /defintions, probably the translation is only relevant for non word types, translation and defintion is relevant for expression, defintion is only relevant for word type and expression types
4. /links should be incorporated in the audio suggestion as before, but as separate providers/separate option, also an additional option in the settings to turn off/on order them
5. audio and ipa should have their settings to order the dialects for each of them, turn/off/on rendering +fetching of some of themf. should be implemented the audio on demand as well.
5. definitions and translations need completely new ui, very smart and very thought through. Since we have multiple definitions, we need a way also to merge multiple of them from different providers/same providers, very easily, by dragging them, ordering them etc. The ux should be not verbose not overwhelming, and very intuitive and have the same level of freedom to configure as it is now with the suggestions etc. i should be able to easily differentiate/separate and merge different defitions, and each definition has its set of examples 
6. plus all the new labels and info that is returned by defintions should be appropriately displayed to allow for easy select
7. last but not least the /expressions endpoint as a completely new tab i guess or a new button, and also an easy way to create notes, with popup preview where i can edit it before and check it out, with audio fetching and then i can create it as a new note of some type, prefilled with examples and defintions provided
- of course this should migrate the existing ones to the correct columns and for the defintions, they will have just one defintion by default
- this should retain the nice and modern ui and smooth ux experience, and high configurability via settings, i need i very nice ui mockup to test and check everything, but we need to discuss it first thoroughly
- archive all the changes for smia api and stabbur api afterwards

[later,not in this package]
- hover-translate rehaul to match new smia api
- builder adjustments to match new stabbur model
- retrospective normalization of notes: ipa, inflections, headword+complement,examples/definitions if possible, maybe a new queue


### smia afterfixes /examples
smia
smia playground try it yourself should prefill "pos" field and provide some dropdown for me to select or remove
- examples pos list makes no sense, its always one PoS
  -kaikii: "rett" gives senses with no noun as examples, but what about other types, it should have some other type like occurence or sentence i guess? like free text search, should propbably not give out sense, since the sense is for the headword, not the
- it gives "examples" for Opplysningene satte politiet på rett spor., no PoS, sense is wrong ( "sense": "to lead, guide, or direct someone to a particular place, path, subject, occupation, or target"), i mean the sense is right probably for "sett paa rett spur", but not for "rett", or idk, what was the headword, it actually fills like expression and not occurence(sentence)
- same goes for {"example": "Kunden har alltid rett.","sense": "a customer","translations": {"en": "the customer is always right"},"type": "example"},, which has correct translation and example is fine, but it was probably free text search, where it got the sense, but the sense has nothing to do with "rett"
- dict_cc examples are way long loading
- dict_cc query:lys, no example "stille sitt lys under en skjeppe"f
- dict_cc first candidate of "å stille" of "sit stille" does not have a pos, if there is no pos fine, but why its on top, there is order to follow, to match and "å stille" is obviously a verb, so is "et stille" is obviousely a noun
- all expressions should be without dot at the end and starting with small letter
- also for"stille" there is no "stille om til noe", also "stille vann har dypest grup", also "a sta stille i lufta"
- all dict_cc examples should move to /expressions, not examples, dict_cc has no examples.

- maybe we need to revise all the types,
- there is expressions, that should go to a separate enpdoint
- there is one for the dedicated example of usage, there is occurance in the freetext and there is quotation, which i think we shoul just drop from kaikii completley,
- rename those types
- also rename "translations" to "definitions"
IMPORTANT: HEADWORD SHOULD INCLUDE ARTICLE, EXACTLY AS SMIA RETURNS IT!

lexin
eksempel - example (no sense)
utrykk - expression
revise difference between translations/sense and context for /examples
[idea] additional endpoint for expressions (include  sammensetning of lexin), those are displayed in stabbur in the meaning tab as related words/expressions, not just usage or example, but actually different meaning, most likely an idiom or a fixed expression
those are needed not to provide context and eaxpmles of uses but to understand that there are simial expressions and i can create notes from them.
lexin should hovewever filter out all the articles, whose headword does not contain the query, then also for
of course the usual ordering rules by gender and pos apply
ideally maybe for a query "ta" in /expressions it should provide expressions that are in "utrykk" for "ta", e.g. "i det hele tatt (generelt)", but they do not have examples on their own to pass to the new note, and "ta skade (bli skadet)", which should have extracted in () as nb definition provided in the new note. det tar seg dårlig ut (det gir et dårlig inntrykk) same
ta av seg hatten for (vise respekt for) as well but that's only what is in "utrykk", however for all other results that contain the query
"ta av" and "ta opp" as their own article, they should also be provided as expressions, with their own definition(forklaring) and examples that they contain in eksempel
/examples of "ta" should just return the examples in "eksempel" of each article that has exact headword as the query, with the same sense of that article: "
ta tak i spaken!", "ta bussen til jobben", "reisen tar 20 minutter"

ordbokene, use gender via article and pos as hint to order the outputs

there is example for each betydning og bruk, (the same definitions returned by ordbokene  in /definitions). this is each dedicated usage example, not just freetext occurence
sense is the same as the translation would return, so for "ta" it should return "ta tauet", sense "gripe med hendene eller redskap (og holde fast eller flytte)"
there is also "faste uttrykk", which goes to /expressions, where each one has examples for example "ta seg for" is one expression, it has definition nb->nb "gripe etter noe å holde seg i;
finne feste", and example "hun snublet og måtte ta seg for", "ta seg inn" has two definitions "komme seg inn" + 1 example, "få igjen krefter; samle seg" + 1 example

also revise leipzig and kaikii and tatoeba to check what moves to expressions and what not

### smia afterfixes /translations

/translations
- pos and gender doesn't make sense to be a list, maybe encode gender somewhere else? like what exactly is being translated
- revise difference between sense, context and the original, what is being translated, rename "text"?
 follow the convention of /tts for dict_cc how to create a sense, introduce some field like "transcript" in audio, that just carries what is written there and for what is the translation, but the translations for dict_cc has to match the headword just as before, no superset, but we need to think how to join multiple entries and where to put the sense
- somehow we need to not ask large text for dict_cc if we know that it's for machine translation. Like there is a difference between translating an idiom or phrase or word and translating live speech and we can ignore some providers, or differentiate between translation and dictionary lookup
- maybe additional endpoint for machine translation vs /dictionary lookup?
  lexin  forklaring -> nb always, match only the same headword, not inflected, ignoring å/en/ei/et, take hint from gender (derived from en/et/ei) and PoS to sort, strip away anything that doesn't match, ignore the parenthesis in oppslagsord, "stille opp (for)", so it matches "å stille opp" query, but ignore all other partial matches, particle included
- check google api for dictionary and machine translation difference
- Google — the dictionary data is real, and it's richer than the adapter admits
  The adapter already hits the right endpoint. The whole dictionary surface is just extra dt params on the same call — no new auth, no new host, no extra request.


### smia afterfixes /tts
/ tts
kaikki, dict_cc and pygmalion, probably should follow the ipa standard of the dialects specification , but we need a way to provide dict_cc users with dialects in realtime, so i can select myself what dialect each user relates to
dict_cc should also provide much more audios(but still take hint from PoS and gender encoded in en/ei/et to sort the results), so its not like in the translations and not like in examples, its more like everything it can find on it, everything that dict_cc is returning. the only problem, it is slow and we need to solve it somehow, not loading all audios?
- pygmalion if posible should also correctly differentiate between et fyr and en fyr, and provide correct order, but of course it doesn't have the pos to differentiate by
- also let's revise difference between sense and context and what to put where? Maybe here its much more easier to just put context there, with what dict_cc is providing
- gender is derivable from context
- all providers of tts are currently so different in the responses so i want to unify them, maybe we should move filmot and forvo out of the tts to their own endpoint which will return web pages where i could manually find it, so that it doesn't sit under tts, which really return the audio


### smia afterfixes /ipa
/ipa
- assuming that ipa takes as query what headword gets in the /inflection + PoS
- should we include particles, articles, complements? How important is it for getting the pronounciation right? Im always scared i will forget the difference in pronounciation of ta pa(preposition) and ta pa(particale), maybe ignore the preposition and article, but particle is the part of the word always has the same stress, and do our assumption what tonenme the particle gets really matches the phononlogy of norwegian?
- tanken (the thought vs the tank) vannet (verb vs substantiv) is it resolved correctly?
- does ipa correctly responds to the inflected forms and do not return the base form?
- (ordbank) why there is sometimes no pos?, like for stillet first candidate has no pos
- change the "/' to upper script numbers, if that doesn't mess up with encoding or display or anything, i mean ipa already contains a lot of encoded symbols? Also what could we display for a second stress?

### smia afterfixes /inflections
/inflections
- perfektum should have "har" always
- pos of list makes no sense, remove
- perfektum and presens partisipp of particle verbs is wrong, it should not have the particle or the form at all, if it is not provided by the dictionary, since "seende opp" i am not sure that is gramatically correct
- no need for gender as a separate field?
- lemma should be returned with "å" for verbs always, also rename "lemma" to "headword"
- detected should split into article, particle and optional preposition that it has detected and lemma, only the bare verb/substantiv
- order the paradigm output in the different order, for substantive: article, sg_indef, sg_def, pl_indef, pl_def
- for adjektiv: positiv, noytrum, flertall, komparativ, superlativ
- for verb: infinitiv, presens, preteritum, perfektum, preteritum_partisipp, perfektum_partisipp, perfektum_partisipp_{noytrum,flertall}
- also why for ordbank for query "stille" it returns 2 identical adjectives and 2 different verbs

### CALST clone
[idea] copy calst exercises, just better ui, navigation, every manifest is there. A new completly project, a clone of existing pygmalion/calst, using their data but with our ui for us.
[idea] use caslt/pygmalion data and create our own platform of sound training, or at least make an easy to navigate index to the calst excercises

_(the item above moved here verbatim from *Pronunciation…* during design, 2026-11-30: Øre delivers it)_

### Øre progress per dialect
projects: ore

_(added 2026-12-01 from operator live feedback on the archived CALST clone package; the operator chose to design it inside this batch. Depends on CALST clone, which is archived.)_

[rehaul] ore progress: We need to rething the progress a little bit, i want to properly see the progress saveed per dialect, so if i switch the dialect it has different progress as the previous dilect. When i switch to mixed, this is the equivalent of all dialects, this should somehow display the total percentage of all dialects, what dialects are done, and what are left for each pair. Also each consonant has to have its progress based on all the positions of that consontat exercised, with all the pairs. So the progress per consontat/vowel is the sum of progresses of each pair it occurs in. And additionally this applies to the different exercise types within a pair. so the 100% of a pair is 100% of each of exercise of that pair, and 100% of a consonant for dialect is 100% of each pair that consonant occurs, and the 100% of consonant across all dialects is 100% of each consonant of dialect. would be nice to also have ability to clear the progress for a pair.
[ux] ore: Match should be before Identify always.
[ux] ore: When mixed mode is used i should get much more pairs and much more words than just 10.
[idea] ore: If possible when i do the mixed mode, the vowels/consonants that are in audio and i get them wrong/right, should influence only the progress of that dialect for that consonant for that pair.

### stabbur ui
[ux] stabbur gets additional page for grouping multiple notes as similar, so that i can remove duplicates, at least for the multiple "ready" types
[ux] merging of two ready should merge selected fields in the selected note, and the one that got ovewritten, should get the data of another draft note that i can select. 
[ux] stabbur ideally i would get a large warning sign, if there is already a note with the same text (ignoring articles/å/particles maybe even the same lemma, just different inflection should also be detected and seen as identical)
[ux] stabbur grammar tab should not be visible in the phone ui, if that is not a grammar type of note.

### stabbur small fixes
[ux] stabbur should show the context of voices from pygmalion
[ux] merging text and inflections should place it via "/"

### smia provider data, PoS ownership & responses

projects: smia, stabbur, **hover-translate** (added 2026-12-06: the
cross-kind request rename breaks its `/translations` call, and the operator
chose to fix it in this batch rather than leave the extension erroring —
`hover-translate` is a submodule, so this is a commit in its own repo plus a
pointer bump here)
[rehaul] make stabbur not solve most of the problems of particular smia providers, and move the logic to smia and make stabbur just the pure ui client of smia, reducing the logic it takes to properly fill the tokens:
[rehaul] we should  verify provider by provider in detail, what they offer for format, what can we use more, if it's not good enough and how can we unify all providers within the type, really think this through. Starting with this item, let's discuss each type and each provider one by one in detail, what each has to offer and what do we use  
1. EXAMPLES: ??
2. IPA:
 - ipa should be merged on smia side, all the " " automatic joining should be done on smia side, if the providers don't support whole phrase, unify it
 - this should be done unified, so that different providers support it just fine
 - ideally we would strip all the // and [] stuff
 - also unify the tonelag marker and stress markers, so that its always the same symbol and properly defines where the stress is " and ' is nice, but should be ubiquitous in all providers
 - also let's provide the type of ipa, phonetic or phonemic, providers differ on it
TRANSLATIONS
[ux] smia translations dictcc should merge same text(translations) entries by joining context with "/" but verify that the stabbur can properly parse the PoS with such merge
TTS
[ux] smia dictcc doesn't deduplicate the same audios from different langs? for "stille" there is context "stille om"x2 with 2 identical(?) audios, their sha is different however, how so?
[ux] dict_cc is very slow for audio(tts) now after we fetch every audio? At least the context and link should (theoretically) be available even before we load audio.
[bug] smia/stabbur dict_cc when asked "rett" it has the same audio for both adv and adj, however in the stabbur it presented as only as adverb, even if the original PoS was adjective, it will not pick it, since its adverb
TRANSLATION/AUDIO
[bug] maybe we should move the PoS picking logic to smia, since each providers know how to pick their PoS, at least order them in the result .
[ux] multiple en/de from same provider feks. å rense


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

### Shadow playback, splitting & chapter reading
projects: shadow

we need to polish the current state and fix optimization/bugs of the shadow:
[bug] shadow study doesn't trim the previously merged/split sentences good enough, they don't have that trim, that normal sentences have.
[ux]  shadow pause button needs to be added, but only as a secondary button in the tray.
[ux] When picking where to split, when its already playing it doesn't stop or show the line where to split, also its buggy a little bit. I would reverse it and put the line only after i pressed "split"
?[bug] shadow pause/stop/play feature doesn't work for prepare/explore as it works for normal sentence
[ux] shadow explore still has lags when playing the sentences, the live line doesn't match and it sometimes silenced completely
[ux] the shadow website constantly has icon of using my mic after i used it once, even if record not pressed.

new ideas
[rehaul] the settings page should match the design of the shadowing in general, currently it uses old phonexa design, make it also good minimalistic and cool. 
Put following in the settings: theme, trim silence toggle, stt provider. Also manage users in the settings, to allow deleting/adding renaming
[idea] shadow add chapterwise: this is needed for me to allow to read the audiobook exactly as it's recorded,without trims, just the natural tempo. but with the ability to stop at any given moment, exercise that sentence (as usual shadowing with trimming etc) and then resume the usual audiobook tempo 
this will:automatically read sentence by sentence of the whole chapter, just as if i am pressing continue all the time(don't mark as ready), but when stopped at a sentence it should play trimmed and then i would be able to continue as usual
+ settings option that says whether to trim/not trim settings when played in the audiobook mode.
+ the audiomode should be visibly on the sreen, that it's currently being played automatically without my intervention, going from one sentence to the other and playing it with the live line etc
+ also think through the phone ui, how audio mode is gonna work there
[ux] add option to split chapter anywhere in the prepare tab, so that i can customize chapters as i want.
[ux] opening a new sentence should play it immediately (can be toggled of in the settings, this does not apply to audiobook mode, this is separate, as if i am reading it usually.) 
[ux] (ready, next) is a little laggy, waitning for something, want to check if the performance could be improved
[ux] phone ui , put pull for nav/name of book, chapter nav, "more", exit and sentence on one/two lines to make it more compact (the upper part)
[ux] phone shadow  should provide installable "app", if that's easy to do?

## Dropped / deferred

- *Shadow playback…* — "manage users in the settings, to allow deleting/adding renaming": **dropped**. The operator chose to make shadow single-user instead (ADR D168), so there are no profiles left to manage.
- *Shadow playback…* — re-trimming sentences merged/split before the 2026-11-17 fix: **dropped**. Those rows are disposable; the operator re-analyses a book when it matters. Only parity for new edits is built.

## Blocked / awaiting the operator

- **[smia provider data…] N07's over-mark ceiling — tier 3, needs the operator.**
  Acceptance N07 and task 6.4 require NST-derived consonant length to agree
  with kaikki at **≥85% exact and ≤0.1% over-marks**. The implementation
  measures **85.5% exact** (met) and **0.34% over-marks** — 3.4× the written
  ceiling, and worse than the design's own pre-guard prototype (0.15%,
  design.md:524). The implementer relaxed the committed test to ≤0.5% and
  recorded it as tier-2; the reviewer correctly reclassified that as **tier 3**,
  because changing a falsifiable threshold the operator signed off on
  contradicts the design record.
  The argued justification is that the residual over-marks are the compound
  seams the design explicitly wants (`fjellrev`, `brannbil`) that kaikki itself
  under-marks. Also noted: the two figures are not comparable — the design
  measured 5,194 shared words, the test 2,051 "comparable" ones after
  restricting to rows where kaikki marks length at all.
  **Operator's call:** accept 0.5% as the real ceiling (amend N07 and task 6.4),
  or require the derivation be tightened to 0.1%. Nothing else in the package
  depends on this.

## Builder's judgment (tier-2, from design sessions)

- *stabbur small fixes*: which Pygmalion word to use for the B1 check (any word with ≥2 dialect recordings in the dev smia data).

- *stabbur ui*:
  - whether the identical-note key is computed in SQL (expression index) or Python — same normalisation in both the editor and the Duplicates page;
  - how the merge request carries the refill draft id.

  Everything visible is fixed by `mockups/stabbur-duplicates.html`, to be implemented **1-1** (its floating switcher/phone frame are mockup chrome only).

- *smia provider data…* (so far):
  - smia: merging leipzig collocation scores across the three corpora, and their min count/significance cut-off;
  - smia: how pre-change `/examples` cache rows are invalidated (purge or key version);
  - smia: the exact dict.cc label list (DC4: labels dropped, everything else in brackets is a gloss → sense);
  - stabbur: the storage shape of the expression-provider set and per-provider counts.
  - stabbur: the Audio section's loading and `/tts`-failure states in the new-expression-note dialog (not drawn in the mockup);
  - smia: the storage shape of the `rec_id → sha256` memo (DT3) and its migration;
  - smia: the exact dict.cc register/label list used to separate labels from senses, completed from observed payloads;
  - stabbur: the two-stage Prefill strip's exact countdown wording and the delay's accepted range;
  - hover-translate: whether `TranslateParams`' local field names are renamed with the wire body;
  - stabbur: the storage shape of the dialect preference's on/off state (alongside the existing order);
  - stabbur: the sample strings in the IPA mockup are invented filler — the real transcriptions come from nst/kaikki;

  Everything visible in the stabbur Examples sheet/Settings is fixed by `stabbur/openspec/changes/stabbur-examples-types/mockups/stabbur-examples-types.html` (v4), to be implemented **1-1** (its floating switcher/phone frame are mockup chrome only).

- *stabbur rehaul to match new smia api* (`stabbur-senses-model`, designed 2026-12-10):
  - stabbur: storage shape of the new settings (Prefill per context, stages,
    per-provider language chips, grouping toggles, dialect lists), alongside
    `provider_prefs`;
  - stabbur: how the migration is written (SQL vs Python step) provided SM10's
    end state is exact;
  - stabbur: the drag-and-drop mechanism (HTML5 DnD vs pointer events) and
    its touch fallback (phone uses menus per the mockups);
  - stabbur: how "unused candidate count" on the Senses sparkle and the
    Related pill count are computed and cached;
  - stabbur: the exact settings keys retired with `/examples`
    (`examples_*` + their CHECK) and how stored `provider_prefs` naming
    dict.cc/lexin/forvo/filmot under old kinds are reconciled;
  - stabbur: undo depth for merges (one step minimum, as drawn);
  - everything visible is fixed by the four mockups, 1-1; their yellow
    MOCKUP chrome, phone frames and invented sense texts are not part of the UI.

- *smia afterfixes /examples* (`senses-and-expressions`, designed 2026-12-09):
  - smia: how pre-change `/definitions` and `/examples` cache rows are
    retired, purge or key version (as IF9/AF9/PA11);
  - smia: the kaikki importer's storage for every sense (glosses, tags,
    gender), the examples with their translations, and `derived`, plus its
    migration;
  - smia: whether `_form_expansion.py` survives (only if something other than
    the removed corpus adapters still imports it; `dictcc_api` does today);
  - smia: how "fewer words beyond the headword" counts a leading `å` or
    article on `/expressions`;
  - smia: the exact lexin inflection-tail pattern stripped from `sms`
    compounds (`innstilling -en/-a` → `innstilling`);
  - smia: how ordbokene examples sitting directly in a wrapper node with no
    explanation of its own are attached (to the nearest enclosing item).

  The table drop for `corpus_sentence`/`corpus_collocation` is
  **operator-approved removal** (SE13), not a tier-3 stop. Everything
  visible in the try-it PoS dropdown is fixed by
  `smia/openspec/changes/senses-and-expressions/mockups/smia-tryit-pos.html`,
  to be implemented **1-1** (its MOCKUP tag and fake Send response are
  mockup chrome only).

- *smia afterfixes /translations* (`definitions-split`, designed 2026-12-08):
  - smia: how the now-unreachable `translations` cache rows for `dictcc_api`,
    `dictcc_static` and `lexin` are retired — purge or key version (as IF9 /
    AF9 / PA11);
  - smia: the exact dict.cc register/label list, now that labels land INSIDE
    `senses` instead of being dropped — a misclassification costs a label's
    position in the bracket, never a dropped candidate;
  - smia: whether `google`'s two kinds share one adapter module or get two,
    and how the single HTTP call is shaped for each.

  No mockup: the operator chose console-entry-only for the `/smia/` UI, so
  nothing visual is fixed by this package.

- *smia afterfixes /ipa*:
  - smia: how pre-change `/ipa` cache rows are invalidated (PA11, as IF9/AF9);
  - smia: whether the new `¹`/`²` marks are produced by re-running the NST
    import or by migrating `nst_lexicon.ipa` / `nst_dialect.ipa` in place
    (task 1.6) — either is fine provided the 6 499 monosyllabic `²` circumflex
    rows survive;
  - smia: where the one phrase accent is placed in the pipeline (inside
    `_assemble` vs a post-step), and how the head's stressed syllable is
    located in an already-normalised string;
  - smia: whether the smia UI's `/ipa` view needs adapting to the new marks
    and the removal of `tokens`.
  No mockup: the package has no UI.

- *smia afterfixes /tts*:
  - smia: how pre-change `/tts` cache rows are invalidated (TA14, as IF9/AF9/PA11);
  - smia: where the shared place→dialect table lives now that `/tts` reads it too (it is `ipa_dialects.KAIKKI_PLACE_TAGS` today, which is `/ipa`-shaped naming);
  - smia: the `speaker_dialect` table's exact columns and how the "speakers seen" list is derived from the `/tts` cache rows;
  - smia: the `/smia/` speakers page's layout — the operator fixed the behaviour (list every speaker seen, assign without restart), not the visuals;
  - smia: how containment is expressed per provider — dict.cc filters its own entry list, pygmalion queries `match_key` — provided both use the one shared headword-equality helper;
  - smia: whether the smia UI's `/tts` view needs adapting to `transcript`/`senses`/`dialect` and the audio-less candidate.
  No mockup: the operator did not ask for one, and the only new UI is the speakers page.

- *smia afterfixes /inflections*:
  - smia: how pre-change `/inflections` cache rows are invalidated (AF9, as IF9);
  - smia: where canonical slot order is re-applied (response boundary vs ordering step) and how Flask key sorting is disabled without breaking other kinds' tests;
  - smia: whether the smia UI's inflections view needs adapting to `headword`/scalar `pos`.
  No mockup: the package has no UI.

- *Shadow playback…*:
  - how the old `settings.html` redirects to the in-app Settings screen;
  - the PWA icon artwork;
  - the wake-lock fallback when the API is unavailable;
  - the boundary-crossing detection for continuous audiobook playback (within acceptance A10.4's 300 ms).

  Everything visible is fixed by `mockups/`, to be implemented **1-1**.
- *CALST clone* (Øre):
  - the backend framework, and how the in-memory catalogue is shaped (or whether to keep a derived, never-committed cache);
  - the pair heuristic's thresholds and the override file format;
  - the image-name → stressed-word mapping entries beyond those listed in design.md;
  - the audio URL scheme and cache headers;
  - how the mockup's static data is replaced by API calls;
  - the LAC literal parser.

  Everything visible is fixed by `openspec/changes/ore-calst-clone/mockups/ore-mockup.html`, to be implemented **1-1** (operator: "should be exactly like this and not any different").
- *Øre progress per dialect*: API shapes; how mixed rounds spread dialects; undo-toast duration; long-press timing. Everything visible is fixed by `openspec/changes/ore-progress-per-dialect/mockups/ore-progress-mockup.html`, implemented 1-1. Design decisions (operator, 2026-12-01): a cell is done after the last 3 answers are correct; counted modes are the listening ones (Record & compare separate); clearing is a reset that keeps history, with undo; mixed rounds draw unfinished pair × dialect cells, up to 3× the round length.
