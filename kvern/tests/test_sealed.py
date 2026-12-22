"""
The suite never talks to the outside world.

It never did — every test points the NRK client at `tests/standin/` — but
nothing enforced it, and `scripts/crawler.py` defaults to
`https://psapi.nrk.no`. One forgotten `KVERN_NRK_BASE` and a routine
`pytest` would have started crawling a public broadcaster from whatever
machine it ran on. The operator's permission covers kvern crawling politely
at one request a second; it does not cover a test suite.

`conftest.py` seals it. This is the test that the seal is real — without it,
the seal is a comment.
"""

from __future__ import annotations

import socket

import pytest
import requests


@pytest.mark.parametrize(
    "url",
    [
        "https://psapi.nrk.no/medium/tv/categories",
        "https://undertekst.nrk.no/x.vtt",
        "https://tv.nrk.no/se?v=x",
        "https://example.net/",
    ],
)
def test_a_test_that_reaches_outside_fails_and_says_where(url):
    with pytest.raises(RuntimeError) as caught:
        requests.get(url, timeout=5)
    host = url.split("/")[2]
    assert host in str(caught.value), caught.value
    assert "tests/standin" in str(caught.value)


def test_the_dns_query_itself_never_goes_out():
    """Caught at the name, not at the address: resolving `psapi.nrk.no` is
    already a request to someone else's server."""
    with pytest.raises(RuntimeError) as caught:
        socket.getaddrinfo("psapi.nrk.no", 443)
    assert "psapi.nrk.no" in str(caught.value)


def test_the_things_the_suite_DOES_need_are_still_reachable():
    """Loopback and the compose network, or nothing would run at all."""
    for host in ("127.0.0.1", "localhost", "::1", "172.20.0.3", "192.168.1.5"):
        socket.getaddrinfo(host, 80)
