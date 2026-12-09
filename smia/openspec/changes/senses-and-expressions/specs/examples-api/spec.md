# Spec Delta — examples-api

The kind is removed (design SE1). Every requirement — those in
`openspec/specs/examples-api/` and those ADDED by the still-unarchived
`smia-provider-unification` and `ordbokene-definitions` deltas — is removed.
Archive this change only after those two are archived.

## REMOVED Requirements

### Requirement: Example lookup returns a short ranked candidate list
**Reason**: `/examples` is removed as a kind (senses-and-expressions SE1). Usage examples belong to the sense they illustrate; fixed expressions are not uses of the word; quotations and free-text occurrences carry no sense of the queried word.
**Migration**: usage examples → `examples` on the `/definitions` sense candidate; fixed expressions → `POST /expressions`; quotations and corpus sentences → none.

### Requirement: Provider set spans dictionary and corpus sources
**Reason**: `/examples` is removed as a kind (senses-and-expressions SE1). Usage examples belong to the sense they illustrate; fixed expressions are not uses of the word; quotations and free-text occurrences carry no sense of the queried word.
**Migration**: usage examples → `examples` on the `/definitions` sense candidate; fixed expressions → `POST /expressions`; quotations and corpus sentences → none.

### Requirement: The leipzig provider is one provider spanning several corpora
**Reason**: `/examples` is removed as a kind (senses-and-expressions SE1). Usage examples belong to the sense they illustrate; fixed expressions are not uses of the word; quotations and free-text occurrences carry no sense of the queried word.
**Migration**: usage examples → `examples` on the `/definitions` sense candidate; fixed expressions → `POST /expressions`; quotations and corpus sentences → none.

### Requirement: Corpus providers match any inflected form of the queried word
**Reason**: `/examples` is removed as a kind (senses-and-expressions SE1). Usage examples belong to the sense they illustrate; fixed expressions are not uses of the word; quotations and free-text occurrences carry no sense of the queried word.
**Migration**: usage examples → `examples` on the `/definitions` sense candidate; fixed expressions → `POST /expressions`; quotations and corpus sentences → none.

### Requirement: Corpus candidates are ranked, and ties are broken without positional bias
**Reason**: `/examples` is removed as a kind (senses-and-expressions SE1). Usage examples belong to the sense they illustrate; fixed expressions are not uses of the word; quotations and free-text occurrences carry no sense of the queried word.
**Migration**: usage examples → `examples` on the `/definitions` sense candidate; fixed expressions → `POST /expressions`; quotations and corpus sentences → none.

### Requirement: Dictionary providers resolve source-specific example encodings
**Reason**: `/examples` is removed as a kind (senses-and-expressions SE1). Usage examples belong to the sense they illustrate; fixed expressions are not uses of the word; quotations and free-text occurrences carry no sense of the queried word.
**Migration**: usage examples → `examples` on the `/definitions` sense candidate; fixed expressions → `POST /expressions`; quotations and corpus sentences → none.

### Requirement: lexin examples provider
**Reason**: `/examples` is removed as a kind (senses-and-expressions SE1). Usage examples belong to the sense they illustrate; fixed expressions are not uses of the word; quotations and free-text occurrences carry no sense of the queried word.
**Migration**: usage examples → `examples` on the `/definitions` sense candidate; fixed expressions → `POST /expressions`; quotations and corpus sentences → none.

### Requirement: Example text is returned as a well-formed sentence
**Reason**: `/examples` is removed as a kind (senses-and-expressions SE1). Usage examples belong to the sense they illustrate; fixed expressions are not uses of the word; quotations and free-text occurrences carry no sense of the queried word.
**Migration**: usage examples → `examples` on the `/definitions` sense candidate; fixed expressions → `POST /expressions`; quotations and corpus sentences → none.

### Requirement: kaikki searches its own lists and its full example text
**Reason**: `/examples` is removed as a kind (senses-and-expressions SE1). Usage examples belong to the sense they illustrate; fixed expressions are not uses of the word; quotations and free-text occurrences carry no sense of the queried word.
**Migration**: usage examples → `examples` on the `/definitions` sense candidate; fixed expressions → `POST /expressions`; quotations and corpus sentences → none.

