# acceptance — stabbur-inflections (stabbur)

Observed in dev compose in stabbur's triage and note editor (claude-in-chrome), with
smia's `smia-provider-unification` built.

- **SI01:** Create a note with text `et ting` and no PoS, then Prefill.
  - PoS becomes `substantiv`.
  - The article field shows `et`.
- **SI02:** In the network panel, the `/api/enrich/inflections` request for SI01
  carries `"text":"et ting"`, with no `word` and no `lemma`-derived query.
- **SI03:** Create a note with text `kastet` and PoS `substantiv`, then Prefill. The
  noun fields show `kast` / `kastet` / `kast` / `kasta/kastene` (or the forms smia
  returns first for `et kast`), not a verb's forms. Change PoS to `verb`: the
  inflections re-run and the verb fields fill with `kaste`'s forms.
- **SI04:** Create a note with text `ta på` and no PoS, then Prefill.
  - PoS becomes `verb`.
  - The verb fields show `tar på` (presens) and `tok på` (preteritum).
- **SI05:** On a verb note `kaste` after Prefill (ordbank first):
  - the verb group shows four additional inputs after perfektum;
  - presens partisipp holds `kastende`;
  - preteritum holds `kastet/kasta`.
- **SI06:** The PoS picker lists `pronomen`, `subjunksjon`, `determinativ`,
  `interjeksjon`, `egennavn`, `tallord` and `uttrykk` alongside the six existing
  values. Choosing `pronomen` shows "No paradigm for pronomen".
- **SI07:** Settings' inflections provider list shows `ordbank` and `kaikki` only, with
  no `dictcc_api`.
- **SI08:** The inflections suggestion panel for `kastet` shows candidates in smia's
  order. With the note PoS set to `verb`, the first row is the verb `kaste`.
