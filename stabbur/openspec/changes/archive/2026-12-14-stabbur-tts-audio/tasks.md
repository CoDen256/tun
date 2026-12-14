# Tasks — stabbur-tts-audio

Acceptance criteria are in `acceptance.md`. Everything visible follows
`mockups/stabbur-tts-prefill.html` 1-1. Builds **after** `smia-pure-client`,
`stabbur-ipa-dialects`, `stabbur-inflections` and `stabbur-examples-types`.

## 1. Audio sheet

- [ ] 1.1 Rename the request field to `query`, send `pos`, and prefix a
      noun's article to `query`, reusing the helper `smia-pure-client` adds
      for `/translations` (SA1)
- [ ] 1.2 Candidate row: phrase once in the headline, `sense` + `voice` on
      the sub-line, no duplication (SA2)
- [ ] 1.3 PoS badge from the `pos` **list** with the article for nouns;
      highlight when the note's PoS is in the list; no badge when the
      candidate has no `pos` (SA2)
- [ ] 1.4 Audio prefill takes `candidates[0]` of the first answering
      provider (SA3)
- [ ] 1.5 Delete `contextPosTag`, `POS_TAG_ALIASES`, `normalizePosTag`,
      `orderByPos` and their call sites, and rewrite `stabbur/CLAUDE.md`'s
      "Part of speech orders candidates" section (SA4)

## 2. Two-stage Prefill

- [ ] 2.1 Split `prefill` into an identification stage and a stage-2 set
      driven by the per-kind setting; keep the current concurrency inside
      each stage (SP1)
- [ ] 2.2 The pause strip: detected summary, Continue prefill, countdown,
      Not now, and the quiet done state (SP2) — `.pstrip` in `ui.css`
- [ ] 2.3 Restart the countdown on a PoS or article edit, with the hint
      (SP2)
- [ ] 2.4 Lemma provenance tag (SP4)

## 3. Settings

- [ ] 3.1 Three keys in `settings_store.py` with defaults (off, 5,
      every choosable kind in stage 2) (SP3)
- [ ] 3.2 Settings → Enrichment block: toggle, delay (shown only when on),
      per-kind segmented choice, `inflections` fixed and disabled (SP3)

## 4. Verify

- [ ] 4.1 pytest for the settings keys and their defaults
- [ ] 4.2 Walk `acceptance.md` 1–24 in dev compose with claude-in-chrome