### Requirement: kaikki ranks by part of speech, form and example type
**Reason**: `/examples` is removed as a kind (senses-and-expressions SE1). Usage examples belong to the sense they illustrate; fixed expressions are not uses of the word; quotations and free-text occurrences carry no sense of the queried word.
**Migration**: usage examples → `examples` on the `/definitions` sense candidate; fixed expressions → `POST /expressions`; quotations and corpus sentences → none.

### Requirement: ordbokene carries part of speech, resolved senses and fixed expressions
**Reason**: `/examples` is removed as a kind (senses-and-expressions SE1). Usage examples belong to the sense they illustrate; fixed expressions are not uses of the word; quotations and free-text occurrences carry no sense of the queried word.
**Migration**: usage examples → `examples` on the `/definitions` sense candidate; fixed expressions → `POST /expressions`; quotations and corpus sentences → none.

### Requirement: ordbokene orders expressions first, then examples by tier
**Reason**: `/examples` is removed as a kind (senses-and-expressions SE1). Usage examples belong to the sense they illustrate; fixed expressions are not uses of the word; quotations and free-text occurrences carry no sense of the queried word.
**Migration**: usage examples → `examples` on the `/definitions` sense candidate; fixed expressions → `POST /expressions`; quotations and corpus sentences → none.

### Requirement: tatoeba returns typed sentences with their English translations
**Reason**: `/examples` is removed as a kind (senses-and-expressions SE1). Usage examples belong to the sense they illustrate; fixed expressions are not uses of the word; quotations and free-text occurrences carry no sense of the queried word.
**Migration**: usage examples → `examples` on the `/definitions` sense candidate; fixed expressions → `POST /expressions`; quotations and corpus sentences → none.

### Requirement: tatoeba orders expressions, then exact-form sentences
**Reason**: `/examples` is removed as a kind (senses-and-expressions SE1). Usage examples belong to the sense they illustrate; fixed expressions are not uses of the word; quotations and free-text occurrences carry no sense of the queried word.
**Migration**: usage examples → `examples` on the `/definitions` sense candidate; fixed expressions → `POST /expressions`; quotations and corpus sentences → none.

### Requirement: leipzig returns corpus sentences and collocation expressions
**Reason**: `/examples` is removed as a kind (senses-and-expressions SE1). Usage examples belong to the sense they illustrate; fixed expressions are not uses of the word; quotations and free-text occurrences carry no sense of the queried word.
**Migration**: usage examples → `examples` on the `/definitions` sense candidate; fixed expressions → `POST /expressions`; quotations and corpus sentences → none.

### Requirement: Corpus providers rank the exact queried form above other inflections
**Reason**: `/examples` is removed as a kind (senses-and-expressions SE1). Usage examples belong to the sense they illustrate; fixed expressions are not uses of the word; quotations and free-text occurrences carry no sense of the queried word.
**Migration**: usage examples → `examples` on the `/definitions` sense candidate; fixed expressions → `POST /expressions`; quotations and corpus sentences → none.

### Requirement: dictcc_api returns dict.cc's multi-word entries as expressions
**Reason**: `/examples` is removed as a kind (senses-and-expressions SE1). Usage examples belong to the sense they illustrate; fixed expressions are not uses of the word; quotations and free-text occurrences carry no sense of the queried word.
**Migration**: usage examples → `examples` on the `/definitions` sense candidate; fixed expressions → `POST /expressions`; quotations and corpus sentences → none.

### Requirement: Noun candidates are ordered by the article in the query
**Reason**: `/examples` is removed as a kind (senses-and-expressions SE1). Usage examples belong to the sense they illustrate; fixed expressions are not uses of the word; quotations and free-text occurrences carry no sense of the queried word.
**Migration**: usage examples → `examples` on the `/definitions` sense candidate; fixed expressions → `POST /expressions`; quotations and corpus sentences → none.
