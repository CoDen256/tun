"""
adapters/manual_link.py — the `forvo` and `filmot` `/links` providers
(task 3.3/3.4, `provider-tokens-and-manual-link-fallback`), replacing the
`not_configured.py` stubs they shipped as in `smia-service-foundation`.

Neither Forvo nor filmot.com has a free, accessible API (confirmed
earlier), and that's permanent — not a temporary gap a future key fills.
**Half of that is now false** (`link-providers` D1, 2026-12-15): the
operator holds a Forvo API key and `apifree.forvo.com` returns named
contributors and downloadable audio, so `forvo` is ALSO a `/tts` provider
(`adapters/forvo.py`). It stays a `links` provider — the two kinds answer
different questions — and the FORVO LINK ITSELF is unchanged: a pure
function of `(query, lang)`, no API call, operator decision. For filmot the
original claim still holds.
Rather than erroring forever, these adapters always "succeed" with
`{url}` (D-T3): a link to that provider's own site with the word/language
pre-filled, for the caller to open and check by hand. They moved off `/tts`
onto their own `/links` kind in `tts-afterfixes` (TA13).
This is cached normally per `lookup-cache` like any other result, since the
URL is a pure function of `(text, lang)` — no network call happens here at
all. *(That is true of THIS module's providers. It was also true of every
`links` provider until 2026-12-23: `kvern` calls kvern, the one named
exception — `adapters/kvern_link.py`, `kvern-link-provider` KL1.)*

## URL shapes (tasks 3.1/3.2)

- **Forvo**: `https://forvo.com/word/<word>/#<code>` — e.g.
  `https://forvo.com/word/hygge/#no` (user-corrected; an earlier pass
  guessed `#language-<code>` from a word page's section anchor id, but the
  real shared/bookmarked link format is the bare code fragment). Forvo's
  own language code for Norwegian is `no`, not `nb` — Forvo's language
  list predates the Bokmål/Nynorsk distinction smia uses internally, so
  `nb` is mapped to `no` here; other codes (`en`, `de`, ...) pass through
  unchanged.
- **filmot**: `https://filmot.com/search/<query>/1?gridView=1&lang=<code>`
  — e.g. `https://filmot.com/search/jeg+er+norsk/1?gridView=1&lang=no`
  (user-corrected; an earlier pass couldn't confirm this live after
  hitting filmot's CAPTCHA on the search UI and fell back to a bare
  `/search/<query>` path with no `/1?gridView=1&lang=` suffix). `<query>`
  is the text with spaces as `+` (`quote_plus`, not `quote`); `<code>` uses
  the same `nb`->`no` mapping as Forvo. A query of two or more
  whitespace-separated tokens is wrapped in literal double quotes before
  encoding, so filmot searches the phrase and not its separate words
  (`https://filmot.com/search/%22fastsatt+av%22/1?...`); a single word is
  left unquoted.

  `hideDeleted=1` IS added, on both filmot providers. This **reverses**
  `dictcc-parsing-fixes` D4, which read "`hideDeleted=1` is deliberately
  NOT added" on the ground that the parameter was incidental to a URL the
  operator had pasted. It appeared again in the URL pasted for
  `link-providers`, and the operator confirmed on 2026-12-15 that it is
  intentional: a deleted video is a dead result. Recorded as an explicit
  correction (link-providers D7) rather than silently flipped, so the
  earlier reasoning is not re-derived from the archived note.
- **filmot_channels** (`link-providers` D5): the same URL as `filmot` plus
  `&channelID=<enabled ids joined by %2C>`, taken from the operator's
  stored allowlist (`filmot_channels.py`). A SEPARATE registered provider,
  not a second URL on `filmot` — `/links` answers `{provider, url}` and
  stabbur renders one button per entry keyed on the provider name, so a
  second provider is what gives the scoped search its own entry and its own
  independent on/off switch in stabbur with no stabbur change at all.
  Reading the allowlist is a read of smia's OWN database, not a call out:
  the no-network guarantee is intact.
"""

from __future__ import annotations

import re

from urllib.parse import quote, quote_plus

from norwegian import parse_query
from registry import registry

# Both sites' language code predates the Bokmål/Nynorsk split; everything
# else (en, de, ...) is already the target site's own code and passes
# through unchanged.
_MANUAL_LINK_LANG_CODES = {"nb": "no"}


