# acceptance — stabbur-tts-audio (stabbur)

Verified in dev compose with claude-in-chrome, against a smia built from
`smia/openspec/changes/provider-contract-unify`. Visual details not named
here are fixed by `mockups/stabbur-tts-prefill.html`, implemented 1-1.

## Item — Audio sheet reads the new /tts shape (locked 2026-12-06)

1. On a note with text `rett` and part of speech `adjektiv`, opening the
   Audio sheet shows the `dictcc_api` box with **exactly one** row. Its
   headline is `rett`, its badge reads `adv / adj / subst · en` and is
   highlighted in the same style a matching translations badge uses, and
   its sub-line reads `riktig / direkte / domstol · mtbboy1993`.
2. That same sheet contains no row headed `rett og slett`, `å ha rett`,
   `rett vinkel` or `Kunden har alltid rett.`
3. Changing the note's part of speech to `substantiv` and reopening the
   sheet shows the same single row with the badge still highlighted.
4. Changing it to `verb` shows the same row with the badge **not**
   highlighted (outlined), and the row is still usable.
5. The `kaikki` box's rows carry **no** part-of-speech badge. A kaikki row
   for a word whose sound item has dialect tags shows that dialect on its
   sub-line; a row for a word with a boilerplate filename shows no
   sub-line at all.
6. In the `pygmalion` box, a fuzzy-tier row (e.g. the note `avis`, whose
   recording is of `ei avis`) prints `ei avis` **once** — in the headline —
   with only the dialect on the sub-line.
7. `forvo` and `filmot` still appear as links at the foot of the sheet,
   not as provider boxes, and open externally.
8. Pressing Play on the dict.cc row plays audio; pressing Use attaches it
   and the row shows as used.
9. In the browser's network panel, the `/api/enrich/tts` request body for
   a `substantiv` note `fyr` whose inflections article is `et` carries
   `query: "et fyr"` and `pos: "substantiv"`, and **no** `gender` field;
   for the `adjektiv` `rett` note it carries `query: "rett"` and
   `pos: "adjektiv"`.
10. Running Prefill on a note with no audio, with `rett` as its text and
    `adjektiv` as its PoS, attaches the one dict.cc recording (before this
    change it attached nothing).
11. `grep -c 'contextPosTag\|POS_TAG_ALIASES\|normalizePosTag\|orderByPos'
    stabbur/ui/ui.js` is `0`, and every sheet (translations, IPA,
    inflections, examples, audio) still renders candidates.

## Item — Two-stage Prefill (locked 2026-12-06)

12. With two-stage prefill **off** (the default), pressing Prefill on a
    fresh note fills every field as it does today and shows no strip.
13. With it **on** and the delay at 5 s, pressing Prefill on a note whose
    text is `å stille om`: the lemma, part of speech and the verb paradigm
    fill first; a strip appears naming what was detected, offering
    **Continue prefill** and counting down; and the IPA, Translations,
    Examples and Audio fields are still empty while it counts.
14. Letting the countdown reach zero starts stage 2: IPA, translations,
    examples and audio fill, each with its provider provenance, and the
    strip ends in a quiet state naming what filled what.
15. Repeating 13 and pressing **Continue prefill** at 3 s remaining starts
    stage 2 immediately.
16. Repeating 13 and changing the part of speech while it counts: the
    countdown restarts from 5 s, the strip says so, and no stage-2 field
    has filled.
17. Repeating 13 on a `substantiv` note and editing the article while it
    counts restarts the countdown the same way.
18. Repeating 13 and pressing **Not now**: the countdown stops, no stage-2
    field fills, and **Continue prefill** still works afterwards.
19. The Lemma field shows a provenance tag naming what filled it, in the
    same style as the other fields' tags.

## Item — the setting (locked 2026-12-06)

20. Settings → Enrichment shows **Two-stage prefill** off, with no delay
    field visible and the per-kind choices inert.
21. Turning it on reveals a delay field reading 5 and four editable
    Stage 1 / Stage 2 choices (`ipa`, `translations`, `examples`,
    `audio`), all reading Stage 2, plus `inflections` shown as Stage 1 in a
    disabled control.
22. Setting the delay to 15, reloading the page, and reopening Settings
    shows 15 (the value is persisted, not per-session).
23. Setting `ipa` to Stage 1 and running Prefill: the IPA field fills
    **before** the strip's countdown starts, and translations, examples and
    audio still wait for it.
24. Turning the toggle back off and running Prefill shows no strip and no
    countdown.

## Item — cross-kind unification, stabbur side (locked 2026-12-06)

25. In the browser's network panel, every enrichment request body —
    inflections, ipa, translations, examples, tts — carries `query` and no
    `text` or `word` key, and the translations request carries `lang_from`
    and `lang_to` and no `from`/`to`.
26. No enrichment request body carries a `gender` key; a noun note's
    requests instead carry the article inside `query`.
27. Every candidate badge in every sheet is built from a `pos` **list**,
    and a candidate whose `pos` is absent renders no badge (rather than an
    empty one).
28. Every gender shown anywhere in the editor is an article (`en`, `ei`,
    `et`, `en/ei`); the strings `m`, `f`, `n`, `m/f` appear in no badge.
29. The IPA sheet shows all six dialect sections in the fixed order even
    when smia returns candidates for only two — the empty ones render as
    empty, from stabbur's own dialect list.
30. `stabbur/CLAUDE.md`'s "Part of speech orders candidates; it never
    filters them" section no longer claims that the ordering is stabbur's
    own, that no `pos` parameter is sent to smia, or that tags are parsed
    out of `context`.
