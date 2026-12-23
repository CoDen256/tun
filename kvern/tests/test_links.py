"""
`GET /api/links` — the one route another service calls (spec kvern-links,
design K15, tasks 9.1).

Every scenario in the spec has a test, and the one that matters most is
"Same first line": the endpoint and the page must agree, because they are
the same engine and not two implementations that happen to be in step.
"""

from __future__ import annotations

import json

import pytest

from tests.conftest import AUTH

Q = "gå på trynet"


def links(client, query=Q, **params):
    args = {"q": query, **params}
    return client.get("/api/links", query_string=args, headers=AUTH)


def test_a_phrase_with_hits(seeded):
    """Each returned line carries an address that opens NRK at that line."""
    body = links(seeded).get_json()
    assert body["q"] == Q
    assert body["total"] == 14
    assert len(body["links"]) == 5
    for link in body["links"]:
        assert link["url"].startswith("https://tv.nrk.no/se?v=")
        assert "&t=" in link["url"]
        assert link["show"] and link["t"]


def test_the_first_link_is_the_first_search_result(seeded):
    """Spec scenario "Same first line"."""
    # `counts=1`: the PAGE fetches its numbers separately (they are an order
    # of magnitude dearer on a full corpus), everything else asks for both.
    page = seeded.get("/api/search", query_string={"q": Q, "limit": 1, "counts": 1},
                      headers=AUTH).get_json()
    body = links(seeded).get_json()
    assert body["links"][0]["t"] == page["rows"][0]["t"]
    assert body["total"] == page["total"]


def test_links_come_from_different_shows(seeded):
    shows = [link["show"] for link in links(seeded).get_json()["links"]]
    assert len(set(shows)) == len(shows)


def test_the_lead_is_applied_once(seeded):
    """A line at 12:04 with the default 3 s lead opens at `t=12m1s` — the
    same rule the page's button uses (acceptance criterion 20)."""
    first = links(seeded).get_json()["links"][0]
    assert first["url"].endswith("t=12m1s")


def test_an_ignored_show_is_neither_returned_nor_counted(seeded):
    before = links(seeded).get_json()
    assert any(link["show"] == "Kveldsrunden" for link in before["links"])
    seeded.post("/api/ignore", json={"scope": "show", "id": "kvelden"}, headers=AUTH)
    after = links(seeded).get_json()
    assert after["total"] == before["total"] - 1
    assert all(link["show"] != "Kveldsrunden" for link in after["links"])


def test_no_hits_is_a_success_with_nothing_in_it(seeded):
    body = links(seeded, "kvernkvernkvern").get_json()
    assert body["total"] == 0 and body["links"] == []


def test_the_limit_is_honoured_and_bounded(seeded):
    assert len(links(seeded, limit=2).get_json()["links"]) == 2
    assert len(links(seeded, limit=999).get_json()["links"]) <= 50
    assert len(links(seeded, limit="nonsense").get_json()["links"]) == 5


def test_without_a_credential_it_is_refused(seeded):
    assert seeded.get("/api/links", query_string={"q": Q}).status_code == 401


def test_the_search_address_carries_the_prefix_the_browser_sees(seeded, monkeypatch):
    """With no public address configured, the gateway's prefix is used."""
    monkeypatch.delenv("KVERN_PUBLIC_URL", raising=False)
    body = seeded.get(
        "/api/links", query_string={"q": Q}, headers={**AUTH, "X-Forwarded-Prefix": "/kvern"}
    ).get_json()
    assert body["search_url"].startswith("/kvern/?q=")


def test_the_search_address_is_public_for_an_internal_caller(seeded, monkeypatch):
    """No gateway header, as smia calls it: the address is still absolute."""
    monkeypatch.setenv("KVERN_PUBLIC_URL", "https://tun.example.net/kvern/")
    for query, encoded in ((Q, "g%C3%A5+p%C3%A5+trynet"), ("kvernkvernkvern", "kvernkvernkvern")):
        assert links(seeded, query).get_json()["search_url"] == (
            f"https://tun.example.net/kvern/?q={encoded}"
        )


@pytest.mark.parametrize("query", ["a|b", "gå*", '"gå', "-gå", "|", "*", '"', "-"])
def test_operator_characters_never_fail(seeded, query):
    """smia passes a looked-up word through as it is."""
    assert links(seeded, query).status_code == 200


def test_a_switched_off_category_is_absent_from_links(seeded):
    """"A category switched off in Order in results SHALL be absent from
    results, counts, saved-search news AND links" (spec kvern-search)."""
    seeded.put("/api/settings/categories/News", json={"list": "search", "on": False}, headers=AUTH)
    body = links(seeded).get_json()
    assert body["total"] == 13
    assert all(link["show"] != "Kveldsrunden" for link in body["links"])


def test_unavailability_is_said_not_faked(seeded, monkeypatch):
    """Spec "Unavailability is quick and clear" — never an empty success."""
    import app as app_module

    engine = app_module.app.extensions["kvern"]["engine"]
    monkeypatch.setattr(engine.store, "ready", lambda: False)
    response = links(seeded)
    assert response.status_code == 503
    assert response.get_json()["error"] == "search unavailable"
