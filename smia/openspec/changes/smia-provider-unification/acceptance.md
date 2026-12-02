# Acceptance — smia-provider-unification

Verified against the dev stack by calling smia's `/examples` (and later
kinds) directly — curl with `INTERNAL_TOKEN` against `smia-backend` — and,
for stabbur-visible criteria, in the browser (claude-in-chrome). A unit test
passing on its own is not a pass. The dev container must be rebuilt from the
change's code first (on 2026-12-01 the running dev image predated
`examples-sentence-normalisation`).

## Cross-type contract (X1–X3)

- **C01** For every `/examples` provider, no candidate carries a `best`
  field. *(The best-pick criteria for the other kinds are added when they are
  walked.)*
- **C02** `POST /examples {text:"få", provider:"kaikki", limit:10, pos:"adjektiv"}`
  and the same with `pos:"verb"`: the two sets of `example` values are equal.
- **C03** `pos:"noun"` (not canonical) → HTTP 4xx.
- **C04** No candidate from any `/examples` provider has a `pos` outside
  `substantiv|adjektiv|verb|adverb|preposisjon|konjunksjon`.

## Examples — shape (E1, E2)

- **E01** For each of `kaikki`, `ordbokene`, `lexin`, `tatoeba`, `leipzig`
  (leipzig only if imported in dev), a word returning ≥1 candidate: every
  candidate has `example` and none has `text`.
- **E02** Same lookups as E01: every candidate has `type` ∈
  {`expression`, `example`, `quotation`, `sentence`}; kaikki candidates are
  only `example`/`quotation`, ordbokene only `expression`/`example`.

- **E03** `{provider:"ordbokene", text:"stille", limit:3}`: at least 3
  non-expression candidates are returned in addition to every expression
  (expressions ≤ 10), i.e. the expressions do not consume the limit.

## Examples — kaikki (K1–K6)

- **K01** `{text:"få", pos:"adjektiv", limit:10}`: the first candidate has
  `pos:"adjektiv"`, `type:"example"`; every `pos:"adjektiv"` candidate
  precedes every `pos:"verb"` candidate.
- **K02** `{text:"få", pos:"adjektiv", limit:10}`: among `pos:"adjektiv"`
  candidates, those whose `example` contains the whole word `få` precede
  those that do not (e.g. `Hun syntes hun fikk få gaver til jul.` before
  `De færreste vet om hendelsen.`).
- **K03** `{text:"sol", limit:10}`: no `type:"quotation"` candidate precedes
  a non-quotation candidate.
- **K04** `{text:"buss", limit:10}`: one candidate has `example`
  `Jeg gråter heller i en Mercedes enn på bussen, for å si det sånn.` and a
  `translation` beginning `I'd rather cry in a Mercedes`; no candidate's
  `example` contains `Hærland` or begins `I'd`.
- **K05** `{text:"få", limit:10}` (and `angre`): no candidate's `example`
  begins with `Pray,` or `The best is good enough` / `Therefore, repent`; the
  Norwegian `Be, så skal dere få.`-sentence appears with its English as
  `translation` (limit permitting — use `pos:"verb"`).
- **K06** `{text:"kamel", limit:10}`: a candidate has `example`
  `Enpuklet kamel.` and `translation` `dromedary`.
- **K07** `{text:"bar"}` and `{text:"ottoman"}`, `limit:10`: no candidate's
  `example` contains `http` or `ISBN`.
- **K08** `{text:"mannen", limit:10}`: non-empty; at least one candidate is
  an example kaikki files under `mann` (carries `pos:"substantiv"`).
- **K09** `{text:"mann", limit:10, pos:"substantiv"}`: the candidate
  `Gå ned med mann og mus.` carries `translation` `Be lost with all hands`,
  `sense` `A human being, person`, `pos` `substantiv`, `type` `example`.
- **K10** Full-text: the builder picks a word with no kaikki entry of its own
  that occurs in another entry's example text (recorded in DECISIONS-MADE);
  the lookup returns that sentence, without `pos` and without `sense`.
- ~~K11~~ withdrawn (no `best` on `/examples`, E4).

## Examples — ordbokene (O1–O7)

All with `provider:"ordbokene"`, `text:"stille"`, `limit:10` unless stated.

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
- **O08** `text:"mannen"`: non-empty, candidates carry `pos:"substantiv"`
  (ordbokene resolved the inflected form to `mann`).