def _forvo_url(text: str, lang: str) -> str:
    code = _MANUAL_LINK_LANG_CODES.get(lang, lang)
    return f"https://forvo.com/word/{quote(text)}/#{code}"


def _filmot_base_url(text: str, lang: str) -> str:
    code = _MANUAL_LINK_LANG_CODES.get(lang, lang)
    return (
        f"https://filmot.com/search/{quote_plus(_filmot_query(text))}"
        f"/1?gridView=1&lang={code}&hideDeleted=1"
    )


def _filmot_url(text: str, lang: str) -> str:
    return _filmot_base_url(text, lang)


def filmot_channels_url(text: str, lang: str, ids: list[str]) -> str | None:
    """The channel-scoped filmot URL, or `None` when there is nothing to
    scope to (D6). `None` means the provider contributes NO entry to
    `/links` — never an entry with a null or placeholder URL, which would
    push the branch into every caller, and never an unscoped URL, which
    would be a silent duplicate of `filmot`."""
    if not ids:
        return None
    return f"{_filmot_base_url(text, lang)}&channelID={'%2C'.join(ids)}"


def _filmot_query(text: str) -> str:
    """A multiword query is wrapped in literal double quotes so filmot
    searches the phrase rather than its separate words — the encoded form
    carries `%22` at both ends. A single word is left alone: quoting it
    changes nothing about what filmot matches while making the visible URL
    noisier (dictcc-parsing-fixes D4)."""
    if len(text.split()) > 1:
        return f'"{text}"'
    return text


_PARENS_RE = re.compile(r"\([^)]*\)")


def bare_form(text: str, lang: str) -> str:
    """What a link searches for (`query-forms-and-spellings` QF1.5): every
    parenthesised group removed and whitespace collapsed; for Norwegian
    also a leading article (bare or slash-joined, `en/ei`) and a leading
    `å`, through the shared `parse_query`. A lone `en`/`å` is still itself
    (the two-token minimum). Falls back to the text as given when nothing
    would remain."""
    cleaned = " ".join(_PARENS_RE.sub(" ", text or "").split())
    if lang == "nb":
        cleaned = parse_query(cleaned).base or cleaned
    return cleaned or text


class ManualLinkAdapter:
    def __init__(self, url_fn):
        self._url_fn = url_fn

    def lookup(self, input_dict: dict) -> dict:
        lang = input_dict["lang"]
        url = self._url_fn(bare_form(input_dict["query"], lang), lang)
        return {"url": url}


class FilmotChannelsAdapter:
    """`filmot_channels` — filmot scoped to the operator's allowlist.

    The allowlist is read from smia's own database on every lookup, so an
    edit applies to the next `/links` call with no restart. The `/links`
    cache rows for this provider are dropped whenever the list is edited
    (`app.py`'s channel endpoints), since the URL is a function of the
    stored list as well as of `(query, lang)`."""

    def lookup(self, input_dict: dict) -> dict:
        from db.session import session_scope
        from filmot_channels import enabled_ids

        lang = input_dict["lang"]
        with session_scope() as db:
            ids = enabled_ids(db)
        url = filmot_channels_url(bare_form(input_dict["query"], lang), lang, ids)
        # No `url` key at all when nothing is enabled: `/links` appends an
        # entry only for a provider that answered with one (D6).
        return {"url": url} if url else {}


# `tts-afterfixes` TA13: filmot is a `links` provider, NOT a `/tts` one.
# These adapters answered `/tts` with `{candidates: [], url}` — always
# empty, forever — which is what made `/tts` providers all differently
# shaped. `/tts` now means "audio bytes exist", so its empty `candidates`
# is a real answer about a real word rather than a permanent property of
# the provider. `forvo` is the one that outgrew it: it is registered here
# for `links` AND in `adapters/forvo.py` for `tts` (link-providers D1),
# because it now has an API that returns bytes. The rule TA13 illustrated
# is unchanged — both filmot providers stay link-only.
registry.register("links", "forvo", ManualLinkAdapter(_forvo_url))
registry.register("links", "filmot", ManualLinkAdapter(_filmot_url))
registry.register("links", "filmot_channels", FilmotChannelsAdapter())
