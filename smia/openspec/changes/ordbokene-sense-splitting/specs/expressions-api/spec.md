# Spec Delta

## MODIFIED Requirements

### Requirement: ordbokene serves the expressions printed in the word's own articles
For `provider=ordbokene`, the candidates SHALL be the `sub_article` nodes, at any depth, of the articles whose lemma equals `headword` by the `/definitions` exact-lemma rule. No request SHALL be made beyond those article fetches.
- `expression` SHALL be the sub-article's lemma, with an alternatives slot `[a|b]` written `a/b`, as one candidate.
- Each definition node of the sub-article with its own explanation SHALL be one item, by the `/definitions` rules for ordbokene: split on `;` only, never merged, comparison pointers dropped, prefixes and `brukt som` notes kept in the text, no `labels`.
- An explanation that is only a "Se: …" cross-reference SHALL NOT become a definition.

#### Scenario: Every printed expression, no pos
- **WHEN** `POST /expressions {query:"ta", provider:"ordbokene"}` is called
- **THEN** more than 10 candidates are returned, including `ta av`, `ta for seg`, `ta seg inn` and `ta over`, and none carries `pos`

#### Scenario: One expression, two definitions
- **WHEN** the same call is made
- **THEN** exactly one candidate has `expression: "ta seg inn"`, and its `definitions` is `[{definition:{nb:["komme seg inn"]}, examples:[{nb:"de tok seg inn gjennom vinduet"}]}, {definition:{nb:["få igjen krefter","samle seg"]}, examples:[{nb:"ta seg inn etter VM"}]}]`

#### Scenario: A definition with no examples is kept
- **WHEN** `POST /expressions {query:"stille", provider:"ordbokene"}` is called
- **THEN** `den stille uke` has an item whose first `definition.nb` entry begins `uka fra palmesøndag til påskeaften` and that has no `examples`

#### Scenario: Slots merged, cross-references dropped, own page only
- **WHEN** the same call is made
- **THEN** exactly one candidate is `stille klokka etter noe/noen`, no `expression` contains `[` or `|`, no `definition.nb` entry begins `Se:`, and `stille sitt lys under en skjeppe` is absent

#### Scenario: Commas and prefixes kept
- **WHEN** `POST /expressions {query:"være", provider:"ordbokene"}` is called
- **THEN** `være eller ikke være` has an item with `definition.nb` `["brukt substantivisk: det å eksistere eller ikke eksistere","livsviktig sak","liv eller død"]`
