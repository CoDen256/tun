## REMOVED Requirements

### Requirement: An assembled phrase transcription is offered only when the provider supplies one, and is never fabricated
**Reason**: smia now always assembles a phrase per dialect group and flags incomplete
ones as `partial`. There is no client-side assembly left to restrict.
**Migration**: The transcription panel shows smia's phrase candidates
(`smia-enrichment` change).
