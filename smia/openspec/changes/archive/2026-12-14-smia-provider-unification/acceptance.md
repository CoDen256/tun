# Acceptance — smia-provider-unification

Verified against the dev stack by calling smia's `/examples` (and later
kinds) directly — curl with `INTERNAL_TOKEN` against `smia-backend` — and,
for stabbur-visible criteria, in the browser (claude-in-chrome). A unit test
passing on its own is not a pass. The dev container must be rebuilt from the
change's code first (on 2026-12-01 the running dev image predated
`examples-sentence-normalisation`).

**Reading these criteria** (added by the 2026-12-06 unification review): a
**request** body writes `pos` as a scalar hint (`pos:"adjektiv"`); where a
criterion writes `pos:"X"` of a **candidate**, it means the candidate's `pos`
**list** contains `X` — `pos` is always a list (`candidate-contract`). Every
request's identifying field is `query`; no request carries `text`, `word` or
`gender`. A candidate's gender, where one is reported, is an article
(`en`/`ei`/`et`/`en/ei`).

## Cross-type contract (X1–X3)

- **C01** For every provider of every kind, no candidate carries a `best`
  field (X1 amended to order-only, 2026-12-02). *(Originally: for every `/examples` provider; best-pick criteria for the other kinds were to be added when they are
  walked.)*
- **C02** `POST /examples {query:"få", provider:"kaikki", limit:10, pos:"adjektiv"}`
  and the same with `pos:"verb"`: the two sets of `example` values are equal.
- **C03** `pos:"noun"` (not canonical) → HTTP 4xx.
- **C04** No candidate from any `/examples` provider has a `pos` outside
  `substantiv|verb|adjektiv|adverb|preposisjon|konjunksjon|subjunksjon|pronomen|determinativ|interjeksjon|egennavn|tallord|uttrykk`
  *(vocabulary widened from six to thirteen values, 2026-12-02, IF8).*

## Examples — shape (E1, E2)

- **E01** For each of `kaikki`, `ordbokene`, `lexin`, `tatoeba`, `leipzig`,
  `dictcc_api` (leipzig only if imported in dev), a word returning ≥1
  candidate: every candidate has `example` and none has `text`; no candidate
  of any provider carries a field named `translation` (singular) — only
  `translations` (E2 amended, 2026-12-02).
- **E02** Same lookups as E01: every candidate has `type` ∈
  {`expression`, `example`, `quotation`, `sentence`}; kaikki candidates are
  only `example`/`quotation`, ordbokene only `expression`/`example`,
  dictcc_api only `expression`.

- **E03** `{provider:"ordbokene", query:"stille", limit:3}`: at least 3
  non-expression candidates are returned in addition to every expression
  (expressions ≤ 10), i.e. the expressions do not consume the limit.

## Examples — kaikki (K1–K6)

- **K01** `{query:"få", pos:"adjektiv", limit:10}`: the first candidate has
  `pos:"adjektiv"`, `type:"example"`; every `pos:"adjektiv"` candidate
  precedes every `pos:"verb"` candidate.
- **K02** `{query:"få", pos:"adjektiv", limit:10}`: among `pos:"adjektiv"`
  candidates, those whose `example` contains the whole word `få` precede
  those that do not (e.g. `Hun syntes hun fikk få gaver til jul.` before
  `De færreste vet om hendelsen.`).
- **K03** `{query:"sol", limit:10}`: no `type:"quotation"` candidate precedes
  a non-quotation candidate.
- **K04** `{query:"buss", limit:10}`: one candidate has `example`
  `Jeg gråter heller i en Mercedes enn på bussen, for å si det sånn.` and a
  `translations.en` beginning `I'd rather cry in a Mercedes`; no candidate's
  `example` contains `Hærland` or begins `I'd`.
- **K05** `{query:"få", limit:10}` (and `angre`): no candidate's `example`
  begins with `Pray,` or `The best is good enough` / `Therefore, repent`; the
  Norwegian `Be, så skal dere få.`-sentence appears with its English as
  `translations.en` (limit permitting — use `pos:"verb"`).
- **K06** `{query:"kamel", limit:10}`: a candidate has `example`
  `Enpuklet kamel.` and `translations.en` `dromedary`.
