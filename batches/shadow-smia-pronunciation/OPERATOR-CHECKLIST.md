# shadow-smia-pronunciation

---

## Shadow playback, splitting & chapter reading — `shadow-playback-chapter-reading` (shadow)

shadow becomes single-user (D168) and gets the following:
- the in-app Settings screen;
- audiobook mode;
- pause;
- the reversed split flow;
- autoplay;
- the compact phone header;
- chapter break, merge and title in Prepare;
- an installable app (PWA).

Agent-verified against `shadow/openspec/changes/archive/2026-11-24-shadow-playback-chapter-reading/acceptance.md` in dev, including a headless Chromium run. That is **not** your acceptance (D161).

### 1. Before deploying: check the owner pin will succeed

The migration `e5b9c2d47a10` pins ONE owner id. If shadow's data holds more
than one distinct `user_id`, it **aborts and changes nothing**: shadow keeps
serving, reports *degraded*, and its database-backed pages answer 503 (D157).
Check first, on the VPS:

```bash
docker compose exec -T postgres psql -U shadow -d shadow -c "
select 'media' t, user_id, count(*) from shadowing_media group by 2
union all select 'uploads', user_id, count(*) from shadowing_uploads group by 2
union all select 'ranges', user_id, count(*) from shadowing_progress_ranges group by 2
union all select 'cursors', user_id, count(*) from shadowing_cursors group by 2;"
```

Expect exactly one distinct `user_id`. If you see two, decide which rows are
junk and delete them by hand **before** deploying. The migration will not
choose for you.

### 2. Deploy

```bash
git pull
docker compose up -d --build shadow-backend
```

The migration runs by itself at boot. It adds:
- `shadow_owner`;
- `shadow_settings`;
- `shadowing_segments.title`;
- `shadowing_split_configs.manual_edit_count`.

It is additive: no span, progress range or cursor is touched.

### 3. Verify the migration and the one-time settings import

```bash
docker compose exec -T postgres psql -U shadow -d shadow -c "select * from shadow_owner;"
docker compose exec -T postgres psql -U shadow -d shadow -c "select key, value from shadow_settings order by key;"
docker compose logs shadow-backend | grep -i -E "owner|import|AmbiguousOwner" | tail
```

- `shadow_owner` holds your id.
- Within a few minutes `shadow_settings` holds:
  - `transcribeBackend` with your provider;
  - `shadowTrimSilence` as you had it in phonexa;
  - the `_phonexaImportDone` marker.

  If phonexa is down at boot, the import retries in the background (up to
  10 min backoff); defaults apply meanwhile.
- From now on shadow never asks phonexa for users or settings.

### 4. Test live (browser and phone)

