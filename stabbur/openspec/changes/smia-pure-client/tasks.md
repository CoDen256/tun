# Tasks — smia-pure-client

Builds after `smia/openspec/changes/provider-contract-unify`. Grows as
each kind is designed. Acceptance criteria are in `acceptance.md`.

## 1. Translations

- [ ] 1.1 Rename the request fields to `query`/`lang_from`/`lang_to`; send
      `pos`, and prefix a noun's article to `query` (no `gender` field)
      on every `/api/enrich/translations` lookup (design S1); translations
      Prefill waits for inflections when the article is unknown
- [ ] 1.2 Sheet rows: one per smia candidate, unsplit, PoS badge with
      gender, context muted, no best marker — `mockups/translations-sheet.html`
      1-1 (S2)
- [ ] 1.3 Prefill appends smia's leading (pos, gender) group per language, skipping
      duplicates; Force replaces with the picked set (S3)
- [ ] 1.4 Remove `splitAlternatives` / `contextPosTag` / `POS_TAG_ALIASES` /
      `normalizePosTag` / translations `orderByPos` (S4)
- [ ] 1.5 Rewrite `stabbur/CLAUDE.md` "Part of speech orders candidates; it
      never filters them" — ordering is now smia's, stabbur sends `pos`