- **K07** `{query:"bar"}` and `{query:"ottoman"}`, `limit:10`: no candidate's
  `example` contains `http` or `ISBN`.
- **K08** `{query:"mannen", limit:10}`: non-empty; at least one candidate is
  an example kaikki files under `mann` (carries `pos:"substantiv"`).
- **K09** `{query:"mann", limit:10, pos:"substantiv"}`: the candidate
  `Gå ned med mann og mus.` carries `translations.en` `Be lost with all hands`,
  `sense` `A human being, person`, `pos` `substantiv`, `type` `example`.
- **K10** Full-text: the builder picks a word with no kaikki entry of its own
  that occurs in another entry's example text (recorded in DECISIONS-MADE);
  the lookup returns that sentence, without `pos` and without `sense`.
- ~~K11~~ withdrawn (no `best` on `/examples`, E4).

## Examples — ordbokene (O1–O7)

All with `provider:"ordbokene"`, `query:"stille"`, `limit:10` unless stated.

- **O01** No candidate's `sense` contains `$`, and none contains `brukt som`.
- **O02** With `pos:"verb"`: a candidate `Tablettene stilte de verste
  smertene.` has `sense` `stanse, stagge`.
- **O03** With `pos:"adverb"`: `Jeg prøvde å gå stille i trappa.` (or another
  example from the ADJ article's `brukt som adverb:` block) is present with
  `pos:"adverb"`, `type:"example"`.
- **O04** At least one candidate has `type:"expression"`; `Gå stille i
  dørene.` is one, with `sense` containing `fare varsomt fram` and an
  `expression_examples` array (≥1 entry); that array's sentences do not also
  appear as separate candidates.
- **O05** No `type:"example"` candidate precedes a `type:"expression"` one.
- **O06** With `pos:"adjektiv"`: among `type:"example"` candidates, every
  `pos:"adjektiv"` one precedes every other `pos`; an adjective example such
  as `Et stille hav.` or `Det er et stille og fredelig sted.` appears (today
  only VERB-article examples fit in 10).
- **O07** With `pos:"verb"`: `Jeg stiller som kandidat ved valget.` appears
  with a single space between `stiller` and `som`.
- **O08** `query:"mannen"`: non-empty, candidates carry `pos:"substantiv"`
  (ordbokene resolved the inflected form to `mann`).
- **O09** With `pos:"adjektiv"`: candidates from VERB articles carry
  `pos:"verb"`; candidates from the ADJ article carry `pos:"adjektiv"`.

## Examples — lexin (L1–L6)

All with `provider:"lexin"`, `query:"stille"`, `limit:10` unless stated.

- **L01** No candidate's `example` is `Stille opp i en konkurranse.`,
  `Stille opp for vennene sine.`, `Stille inn radioen.`, `Stille ut
  malerier.` or `Framstille en atombombe.`.
- **L02** `query:"stille opp"`: `Stille opp i en konkurranse.` is a candidate
  with `pos:"verb"`, `type:"example"`.
- **L03** A candidate has `type:"expression"`, `example` `Holde stille om
  noe.`, `sense` `ikke avsløre noe`; another has `example` `Ti stille!`,
  `sense` `vær stille!`. No `expression` `example` ends with `)`.
- **L04** With `pos:"adjektiv"`: no `type:"example"` precedes a
  `type:"expression"`; among examples, every `pos:"adjektiv"` one precedes
  every `pos:"verb"` one.
- **L05** With `pos:"verb"`: `Stille krav.` is present with `pos:"verb"` and
  `sense` `framføre, rette`.
- **L06** `query:"stilte"`: non-empty, all candidates come from `stille`
  entries (resolved through `mor`).
- **L07** No lexin candidate carries `translations`.

## Examples — tatoeba (T1–T5)

Requires the tatoeba import re-run with links, English sentences and tags.

- **T01** `{provider:"tatoeba", query:"rett", limit:10}`: `Du har rett.` is a
  candidate with `translations` `{en: "You're right./You are right."}`, `type`
  `sentence`, `source` `tatoeba`, no `pos`.
- **T02** `{query:"stille", limit:10}`: `Hun er en stille kvinne.` (if
  returned) has `translations.en` `She is a quiet woman.`; every candidate has
  `type` `sentence` or `expression` and no `pos`.
- **T03** `{query:"stille", limit:10}`: no `sentence` candidate lacking the
  whole word `stille` precedes one containing it.
- **T04** The builder finds a word occurring in a Tatoeba sentence tagged
  `idiom` or `proverb` (recorded in DECISIONS-MADE); that lookup returns the
  sentence as `type:"expression"`, before every `type:"sentence"`.
- **T05** `{query:"stille", limit:10}` with `pos:"verb"` and with
  `pos:"adjektiv"`: identical responses.
- **T06** A sentence with no English link (builder picks one, recorded)
  comes back without `translations`.

## Examples — leipzig (Z1–Z4)

Requires leipzig imported in dev (at least one 1M archive, or the official
10K samples; builder records which) with `co_n`.

- **Z01** `{provider:"leipzig", query:"stille", limit:10}`: ≥1 candidate has
  `type:"expression"`; `Stille opp.` is one (if present in the imported
  data), with `expression_examples` of 1–3 sentences each containing
  `stille opp`; no expression is `Å stille.`, `Har stille.` or ends in
  punctuation-only partner. At most 5 expressions.
- **Z02** Same lookup: no `type:"sentence"` precedes a `type:"expression"`.
- **Z03** Same lookup: no candidate's `example` contains `Foto:`,
  `Illustrasjon:`, `Kopier lenkeadresse`, or matches `^\d{1,2} \w+ \d{4}
  \d{1,2}:\d{2}`.
- **Z04** `{query:"mann", limit:10}`: no sentence containing only `mannen`/
  `menn`/`mennene` precedes one containing the whole word `mann`; at least
  one inflected-form sentence is returned if fewer than 10 exact hits exist
  (builder verifies the data allows this, else picks a word that does).
- **Z05** Every sentence candidate has `source` ∈ {`web_2020`, `news_2013`,
  `wikipedia_2014`}, no `pos`, no `translations`.
- **Z06** `{provider:"tatoeba", query:"mann", limit:10}`: same ordering
  property as Z04 (today `Mannen …` sentences come first).

## Examples — dictcc_api (DC1–DC8)

Live against dict.cc (DENO + ENNO); no import needed.

- **DC01** `{provider:"dictcc_api", query:"stille", limit:10}`: non-empty;
  every candidate has `type:"expression"`; no candidate's `example` is a
  single word (`Stille.`), i.e. dict.cc's 1-word entries are absent.
- **DC02** Same lookup: the candidate `Ti nå stille!` (normaliser may only
  touch capitalisation/final punctuation) carries `translations` equal to
  `{en:"Shut up!", de:"Schweig!/Sei still!"}` (de in dict.cc's order), and
  appears once.
- **DC03** Same lookup: `Sitt stille!` has no `pos`; the candidate for
  `å stille et spørsmål` has `pos:"verb"`; `stille som en mus` has
  `pos:"adverb"`.
- **DC04** Same lookup: no candidate's `example` contains `[`, `]`, `{` or
  `}`; the candidate for `å stille noen opp mot veggen` carries `sense`
  `for å bli henrettet`; the candidate for `å gå stille i dørene` has no
  `sense` (its only bracket is the label `[idiom]`) — no candidate's `sense`
  contains `idiom`, `uform.`, `fig.` or `vulg.`.
- **DC05** Same lookup: the candidate for `å stille om` has `audio:true`;
  the candidate for `å gå stille i dørene` has no `audio` (no Norwegian
  recording on 2026-12-02 — builder re-checks the live data and records a
  substitute pair if it changed).
- **DC06** `{query:"stille", limit:10, pos:"verb"}`: every `pos:"verb"`
  candidate precedes every other; the same request without `pos` returns
  the same set of `example` values; without `pos`, no 3-word phrase
  precedes a 2-word one (dict.cc word-count order).
- **DC07** `{query:"stilte", limit:10}`: returns the same set of `example`
  values as `{query:"stille", limit:10}` (lemma resolution through Ordbank;
  dict.cc itself returns nothing for `stilte`).
- **DC08** `POST /tts {query:"å stille om", provider:"dictcc_api"}`: the
  first candidate's `context` names exactly `å stille om` (not
  `å stille om til noe`) — the audio a DC05 row promises is reachable as
  the first `/tts` candidate.

## Examples — inflected queries, every provider

- **I01** For each of `kaikki`, `ordbokene`, `lexin`, `tatoeba`, `leipzig`, `dictcc_api`:
  `{query:"mannen", limit:5}` returns ≥1 candidate.


/ipa criteria are observed against dev compose, in the smia UI at `/smia/` or with `POST /ipa`. NST must
be imported first: `nb_uttale_tillegg.zip` plus the local `nb_uttale_leksika.zip`.

## /ipa — type-wide (P1–P4)

- **P01:** `POST /ipa {query:"hus", provider:"kaikki"}`.
  - The response is `{provider, query, candidates}` — a flat list, with **no**
    `groups` object.
  - Every candidate carries `dialect`, and candidates appear in the dialect order
    `standard, east, southwest, west, central, north`.
  - At least one `standard` candidate is returned and no candidate carries any
    other dialect (a dialect with no data contributes none).
  - The response has no `mode`, `tokens` (top-level), `joined`, `variety` or `best`
    key.
- **P02:** `POST /ipa {query:"se", provider:"nst"}`. Six candidates are returned, one per
  dialect, each with `ipa: "'seː"`. No candidate lists more than one dialect.
- **P03:** `POST /ipa {query:"tømmer", provider:"nst", pos:"verb"}`.
  - the first `standard` candidate is `{"ipa":"\"tœmːər", "pos":[…"verb"…,"substantiv"…]}`.
  - the second `standard` candidate's `ipa` is `'tœmːər`.
  - The same call without `pos` still returns both.
- **P04:** In every response for P01–P03, no `ipa` value contains `/`, `[`, `]` or `.`.
- **P05:** `POST /ipa {query:"å lyse opp", provider:"nst", pos:"verb"}`. The first
  candidates are:
  - `standard` and `east`: `ɔ "lyːsə 'ɔp`
  - `southwest` and `west`: `ɔ "lyːsɑ 'ɔp`
  - `central` and `north`: `ɔ "lyːs 'ɔp`

  Each carries a `tokens` list of three `{text, ipa}` entries.
- **P06:** `POST /ipa {query:"ta på", provider:"nst"}`: the first `standard` candidate's `ipa` is
  `'tɑː 'poː`. With `query:"ta (på)"`: `'tɑː (pɔ)`. With `query:"se (på noe)"`: an
  `ipa` whose parenthesised part contains no `'` or `"`.
- **P07:** A phrase whose second word is unknown to the provider in some group, e.g.
  `POST /ipa {query:"hus xqzv", provider:"nst"}`. Every group's candidate:
  - contains `…`;
  - carries `partial: true`;
  - is listed after any non-partial candidate.
- **P08:** `POST /ipa {query:"i dag", provider:"kaikki"}` returns kaikki's whole-phrase
  entry, not an assembly. The candidate has no `tokens`.

- **P09:** `POST /ipa {query:"hus", provider:"kaikki"}` (kaikki holds both `/hʉːs/` and
  `[hʉʷːs]`). the first `standard` candidate has `notation: "phonetic"`, and a `phonemic`
  candidate follows it.

## /ipa — nst (P5)

- **N01:** The `/smia/` provider catalogue shows `nst` with a non-zero record count.
- **N02:** `POST /ipa {query:"lyse", provider:"nst", pos:"verb"}`.
  - the first `standard` candidate's `ipa` is `"lyːsə`.
  - `'lyːsə` is present, with `pos` containing `adjektiv`.
- **N03:** `POST /ipa {query:"bacheloren", provider:"nst"}`: the `standard` candidates is
  at least one `standard` candidate is returned, and so is at least one for each of the five other dialects.
- **N04:** `POST /ipa {query:"barnet", provider:"nst"}`: the `standard` candidates include both
  `'bɑːɳə` and `'bɑːrnə`, with neither flagged differently.
- **N05:** `POST /ipa {query:"kjøre", provider:"nst"}`:
  - the first `central` candidate's `ipa` is `"çøːr`;
  - the first `west` candidate's `ipa` is `"çøːrɑ`;
  - the first `standard` candidate's `ipa` is `"çøːrə`.
- **N06:** Length. Standard transcriptions for these words:
  - `rett`: `'rɛtː`
  - `kokken`: `"kɔkːən` and `'kɔkːən`, both present
  - `hest`: `'hɛst`, with no `ː`
  - `lyse`: no `ː` after `s`
  - `samarbeid`: no `ː` after `m`
- **N07:** The length agreement test (task 6.4) runs in `pytest` and passes. It prints
  exact ≥ 85% and over-marks ≤ 0.1% against kaikki.
- **N08:** With `nb_uttale_leksika.zip` moved aside, `import_nst`:
  - still imports the standard lexicon (N1 holds);
  - logs a warning naming the missing file;
  - returns no candidate for `nst`'s five non-standard dialects instead of failing.

## /ipa — kaikki (P6)

- **KI01:** `POST /ipa {query:"vatnet", provider:"kaikki", pos:"substantiv"}`.
  - the first `standard` candidate is `{"ipa":"'ʋatnə", "notation":"phonetic", "pos":[…"substantiv"…]}`.
  - `"ʋatnə`, with `pos` containing `verb`, follows it.
  - With `pos:"verb"`, `"ʋatnə` is first.
  - No `'ʋatnə` candidate appears twice.
- **KI02:** `POST /ipa {query:"karaten", provider:"kaikki"}`.
  - the `standard` candidates contains `ka'rɑːtən` and `ka"rɑːtən`.
  - No `ipa` contains `¹`, `²`, `/`, `[` or `.`.
  - No candidate has a `note` field.
- **KI03:** `POST /ipa {query:"huldre", provider:"kaikki"}`. the `standard` candidates hold
  `'hʉldɾə` (phonetic), then `'hʉldrə` (phonemic).
- **KI04:** `POST /ipa {query:"grønnest", provider:"kaikki"}`. the first `east` candidate's
  `place` is `Fredrikstad`, and no `standard` candidate is returned.
- **KI05:** `POST /ipa {query:"17. mai-toga", provider:"kaikki"}`. An `ipa` contains
  `(ə)`.
- **KI06:** `POST /ipa {query:"V", provider:"kaikki"}`. `candidates` is `[]`.
- **KI07:** For every candidate in KI01–KI05, the `ipa` contains none of the combining
  tone diacritics U+0300, U+0301, U+0302 or U+030C.
- **KI08:** `POST /ipa {query:"å bo", provider:"kaikki"}`. the first `standard` candidate's `ipa`
  starts with `ɔ ` (kaikki's unstressed particle form).

## /ipa — wikipron removed (P7)

- **W01:** On `/smia/`, and in `GET /providers`, the `ipa` provider list does not
  contain `wikipron`.
- **W02:** `POST /ipa {query:"hus", provider:"wikipron"}` is rejected as an unknown
  provider: a 4xx, with the available list not naming wikipron.

## /ipa — ipadict removed (P8)

- **D01:** `GET /providers`: the `ipa` list contains neither `ipadict` nor
  `wikipron`. `POST /ipa {query:"hus", provider:"ipadict"}` is rejected as an unknown
  provider.
- **D02:** `providers/open-dict/mp3/` still exists, with 829 files.

## /ipa — tone unknown (P4)

- **P10:** `POST /ipa {query:"abroddene", provider:"kaikki"}`. the `standard` candidates
  contains `aˈbrɔdːənə`, and that string contains no `'` or `"`.

## /ipa — ordbokene removed (P9)

- **R01:** In `GET /providers`, `ipa` does not contain `ordbokene`, and `examples`
  does. `POST /ipa {query:"sjanger", provider:"ordbokene"}` is rejected as an unknown
  provider.

## /ipa — provider set (P7–P10)

- **R02:** In `GET /providers`, `ipa` is exactly `["kaikki","nst"]`. `examples` still
  contains `lexin` and `ordbokene`, and `translations` still contains `lexin`.
- **R03:** `POST /ipa {query:"garasje", provider:"lexin"}` is rejected as an unknown
  provider.

## /ipa — normaliser endpoint

- **P11:** `POST /ipa/normalize {ipa:"/¹ʋatnə/"}` → `{"ipa":"'ʋatnə"}`.
  `{ipa:"[ˈʋâtnə̌]"}` → `"ʋatnə`. `{ipa:"/aˈbrɔd.də.nə/"}` → `aˈbrɔddənə`.
  `{ipa:"'seː"}` → `'seː`.

## /inflections (IF1–IF9)

All calls are `POST /inflections` with `lang:"nb"`. "First candidate" means
`candidates[0]`.

- **IF01:** `GET /providers` lists `inflections` as exactly `["kaikki","ordbank"]`.
  `{query:"bok", provider:"dictcc_api"}` gets a 4xx unknown-provider error.
- **IF02:** `{query:"bok", provider:"ordbank"}` (the old field) gets a 4xx.
- **IF03:** `{query:"kaste", provider:"ordbank"}`.
  - There is exactly one `verb` candidate. Its `preteritum` and `perfektum` are
    both `kastet/kasta`, and its `presens_partisipp` is `kastende`.
  - It has `perfektum_partisipp`, `perfektum_partisipp_nøytrum` and
    `perfektum_partisipp_flertall`, the last containing `kastede`.
  - No value anywhere contains ` / ` (space-slash-space).
- **IF04:** `{query:"bok", provider:"ordbank"}`.
  - There are exactly two candidates, both `substantiv` with `article:"en/ei"`,
    `sg_def:"boken/boka"` and `lemma:"en/ei bok"`.
  - One has `pl_indef:"bøker"` and the other `pl_indef:"boker"`.
- **IF05:** `{query:"et ting", provider:"ordbank"}`.
  - The first candidate has `article:"et"`.
  - A later candidate has `article` `en` or `en/ei`.
  - `detected` is `{pos:"substantiv", gender:"et", lemma:"ting"}`.
- **IF06:** `{query:"kastet", provider:"ordbank", pos:"verb"}`: the first candidate
  is the verb with `lemma:"kaste"`. The same call with `pos:"substantiv"`: the
  first candidate has `lemma:"et kast"`. Both responses hold the same set of
  candidates. No candidate in either has `lemma:"kastet"`.
- **IF07:** `{query:"kastet", provider:"ordbank"}` (no hint): `detected.pos` equals
  the first candidate's `pos`.
- **IF08:** `{query:"ta på", provider:"ordbank"}`.
  - The first candidate is a `verb` with `lemma:"ta på"`, `presens:"tar på"`,
    `preteritum:"tok på"` and `perfektum:"tatt på"`.
  - `detected.pos` is `verb`.
- **IF09:** `{query:"ta (på)", provider:"ordbank"}`: the first candidate has
  `lemma:"ta"`, `presens:"tar"`, and no slot value contains `på`.
- **IF10:** `{query:"stille om", provider:"ordbank"}`: the first candidate is a verb
  whose `presens` is `stiller om` and whose lemma is `stille om`.
  `{query:"å stille", provider:"ordbank"}`: the first candidate is a verb.
- **IF11:** `{query:"ta opp", provider:"kaikki"}`: the first candidate has
  `lemma:"ta opp"` and `pos:"verb"`.
- **IF12:** `{query:"kaste", provider:"kaikki"}`.
  - The verb candidate has `presens:"kaster"` exactly, and
    `presens_partisipp:"kastende"`.
  - It has `perfektum_partisipp`, but no `perfektum_partisipp_nøytrum` or
    `_flertall` key.
- **IF13:** `{query:"liten", provider:"kaikki"}`.
  - The adjective has `flertall:"små"` and `superlativ:"minst"`.
  - No value contains `lille`, `vesle` or `minste`.
  - No candidate has `lemma:"lita"`.
- **IF14:** `{query:"hus", provider:"kaikki"}`: no candidate is a verb with
  `infinitiv:"hus"`, and a verb candidate with `lemma:"huse"` exists.
  `{query:"bok", provider:"kaikki"}`: every noun candidate's `article` is `en/ei`
  or (for `bøk`) its own gender, never a bare `en` fallback on a `bok` lemma.
- **IF15:** `{query:"han", provider:"ordbank"}`: a candidate with
  `pos:"pronomen"` and `paradigm:{}`. `{query:"Oslo", provider:"kaikki"}`: a
  candidate with `pos:"egennavn"`.
- **IF16:** Across every IF call above, no `pos` value falls outside IF8's thirteen,
  and `{query:"bok", provider:"ordbank", pos:"noun"}` gets a 4xx.

