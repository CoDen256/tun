## ADDED Requirements

### Requirement: A provider may be registered as uncached
Every lookup of a provider registered as uncached SHALL invoke it, and SHALL
neither read nor write a cache entry. This is for a provider whose answer can
change while its input does not, and for which a stale answer is wrong rather
than merely old. Its requests, successes and failures SHALL still be
recorded in provider health. This is an exception to "Content-addressed cache
key" and "Idempotent creation by content address", and applies only to a
provider registered this way; `links`/`kvern` is the only one.

#### Scenario: Asked twice
- **WHEN** the same input is looked up twice with an uncached provider
- **THEN** the provider is invoked both times and no cache entry exists for it

#### Scenario: Other providers are unaffected
- **WHEN** the same input is looked up twice with any other provider
- **THEN** the second answer is served from cache
