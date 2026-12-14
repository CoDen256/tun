# stabbur-senses-model — what should be fixed

Package *stabbur rehaul to match new smia api*. Build paused 2026-12-14 at the
operator's request ("just document what should be fixed"). All six items are
implemented (`143be1007`, `95a19d515`, `91ff8c0a3`, `5e6a0eb58`). The
independent review is done. The independent test run was cut off by a usage
limit **before it wrote any verdicts**. Nothing is archived. The seven smia
changes and the five superseded stabbur changes are still unarchived (SM32).

The operator's own live review is in `BACKLOG.md` under "stabbur ui review"
(uncommitted). That list is new backlog. It is not repeated here.

## Must fix before archiving

1. **The headword is recomputed every time a note opens** (tier-3 per the
   reviewer: it contradicts SM6, SM8 and SM12, and silently rewrites stored
   data).
   - **Where:** `stabbur/ui/ui.js` ~665–671, `deriveLemmaOnOpen`, called
     from `newEditor`.
   - **What happens:** when the stored headword equals the text,
     `deriveLemmaGuess(text)` replaces it and strips `å` and a trailing
     particle. `å ta opp` becomes `ta`. The note turns dirty, triage
     autosave writes it, and the gate shows the derived `ta` as **Used**.
     Stage 2 then queries `ta`.
   - **This is why SM-D04 only half worked.**
   - **Fix:** remove derive-on-open. The headword comes only from the gate
     or smia, and `å` or a particle is never stripped.
2. **Derive-on-open also runs on note types that have no headword.**
   - **Where:** `ui.js` ~665.
   - **What happens:** listening, pronunciation, grammar and expression
     notes get a hidden headword and turn dirty on open.
   - **Fix:** this goes away with #1. Otherwise guard it with
     `typeHas('headword')`.
3. **Editing the text overwrites an agreed headword.**
   - **Where:** `ui.js` ~4758 (text input) and ~3232 (STT Use).
   - **What happens:** `headwordDirty` is false on every reopened note, so
     fixing a typo turns `å stille opp` into `stille`.
   - **Fix:** never let the headword follow the text once one exists.
4. **With the gate off, a particle verb is looked up by its head only.**
   - **Where:** `ui.js` ~3441–3444, the single-phase `prefill()`.
   - **What happens:** `ta opp` is queried as `ta` for inflections,
     definitions, IPA, audio and expressions.
   - **Fix:** query the text as written, or take the first `/inflections`
     headword.
5. **The headword must include the article, exactly as smia returns it.**
   - **Operator directive** (manifest, `59ca7763e`): "HEADWORD SHOULD
     INCLUDE ARTICLE, EXACTLY AS SMIA RETURNS IT!" This agrees with SM8.
   - **Where:** `ui.js` ~3465–3471, `stripArticle`. The code currently
     stores `en tank` as `tank`, which was a tier-2 decision.
   - **Fix:**
     - Store `en tank` and `å kaste` as smia writes them.
     - Do not add the article again for stage-2 queries, since it is
       already in the headword.
     - Amend acceptance SM-B02 in place: the headword reads `en tank`.
     - Mark the tier-2 line in `DECISIONS-MADE.md` as superseded.
     - Add one line to D172.
6. **pytest cannot run.**
   - **What happens:** `stabbur_test`'s tables are owned by `tunadmin`
     after the earlier runs, so the `stabbur` role gets "permission denied
     for table notes". Running as `tunadmin` was refused by the permission
     check.
   - **The suite was last green at `91ff8c0a3`** (535 passed). It has not
     run on `5e6a0eb58`.
   - **Fix:** the operator re-owns the tables, or drops `stabbur_test` and
     lets it be recreated, then runs the suite.
   - **DONE 2026-12-14:** `stabbur_test` was dropped and recreated empty,
     `OWNER stabbur`, with `pg_trgm` installed by `tunadmin` (the `stabbur`
     role has no CREATEDB, so the suite cannot create the database itself).
     The suite creates its own tables as `stabbur`. Never run it as
     `tunadmin` again. The backend image does not ship `tests/`, so run it
     from the host as before.
