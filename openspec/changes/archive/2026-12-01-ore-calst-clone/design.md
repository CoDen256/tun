# Design — ore-calst-clone

## Context

The corpus already exists:
- `smia/providers/calst/calst_manifest.json` (171 MB): 354 exercises × 8 dialects, saturated pools, `tonePattern`/`stressPattern` per word.
- `smia/providers/pygmalion/audio/<Dialect>/*.mp3`: about 54k takes, 5–8 KB each, every in-scope URL present locally. `manifest.jsonl` maps CALST URL → path → sha256.

smia already mounts `providers/` read-only into its own container, so a read-only bind mount of committed data is an established pattern here.

**Measured data facts** (design session 2026-11-30). They shape the decisions below:
- **In scope:** 312 records = 299 distinct exercises: 268 contrast records (255 distinct), 29 clusters, 9 tonelag, 5 stress, 1 intonation.
- **Pool sizes:** contrasts are almost all 20 words (10 pairs), some 2–6. Clusters 8–165 words, stress 70–300, tonelag 22–238.
- **No pairs are stored.** Adjacent wordIDs alone mis-pair, because shared words break adjacency. Sound- and spelling-aware matching with ID adjacency as tie-break pairs 4,680/4,711 contrast words (99.3%), with a few wrong pairs ("h - j": gi/hi, her/jeg). Clusters pair about 88%.
- **Tonelag:**
  - 1A/1B/1C are true minimal pairs (8, 53, 48 pairs).
  - 2A–4B and Stress "2/3 syllables" are classification sets; Stress "Word pairs" has 23 pairs.
  - Tone 1 = `L l r` / `L r` / `m L r`; tone 2 = `Fh1 fh2 r` / `F r`.
  - CALST is not fully consistent (`kaffe` is `F r` in one set and `L r` in another); show what the set says.
- **Contrast and cluster words have no patterns** (0 words).
- **Dialects:**
  - Contrasts have takes in all 8 dialects.
  - Clusters, stress, intonation and Tonelag 1C are Oslo-only.
  - Oslo, Trondheim, Bergen and Sandnessjøen are male-only; the other four are mostly female.
  - 8,264 (word, dialect) entries have no take.
- **Ids:** all 29 cluster exercises have `exercise_id` 0, and some exercises are listed in two lessons (13 duplicate records in the ø: group).
- **Intonation:** the `LAS` pool (the only type crawled) is a flat list of 31 questions and 13 answers with no linkage. The structure lives in type **`LAC`** (`Calst.IntonationExerciseData`):
  - 28 trials, each with 1 question (1 take) and 3 answer takes, exactly one `CAnswer`. *(Corrected during build: 30 trials — the probe keyed by question and folded 26/27 into 25.)*
  - All 8 dialects return the same trials, but only Oslo has audio, and all 58 Oslo takes are already local.
  - `focusWord` is always 0, so the stressed word is read from the take's image name.

  Probed 2026-11-30 with 5 samples per dialect and zero growth, so the trial set is complete.

## Goals / Non-Goals

**Goals:** a 1-1 implementation of `mockups/ore-mockup.html` on the real corpus; server-side results; zero writes to smia's data; zero runtime dependency on smia.

**Non-Goals:**
- Vocabulary exercises and images.
- Automatic scoring of speech (STT or acoustic): Record & compare is self-graded.
- Sentence pitch contours: CALST has no sentence pitch data.
- Any link to stabbur or Mjølnir cards (operator: Øre stands alone; the Pronunciation package owns cards).
- Multi-user (single owner, like shadow, D168).

## Decisions

1. **New project `ore`** (UI "Øre"; `ø` is invalid in hostnames).
   - `ore-backend` under `/ore/`, database and role `ore`, operator zone in the gateway.
   - A python service on `libs/pyservice` (bootstrap, auth, prefix, icon, healthcheck), like smia, stabbur and shadow.
   - *Alternative rejected:* a page inside phonexa. The operator explicitly wants a new project, and phonexa's drills are vowel-formant tools, not exercise playback.
2. **Corpus via read-only bind mount** of `../smia/providers/calst` and `../smia/providers/pygmalion/audio`.
   - *Rejected:* copying the corpus (duplicates about 670 MB in git and splits ownership of the crawl); serving through smia `/tts/<sha>` (smia imports at most 2 takes per word and dialect, and it would add a runtime dependency).
   - The catalogue (exercises, ids, pairs, patterns, trials, take index) is **derived at boot** from the mounted files and held in memory. It is not imported into the database: it is a pure function of committed files, so storing it would put the same value in two places (D151 in spirit).
   - Results reference exercises by the stable Øre id.
