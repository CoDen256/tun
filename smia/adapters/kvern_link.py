"""
adapters/kvern_link.py — the `kvern` `/links` provider
(`kvern-link-provider`): a link to kvern's search over NRK's subtitles,
offered only when somebody actually says the phrase.

THE ONE LINK PROVIDER THAT MAKES A NETWORK CALL (KL1), and it calls a service
inside the stack, never a third party. It asks kvern's `GET /api/links`
whether the phrase occurs; with a hit the URL is kvern's own public search
address, as kvern returned it, and with none there is no entry.

Three rules follow from being a call in a row of pure functions:

- **Uncached** (KL5): kvern's corpus grows every night and `lookup_cache` has
  no expiry, so a stored "no hits" would stay wrong for good.
- **One second, no retry** (KL6): providers run in turn, so a stuck kvern
  would hold back the other links.
- **Zero hits is a success** (`{}`), every failure a `ProviderLookupError`,
  so smia's health page tells "nobody says it" from "kvern is down".

The phrase is the same bare form the other links get, but NEVER quoted (KL3):
in kvern quotes mean "exactly these words", and `ta farvel` unquoted also
finds `tok farvel`.
"""

from __future__ import annotations

import os

import requests
from urllib3.util import Timeout

from adapters.manual_link import bare_form
from cache import ProviderLookupError
from registry import registry

# A total, not `timeout=1`, which would allow a second to connect and another
# to answer.
_TIMEOUT = Timeout(total=1.0)


def _base_url() -> str:
    return (os.environ.get("KVERN_BASE_URL") or "").strip().rstrip("/")


class KvernLinkAdapter:
    def lookup(self, input_dict: dict) -> dict:
        lang = input_dict["lang"]
        if lang != "nb":
            return {}  # KL4: NRK's subtitles are Norwegian
        token = os.environ.get("INTERNAL_TOKEN") or ""
        try:
            resp = requests.get(
                f"{_base_url()}/api/links",
                params={"q": bare_form(input_dict["query"], lang), "limit": 1},
                headers={"Authorization": f"Bearer {token}"},
                timeout=_TIMEOUT,
                allow_redirects=False,
            )
            if resp.status_code != 200:
                raise ProviderLookupError(f"kvern answered {resp.status_code}")
            data = resp.json()
        except (requests.RequestException, ValueError) as exc:
            raise ProviderLookupError(f"kvern request failed: {exc}") from exc

        total = data.get("total") if isinstance(data, dict) else None
        if not isinstance(total, int):
            raise ProviderLookupError("kvern returned an unexpected response shape")
        if total <= 0:
            return {}
        url = data.get("search_url")
        # A relative address would open nothing from stabbur: a failure, not
        # a dead button (KL7).
        if not isinstance(url, str) or not url.startswith(("http://", "https://")):
            raise ProviderLookupError(f"kvern returned no absolute address: {url!r}")
        return {"url": url}


# After `manual_link`'s three; `providers_for` sorts by name, so `kvern` is
# listed last of the four.
registry.register(
    "links",
    "kvern",
    KvernLinkAdapter(),
    available=lambda: bool(_base_url()),
    uncached=True,
)
