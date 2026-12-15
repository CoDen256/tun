"""The filmot channel allowlist and the `filmot_channels` link provider
(`link-providers` L2/L3)."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from app import app
from db.models import FilmotChannel
from db.session import session_scope
from filmot_channels import parse_paste

# The operator's own URL, from the backlog item.
BACKLOG_URL = (
    "https://filmot.com/search/%22straks%22/1?channelID=UCYM3pKj9tFQOXc2XcJmj8Vg%2C"
    "UCbrUYR892qBNQyY3DEqfTBg%2CUC-kvsbMKDTLfbdzmgGQ7rNQ%2CUCztnwIx2n5Emrz8czAE7IpQ%2C"
    "UCqXBQZy_jJ-o8-xTaYiB12g%2CUC581Mv3nv_E2bzHpKI-1Svw%2CUCYtPCrC03j9txRKY1Kw3EFw%2C"
    "UC9ji5i742uSV6hR4Cb7P5rQ%2CUCfkUVxHfwtQE4yN9nDsJhAQ%2CUCqWoJZtKdR5j5gC8xrQV1lQ"
    "&lang=no&hideDeleted=1&gridView=1&"
)
TEN_IDS = [
    "UCYM3pKj9tFQOXc2XcJmj8Vg", "UCbrUYR892qBNQyY3DEqfTBg", "UC-kvsbMKDTLfbdzmgGQ7rNQ",
    "UCztnwIx2n5Emrz8czAE7IpQ", "UCqXBQZy_jJ-o8-xTaYiB12g", "UC581Mv3nv_E2bzHpKI-1Svw",
    "UCYtPCrC03j9txRKY1Kw3EFw", "UC9ji5i742uSV6hR4Cb7P5rQ", "UCfkUVxHfwtQE4yN9nDsJhAQ",
    "UCqWoJZtKdR5j5gC8xrQV1lQ",
]


@pytest.fixture(autouse=True)
def clean_channels():
    with session_scope() as db:
        db.query(FilmotChannel).delete()
        db.commit()
    yield
    with session_scope() as db:
        db.query(FilmotChannel).delete()
        db.commit()


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("INTERNAL_TOKEN", "test-token")
    app.config["TESTING"] = True
    with app.test_client() as c:
        # The shared check (libs/pyservice/auth.py) wants the gateway marker
        # or the internal bearer on EVERY route; set it once rather than on
        # each of the two dozen calls below.
        c.environ_base = {**c.environ_base, "HTTP_AUTHORIZATION": "Bearer test-token"}
        yield c


def _post(client, path, body):
    return client.post(path, json=body)


def _add(client, text, names=None):
    """Add with the og:title fetch stubbed — no network in a test."""
    lookup = names if names is not None else {}
    with patch("filmot_channels.resolve_name", side_effect=lambda cid: lookup.get(cid, "")):
        return _post(client, "/filmot-channels", {"input": text})


# --- parsing ---------------------------------------------------------------

def test_a_pasted_filmot_url_contributes_its_channels():
    assert parse_paste(BACKLOG_URL).ids == TEN_IDS


def test_the_other_accepted_forms():
    assert parse_paste("UCqWoJZtKdR5j5gC8xrQV1lQ").ids == ["UCqWoJZtKdR5j5gC8xrQV1lQ"]
    assert parse_paste(
        "https://www.youtube.com/channel/UCqWoJZtKdR5j5gC8xrQV1lQ"
    ).ids == ["UCqWoJZtKdR5j5gC8xrQV1lQ"]
    parsed = parse_paste("https://www.youtube.com/@uttaleno")
    assert parsed.ids == [] and parsed.handles == ["uttaleno"]


def test_unusable_input_names_no_channel():
    parsed = parse_paste("just some words")
    assert parsed.ids == [] and parsed.handles == []


def test_an_email_address_is_not_read_as_a_handle():
    # The handle form exists so a pasted channel URL works; an `@` in the
    # middle of a token is not one, and must not send a fetch to
    # youtube.com/@example.com.
    parsed = parse_paste("write to karense@example.com about it")
    assert parsed.ids == [] and parsed.handles == []


# --- endpoints -------------------------------------------------------------

def test_ten_channels_are_added_in_the_urls_order(client):
    resp = _add(client, BACKLOG_URL)
    assert resp.status_code == 200
    assert [c["id"] for c in resp.get_json()["channels"]] == TEN_IDS


def test_a_resolved_name_is_stored_and_a_failed_one_still_adds(client):
    resp = _add(
        client, "UCbrUYR892qBNQyY3DEqfTBg UCqWoJZtKdR5j5gC8xrQV1lQ",
        names={"UCbrUYR892qBNQyY3DEqfTBg": "Norsklærer Karense"},
    )
    body = resp.get_json()
    assert {c["id"]: c["name"] for c in body["channels"]} == {
        "UCbrUYR892qBNQyY3DEqfTBg": "Norsklærer Karense",
        "UCqWoJZtKdR5j5gC8xrQV1lQ": "",
    }
    # The unreadable name is reported, but the channel is there.
    assert body["unresolved"] == ["UCqWoJZtKdR5j5gC8xrQV1lQ"]


def test_an_already_listed_channel_is_not_duplicated(client):
    _add(client, BACKLOG_URL)
    resp = _add(client, "UCqWoJZtKdR5j5gC8xrQV1lQ")
    body = resp.get_json()
    assert body["added"] == [] and body["skipped"] == ["UCqWoJZtKdR5j5gC8xrQV1lQ"]
    assert len(body["channels"]) == 10


def test_unusable_input_creates_no_row(client):
    resp = _add(client, "just some words")
    assert resp.status_code == 400
    assert "UC" in resp.get_json()["error"]  # names what is accepted
    assert client.get("/filmot-channels").get_json()["channels"] == []


def test_a_typed_name_is_not_overwritten_by_a_later_resolution(client):
    _add(client, "UCqWoJZtKdR5j5gC8xrQV1lQ")
    client.put("/filmot-channels/UCqWoJZtKdR5j5gC8xrQV1lQ", json={"name": "mine"})
    # Re-pasting the same id must not re-resolve over the typed name.
    _add(client, "UCqWoJZtKdR5j5gC8xrQV1lQ", names={"UCqWoJZtKdR5j5gC8xrQV1lQ": "uttale.no"})
    assert client.get("/filmot-channels").get_json()["channels"][0]["name"] == "mine"


def test_removing_is_not_the_same_as_disabling(client):
    _add(client, " ".join(TEN_IDS[:2]))
    client.put(f"/filmot-channels/{TEN_IDS[0]}", json={"enabled": False})
    client.delete(f"/filmot-channels/{TEN_IDS[1]}")
    channels = client.get("/filmot-channels").get_json()["channels"]
    assert [(c["id"], c["enabled"]) for c in channels] == [(TEN_IDS[0], False)]


def test_reordering_is_stored(client):
    _add(client, " ".join(TEN_IDS[:3]))
    reversed_ids = list(reversed(TEN_IDS[:3]))
    resp = _post(client, "/filmot-channels/order", {"ids": reversed_ids})
    assert [c["id"] for c in resp.get_json()["channels"]] == reversed_ids
    assert [c["id"] for c in client.get("/filmot-channels").get_json()["channels"]] == reversed_ids


# --- /links ----------------------------------------------------------------

def _links(client, query="straks"):
    resp = _post(client, "/links", {"query": query, "lang": "nb"})
    return {link["provider"]: link["url"] for link in resp.get_json()["links"]}


def test_both_filmot_urls_hide_deleted_videos(client):
    _add(client, BACKLOG_URL)
    links = _links(client)
    assert "hideDeleted=1" in links["filmot"]
    assert "hideDeleted=1" in links["filmot_channels"]


def test_the_enabled_channels_are_in_the_url_in_order(client):
    _add(client, BACKLOG_URL)
    links = _links(client)
    assert links["filmot_channels"].endswith("&channelID=" + "%2C".join(TEN_IDS))
    assert "channelID" not in links["filmot"]
    assert set(links) == {"forvo", "filmot", "filmot_channels"}


def test_a_disabled_channel_is_left_out_but_still_stored(client):
    _add(client, BACKLOG_URL)
    client.put(f"/filmot-channels/{TEN_IDS[3]}", json={"enabled": False})
    links = _links(client)
    assert TEN_IDS[3] not in links["filmot_channels"]
    assert links["filmot_channels"].endswith(
        "&channelID=" + "%2C".join(i for i in TEN_IDS if i != TEN_IDS[3])
    )
    assert len(client.get("/filmot-channels").get_json()["channels"]) == 10


def test_nothing_to_scope_to_withholds_the_provider(client):
    # An empty allowlist, and then an explicitly all-off one: both withhold
    # the entry entirely rather than emitting a null or unfiltered URL.
    assert set(_links(client)) == {"forvo", "filmot"}
    _add(client, BACKLOG_URL)
    for channel_id in TEN_IDS:
        client.put(f"/filmot-channels/{channel_id}", json={"enabled": False})
    links = _links(client)
    assert "filmot_channels" not in links
    assert set(links) == {"forvo", "filmot"}


def test_an_edit_applies_without_a_restart(client):
    # The /links answer is cached; the stored list is part of what the URL
    # is a function of, so an edit has to beat the cache.
    _add(client, BACKLOG_URL)
    before = _links(client)["filmot_channels"]
    client.put(f"/filmot-channels/{TEN_IDS[0]}", json={"enabled": False})
    assert _links(client)["filmot_channels"] != before


def test_no_links_lookup_makes_a_network_call(client):
    _add(client, BACKLOG_URL)
    import requests

    with patch.object(requests, "get", side_effect=AssertionError("/links called out")), \
         patch.object(requests, "post", side_effect=AssertionError("/links called out")):
        links = _links(client, "å overraske")
    # L4.3: the forvo link is the bare form, built with no API call.
    assert links["forvo"] == "https://forvo.com/word/overraske/#no"