3. **Stable exercise ids.** The id is CALST's `exercise_id` when it is non-zero, and (`wrid`, `vwrid`) for the 29 id-0 cluster exercises; the manifest's (`exercise_id`, `wrid`, `vwrid`) triples are all unique.
   - The 13 non-zero ids that appear under two `wrid`s (the ø: sound group, listed in Lessons 7 and 10) have identical pools (verified). They collapse into one exercise with two appearances, giving 299 distinct exercises from 312 records.
   - *Builder asserts at boot that every collapsed pair has identical pools, and fails loudly otherwise.*
4. **Pair reconstruction**, in order:
   1. tonelag/stress: patterns differ and spellings are minimal pairs;
   2. contrasts: match by the contrast's sounds and the spelling (consonant frame for vowel contrasts, vowel frame for consonant contrasts);
   3. ID adjacency as a tie-break;
   4. an override file in `ore/` (committed, hand-edited) has the final say.
5. **Intonation from LAC trials**, crawled by smia (companion change `smia/openspec/changes/calst-intonation-trials`) into `providers/calst/calst_intonation.json`.
   - Groups = trials sharing the same three answer takes (9 × 3 + 1). *(Corrected during build: 10 × 3 — the "+ 1" group has three rows with the same question, one ✓ each.)*
   - The stressed word comes from the image name via a small committed mapping (`naboer_mf` → Naboen, `dra_menneske` → drar, `12.00` → tolv, …).
   - CALST's data is used as it is, including its oddities (operator decision).
6. **Audio is served by Øre** straight from the mount (content-addressed URL by sha256 or path, long cache headers). Takes are chosen per item: the selected dialect, falling back to Oslo; with mixed speakers, any dialect and voice.
7. **Results:** one append-only table of answers (fields per the `ore-progress` spec), plus a single-row settings store (dialect, mixed, autoplay, round length, theme), like shadow's owned settings (D168). Every progress view is computed from the answers table on request; no denormalised counters until measured slow.
8. **Recording** stays in the browser: the take is played back locally and never uploaded; only the self-grade is stored. This keeps a new audio store and the backup set small.
9. **Gateway:**
   - a `/ore/*` site route with the same operator `basic_auth` as every zone (D160);
   - a status-page entry;
   - `libs/icons/ore.svg` (a disc with a gradient and an ear glyph, as in the mockup; D169);
   - the zone switcher lists `ore`.

   No device-plane route is touched.
10. **Cluster:** `ore` is added to `DATABASES` in `postgres/init/bootstrap.sh`, its password derived as `<POSTGRES_PASSWORD>_ore` (D155/D156), and `ore` is added to the backup dump list.
11. **ADR:** a new row in `docs/07-decisions.md` records Øre, the read-only corpus mount, and catalogue-at-boot vs DB.

## Risks / Trade-offs

- **Booting reads a 171 MB JSON** (several seconds, a few hundred MB of RAM). → Serve-before-migrate already covers it: the catalogue loads in the background behind readiness. A builder may pre-derive a compact catalogue cache file at boot (derivable, never committed, tier 2) if memory is a problem.
- **Wrong reconstructed pairs** degrade drills. → The override file, and the exercise page lists unpaired words visibly so mistakes are easy to spot.
- **The corpus changes on re-crawl** (ids stable by construction; pairs may shift). → Results keep the played and chosen words, not pair ids, so history stays meaningful.
- **Female voices are missing for Oslo-only material.** → Mixed speakers affects only what exists; the reveal names what played.
- **iOS/Safari autoplay and recording quirks.** → A visible "tap to play" prompt and an error card; no silent failure.

## Migration Plan

New service, no data migration. Deploy order:
1. Pull.
2. The smia companion change's `calst_intonation.json` is already committed.
3. Rebuild: `postgres-init` creates `ore` on boot (idempotent).
4. `docker compose up -d ore-backend caddy`.

Rollback: stop `ore-backend` and remove the include; the empty `ore` database is harmless.

## Builder's judgment (tier 2)

- Backend framework details, the in-memory catalogue shape, the optional derived cache.
- The exact image-name → word mapping entries beyond those listed.
- The heuristic's thresholds and its override file format.
- The audio URL scheme and cache headers.
- How the mockup's static data is replaced by API calls.

Everything visible is fixed by the mockup.