- **O09** With `pos:"adjektiv"`: candidates from VERB articles carry
  `pos:"verb"`; candidates from the ADJ article carry `pos:"adjektiv"`.

## Examples — lexin (L1–L6)

All with `provider:"lexin"`, `text:"stille"`, `limit:10` unless stated.

- **L01** No candidate's `example` is `Stille opp i en konkurranse.`,
  `Stille opp for vennene sine.`, `Stille inn radioen.`, `Stille ut
  malerier.` or `Framstille en atombombe.`.
- **L02** `text:"stille opp"`: `Stille opp i en konkurranse.` is a candidate
  with `pos:"verb"`, `type:"example"`.
- **L03** A candidate has `type:"expression"`, `example` `Holde stille om
  noe.`, `sense` `ikke avsløre noe`; another has `example` `Ti stille!`,
  `sense` `vær stille!`. No `expression` `example` ends with `)`.
- **L04** With `pos:"adjektiv"`: no `type:"example"` precedes a
  `type:"expression"`; among examples, every `pos:"adjektiv"` one precedes
  every `pos:"verb"` one.
- **L05** With `pos:"verb"`: `Stille krav.` is present with `pos:"verb"` and
  `sense` `framføre, rette`.
- **L06** `text:"stilte"`: non-empty, all candidates come from `stille`
  entries (resolved through `mor`).
- **L07** No lexin candidate carries `translation`.

## Examples — tatoeba (T1–T5)

Requires the tatoeba import re-run with links, English sentences and tags.

- **T01** `{provider:"tatoeba", text:"rett", limit:10}`: `Du har rett.` is a
  candidate with `translation` `You're right. / You are right.`, `type`
  `sentence`, `source` `tatoeba`, no `pos`.
- **T02** `{text:"stille", limit:10}`: `Hun er en stille kvinne.` (if
  returned) has `translation` `She is a quiet woman.`; every candidate has
  `type` `sentence` or `expression` and no `pos`.
- **T03** `{text:"stille", limit:10}`: no `sentence` candidate lacking the
  whole word `stille` precedes one containing it.
- **T04** The builder finds a word occurring in a Tatoeba sentence tagged
  `idiom` or `proverb` (recorded in DECISIONS-MADE); that lookup returns the
  sentence as `type:"expression"`, before every `type:"sentence"`.
- **T05** `{text:"stille", limit:10}` with `pos:"verb"` and with
  `pos:"adjektiv"`: identical responses.
- **T06** A sentence with no English link (builder picks one, recorded)
  comes back without `translation`.

## Examples — leipzig (Z1–Z4)

Requires leipzig imported in dev (at least one 1M archive, or the official
10K samples; builder records which) with `co_n`.

- **Z01** `{provider:"leipzig", text:"stille", limit:10}`: ≥1 candidate has
  `type:"expression"`; `Stille opp.` is one (if present in the imported
  data), with `expression_examples` of 1–3 sentences each containing
  `stille opp`; no expression is `Å stille.`, `Har stille.` or ends in
  punctuation-only partner. At most 5 expressions.
- **Z02** Same lookup: no `type:"sentence"` precedes a `type:"expression"`.
- **Z03** Same lookup: no candidate's `example` contains `Foto:`,
  `Illustrasjon:`, `Kopier lenkeadresse`, or matches `^\d{1,2} \w+ \d{4}
  \d{1,2}:\d{2}`.
- **Z04** `{text:"mann", limit:10}`: no sentence containing only `mannen`/
  `menn`/`mennene` precedes one containing the whole word `mann`; at least
  one inflected-form sentence is returned if fewer than 10 exact hits exist
  (builder verifies the data allows this, else picks a word that does).
- **Z05** Every sentence candidate has `source` ∈ {`web_2020`, `news_2013`,
  `wikipedia_2014`}, no `pos`, no `translation`.
- **Z06** `{provider:"tatoeba", text:"mann", limit:10}`: same ordering
  property as Z04 (today `Mannen …` sentences come first).

## Examples — inflected queries, every provider

- **I01** For each of `kaikki`, `ordbokene`, `lexin`, `tatoeba`, `leipzig`:
  `{text:"mannen", limit:5}` returns ≥1 candidate.
