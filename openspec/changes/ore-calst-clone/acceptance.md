# Acceptance criteria — ore-calst-clone

Observed in **dev compose** with claude-in-chrome (desktop window, then resized to about 390 px for phone), plus shell/psql for stored state. No VPS, real phone or TLS needed. The visual contract is `mockups/ore-mockup.html`. Where a criterion says "as in the mockup", compare side by side; a visible difference in layout, component or wording is a failure.

**Audio note.** claude-in-chrome cannot hear. "Plays" means observed through the page's playing state (lit tile or waveform) AND `currentTime` advancing / an AudioBufferSourceNode started, checked via the javascript tool. Never trust a log line.

## Stack and zone

1. `docker compose up` at the root starts `ore-backend` healthy, and `docker compose ps` shows no published port for it. `cd ore && docker compose up` serves Øre on a `127.0.0.1` port with the full catalogue and working audio.
2. `/ore/` without the operator credential is refused by the gateway; with it, the Øre home page loads. The status page and the zone switcher list `ore` with its ear icon.
3. In `psql`, database `ore` and role `ore` exist. The role `ore` cannot connect to the `stabbur` database.
4. With `smia-backend` stopped, Øre's home page, an exercise page and a drill with audio all still work.
5. Inside the container, writing to the mounted `providers` paths fails (read-only).
6. With `postgres` stopped, `/ore/` still loads, a drill plays, the UI shows that results are not being saved, and the health endpoint reports degraded. After restart, answers are stored again.
7. A backup run's log has a dump line for `ore`.

## Home and navigation

8. Home shows exactly the vowel chart, the consonant chart and the four tiles (Word accent, Stress, Intonation, Clusters) as in the mockup. There is no greeting, statistics sentence, Continue card or "Drill my weak spots" card, and no explanatory prose on the page.
9. Clicking `yː` opens the drawer listing its contrasts (including "y: - i:"). Clicking `yː` again closes it. Clicking `iː` while it is open switches the content to `iː`'s contrasts. Esc closes it, and so does a click outside it.
10. Ten rapid clicks across different vowel symbols leave the drawer open on the last-clicked symbol's contrasts. Hovering a symbol opens nothing.
11. At phone width, the drawer is a bottom sheet with a scrim, and the same toggle/switch/close behaviour holds.
12. ⌘K (and `/`) opens search. Typing "bil" lists exercises containing `bil`, each showing its partner word. Typing "y" offers the sound `yː`, and Enter opens its drawer. At phone width, search is full screen.
13. No Vocabulary exercise is reachable: searching "lommebok" (a word that occurs only in vocabulary) or "alphabet" returns nothing. *(Corrected during build: "helg" also occurs in the cluster set "tolk or toll", so it legitimately matches.)*

## Exercise pages

14. "ɪ - i:" lists its word pairs (e.g. `vin`/`vinn`), each word with a play button that plays. No contour sketch appears on the page. The voices panel shows takes per dialect.
15. Tonelag 1C lists `bindene`/`bindende` as a pair, each with a play button and a contour sketch: `bindene` tone 1, `bindende` tone 2, drawn as curves.
16. "seil or speil" and "dunst or dust" open different pages with different word pools. An exercise listed in two lessons (an ø: contrast, e.g. "ø: - ʏ") appears once in search.
17. The intonation page shows trial groups as 3×3 grids as in the mockup. In the katten/trappa group, clicking the header of the take stressing "katten" plays it, and the correct marks fall on (Sitter hunden… / katten), (Ligger katten… / sitter) and (Sitter katten på stolen? / trappa). Clicking a cell plays the question, then the take.
18. The intonation page also shows CALST's oddities as they are: the "Vi." / "Spise." / "Vi skal spise ute." group, and the group whose three rows all have the question "Anne drar om et kvarter.", each with its ✓ under a different take *(corrected during build, 2026-12-01: this read "the single trial"; CALST serves three such trials and the data is kept as-is)*.