**Settings and single-user**
- [ ] No profile picker anywhere. ⚙ in the nav opens Settings in the same page. ◐ is gone from the nav, and the Trim card is gone from Library.
- [ ] Flip Trim silence, "Play sentence when opened" and "Trim in audiobook mode", and change the STT provider. Each row shows ✓ saved, and everything survives a reload.
- [ ] Set Theme to Dark on the phone. The desktop stays on its own theme.
- [ ] The old link `/shadow/settings.html` (still used by phonexa's nav) lands on Settings.

**Study loop**
- [ ] Pause pill (K) right of Play; pause mid-sentence, wait, resume. Play while paused restarts from the start.
- [ ] Record a take and stop. The browser's microphone indicator disappears within a second, on desktop Chrome and on the phone.
- [ ] Done & next (↵) jumps instantly even on mobile data. The next sentence autoplays, and the "↻ autoplay" chip flashes.
- [ ] Split (X, or ⋯ → Split… on the phone):
  - playback stops and a red line appears;
  - drag it, use hear left and hear right, then confirm;
  - the two halves trim like normal sentences.
- [ ] Phone header: two lines (✕ · book · ⋯ / ‹ chapter › · n / N · ▶▶ Listen). The grabber reveals the nav.

**Audiobook mode (the big one — on the phone)**
- [ ] ▶▶ Listen from mid-chapter: it reads on at natural tempo with the pauses as recorded. The sentence, counter and playhead follow along, and the banner says it's automatic.
- [ ] **The screen stays on** past your phone's screen timeout ("☼ screen stays on" in the banner). After Stop, it dims normally again. *Agents could not test this — headless Chromium refuses the wake lock.*
- [ ] Stop by:
  - tapping the waveform;
  - the big bottom button;
  - pressing Record, which only stops and does not record.

  Study that sentence, then "▶▶ Resume · N+1" continues from the next one.
- [ ] Let it reach the end of a chapter: "End of chapter N", and nothing from the next chapter plays.
- [ ] Turn "Trim in audiobook mode" on: the pauses between sentences are skipped.

**Explore and Prepare**
- [ ] Explore previews are instant after expanding a chapter, with no lag or silence. The live line follows the sound and freezes on pause.
- [ ] Prepare:
  - hover between two sentences (on the phone, use "⤒ Show chapter breaks") → Start new chapter here → confirm, and check the renumbering;
  - Undo puts it back;
  - ⇣ Merge with next chapter, then ✎ Title. The title shows in Explore and Study as "Chapter N · Title".
- [ ] Re-analysing that config warns that chapter edits are discarded, and discards them.

**Installable app**
- [ ] On the phone in Chrome: ⋮ → **Install app**. It opens standalone at shadow's Library.
- [ ] You may be asked for the gateway login once inside the app window. *Not testable headless.*
- [ ] Afterwards, report whether the login prompt reappears on every launch. If it does, that's a new backlog item.

### Known, not fixed (out of scope)
- Library's resume line still shows "Chapter N" without the chapter title.
- In Study, M on a chapter's last sentence says "Nothing after this one in this chapter to merge". Prepare says "merge the chapters first".
- The phonexa nav still links to `/shadow/settings.html`. It works, via the forwarder.

---

## stabbur ui — `stabbur-duplicates` (stabbur)

What's new:
- a large "Already exists" banner when a note duplicates another;
- a **Duplicates** page;
- a merge of two ready notes, done by refilling the merged-away note from a draft;
- the phone Grammar tab, shown only when relevant.

Agent-verified against `stabbur/openspec/changes/archive/2026-11-30-stabbur-duplicates/acceptance.md`. All 30 criteria were observed passing in headless Chromium against the dev stack. That is **not** your acceptance (D161).

### Deploy

There is **no schema migration and no config change**. Do the standard pull, then rebuild and restart:

```bash
docker compose up -d --build stabbur-backend
```

The seed script `stabbur/scripts/seed_duplicates_acceptance.py` is dev-only: it refuses any URL that isn't loopback. Do not run it against production.

### Test live

1. **Banner.** Open a draft whose text duplicates an existing note of the same type, such as "et hus" vs "hus", or "huset" when hus's inflections contain "huset".
   - A large banner names only the matching texts.
   - Click it: you get a popover on the laptop and a bottom sheet on the phone, with Open and Merge….
   - Save and Mark ready still work while the banner shows.
   - A different type with the same text shows no banner.
2. **Banner on a new note.** On New note, type the text of a note that already exists. The banner appears before you save.
3. **Duplicates page.** Open it from the nav.
   - Groups with 2+ ready notes come first, under "Ready duplicates".
   - The header counts look right.
   - There is no dismiss control, by design.
4. **Ready + ready merge.** This rewrites a real ready note. Pick a pair you actually want collapsed.
   - In a ready group, keep one note, merge away the other, and pick the fields to take.
   - Step 3 lists only same-type, same-language drafts, and commit stays disabled until you pick one.
   - Confirm. The kept note has the taken fields. The merged-away note keeps its URL/id and now holds the draft's content, still ready. The draft is gone.
5. **Phone check.** After the next builder publish, the refilled note's card on the phone shows the new content and keeps its learning progress. That is the accepted trade-off.
6. **Phone Grammar tab.**
   - A plain word note shows Word / Sound / Meaning, and Meaning ends with "+ Link a rule".
   - A grammar note, or a word with a rule linked, also shows Grammar.
   - Desktop is unchanged.

Known and accepted:
- If the merged-away ready note was itself promoted from a capture, the refill hands it the draft's capture. The old capture then shows as unattached again, just as an ordinary draft merge does.
- The banner looks up duplicates against all notes of that type in Python. That is fine at today's size, and the lookup grows linearly.

---

## stabbur small fixes — `stabbur-small-fixes` (stabbur)

Changes in this package:
- audio suggestions show the voice or dialect;
- merge takes of text and inflections now join with " / ".

**Verified by pytest only.** No agent checked the UI criteria in a browser, at your direction. You are the first to look at them on screen.

### Deploy

There is no migration and no config change. After the standard pull, run:

```bash
docker compose up -d --build stabbur-backend
```

### Test live

1. **Voice on audio suggestions.** On a note "sand" (or "sang"), open the audio suggestions and pick Pygmalion. Each recording shows its dialect (Oslo, Bergen, Trondheim) on a grey line. On "avis", the candidate reads "ei avis · Oslo". Audio from other providers looks as before.
2. **Text take.** Merge a note "doen" into "do" and take text. The result is "do / doen". Taking text that differs only by case ("Do" and "do") changes nothing.
3. **Inflection take.** Take inflections where the two notes' slots differ, e.g. `bestemt entall` "doen" vs "doet". That slot becomes "doen / doet". Slots that are equal stay single, and empty slots are filled in. The part of speech still comes along.
4. **Preview and wording.** In the merge sheet, the take rows preview the joined value before you commit. The explanatory text says text and inflections join, translations and examples add, and the rest replace. IPA still replaces.

Known limitations:
- **Superlative loses a variant.** `superlativ` keeps only its first "/" variant once saved (existing normalisation), so a joined superlative shows one value.
- **One-way containment check.** A taken value that already contains the kept one, e.g. kept "do" and taken "do / doen", leaves the kept text unchanged. That follows design D2.

---

## CALST clone — Øre: `ore-calst-clone` (new project `ore/`) + `calst-intonation-trials` (smia)

**What it is.** Øre is a new operator zone at `/ore/` for drilling CALST exercises. It reads smia's committed CALST corpus through a read-only mount, and saves only your answers and settings in its own database `ore`. Spec: `openspec/specs/ore-*`. The UI is the accepted mockup, archived with the change: `openspec/changes/archive/2026-12-01-ore-calst-clone/mockups/ore-mockup.html`.

**How it was verified.** An independent tester checked it in headless Chromium against throwaway containers and the real gateway image, using test credentials. Three things could not be checked in dev; they are steps 4, 5 and 6 below.

### Deploy (one-time steps, in this order)

1. Pull. The intonation data `smia/providers/calst/calst_intonation.json` (30 trials) is committed. **There is no crawl to run.**
2. **Create the new database.** Rebuild, then let the cluster bootstrap create database `ore` and role `ore`. It runs on every boot and is idempotent (D156). The password is derived from `POSTGRES_PASSWORD`, so there is nothing to type.
   ```bash
   docker compose up -d --build postgres-init ore-backend caddy
   ```
   Then confirm:
   ```bash
   docker compose exec postgres psql -U postgres -c '\l' | grep ore
   ```
   It should list `ore`. Øre applies its own schema in the background (serve-before-migrate). Wait for `docker compose ps ore-backend` to show `healthy`; the catalogue load takes a few seconds.
3. Rebuild the backup console so it lists `ore.sql`:
   ```bash
   docker compose up -d --build backup backup-console
   ```

### Test live (things the agents could not check)

4. **A real root `docker compose up` on the VPS.** `ore-backend` comes up healthy with no published port, and `https://<host>/ore/` asks for the operator credential and then shows the sound map.
5. **The next nightly backup** (or "Run now"). The log shows a dump line for `ore`, the commit contains `ore.sql`, and the backup console's sources panel shows ore.
6. **The zone switcher** in another console (hub or stabbur) lists `ore` with the ear icon, and the status page lists it too.

### Test live (UI, with the real browser and phone)

7. **Home.** It shows only the vowel chart, the consonant chart and the four tiles. Clicking `yː` opens the drawer; clicking it again closes it; clicking `iː` switches it. Esc and a tap outside close it. On the phone it is a bottom sheet.
8. **Search.** ⌘K or `/`, type `y`, press Enter: the drawer opens on `yː`. "bil" finds exercises with the partner words.
9. **Real audio** (this is the one thing no agent could hear). Play `vin`/`vinn`, `ski`/`sky` and `bindene`/`bindende` on their exercise pages, and the katten/trappa intonation grid (each header plays its take; each cell plays the question, then the take).
10. **Drills:**
    - **Identify:** on `ski`/`sky`.
    - **Match:** on `ski`/`sky`; it plays ski, then sky, then the unlabelled tile.
    - **Write it:** on Tonelag 1C; both words get audio and a contour.
    - **Tone sketch:** tone 1 is blue on the left, tone 2 orange on the right.
    - **Record & compare** on `bindene`. Recording needs HTTPS, so it works on the VPS but not on plain-HTTP dev. The contour shows next to the reference; after recording, grade with ✕ / ≈ / ✓.
    - **Focus and Which question?:** on katten/trappa.
11. **Settings.** Set the dialect to Bergen, then run a vowel contrast drill: the reveal says Bergen. Mixed speakers draws several dialects. Round length 5 carries over to the phone.
12. **Progress.** After a few rounds, By type shows each category plus Pronunciation (your self-grades), weak contrasts lists the pairs you miss, and the confusion grid is the fixed 8×8.
13. **Install on the phone.** Open `/ore/` in Chrome on Android and choose Install. It launches standalone with the ear icon. Check that the service worker registers behind the gateway's basic auth; the agents verified this only on the throwaway gateway.

### Known limitations (by design or data)

- **Oslo-only material.** Clusters, stress, intonation and Tonelag 1C exist only in Oslo, so with another dialect selected their reveal says Oslo.
- **Pairs are reconstructed** (99.3% of contrast words). If you spot a wrong pair, fix it in `ore/pairs_override.json`, then restart `ore-backend`.
- **CALST data kept as it is:**
  - the "Vi. / Spise. / Vi skal spise ute." group;
  - "Anne drar om et kvarter." appears as 3 identical questions, each with a different correct take, so in Which question? any of the three counts as correct.
- **Word search matches word beginnings** ("bil" doesn't find "mobil").
- **Fonts load from Google Fonts,** as in the mockup.

## smia provider data, PoS ownership & responses — deploy notes (added at design time, 2026-12-06)

These are **not** yet implemented — they are the deploy facts the design
session established, recorded here so they are not re-derived later.

1. **Order matters.** Deploy smia first, then stabbur, then load a rebuilt
   hover-translate extension. The request fields of every smia kind are
   renamed (`text`/`word` → `query`, `from`/`to` → `lang_from`/`lang_to`)
   with **no** compatibility aliases, so an old client against a new smia
   fails outright, and vice versa.
2. **Rebuild and reload hover-translate.** It is a submodule with its own
   repo; `git submodule update` in tun does not rebuild the extension.
   Until it is reloaded in the browser, hovering a word errors.
3. **Re-run the nst import on the VPS** (`/ipa` · nst needs the dialect
   lexica and `newwords_2022.csv`). `nb_uttale_leksika.zip` is already on
   the host and stays out of git.
4. **Lookup-cache rows written before the change must not be served** for
   `/examples`, `/inflections`, `/ipa`, `/translations` or `/tts` — new
   request field names, new shapes, new ordering. The builder chooses purge
   or key version (tier 2); verify after deploy that a lookup of a
   previously cached word returns the new shape.
5. **Stored IPA transcriptions** are migrated notation-only through
   `/ipa/normalize` (stabbur S6) — a one-time run, see
   `stabbur/openspec/changes/stabbur-ipa-dialects`.
6. **Live-test the three dict.cc complaints** this package closes: `rett`
   on an adjective note attaches the recording; `stille` yields one audio
   candidate per real recording, not duplicates; and the Audio sheet for
   `rett` opens fast (one download instead of twenty).

## smia provider data, PoS ownership & responses — smia half (2026-12-06)

**Deploy order matters.** smia's request vocabulary is BREAKING and the old
names are rejected, not aliased: deploy smia together with its stabbur and
hover-translate halves, never before them.

One-time steps on the VPS, after pulling and rebuilding `smia-backend`:

1. `docker compose exec smia-backend alembic upgrade head` — five
   migrations: `a9c4e7b21d08` (drops `wikipron_entry` and `ipa_dict_entry`),
   `c2f8a1d93b47` (nst `pos`/`feats`/`source`), `d5b19f3c0a26` (kaikki
   `form_of`/`senses`), `e1a6c84f2b73` (`dictcc_recording`), `f7c4b02e5d19`
   (`kaikki_example`), `a3e8d71c9f26` (corpus `translation`/`tags` +
   `corpus_collocation`). The first one **drops two tables** — both were
   re-importable from tracked files and both providers are gone.
2. **Re-run the NST import**: `docker compose exec smia-backend python -m
   scripts.import_nst providers/nbno/nb_uttale_tillegg.zip
   providers/nbno/nb_uttale_leksika.zip` (the zip is already on the VPS and
   stays out of git). It now imports `newwords_2022.csv`, the `.pron`
   alternatives and the five SPOKEN dialect lexica only, with consonant
   length derived. Expect ≈1.0M `nst_lexicon` and ≈4.1M `nst_dialect` rows.
3. **Re-run the kaikki import, then its derived examples**:
   `python -m scripts.import_kaikki providers/kaikii/nb.jsonl` then
   `python -m scripts.import_kaikki_examples` (≈9.4k rows). The first fills
   the new `form_of`/`senses` columns; the second is what makes `/examples`
   answer an inflected query.
4. **Re-run the tatoeba import** so it picks up the two new committed
   sidecar files: `python -m scripts.import_tatoeba
   providers/tatoeba/nob_sentences.tsv.bz2`.
5. **Import the Leipzig collocations**: `python -m
   scripts.import_leipzig_collocations providers/leipzig/*.tar.gz`
   (≈1.14M rows). Only needed if the Leipzig archives are on the VPS.
6. No cache purge is needed: the request-field rename changes every
   request's `input_hash`, so pre-change `lookup_cache` rows are
   unreachable under the new names.

Live checks on `/smia/`:

- `GET /providers`: `/ipa` lists exactly `kaikki`, `nst`; `/inflections`
  exactly `kaikki`, `ordbank`; `/examples` now includes `dictcc_api`; every
  provider still reports a non-zero count where it had one, `nst` included.
- Try-it on `/smia/`: `/ipa {query:"hus", lang:"nb", pos:"substantiv"}`
  answers a flat `candidates` list with `dialect` on each and NO `groups`.
- `/tts {query:"rett", lang:"nb", provider:"dictcc_api"}` returns ONE
  candidate (it used to download twenty) and it carries all three of
  `substantiv`, `adverb`, `adjektiv` in `pos`.
- `/examples {query:"mannen", lang:"nb", provider:"kaikki"}` is no longer
  empty.

## smia afterfixes /inflections — `inflections-afterfixes` (smia)

- `/inflections` rows cached before this change are not served (the cache key now carries a version, AF9): the first call per query goes back to the provider, nothing to clear by hand.
- **Deploy:** standard pull/build/restart of `smia-backend` (no schema change, no migration). Order: after the smia pair, **before** `stabbur-inflections`, which must be amended to this contract first. Not archived (operator direction, 2026-12-07): `inflections-afterfixes` stays open under `smia/openspec/changes/`, delta specs not synced.
- **Dev-only note:** the dev DB was missing `dictcc_recording`; the rebuild applied the migration. On prod, migrations run at boot as usual.
- **Live flows** (curl `POST /smia/inflections`, `lang:"nb"`, with the operator/internal credential; or the `/smia/` try-it page):
  1. `bil` / ordbank: candidates are `{headword, pos, paradigm}`, `pos` a string, no `lemma`/`gender`.
  2. `kastet` / ordbank: headwords `å kaste` and `et kast`, never `kastet`; `detected` is exactly `{"lemma":"kastet"}`.
  3. `å stille opp (med)`: `detected` = `{pos:verb, lemma:stille, particle:opp, complement:med}`; `å ta opp`: `infinitiv "å ta opp"`, `perfektum "har tatt opp"`, no participle slots.
  4. `kaste`: `infinitiv "å kaste"`, `perfektum "har kastet/kasta"`; key order is `infinitiv, presens, preteritum, perfektum, presens_partisipp, perfektum_partisipp, …` — also on the second (cached) call.
  5. `bok`: noun keys `article, sg_indef, sg_def, pl_indef, pl_def`; still two noun candidates.
  6. `en stor bil` stays a noun reading; `god morgen` gives no adjective with carried forms; `(med)` doesn't error.
- **AF18 — resolved (operator, 2026-12-07):** ordbank has two *different* adjective lemmas for `stille` (`stille`, and `still` via its form), so they correctly stay two candidates; only identical headword+pos+paradigm collapse. Acceptance reworded, behaviour unchanged. Live check: `stille` / ordbank → two adjektiv candidates, two differing verbs, no JSON-identical pair.
- **Known/accepted:** `god morgen`-style article-less multi-word queries read as a verb (AF5's stated cost; `/ipa` gets a verb hint for them). `GET /inflections/{old_id}` can still serve a pre-change cache row by id. `app.json.sort_keys=False` is global. Pre-existing smia test failures (8 re-verified identical on the pre-change commit: corpus/pygmalion; others kaikki/NST/leipzig/tatoeba dev-data) are unrelated; the full suite was not cleanly run once end-to-end after the last fix.

## smia afterfixes /ipa — `ipa-afterfixes` (smia only)

- **Deploy:** standard pull/build/restart of `smia-backend`. **No schema change, no migration, no NST re-import.** The retired `'`/`"` marks are translated to `¹`/`²` on read by `normalise()`, so the 1M-row `nst_lexicon` is untouched (and the 6 499 monosyllabic `²` circumflex rows in central/north are preserved by construction).
- `/ipa` rows cached before this change are not served: the cache key carries `IPA_CACHE_VERSION = 2`, the same mechanism AF9 used. The first call per query goes back to the provider; **nothing to clear by hand.**
- Order: after the smia pair, **before** `stabbur-ipa-dialects`. Not archived (operator direction, 2026-12-08) — `ipa-afterfixes` stays open under `smia/openspec/changes/`, delta specs not synced.

### Owed to stabbur — NOT done here (operator: smia only, 2026-12-08)

`stabbur/openspec/changes/stabbur-ipa-dialects` was written against the old `/ipa` contract and **must be amended before it builds.** Nothing under `stabbur/` was touched by this package. What it needs:

1. **Tone marks are `¹`/`²`, not `'`/`"`.** Every expected literal in its acceptance (`"tœmːər`, `'tɑː 'poː`, `'seː`, the `' …` placeholder) is in the retired notation.
2. **`tokens` no longer exists.** Its read-only per-token table (design S3/S4, task 1.6) has no data source. **Its accepted mockup `mockups/stabbur-ipa-panel.html` still draws that table** — deliberately NOT redrawn by an agent, because you accepted it. You decide what replaces that panel region, or whether it just disappears.
3. **A phrase candidate now carries `pos`**, like every single-word candidate — the PoS badge logic applies to phrase rows too.
4. **A parenthesised complement is absent from the transcription.** `ta (på)` is `¹tɑː`; the old `'tɑː (pɔ)` shape is gone, so nothing should expect parentheses inside an `ipa` string.
5. **A phrase carries one computed accent that differs by dialect** — `ta opp` is `²tɑː ɔpː` in standard/east/central and `tɑː ˈɔpː` in west/southwest/north. That divergence is correct, not something to normalise away.
6. **`lemma` is a rejected request field** (400) — never send it.

### Live flows (curl `POST /smia/ipa`, `lang:"nb"`, provider `nst` unless noted; or the `/smia/` try-it page)

Call each one **twice** — the whole defect class found in review was invisible on the first call.

1. **Notation.** `tanken` → three standard candidates `²tɑːŋkən`, `¹tɑŋkən`, `²tɑŋkən`. No `'` or `"` anywhere in any response.
2. **The distinction this package exists for.** `ta opp` + `pos:"verb"` → `²tɑː ɔpː`; `ta (på)` → `¹tɑː`. They must differ.
3. **Dialect split.** The same `ta opp` call: west/southwest/north give `tɑː ˈɔpː` — accent on the particle, not the verb.
4. **The `seg` fix.** `glede seg` + `pos:"verb"` → `²gleːdə sæ͡ɪ`, central `²gleːd sæ͡ɪ`. It must NOT contain `seːg` (NST's verb-tagged row for `seg`), and central must still say `²gleːd` on the second and third call.
5. **Monosyllables and the circumflex.** `vann` → `¹vɑnː` (not `ˈvɑnː`). `sole` → central and north `²suːl` — one syllable carrying toneme 2. If either of these loses its mark, the apocope contrast has been flattened.
6. **Proper names.** `Agersborg` and `Bergen` → `pos: ["egennavn"]`. Before this change every proper name in NST (~58 000 rows) came back with no PoS at all.
7. **Blank PoS is still blank.** `stillet` → one standard candidate `²stɪlːət` with **no `pos` key** (NST's own row is empty there) and one `¹stɪlːət` with `["substantiv"]`. Never `pos: []`.
8. **Compounds.** `sykkeltur` → `¹sʏkːəlˌtʉːr`, `vaskemaskin` → `²vɑskəmɑˌʃɪːn` — the `ˌ` must survive. `bokhyllestativ` → `{"candidates": []}`, never a transcription stitched from `bokhylle` + `stativ`.
9. **Empty is a real answer.** `stille` with `provider:"kaikki"` → `{"candidates": []}` with `provider: "kaikki"` — no silent fallback to nst.
10. **Rejected field.** `{query:"tanken", lemma:"tanke"}` → 400.

### Known / accepted

- **`god morgen`-style article-less multi-word queries read as a verb** and so get a particle-verb accent (`²goː mɔrgən`). This is AF5's stated cost, inherited by `/ipa` through the shared `parse_query`.
- **A multi-word query that is NOT read as a particle verb** (`en stor bil`) gets no computed phrase accent at all, and its `pos` is the **head word's** (`stor` → `adjektiv`), which need not be the phrase's. Such queries are outside the headword contract stabbur calls under (PA5); smia answers them rather than erroring.
- **`GET /ipa/{rid}` applies no `pos` hint**, like every kind. It therefore matches a hint-free POST exactly, but can differ from a *hinted* POST of an assembled phrase — the hint is a property of the request, not of the resource.
- **`GET /ipa/{old_id}` can still serve a pre-change cache row by id** if you are holding an old `Location`. Same accepted limitation as `/inflections` (AF9).
- **`tanken` stays unresolvable.** Three noun candidates, all `pos: ["substantiv"]` — NST has no lemma column and the two real ones have identical features. Query the headword (`tanke` / `tank`) instead; a `lemma` filter was explicitly not added.
- **The phrase accent is a derived rule, not provider data** — no `/ipa` provider holds a multiword Norwegian entry. It is sourced in `smia/ipa_dialects.py`. The literature is explicit that no dialect is categorical, so this is the best single rule, not a law.
- **A judgment call you may want to reverse (tier 2).** When a word of a phrase has no transcription, the candidate is flagged `partial` and shows `…`. Whether it ALSO carries the computed phrase accent depends on which word is the accent bearer: `ta blurfz` gives `tɑː …` in west/southwest/north (the missing particle was the bearer) but `²tɑː …` in standard/east/central (the head is the bearer and is present) — and that `²` overrides `ta`'s own lexical `¹`. I kept the mark, on the grounds that the particle-verb reading licenses it and does not depend on transcribing the particle. The conservative alternative — a `partial` candidate asserts no derived prosody at all — is equally defensible. Say the word and it flips.
- **Pre-existing, unrelated:** `tests/test_import_pygmalion.py::test_real_committed_corpus_imports_cleanly` fails (expects 7 160 rows, the committed manifest now has 33 350). Nothing to do with IPA; already noted for earlier packages. Excluded from the 590-pass run.

## smia afterfixes /tts — `tts-afterfixes` (smia only)

- **Deploy:** pull/build/restart `smia-backend`. **One migration**, `c2f8a41d7b03` (`speaker_dialect`), applied automatically by the container's `alembic upgrade head` on boot — nothing to run by hand. It also runs `DELETE FROM lookup_cache WHERE kind = 'tts'`: those rows carry the old shape *and* the old pygmalion `voice: "Oslo"`, which would otherwise show up on the new Speakers page as speakers to assign. They are a cache; nothing is lost.
- `/tts` rows cached after the migration are keyed with `TTS_CACHE_VERSION = 2`, the same mechanism IF9/AF9/PA11 used, so a pre-change key is unreachable even if a row survives.
- **Breaking for stabbur** — see below. Order: after the smia pair, **before** `stabbur-tts-audio`.
- Not archived (same reason as `/ipa`): the delta MODIFIES requirements the unarchived `provider-contract-unify` adds, so syncing it now would corrupt `specs/tts-api/`. Archive after the smia pair is archived.

### Owed to stabbur — NOT done here (operator: smia only, 2026-12-08)

`stabbur/openspec/changes/stabbur-tts-audio` was written against the old `/tts` contract and **must be amended before it builds.** Nothing under `stabbur/` was touched. What it needs:

1. **`context` is gone; the field is `transcript`** — always present on every candidate from every provider, equal to the text the recording speaks.
2. **`sense` (a joined string) is gone; the field is `senses`**, a LIST like `["[mann / fyrtøy] {en}", "{et}"]` — one member per distinct gender, the gender written as an ARTICLE. It is **omitted entirely** when empty, never `[]`.
3. **There is no `gender` field on a `/tts` candidate.** Gender is read from `senses`' `{…}` marks, or from the article inside `transcript` (`ei avis`).
4. **A candidate may carry no audio.** A superset match comes back with `audio: true` and **no `sha256`** — it must be displayed, and its bytes obtained by calling `/tts` again with that exact `transcript`. Any code that assumes `sha256` is present will break.
5. **`dialect` and `place`** are new, in `/ipa`'s vocabulary. pygmalion carries both and **no `voice`**; dict.cc carries `voice` (the contributor) and a `dialect` only once you have assigned one.
6. **`forvo` and `filmot` are no longer `/tts` providers** — they are `POST /links {query, lang}`, which takes **no provider** and returns both at once.
7. **`lemma` is a rejected request field** (400).

### Live flows (curl `POST /smia/tts`, `lang:"nb"`, or the `/smia/` try-it page)

Call each **twice** — the defect class this ecosystem keeps producing is invisible on the first call.

1. **The new kind.** `POST /smia/links {"query":"hygge","lang":"nb"}` → both forvo and filmot URLs in one response. Send a `provider` → 400. `POST /smia/tts` with `provider:"forvo"` → 400 naming `forvo`.
2. **Dialects.** `{query:"led", provider:"pygmalion"}` → 16 candidates (2 takes × 8 towns), `dialect` + `place` on each, ordered east → southwest → west → central → north. No town in `voice`.
3. **The page this package adds.** Open `/smia/` → **Speakers**. After a dict.cc `/tts` call, `mtbboy1993` is listed unassigned. Pick a dialect → it says "saved" → the next `/tts {query:"rett", provider:"dictcc_api"}` carries `dialect`. No restart. Picking "— unassigned —" removes it again. **If a save fails the dropdown snaps back and says why** — it must never show a value the server refused.
4. **Senses.** `{query:"fyr", provider:"dictcc_api"}` → two candidates, each with `["… {en}", "{et}"]`. `{query:"rett"}` → `["[direkte / riktig]", "[domstol] {en}"]`. `{query:"stille"}`: the bare `stille` candidate has **no** `senses` key at all. No `uform.` / `også fig.` anywhere, and no `{m}`/`{f}`/`{n}`.
5. **Containment, both directions.** `{query:"stille", provider:"dictcc_api"}` → ~21 candidates including `å stille om` and the other expressions. `{query:"stille opp", provider:"pygmalion"}` → `{"candidates": []}` — it must NOT answer with a recording of `stille`. `{query:"heter", provider:"pygmalion"}` → 8 candidates of `Hva heter du?`.
6. **Supersets cost nothing.** Cold `{query:"rett", provider:"dictcc_api", forceRefresh:true}` → `rett og slett`, `å ha rett`, `rett vinkel` and `Kunden har alltid rett.` appear with `audio: true` and no `sha256`; the call is well under 3 s and downloads at most one clip. Then `{query:"å stille om"}` → one candidate WITH `sha256`, and `GET /smia/tts/<that sha>` plays.
7. **Previewing a listed candidate.** On the `/smia/` try-it page, run `/tts` for `rett` against dict.cc. The one exact candidate gets the usual ▶ (its audio is already loaded); every `audio: true` line gets a **↓** instead — nothing has been downloaded for it. Click one: it fetches that candidate's own `transcript` through `/tts`, turns into a ▶ and plays. It is the same two-step a caller does (TA8), just done for you.
8. **Order.** `{query:"å stille", provider:"dictcc_api"}` with **no** `pos` → the first candidate is the verb (it used to be the adjective). `pos:"adjektiv"` on the same query → adjective first, **same number of candidates**.
9. **Rejected field.** `{query:"bil", lemma:"bil"}` → 400.

### Known / accepted

- **Gender as a tie-break is unverified by observation.** TT30's second half asks for a word whose dict.cc candidates carry disjoint `{…}` sets; 45 gender-ambiguous nouns were probed and none exists in the data. The key is implemented and unit-tested, but no live query exercises it.
- **A cold response and its cached replay differ in JSON KEY ORDER** (same keys, same values). Nothing reads `/tts` by byte identity today, but anything that hashes or diffs a raw body would see the first call as different from the rest.
- **`transcript` is the corpus's own notation for pygmalion compounds** — `bok + handel`, `flagg  + stang` (two spaces). It is what the row stores; nobody says it aloud like that. It is the field stabbur will display.
- **Interior punctuation defeats whole-word containment**: `Nei, det er stille.` tokenises as `nei,` + …, so a query for `nei` will not find it. Only leading/trailing punctuation is stripped.
- **The Speakers list is as durable as the `/tts` cache.** An unassigned speaker is only listed while a cached `/tts` row still names them; assigned ones survive on their own row. The migration empties that cache, so the page is empty until you make some `/tts` calls.
- **`GET /smia/tts/<sha256>` answers with `Access-Control-Allow-Origin: *`** (pre-existing, for hover-translate).
- `tests/test_import_pygmalion.py::test_real_committed_corpus_imports_cleanly` was re-pinned from 7 160 to 33 350 rows — it had been failing on a stale number since the manifest grew. The earlier packages' notes calling it "pre-existing, excluded" no longer apply: the whole suite (610 tests) now passes.
- **The dev-data hazard is unchanged:** the smia suite DELETES `pygmalion_audio`, `tts_audio`, `dictcc_recording` and `lookup_cache`. After any local pytest run, restore with `docker compose exec smia-backend python -c "from scripts import import_pygmalion; import_pygmalion.run('providers/pygmalion/audio/manifest.jsonl')"` and check the count is back to 33 350.

---

## smia afterfixes /translations — `definitions-split` (smia only)

Built and agent-verified 2026-12-08: **46 of 48 criteria PASS**, 0 fail, 2
blocked (DS44/DS45, the `/smia/` try-it page — see "Blocked" below). 626
pytest pass. Designed the same day; the "owed to" sections below were written
at design time and still stand — nothing outside `smia/` was touched.

- **Deploy:** pull/build/restart `smia-backend`. **No migration.** Nothing to
  run by hand.
- **The `/translations` cache is key-versioned, not purged.**
  `TRANSLATIONS_CACHE_VERSION = 2` is part of the hashed input (the IF9 / AF9 /
  PA11 / TA14 mechanism), so every pre-change row is unreachable: the
  dictcc/lexin rows that can no longer be served by this kind at all, and the
  google/bing/deepl rows that still carry the dropped `context`. The rows stay
  in the table as dead weight. If you want them gone:
  `docker compose exec postgres psql -U smia -d smia -c "DELETE FROM lookup_cache WHERE kind = 'translations'"`
  — optional, it is a cache.
- `/definitions` is a brand-new kind, so it has no stale rows by construction.
- **Breaking for stabbur and (partly) hover-translate** — see below. Order:
  after the smia pair, before the queued stabbur halves.
- **Not archived** (same reason as `/ipa` and `/tts`): this change MODIFIES and
  REMOVES `translate-api` requirements that the unarchived
  `provider-contract-unify` added, and MODIFIES a `candidate-contract`
  capability that does not exist in `smia/openspec/specs/` at all yet. A delta
  sync today would leave the superseded requirements standing and append the
  new ones beside them. Archive after the smia pair is archived.

### Blocked — needs you, 2 criteria

**DS44 / DS45 — the `/smia/` try-it console.** Could not be observed: the
running gateway's `OPERATOR_HASH` was derived at its boot and no longer
matches `OPERATOR_AUTH_TOKEN` in the root `.env`, so `127.0.0.1:8080/smia/`
answers 401 to the credential on file. Nothing in this change touches auth —
restart `caddy` and it re-derives. Then check, in the browser:

- the kind selector offers **`definitions`** next to `translations`;
- selecting it prefills `{"query":"en fyr","lang_from":"nb","lang_to":"en"}`
  and submitting it unchanged returns 200 with pretty-printed JSON;
- with `definitions` selected the provider picker offers exactly
  `dictcc_api`, `dictcc_static`, `google`, `lexin`; with `translations`
  selected, exactly `bing`, `deepl`, `google`.

The data behind the picker was verified directly (`GET /providers` returns
exactly those lists), and the picker is built from that catalog — but the page
itself was not seen, so this is yours to confirm.

### Live flows (curl `POST /smia/definitions` unless noted, or the try-it page)

Call each **twice** — the defect class this ecosystem keeps producing is
invisible on the first call. (The cold/warm byte-identity below is exactly one
of those: it was broken when first built, found in review, and fixed.)

1. **The split.** `{"query":"fyr","lang_from":"nb","lang_to":"en","provider":"dictcc_api"}`
   on `/translations` → 400 listing `bing, deepl, google`. The same body on
   `/definitions` → 200. `provider:"bing"` on `/definitions` → 400 listing the
   four dictionary providers. `GET /smia/providers` shows `google` under both.
2. **The merge — the backlog item that was never built.**
   `{"query":"engelsk", …, "provider":"dictcc_static"}` → **one** candidate
   saying `English`, `senses: ["[ling.] {en}", "[ubøy. / ling.] {et}"]`. It
   used to be two candidates that both said `English`.
   `{"query":"ball"}` → one `ball` with `["[kule] {en}", "[dans] {et}"]`.
3. **No more slash-joined text.** `{"query":"rett"}` → `right` and `straight`
   are two separate `adjektiv` candidates, then `dish` with
   `["[gastr.] {en}"]`. No candidate's `definition` is `right/straight`, and no
   `definition` anywhere contains a bracket.
4. **No supersets — the opposite of `/tts`.** `{"query":"stille", "provider":"dictcc_api"}`
   → every `entry` is `stille` or `å stille`; no `stille om`/`stille opp`.
   Then `POST /smia/tts {"query":"stille","lang":"nb","provider":"dictcc_api"}`
   → ~21 candidates INCLUDING `å stille om`. The two kinds differ on purpose.
5. **lexin's parentheses.** `{"query":"å stille opp","lang_from":"nb","lang_to":"nb","provider":"lexin"}`
   → candidates whose `entry` is `stille opp` and `stille opp (for)` — the
   parentheses are kept in `entry`, ignored in the match. No `stille`, no
   `stille opp noen`. `{"query":"fyr", …,"lang_to":"en","provider":"lexin"}` → 400.
6. **google, both kinds, one call each.** `/definitions {"query":"lys", …,"provider":"google"}`
   → `light`/`adjektiv` with `senses:["[← lys / lett]"]` and `candle`/`substantiv`.
   `{"query":"fyr"}` → `{"candidates": []}` with HTTP **200**, not a 502 and
   not the machine rendering `dude`. `{"query":"rett","lang_to":"nb"}` →
   `rettighet` and `matrett`.
7. **`/translations` is one bare candidate.**
   `{"query":"jeg er sulten","lang_from":"nb","lang_to":"en","provider":"google"}`
   → exactly `{"provider":"google","candidates":[{"text":"i am hungry"}]}`.
   The lower-case `i` is Google's own output. Add `"pos":"verb"` → 400.
8. **Ordering, and that it never filters.** `{"query":"stille","provider":"dictcc_static","pos":"verb"}`
   → the verb leads and **all four** candidates are still there; without `pos`
   → the same four in dict.cc's order, and the SAME `Location` id (the hint is
   not part of the cache identity). `{"query":"å stille"}` with no `pos` → the
   verb leads anyway, read off the text. `{"query":"et fyr"}` → `lighthouse`
   first; `{"query":"en fyr"}` → `guy` first.
9. **Cold and warm are byte-identical.** Run one call with
   `"forceRefresh": true`, then the same call without it, then `GET` the
   `Location` — all three bodies must be the same STRING, keys in the order
   `provider, headword, candidates` and `entry, definition, pos, senses`.
   `diff <(cold) <(warm)` must be empty.

### Known / accepted

- **`deepl` is absent from this dev host's catalog** — there is no `smia/.env`
  and so no `DEEPL_TOKEN`. It is registered for `/translations` in code and
  will appear once the token is set; the agent could not observe it.
- **The same word gets a different `senses` from `dictcc_api` than from
  `dictcc_static`** — `fyr` → `lighthouse` is `["{et}"]` from the API and
  `["[naut.] {et}"]` from the dump. dict.cc's app backend returns numeric
  `subj_ids` where the dump has a readable `tags` column, so the subject tag
  simply is not available live. Pre-existing (it used to disappear into a
  dropped `context`); now visible, because DF5 puts labels in front of you.
- **`GET /definitions/{id}` applies no ordering** — it has no `query` to read a
  hint or an article from, so it answers in the provider's own order. A POST of
  `et fyr` leads with `lighthouse`; a GET of its `Location` leads with `guy`.
  Same data, same keys. This is the cross-kind rule (the hint is applied after
  the cache read), not something this change introduced.
- **LEXIN's `pol-2` / `hom-1` notes are dropped**, not written as sense labels:
  its `kom` field doubles as a homograph index. Only a real register note
  (`uformelt`) survives.
- **`English <Eng. / Engl.>`** keeps its angle brackets — dict.cc's own
  abbreviation notation. Only `[`/`]`/`{`/`}` are forbidden in a `definition`.
- **The dev-data hazard is unchanged:** the smia suite DELETEs
  `pygmalion_audio`, `tts_audio`, `dictcc_recording` and `lookup_cache`. After
  any local pytest run restore with
  `docker compose exec smia-backend python -c "from scripts import import_pygmalion; import_pygmalion.run('providers/pygmalion/audio/manifest.jsonl')"`
  and check the count is back to 33 350.


### Owed to stabbur — NOT done here (operator: smia only, 2026-12-08)

`/translations` splits in two. `POST /definitions` takes the four dictionary
providers (`dictcc_api`, `dictcc_static`, `lexin`, `google`); `POST
/translations` keeps machine translation only (`google`, `bing`, `deepl`).

The queued, unbuilt stabbur halves — `smia-pure-client` first, and anything
after it that fills a note from a dictionary — were written against the old
endpoint and the old candidate shape. Before they build, their proposals,
specs and acceptance must be amended to:

- call `POST /definitions`, not `POST /translations`, for dictionary data;
- read `definition`, not `text`;
- **stop splitting `[sense]` out of the text string** — read the `senses` list;
- read the article from the `{…}` inside a `senses` member; there is no
  `gender` field;
- read register labels and subject tags from the same `senses` bracket; there
  is no `context` field;
- treat `pos` as a **string**, not a list;
- group an automatic fill on `pos` **only** — contiguity on gender is gone,
  because one merged candidate can carry two articles (`ball` → `{en}`, `{et}`).

### Owed to hover-translate — NOT done here

Its machine-translation call keeps working unchanged: same path, same three
providers, same `{text}` candidate — only the per-candidate `context` naming
the engine disappears (the top-level `provider` already said it). If it does
any dictionary lookup, that call must move to `/definitions`.

### Owed to the unarchived smia pair

`provider-contract-unify`'s `translate-api` is amended twice by this change:
its dict.cc and lexin requirements move kind, and **MT1/D2's stated rationale
for ignoring Google's `dict[]` — "its `pos` describes the English/German word"
— is withdrawn as factually wrong.** Live, with `hl=nb`, `dict[]` returns
`pos: "adjektiv"`/`"substantiv"` on a Norwegian `base_form` with Norwegian
`synsets`: the grouping is by the SOURCE word's part of speech, already in
smia's canonical vocabulary.

### Known / accepted at design time

- **Google's dictionary coverage is patchy and its synonyms are poor.**
  `rett` and `bok` return a full `dict[]`; `fyr` and `å stille opp` return
  none, so `/definitions` answers them with zero candidates. On `nb→nb` the
  synonym data leaks Nynorsk (`eigedom`, `heimstad`, `bustad`, `stove`) and
  degrades badly on common words (`bil` → `ause, øse, tut, slede, vogn`).
  Shipped knowingly — a wrong synonym on the monolingual pair is cheap, and
  the sense grouping (`rett` → `rettighet` / `matrett`) is genuinely useful.
- **A sense bracket mixes senses with registers.** `[mann / uform. / coll.]`
  does not say that `mann` is a sense of *fyr* while `coll.` is a register of
  *guy*. The two-bracket form was offered and declined in favour of one
  notation.
- **`/definitions` does NOT adopt `/tts`'s containment rule.** dict.cc stays
  exact-headword: a translation of `stille om` is not a translation of
  `stille`. The two kinds differ deliberately.
- **`/definitions` is console-only on `/smia/`** — a kind-selector entry and
  raw JSON. No rendered table, no provider-comparison page.

---

## smia afterfixes /examples — `senses-and-expressions` (smia only)

### Owed — NOT done here (task 8.4, operator: smia only)

- **`backup/entrypoint.sh`'s comments about the corpus tables are stale.**
  `corpus_sentence` and `corpus_collocation` (and the derived
  `kaikki_example`) are dropped by smia migration `b8d2e4f6a1c3`; any comment
  there describing their size or why they are (not) dumped no longer applies.
- **stabbur's note model and Examples field** (proposal "Owed"): stabbur
  still sends `examples` (`stabbur/routes/enrich.py`), which now gets a **404**;
  its `/definitions` parsing reads the retired `{entry, definition, pos,
  senses}` shape and sends `lang_from`/`lang_to` (now a **400**). The queued
  `stabbur-examples-types` must be **redesigned**, and `smia-pure-client` and
  `stabbur-tts-audio` **amended**, to the new shape: candidate `{entry, pos,
  gender, definitions:[{definition:{nb,en,de}, complement, labels,
  examples:[{nb,en?,de?}]}]}`, plus an Expressions source from `POST
  /expressions` for new notes.
- **Mjølnir card fields** that read a note's translation and context.
- hover-translate: nothing (it does not call `/definitions`).

### Deploy — smia and stabbur TOGETHER, and only after the unarchived smia pair

- Standard pull/build/restart of `smia-backend`. **Do not deploy smia alone**
  while stabbur still calls `/examples` — its Examples field breaks.
- **Migration `b8d2e4f6a1c3` runs by itself at boot** (bootstrap `prepare`,
  D157: the service serves first). It **drops** `corpus_sentence`,
  `corpus_collocation` and `kaikki_example` — operator-approved (SE13), data
  reproducible from upstream downloads. To check by hand afterwards:
  ```bash
  docker compose exec smia-backend alembic current
  ```
  should print `b8d2e4f6a1c3 (head)`, and `\dt` in the smia database lists no
  `corpus_*` / `kaikki_example`.
- **One-time kaikki re-import, automatic:** on the first boot, bootstrap sees
  the old sense shape in `kaikki_entry` (no `form_of` key) and TRUNCATEs +
  reloads it (~79 400 rows). While it runs, kaikki lookups on `/inflections`,
  `/ipa`, `/tts` wait on the table lock — expect a minute or two of slow
  kaikki calls right after deploy. Verify after: the boot log shows the
  kaikki import once, and the next restart skips it.
- Old `/definitions` and `/examples` cache rows are retired by a key version
  and deleted by the same migration (DECISIONS-MADE.md); no manual purge.
- Rollback: `alembic downgrade` recreates the tables and TRUNCATEs
  `kaikki_entry` so the old bootstrap re-imports; tatoeba/leipzig data would
  have to be re-imported from upstream.

### Blocked — needs you, 2 criteria (SX25, SX35)

The dev stack has **no gateway** (`caddy` not running), and `smia-backend`
answers 401 to a plain browser, so the `/smia/` try-it page could not be
driven. Check by hand behind the gateway:
- the kind selector lists `expressions` and `definitions`, not `examples`;
  selecting `expressions` prefills a body that returns 200 unchanged; its
  provider picker offers ordbokene, lexin, kaikki, dictcc_api, dictcc_static;
- a "PoS hint" select beside Kind/Provider: "— none —" + 13 canonical
  values; `definitions` prefills `"pos": "verb"`; "— none —" removes `pos`
  and Send → 200; typing `"pos": "adjektiv"` switches the select, `"adj"`
  shows "— none —" plus a not-canonical note; disabled with a note for
  `translations`, hidden for `links`.

### Live flows (curl `POST /smia/<kind>` with `lang` omitted, or the try-it page)

- `/examples` → 404; `GET /providers` has `expressions`, no `examples`,
  `tatoeba`, `leipzig`.
- `/definitions stille ordbokene`: one verb candidate (`legge fram` with 3
  examples); an `adverb` candidate with `snøen falt tett og stille`; examples
  lowercase, no final dot.
- `/definitions å stille opp lexin`: one `stille opp` candidate, second item
  `complement:"for"`.
- `/definitions rett kaikki`: English glosses, `dish, course…` with
  `tre retters middag` / `three-course meal`; no `Kunden har alltid rett`.
- `/definitions fyr dictcc_static` with `lang_from` → 400 naming the retired
  field.
- `/expressions ta ordbokene`: > 10 expressions incl. `ta seg inn` with its
  two senses; `/expressions stille dictcc_api`: `å stille om til noe`,
  `Stille vann har dypest grunn.` (label `proverb`), `å stille om` with
  `audio: true`.

### Known / accepted

- **Three criteria corrected in place** in `acceptance.md` (SX06 `ling.`
  label from the dump, SX11 every `ta` sense has examples upstream, SX34
  Google returns no nb→de dictionary data, so no `de` item).
- **SE7 re-homing keeps participle senses**: ordbokene's verb `stille`
  "brukt som adjektiv" node (`hun er godt stilt`) lands in the `adjektiv`
  candidate, now **last** rather than first. It is arguably a sense of `stilt`,
  not `stille` — if you don't want it there, that's a design change (backlog).
- kaikki fills only **multi-word** `derived` terms; `loddrett`/`godta` stay
  bare though they have entries (spec + SE12 annotated).
- **Spec-sync hazard: NOT archived.** Archive after `smia-provider-unification`,
  `provider-contract-unify`, `definitions-split` and `ordbokene-definitions`.
- 9 NST/IPA tests fail in dev because `nst_lexicon.pos` is empty in the dev
  DB — pre-existing, identical on the parent commit.

---

## stabbur rehaul to match new smia api — `stabbur-senses-model` (stabbur)

### Deploy — the one-time senses migration (task 1.2, D172)

Runs by itself when `stabbur-backend` starts on the new image (`alembic
upgrade head` behind the readiness flag). **It is one-way: its downgrade
refuses.** The off-host daily dump from before the deploy is the only way
back, so check that the latest dump exists before you deploy.

- **Word and expression notes:** every translation and every example is
  folded into **one sense** per note — `definition[lang]` holds that
  language's translations joined with ` / ` (`car / automobile`), and the
  sense's examples are the old sentences. Their `translations` list is then
  emptied. A note with neither gets no sense.
- **Listening, pronunciation and grammar notes: their examples are DELETED**
  (your approval, 2026-12-10). Their translations are kept unchanged.
- `lemma` is renamed `headword`; values are not rewritten (no `å` added).
- The notes count is checked equal before and after; a mismatch aborts the
  migration.
- A second migration in the same deploy (`4a7d9e1c2b36`) drops the three
  Examples settings and moves "Triage prefilling → Run providers" into the
  new Prefill settings; your stored choice is carried over.
- **Card building stays suspended** — `GET /api/notes` no longer returns
  `lemma`/`examples`, and word notes return no `translations` (builder break
  accepted, SM11).

### Fix pass (2026-12-14) — NOT agent-verified: run these live

The fix pass (c39e212fd: FIXES #1–5, #8–10, #12–14) was **archived unverified**
at your direction: no browser test ran and the DB-backed pytest was not run on
it. Run `cd stabbur && PYTHONPATH=../libs python3 -m pytest -q` (as the `stabbur`
role, against `stabbur_test`, never as `tunadmin`) before you trust it. The
reviewer read the diff and found nothing blocking.

- **Headword is never recomputed.** Open an old `å ta opp` note: headword stays
  `å ta opp`, the note is not dirty, no autosave. Open a listening,
  pronunciation, grammar and expression note: nothing turns dirty.
- **Typo fix in the text** of a note with an agreed headword leaves the headword alone.
- **Headword keeps its article as smia writes it**: gate → Use `en tank` → Continue;
  the field reads `en tank`, text still `tanken`; definitions, expressions, IPA
  and audio all query `en tank` (network panel). This replaces the old
  "headword `tank`" behaviour and the old SM-B02.
- **Gate off**, text `ta opp`: queried as written; the headword is taken from the
  first `/inflections` candidate.
- **Merge**: an example differing only in case is appended, not dropped.
- **Definition languages**: a definition with `fr` (or any key) shows a row.
- **Watch for** (reviewer, unverified): two gate rows for one reading if one
  provider returns a bare noun and another `en tank`; gate off + a PoS with no
  paradigm leaves the headword empty.
- **Later builder package:** migrated notes keep their old `updated_at`; the
  adapted builder must do one full re-pull.
- Not tested at all: every other criterion (SM-A…SM-F outside the fix scope) is
  **built, not agent-verified (operator scope)**; SM-D08 cannot be shown on dev data.

### Spec archive of the smia changes (2026-12-14)

All eight smia changes were archived with spec sync, in dependency order,
`openspec validate --specs` passing after each (16/16). `openspec archive`
refused the overlapping deltas, so the specs were merged by hand through the
sync skill; incomplete tasks were archived as-is (provider-contract-unify 28/29,
ipa-afterfixes 25/27, inflections-afterfixes 13/14). Skim the main specs
under `smia/openspec/specs/` for these **known stale spots**: translate-api's
first two requirements (still `{text, context?}` candidates), older tts-api
scenarios (synthetic dict.cc voice, `{text, lang}` request shapes), and
smia-ui's TBD Purpose. `examples-api` was deleted (all requirements removed by
senses-and-expressions); candidate-contract's `/definitions` gender text was
edited to match that change's design.