7. **The acceptance test run is still owed.**
   - The tester got through screenshots and scripts for A, B, C and part
     of D, but recorded no PASS or FAIL. The scripts are in the session
     scratchpad, which is temporary.
   - **Fix:** ~~re-run the tester on all 72 criteria after #1–#5.~~
   - **Operator decision 2026-12-14: only the criteria the fixes touch.**
     That means every criterion on the headword, the gate, single-phase and
     two-phase Prefill, and stage-2 queries (#1–#5, SM-B02 as amended), the
     note-type fields criteria that derive-on-open broke (#2), and the merge
     and definition-language criteria (#8, #9). The builder picks the exact
     list (tier 2) and writes it into `DECISIONS-MADE.md`. Every other
     criterion is archived as **built, not agent-verified (operator
     scope)**. The senses editor (Item C) is reworked in the next batch
     anyway.
   - SM-D08 cannot be shown on dev data, because pygmalion has no `rett`
     recording.
   - The tester may have left settings that are not the defaults. Restore
     them before the test.

### Backlog items folded in here (operator, 2026-12-14)

Two lines of the "stabbur ui review" backlog are the same defect as #4/#5.
They are fixed here and not triaged again:
- "headword should include aa and en/et/ei" → #5
- "en/et works for audio dict_cc but not for defintions and expressions" →
  #4/#5. Stage-2 definitions and expressions must query the headword with
  its article, exactly as audio does. Add a check to the fix-touched
  criteria.

## Should fix (minor)

8. **Merge drops an example that differs only in case.**
   - **Where:** `ui.js` ~1297, `mergeInto`.
   - **What happens:** SM21 says "examples are appended". The incoming
     example's en/de is lost.
   - **Fix:** append unconditionally, or drop only exact `{nb,en,de}`
     duplicates.
9. **Definition languages other than nb, en and de are invisible.**
   - **Where:** `ui.js` ~1247–1252, `SENSE_LANGS`.
   - **What happens:** a migrated `fr` or empty-language line shows as an
     empty row.
   - **Fix:** render every key present. Also lowercase and trim `lang` in
     the migration fold (`5b8e2c7d1f43`:46); `EN` and `en` become separate
     keys.
10. **The spec contradicts the migration on empty definitions.**
    - **What happens:** an examples-only note migrates to
      `definition: {}`, as SM10 requires. The notes-schema delta spec says
      at least one language must be present.
    - **Fix:** amend the spec.
11. **A captured word's gloss goes into a field word notes hide.**
    - **Where:** `routes/captures.py`:113.
    - **What happens:** hover-translate translations are written to a
      promoted **word** note's hidden `translations`. They still feed
      similar-notes and reappear if the type changes.
    - ~~**Needs:** the operator to confirm this, or to send the gloss to the
      sense or tray instead.~~
    - **Operator decision 2026-12-14: do nothing.** No change to the capture
      path or to hover-translate for now. Leave `captures.py` as it is.
12. **Logic copied in two places, which can drift apart:**
    - `DEFAULT_SETTINGS` ↔ `settings_store.SECTION_DEFAULTS`
    - `TYPE_FIELDS` ↔ `NOTE_TYPE_FIELDS`
    - `identityKey` ↔ `similarity.identity_key`
    - `push.py` `_fold_meaning` ↔ the migration's `fold_into_sense`
    - **Fix:** serve the copies from `/api/settings`, import the fold, and
      add one shared test-vector test.
13. **Settings validation is loose.** `definitions.languages` accepts any
    provider and language. Restrict both to known values.
14. **Dead code:**
    - `normalizeInflectionValue`, which now returns its input unchanged;
    - `E.prov.*` writes that are never read (SM16);
    - `INFL_PREFIX_STOPWORDS`, used only by `deriveArticleToken`;
    - `deriveExamplesQuery`, which needs renaming.
15. **Checklist note for the later builder package:** migrated notes keep
    their old `updated_at`. The adapted builder must do one full re-pull.