## Drills

19. A drill hides the main navigation, shows progress pips, and reveals the dialect and voice played after each answer.
20. **Identify** on `ski`/`sky`: Space replays, 1/2 answers, Enter continues. A wrong answer shows ✕ with the played word and the wrong pick, both replayable. No contour sketch.
21. **Match** on `ski`/`sky`: the tile labelled "ski" lights and plays first, then "sky", then the unlabelled speaker tile. The answer buttons read "ski" and "sky". The javascript tool finds no visible element whose text is exactly "A", "B" or "X".
22. **Write it** on Tonelag 1C: typing `bindende` for `bindene` shows a letter diff and recognises the partner. The feedback shows both `bindene` and `bindende`, each with a play button AND a contour sketch. æ/ø/å buttons insert those letters.
23. **Identify** and **Match** on Tonelag 1C show both words' contour sketches after answering. Whole-set Identify on Tonelag 2A shows the played word's sketch, plus the wrongly picked word's sketch on a miss.
24. **Tone sketch** on Tonelag 1C: picking a contour gives ✓/✕, and the sketches look as in the mockup.
25. **Record & compare** on `bindene`: before recording, the tone-1 contour is visible next to the reference play button, and no grade buttons exist. After recording (grant the fake mic, or use Chrome's fake media device) and stopping, three grade buttons ✕ / ≈ / ✓ appear. Pressing 3 advances to the next item. On "ɪ - i:", no contour appears.
26. **Focus** on the katten/trappa group: the question text is hidden until answering. Picking the take stressing "sitter" for "Ligger katten på trappa?" marks it ✓, and each take then shows its stressed word highlighted. The question and all three takes remain playable.
27. **Which question?**: a take of "Nei, katten sitter på trappa." plays. Picking "Sitter katten på stolen?" for the take stressing "trappa" marks it ✓, and "trappa" is highlighted.
28. Dialect set to Bergen: an Identify round on a vowel contrast reveals Bergen. A cluster drill still plays, and reveals Oslo.
29. With mixed speakers on, ten Identify items of "y - i:" reveal at least two different dialects or voices.
30. Rename one take file inside a disposable dev copy of the corpus mount, then play its item: the error card appears with Retry and Skip, and Skip advances without storing an answer (check the answers table count).

## Summary, progress, settings

31. After a 10-item Identify round with 3 misses, the summary shows the score ring, the per-item bar and the 3 missed items with replay. Pressing M starts a round of exactly those 3 items.
32. A Record & compare round graded 6 ✓, 3 ≈, 1 ✕ shows those counts in its summary and in Progress → By type's Pronunciation line.
33. The answers table holds one row per answered item, with exercise, mode, played word/dialect/voice, choice or grade, correctness and time. After a round, it has grown by exactly the round length.
34. After answering `ski` as `sky` four times out of five, Progress → Weak contrasts lists `ski`/`sky`, with "usually heard as sky", and its drill button starts a round on that pair. The confusion grid shows the ski→sky cell.
35. A sound with answers loses its unpractised outline on home, and a sound without answers keeps it.
36. Set round length 5 in Settings, then reload in a fresh browser profile with the same credential: rounds have 5 items (settings are server-side).
37. Every screen named in the mockup's Jump menu has a real counterpart that matches it at desktop and phone width, in light and dark themes, with no console errors.

## Installable app (added by the operator during build)

38. Chrome devtools → Application → Manifest on `/ore/` shows a valid, installable manifest: name "Øre", `start_url` and `scope` under `/ore/`, `display: standalone`, and the ear icon at 192 and 512 px with no errors. A service worker is registered and active for the `/ore/` scope.
39. The page head carries an apple-touch-icon and the iOS standalone meta tags, the same set shadow uses. A pytest checks the manifest the same way `shadow/tests/test_pwa_manifest.py` does.
