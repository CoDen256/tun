# Design

Decisions taken with the operator in the `/tun-design` session of
2026-12-15 (batch `stabbur-ui-review`, package `additional features`). Each
section is one locked item.

## QF1: articles are never part of a lookup

> smia "en/ei utfordring" still doesn't get proccessed by dict.cc, since it
> does not ignore the articles, which it should like the other providers do.
> the same for links forvo and filmot, where it should ignore those articles,
> jut like "aa" in front of verbs, check other providers they have to
> properlyhandle "en/ei" "ei/en", its only for gender prioritization, but not
> for actual query

### Observed (2026-12-15, `parse_query` / `query_variants` at HEAD)

| query | parsed today | dict.cc `/definitions` variants | forvo |
|---|---|---|---|
| `en/ei utfordring` | article `en/ei`, base `utfordring` | `["en/ei utfordring"]` only | `word/en%2Fei%20utfordring` |
| `ei/en utfordring` | verb `ei/en`, particle `utfordring` | `["ei/en utfordring"]` | raw |
| `å komme` | verb `komme` | `["å komme","komme"]` | `word/å%20komme` |

### Decisions

1. **The article set.** A first token is an article when it is `en`, `ei`
   or `et`, or any `/`-joined combination of those three, in any order and
   any count (`en/ei`, `ei/en`, `en/et`, `en/ei/et`). Compared
   case-insensitively. `å` stays the infinitive marker. The two-token minimum
   stays (`en` alone is still a noun).
2. **One rule everywhere.** Query parsing (the article and base form), the
   variant list, and the headword comparison forms (`normalise_phrase`,
   `normalize_match_key`) all use this one set. No provider keeps its own
   prefix list. `ein`/`eit` stay in the match key, as today.
3. **The article is only a hint.** It orders candidates by gender as before.
   It is never sent to a provider and never compared against a headword.
4. **dict.cc** searches the stripped form as well (`en/ei utfordring` →
   `utfordring`), on `/definitions`, `/expressions` and `/tts`.
5. **Links.** forvo and filmot build their URL from the bare form. They drop
   a leading article, `å`, and every parenthesized group, then collapse the
   whitespace. Filmot's phrase quoting applies to what remains (`ta farvel` →
   `"ta farvel"`, `utfordring` unquoted).
6. **Audit.** The builder checks every registered `/definitions`,
   `/expressions`, `/tts`, `/ipa` and `/inflections` provider with
   `ei/en <noun>` and `en/et <noun>` queries and fixes any that still send
   the article. One test per provider.

### Cache

Cached answers keyed on a slash-article query are wrong. The builder picks
the purge scope, and the deploy step lands in `OPERATOR-CHECKLIST.md`.

## QF2: an optional complement in parentheses is a complement

> smia dict_cc "ta farvel (med noen/noe)" doesn't get complement "med noen/noe"

### Observed (dict.cc dump `no-de.txt`, 2026-12-15)

```
å ta farvel (med noen/noe)   sich [Akk.] (von jdm./etw.) verabschieden
å ta farvel                  Abschied nehmen
å ta farvel med noen/noe     von jdm./etw. Abschied nehmen
å ta farvel med noen         jdm. auf Wiedersehen sagen
```

Rows 3 and 4 already get a complement through AF4. Row 1 is read as a plain
`ta farvel`, because the exact-headword match removes every parenthesized
group. Its sense has no complement.

### Decisions

1. When the term reads `<headword> (<tail>)` and `<tail>` is a complement tail
   by AF4's rule (a preposition from the allowlist followed by the object slot
   `noe`/`noen`/`noe/noen`/`noen/noe`), the item's `complement` is
   `(<tail>)`, **with its parentheses**. The parentheses mark the complement as
   optional and keep it apart from the obligatory `med noen/noe` row (the
   operator's choice). This matches AF2's `noe (med noen)`.
2. This applies to `dictcc_api` and `dictcc_static`, on `/definitions` and
   on `/expressions`. Through the existing DA1.4 rule, such a term stops
   being an `/expressions` candidate of its headword.
3. A parenthesized group that is not a complement tail (`(seg)`, a gloss)
   keeps today's behavior.
4. Merging is unchanged. Items whose complements differ, `(med noen/noe)` vs
   `med noen/noe`, never merge.

### Cache

dict.cc `/definitions` and `/expressions` answers for the affected verbs are
stale. Use the same purge as QF1.

## QF3: a toneless monosyllable is toneme 1 (D174)

Raised while designing stabbur's NA2/NA3 (IPA normalization of stored and
saved notes). The operator expected `/ˈkɑːlv/` → `¹kɑːlv`. At HEAD,
`ipa_notation.normalise` returns `ˈkɑːlv`, by design: `ipa-afterfixes` P4
(the operator's option (a)) made `ˈ` mean "tone unknown", and PA2 said
nothing counts syllables. The operator amended that standard (2026-12-15).

### Decisions

1. A transcription is affected when it has **no whitespace**, **no `¹`/`²`**,
   and **exactly one syllable nucleus**.
2. Counting nuclei: a run of vowel symbols, with their length, diacritics and
   non-syllabic marks, is one nucleus, so a diphthong (`æɪ`, `œʏ`, `ɑʉ`) is
   one. A consonant carrying the syllabic mark (U+0329/U+030D) is a nucleus.
   The exact vowel set is the builder's, from the symbols the providers
   actually emit.
3. An affected transcription with `ˈ` has the `ˈ` replaced by `¹` in place.
   One with no mark gets `¹` prefixed.
4. Never changed: an explicit `¹`/`²` (the circumflex `²suːl` survives),
   polysyllables (`aˈbrɔdːənə` keeps `ˈ`), and multi-word transcriptions,
   where function words carry no stress of their own.
5. It runs where every other notation rule runs, so every `/ipa` provider's
   candidates and `/ipa/normalize` both follow it. smia's `/ipa` cache is
   purged on deploy.

## QF4: ordbokene reports spelling variants

> smia should support alternative written form, vedlegge/legge ved, lyve ljuge
> lyge juge, and stabbur should support alternative spellings of the same word
> (skåre, score, lyve, lyge). Update smia if smia can differentiate between
> alternative spelling, if not, then only stabbur should have option to use
> different spelling/headword of smia as a second option

### Observed (ord.uib.no, 2026-12-15)

- `lyve`: ONE article whose `lemmas` are `lyve`, `juge`, `ljuge`, `lyge`.
- `skåre`: ONE article whose `lemmas` are `skåre`, `score`.
- `vedlegge`: its own article. Its definition is a link to the separate
  article `legge ved`.

### Decisions

1. An ordbokene `/definitions` candidate carries `variants: [str]`: the
   article's lemmas other than the one that matched the query, in
   ordbokene's order, without `å`, deduplicated. The field is omitted when
   there are none. Querying `lyge` gives `["lyve", "juge", "ljuge"]`.
2. Only same-article lemmas are variants. `vedlegge` / `legge ved` is two
   articles, so it is not reported. The operator adds such pairs by hand in
   stabbur (operator, 2026-12-15).
3. Ordbank `/inflections`: the builder checks whether Ordbank links spelling
   variants of one lemma. If it does, `/inflections` candidates carry the
   same `variants` field. If it does not, the builder records why in
   `DECISIONS-MADE.md`. No other provider changes.
4. `variants` is data on the candidate. It never changes matching, ordering
   or which candidates are returned.

### Cache

ordbokene `/definitions` answers lack the field until re-fetched. Fold that
into QF1's purge.
