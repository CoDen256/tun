# Tasks

## QF1: articles are never part of a lookup

- [x] 1.1 One article set in `norwegian.py` (bare + any `/`-joined combination of en/ei/et), used by `parse_query`, `strip_article_prefix`/`query_variants`, `normalise_phrase`, `normalize_match_key`
- [x] 1.2 dict.cc (`dictcc_api`, `dictcc_static`) searches the stripped form on `/definitions`, `/expressions`, `/tts`
- [x] 1.3 forvo/filmot build links from the bare form (no article, no `å`, no parenthesized groups)
- [x] 1.4 Audit every other provider with `ei/en <noun>` / `en/et <noun>`; fix and add one test per provider
- [x] 1.5 Unit tests for the scenarios in `specs/norwegian-input` and `specs/links-api`
- [x] 1.6 Scoped cache purge on deploy; write the step to `batches/stabbur-ui-review/OPERATOR-CHECKLIST.md` — Alembic `e8a1c3f5b7d2` (runs on boot); checklist step handed to the build orchestrator

## QF2: an optional complement in parentheses is a complement

- [x] 2.1 `_dictcc_terms`: a `(<preposition> <object>)` group right after the headword becomes `complement` with parentheses (both dict.cc providers, `/definitions` + `/expressions`)
- [x] 2.2 Tests: `ta farvel`, `forsone seg`, `holde tett`, and a non-complement parenthesis that is unchanged
- [x] 2.3 Fold the affected dict.cc answers into QF1's cache purge

## QF3: a toneless monosyllable is toneme 1 (D174)

- [x] 3.1 `ipa_notation`: nucleus count; one word + one nucleus + no `¹`/`²` → `¹` (replace `ˈ` or prefix)
- [x] 3.2 Tests: `/ˈkɑːlv/`, `kɑːlv`, `ˈhæɪ`, `aˈbrɔdːənə`, `²suːl`, a multi-word transcription
- [x] 3.3 Purge smia's `/ipa` cache on deploy (step in `OPERATOR-CHECKLIST.md`, before stabbur's NA2) — covered by `e8a1c3f5b7d2`

## QF4: ordbokene reports spelling variants

- [x] 4.1 ordbokene `/definitions`: `variants` from the matched article's other lemmas
- [x] 4.2 Check whether Ordbank links spelling variants. If so, add `variants` to `/inflections` candidates; if not, record why in `DECISIONS-MADE.md` — Ordbank does not link them (separate LEMMA_IDs, no relation file); recorded
- [x] 4.3 Tests: `lyve`, `lyge`, `skåre`, `vedlegge`
- [x] 4.4 Fold ordbokene `/definitions` into QF1's cache purge
