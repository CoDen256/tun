# Spec Delta

## ADDED Requirements

### Requirement: German case labels are dropped
For `provider=dictcc_api` and `provider=dictcc_static`, on every kind, a label consisting only of grammatical-case markers (`Nom.`, `Akk.`, `Dat.`, `Gen.`, optionally `+`-prefixed) joined by connecting words and punctuation (`auch`, `oder`, `od.`, `meist`, `selten`, `ugs.`, `veraltet`, `pl.`, `im Pl. mit`, `,`, `;`, `/`) SHALL be dropped. A label with any other content is kept whole.

#### Scenario: Akk. dropped
- **WHEN** `dictcc_api` is asked for `stille opp`
- **THEN** the `etw. aufstellen` item has no `labels` containing `Akk.`

#### Scenario: Combinations dropped
- **WHEN** a dict.cc row carries `[Gen., ugs. auch Dat.]`
- **THEN** no label is emitted for it

## MODIFIED Requirements

### Requirement: dict.cc complement entries are senses of the headword
For `provider=dictcc_api` and `provider=dictcc_static`, an entry whose cleaned source term is `headword` followed by a complement tail SHALL contribute to `headword`'s candidates as an item with `complement` = that tail as dict.cc writes it. A complement tail is `OBJ` or `P OBJ`, optionally followed by one parenthesised group (`noe (med noen)`). `OBJ` is one of `noe`, `noen`, `noe/noen`, `noen/noe`. `P` is one word from a closed list of **prepositions** (the builder's, extendable); any other word, an adverb or particle, makes the tail not a complement. No other tail SHALL qualify.

#### Scenario: Preposition and object
- **WHEN** `dictcc_api` is asked for `banne`
- **THEN** the `verb` candidate holds `{definition:{de:"jdn./etw. verfluchen/über jdn./etw. fluchen"}, complement:"over noen/noe"}` beside the `fluchen` item

#### Scenario: Adverb particle is a different verb
- **WHEN** `dictcc_api` is asked for `stille`
- **THEN** no item carries a `complement` starting with `opp`

#### Scenario: The particle verb's own object
- **WHEN** `dictcc_api` is asked for `stille opp`
- **THEN** an item carries `complement: "noe"` with `definition.de` `etw. aufstellen`

#### Scenario: Longer tails do not qualify
- **WHEN** `dictcc_api` is asked for `stille`
- **THEN** no item's `complement` is `noe til rådighet` or `seg tvilende til noe`

#### Scenario: Parenthesised extension
- **WHEN** `dictcc_static` is asked for `ta opp`
- **THEN** one item carries `complement: "noe"` with `definition.de` `etw. aufnehmen`, and another carries `complement: "noe (med noen)"` with `definition.nb` `bringe frem noe til drøfting` and `definition.de` `etw. (jdm. gegenüber) ansprechen/thematisieren`

### Requirement: dict.cc glosses are definition values
A dict.cc `[…]` bracket that is not a register label SHALL be classified as a **gloss** (another word for the entry) or **context**. A gloss SHALL be a definition value: on the Norwegian side in `definition.nb`, on the target side in that pair's language, split on commas. Context SHALL stay in `labels`. This applies to `/definitions` and `/expressions` alike.

A bracket SHALL be a gloss only when every comma-separated part is one or more words of letters (no word limit) (an inner hyphen or apostrophe allowed) with no dot, digit, `+`, `{`, `:` or parenthesis; the first word is not an article, pronoun, preposition or adverb such as `et`, `noen`, `for`, `a`, `sth`, `jdn`, `auch`; no word is capitalised on the Norwegian and English sides; no capitalised word is followed by a lower-case one on the German side; and the part is not a known context or category word (`stjernebilde`, `sjakk`, `Schach`, `food`, `veraltend`, …). The lists are the builder's and may be extended; a wrong classification moves a word between `labels` and `definition`, and never drops it.

#### Scenario: A Norwegian gloss
- **WHEN** `dictcc_api` is asked for `fyr`
- **THEN** no `labels` list contains `mann`, `brann` or `fyrtøy`, and items carry them as `definition.nb`

#### Scenario: Objects and categories stay labels
- **WHEN** `dictcc_static` is asked for `stille` and for `løper`
- **THEN** the `å stille` item has `labels:["et spørsmål","a question"]`, and a `løper` item has `sjakk` and `Schach` in `labels` and in no `definition`

#### Scenario: uvanlig is a gloss
- **WHEN** `dictcc_api` is asked for `svær`
- **THEN** an item has `definition.nb` `uvanlig` and `definition.de` `ungewöhnlich`, and no `labels` list contains `uvanlig`

#### Scenario: A four-word gloss
- **WHEN** `dictcc_api` is asked for `et syn`
- **THEN** an item has `definition.nb` `evne til å se` and `definition.de` containing `Sehkraft`, and no `labels` list contains `evne til å se`

#### Scenario: A long explanation is a gloss
- **WHEN** a dict.cc row's Norwegian side carries the bracket `[person som leder husholdningen ved et hoff eller i et herskapelig hus]`
- **THEN** that text is the item's `definition.nb` and not a label
