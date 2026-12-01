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
