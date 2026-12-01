# Acceptance — smia-provider-unification

Verified against the dev stack by calling smia's `/examples` (and later
kinds) directly — curl with `INTERNAL_TOKEN` against `smia-backend` — and,
for stabbur-visible criteria, in the browser (claude-in-chrome). A unit test
passing on its own is not a pass. The dev container must be rebuilt from the
change's code first (on 2026-12-01 the running dev image predated
`examples-sentence-normalisation`).

## Cross-type contract (X1–X3)

- **C01** For every `/examples` provider, a lookup that returns ≥1 candidate
  has exactly one candidate with `best: true`; no other candidate has
  `best: true`.
- **C02** `POST /examples {text:"få", provider:"kaikki", limit:10, pos:"adjektiv"}`
  and the same with `pos:"verb"`: the two sets of `example` values are equal.
- **C03** `pos:"noun"` (not canonical) → HTTP 4xx.
- **C04** No candidate from any `/examples` provider has a `pos` outside
  `substantiv|adjektiv|verb|adverb|preposisjon|konjunksjon`.

## Examples — shape (E1, E2)

- **E01** For each of `kaikki`, `ordbokene`, `lexin`, `tatoeba`, `leipzig`
  (leipzig only if imported in dev), a word returning ≥1 candidate: every
  candidate has `example` and none has `text`.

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
- **K11** `{text:"få", pos:"adjektiv", limit:10}`: the `best:true` candidate
  is the first one.
