"""operator-settings: defaults-on-read, partial write, and catalogue
reconciliation (tasks 6.1-6.9, backend tests for 6.10). Every test mocks
smia_client.get itself, never a real network call — same convention as
tests/test_enrich.py."""

from __future__ import annotations

import pytest

import smia_client
from routes import settings as settings_routes
from tests.conftest import AUTH


@pytest.fixture(autouse=True)
def _empty_catalogue_cache():
    """The catalogue cache is process-global and holds for 60 s, so without
    this a test that never installs its own mock is served a previous
    test's catalogue — and `monkeypatch` undoing `smia_client.get` does not
    undo what the cache already holds."""
    settings_routes.reset_catalogue_cache()
    yield
    settings_routes.reset_catalogue_cache()


def _mock_catalogue(monkeypatch, catalogue):
    # The catalogue cache is PROCESS-GLOBAL (stabbur-prefill-and-settings-fixes
    # D4), so a mock installed by an earlier test would otherwise still be
    # answering here — every test sets its own catalogue, so every test
    # starts from an empty cache.
    settings_routes.reset_catalogue_cache()
    monkeypatch.setattr(smia_client, "get", lambda path, timeout=20.0: (200, catalogue))


def test_reading_before_anything_configured_returns_full_defaults(client, monkeypatch):
    _mock_catalogue(monkeypatch, {"ipa": ["wikipron", "nst"]})
    resp = client.get("/api/settings", headers=AUTH)
    assert resp.status_code == 200
    body = resp.get_json()
    assert "translation_merge_mode" not in body
    assert body["theme"] == "auto"
    assert body["value_color"] == "blue"
    assert body["value_color_custom"] is None
    assert body["override_prefill"] is True
    assert body["default_target_langs"] == ["en", "de"]
    assert body["triage_navigate_save"] == "autosave"
    # stabbur-senses-model task 3.7: the examples settings are retired.
    assert not {"examples_count", "examples_max_providers", "examples_sheet_count", "prefill_timing"} & set(body)
    assert body["providers"]["ipa"]["order"] == ["wikipron", "nst"]
    assert body["providers"]["ipa"]["primary"] == "wikipron"


def test_prefill_timing_is_retired(client, monkeypatch):
    """stabbur-senses-model: Triage's prefill-on-open lives in
    prefill.on_open.triage now; the old key is refused."""
    _mock_catalogue(monkeypatch, {})
    resp = client.patch("/api/settings", json={"prefill_timing": "on_demand"}, headers=AUTH)
    assert resp.status_code == 400


def test_triage_navigate_save_can_be_set_to_manual(client, monkeypatch):
    _mock_catalogue(monkeypatch, {})
    resp = client.patch("/api/settings", json={"triage_navigate_save": "manual"}, headers=AUTH)
    assert resp.status_code == 200
    assert resp.get_json()["triage_navigate_save"] == "manual"


def test_triage_navigate_save_can_be_set_to_autosave(client, monkeypatch):
    _mock_catalogue(monkeypatch, {})
    resp = client.patch("/api/settings", json={"triage_navigate_save": "autosave"}, headers=AUTH)
    assert resp.status_code == 200
    assert resp.get_json()["triage_navigate_save"] == "autosave"


def test_triage_navigate_save_rejects_unknown_value(client, monkeypatch):
    _mock_catalogue(monkeypatch, {})
    resp = client.patch("/api/settings", json={"triage_navigate_save": "sometimes"}, headers=AUTH)
    assert resp.status_code == 400


@pytest.mark.parametrize("key", ["examples_count", "examples_max_providers", "examples_sheet_count"])
def test_examples_settings_are_retired(client, monkeypatch, key):
    """task 3.7: smia removed /examples, so its settings are refused."""
    _mock_catalogue(monkeypatch, {})
    assert client.patch("/api/settings", json={key: 3}, headers=AUTH).status_code == 400


def test_settings_requires_auth(client):
    resp = client.get("/api/settings")
    assert resp.status_code == 401


def test_partial_write_leaves_other_preferences_at_default(client, monkeypatch):
    _mock_catalogue(monkeypatch, {})
    resp = client.patch(
        "/api/settings", json={"theme": "light"}, headers=AUTH
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["theme"] == "light"
    assert body["value_color"] == "blue"
    # Untouched preferences remain at their defaults.
    assert body["override_prefill"] is True
    assert body["default_target_langs"] == ["en", "de"]


def test_partial_write_leaves_other_preferences_at_their_stored_values(client, monkeypatch):
    _mock_catalogue(monkeypatch, {})
    client.patch("/api/settings", json={"override_prefill": False}, headers=AUTH)
    resp = client.patch(
        "/api/settings", json={"default_target_langs": ["fr"]}, headers=AUTH
    )
    body = resp.get_json()
    assert body["default_target_langs"] == ["fr"]
    # The earlier write to override_prefill survives this later, unrelated write.
    assert body["override_prefill"] is False


def test_writing_one_kinds_order_does_not_touch_another_kinds(client, monkeypatch):
    _mock_catalogue(monkeypatch, {"ipa": ["wikipron", "nst"], "tts": ["kaikki_tts", "elevenlabs"]})
    client.patch(
        "/api/settings",
        json={"providers": {"tts": {"order": ["elevenlabs", "kaikki_tts"]}}},
        headers=AUTH,
    )
    resp = client.patch(
        "/api/settings",
        json={"providers": {"ipa": {"order": ["nst", "wikipron"]}}},
        headers=AUTH,
    )
    body = resp.get_json()
    assert body["providers"]["ipa"]["order"] == ["nst", "wikipron"]
    assert body["providers"]["tts"]["order"] == ["elevenlabs", "kaikki_tts"]


def test_unknown_settings_key_is_rejected(client, monkeypatch):
    _mock_catalogue(monkeypatch, {})
    resp = client.patch("/api/settings", json={"bogus": 1}, headers=AUTH)
    assert resp.status_code == 400


def test_translation_merge_mode_no_longer_exists(client, monkeypatch):
    # stabbur-editor-redesign D7: translations are always separate rows.
    _mock_catalogue(monkeypatch, {})
    resp = client.patch("/api/settings", json={"translation_merge_mode": "append"}, headers=AUTH)
    assert resp.status_code == 400


# ------------------------------------- stabbur-editor-redesign D12 --

def test_theme_and_preset_value_color_are_stored(client, monkeypatch):
    # C12, the accepted half.
    _mock_catalogue(monkeypatch, {})
    resp = client.patch("/api/settings", json={"theme": "dark", "value_color": "teal"}, headers=AUTH)
    assert resp.status_code == 200, resp.get_json()
    body = client.get("/api/settings", headers=AUTH).get_json()
    assert body["theme"] == "dark"
    assert body["value_color"] == "teal"


def test_every_theme_and_preset_is_accepted(client, monkeypatch):
    _mock_catalogue(monkeypatch, {})
    for theme in ("auto", "light", "dark"):
        assert client.patch("/api/settings", json={"theme": theme}, headers=AUTH).status_code == 200
    for color in ("blue", "teal", "violet", "orange"):
        assert client.patch("/api/settings", json={"value_color": color}, headers=AUTH).status_code == 200


def test_invalid_appearance_values_are_rejected(client, monkeypatch):
    # C12, the refused half.
    _mock_catalogue(monkeypatch, {})
    for body in (
        {"value_color": "pink"},
        {"value_color_custom": "red"},
        {"value_color_custom": "#c2185"},
        {"value_color_custom": "c2185b"},
        {"value_color_custom": "#c2185bff"},
        {"value_color_custom": 123},
        {"theme": "sepia"},
        {"theme": None},
    ):
        resp = client.patch("/api/settings", json=body, headers=AUTH)
        assert resp.status_code == 400, body
    stored = client.get("/api/settings", headers=AUTH).get_json()
    assert stored["value_color"] == "blue" and stored["value_color_custom"] is None


def test_a_custom_value_color_is_stored_and_can_be_cleared(client, monkeypatch):
    _mock_catalogue(monkeypatch, {})
    resp = client.patch(
        "/api/settings", json={"value_color": "custom", "value_color_custom": "#c2185b"}, headers=AUTH
    )
    assert resp.status_code == 200, resp.get_json()
    assert resp.get_json()["value_color"] == "custom"
    assert resp.get_json()["value_color_custom"] == "#c2185b"

    # Clearing the colour while "custom" is selected would leave nothing to use.
    assert client.patch("/api/settings", json={"value_color_custom": None}, headers=AUTH).status_code == 400

    # Back to a preset; the custom colour can then be cleared.
    assert client.patch("/api/settings", json={"value_color": "violet"}, headers=AUTH).status_code == 200
    resp = client.patch("/api/settings", json={"value_color_custom": None}, headers=AUTH)
    assert resp.status_code == 200
    assert resp.get_json()["value_color_custom"] is None


def test_custom_without_any_custom_colour_is_rejected(client, monkeypatch):
    _mock_catalogue(monkeypatch, {})
    resp = client.patch("/api/settings", json={"value_color": "custom"}, headers=AUTH)
    assert resp.status_code == 400


def test_unknown_kind_is_rejected(client, monkeypatch):
    _mock_catalogue(monkeypatch, {})
    resp = client.patch(
        "/api/settings", json={"providers": {"notakind": {"order": ["x"]}}}, headers=AUTH
    )
    assert resp.status_code == 400


def test_duplicate_provider_in_order_is_rejected(client, monkeypatch):
    _mock_catalogue(monkeypatch, {"ipa": ["wikipron", "nst"]})
    resp = client.patch(
        "/api/settings",
        json={"providers": {"ipa": {"order": ["wikipron", "wikipron"]}}},
        headers=AUTH,
    )
    assert resp.status_code == 400


def test_provider_absent_from_catalogue_is_retained_not_refused(client, monkeypatch):
    # D3/3.3: a stored provider the current catalogue doesn't mention is
    # retained, not rejected — the catalogue can change underneath stabbur.
    _mock_catalogue(monkeypatch, {"ipa": ["wikipron"]})
    resp = client.patch(
        "/api/settings",
        json={"providers": {"ipa": {"order": ["wikipron", "ghost_provider"]}}},
        headers=AUTH,
    )
    assert resp.status_code == 200


def test_reordering_changes_the_primary(client, monkeypatch):
    _mock_catalogue(monkeypatch, {"ipa": ["wikipron", "ipadict", "nst"]})
    resp = client.patch(
        "/api/settings",
        json={"providers": {"ipa": {"order": ["nst", "wikipron", "ipadict"]}}},
        headers=AUTH,
    )
    assert resp.get_json()["providers"]["ipa"]["primary"] == "nst"


def test_disabling_the_first_provider_promotes_the_next(client, monkeypatch):
    _mock_catalogue(monkeypatch, {"ipa": ["wikipron", "ipadict", "nst"]})
    resp = client.patch(
        "/api/settings",
        json={"providers": {"ipa": {"order": ["wikipron", "ipadict", "nst"], "disabled": ["wikipron"]}}},
        headers=AUTH,
    )
    assert resp.get_json()["providers"]["ipa"]["primary"] == "ipadict"


def test_a_vanished_provider_is_skipped_without_error(client, monkeypatch):
    # Store an order while nst is present.
    _mock_catalogue(monkeypatch, {"ipa": ["wikipron", "nst"]})
    client.patch(
        "/api/settings", json={"providers": {"ipa": {"order": ["wikipron", "nst"]}}}, headers=AUTH
    )
    # nst vanishes from the catalogue (e.g. its token got unset).
    _mock_catalogue(monkeypatch, {"ipa": ["wikipron"]})
    resp = client.get("/api/settings", headers=AUTH)
    ipa = resp.get_json()["providers"]["ipa"]
    assert ipa["order"] == ["wikipron"]
    assert ipa["primary"] == "wikipron"


def test_a_vanished_provider_resumes_its_stored_position_and_enabled_state_on_return(client, monkeypatch):
    # The reconciliation case most likely to be got subtly wrong (design
    # D3 / Risks) — a disabled provider must come back disabled, at the
    # same position, not treated as newly discovered and re-enabled.
    _mock_catalogue(monkeypatch, {"ipa": ["wikipron", "nst", "ipadict"]})
    client.patch(
        "/api/settings",
        json={
            "providers": {
                "ipa": {"order": ["wikipron", "nst", "ipadict"], "disabled": ["nst"]}
            }
        },
        headers=AUTH,
    )

    # nst vanishes.
    _mock_catalogue(monkeypatch, {"ipa": ["wikipron", "ipadict"]})
    vanished = client.get("/api/settings", headers=AUTH).get_json()["providers"]["ipa"]
    assert vanished["order"] == ["wikipron", "ipadict"]

    # nst reappears.
    _mock_catalogue(monkeypatch, {"ipa": ["wikipron", "nst", "ipadict"]})
    returned = client.get("/api/settings", headers=AUTH).get_json()["providers"]["ipa"]
    assert returned["order"] == ["wikipron", "nst", "ipadict"]
    assert "nst" in returned["disabled"]
    assert returned["primary"] == "wikipron"


def test_a_new_provider_is_appended_enabled_and_is_not_primary(client, monkeypatch):
    _mock_catalogue(monkeypatch, {"ipa": ["wikipron"]})
    client.patch(
        "/api/settings", json={"providers": {"ipa": {"order": ["wikipron"]}}}, headers=AUTH
    )

    # kaikki_ipa is a brand-new provider in the catalogue.
    _mock_catalogue(monkeypatch, {"ipa": ["wikipron", "kaikki_ipa"]})
    resp = client.get("/api/settings", headers=AUTH)
    ipa = resp.get_json()["providers"]["ipa"]
    assert ipa["order"] == ["wikipron", "kaikki_ipa"]
    assert "kaikki_ipa" not in ipa["disabled"]
    assert ipa["primary"] == "wikipron"


def test_every_stored_provider_vanished_still_resolves_a_primary_from_the_catalogue(client, monkeypatch):
    _mock_catalogue(monkeypatch, {"ipa": ["wikipron"]})
    client.patch(
        "/api/settings", json={"providers": {"ipa": {"order": ["wikipron"]}}}, headers=AUTH
    )

    _mock_catalogue(monkeypatch, {"ipa": ["ipadict", "nst"]})
    resp = client.get("/api/settings", headers=AUTH)
    ipa = resp.get_json()["providers"]["ipa"]
    assert ipa["order"] == ["ipadict", "nst"]
    assert ipa["primary"] == "ipadict"


def test_smia_unreachable_degrades_to_stored_order_rather_than_failing(client, monkeypatch):
    def fake_get(path, timeout=20.0):
        raise smia_client.SmiaUnavailableError("connection refused")

    monkeypatch.setattr(smia_client, "get", fake_get)
    resp = client.get("/api/settings", headers=AUTH)
    assert resp.status_code == 200


def test_pos_and_stt_have_their_own_provider_order(client, monkeypatch):
    """stabbur-editor-redesign C17: part of speech is reconciled against the
    inflections catalogue but ordered independently; stt against smia's own
    stt catalogue."""
    _mock_catalogue(monkeypatch, {"inflections": ["ordbank", "kaikki"], "stt": ["hf_whisper"]})
    body = client.get("/api/settings", headers=AUTH).get_json()
    assert body["providers"]["pos"]["order"] == ["ordbank", "kaikki"]
    assert body["providers"]["stt"]["order"] == ["hf_whisper"]

    resp = client.patch(
        "/api/settings", json={"providers": {"pos": {"order": ["kaikki", "ordbank"], "disabled": ["ordbank"]}}}, headers=AUTH
    )
    assert resp.status_code == 200
    providers = resp.get_json()["providers"]
    assert providers["pos"] == {"order": ["kaikki", "ordbank"], "disabled": ["ordbank"], "primary": "kaikki"}
    assert providers["inflections"]["order"] == ["ordbank", "kaikki"]  # untouched


# --------------------- stabbur-editor-fixes D4: per-language translations --
# The Translations order is per TARGET LANGUAGE, under "translations:<lang>".
# Every other kind keeps exactly one list.


def test_a_translations_order_is_served_per_target_language(client, monkeypatch):
    _mock_catalogue(monkeypatch, {"translations": ["yandex", "google"]})
    body = client.get("/api/settings", headers=AUTH).get_json()
    # google leads by default (DEFAULT_PROVIDER_ORDER, SM-E03); a provider
    # the default does not name follows in catalogue order.
    assert body["providers"]["translations:en"]["order"] == ["google", "yandex"]
    assert body["providers"]["translations:de"]["order"] == ["google", "yandex"]


def test_adding_a_target_language_adds_its_list(client, monkeypatch):
    _mock_catalogue(monkeypatch, {"translations": ["yandex", "google"]})
    client.patch("/api/settings", json={"default_target_langs": ["en", "de", "fr"]}, headers=AUTH)
    body = client.get("/api/settings", headers=AUTH).get_json()
    assert "translations:fr" in body["providers"]


def test_a_new_language_inherits_the_configured_generic_order(client, monkeypatch):
    _mock_catalogue(monkeypatch, {"translations": ["yandex", "google"]})
    # The order the operator configured before any language had its own list.
    client.patch(
        "/api/settings",
        json={"providers": {"translations": {"order": ["google", "yandex"]}}},
        headers=AUTH,
    )
    client.patch("/api/settings", json={"default_target_langs": ["en", "fr"]}, headers=AUTH)
    body = client.get("/api/settings", headers=AUTH).get_json()
    assert body["providers"]["translations:fr"]["order"] == ["google", "yandex"]
    assert body["providers"]["translations:fr"]["primary"] == "google"


def test_one_languages_order_does_not_touch_anothers(client, monkeypatch):
    _mock_catalogue(monkeypatch, {"translations": ["yandex", "google"]})
    resp = client.patch(
        "/api/settings",
        json={"providers": {"translations:de": {"order": ["yandex", "google"]}}},
        headers=AUTH,
    )
    assert resp.status_code == 200
    providers = resp.get_json()["providers"]
    assert providers["translations:de"]["order"] == ["yandex", "google"]
    assert providers["translations:en"]["order"] == ["google", "yandex"]


def test_a_per_language_order_survives_a_second_read(client, monkeypatch):
    _mock_catalogue(monkeypatch, {"translations": ["yandex", "google"]})
    client.patch(
        "/api/settings",
        json={"providers": {"translations:de": {"order": ["google", "yandex"], "disabled": ["yandex"]}}},
        headers=AUTH,
    )
    providers = client.get("/api/settings", headers=AUTH).get_json()["providers"]
    assert providers["translations:de"]["order"] == ["google", "yandex"]
    assert providers["translations:de"]["disabled"] == ["yandex"]
    assert providers["translations:de"]["primary"] == "google"


def test_a_language_removed_from_settings_keeps_its_stored_order(client, monkeypatch):
    _mock_catalogue(monkeypatch, {"translations": ["yandex", "google"]})
    client.patch(
        "/api/settings",
        json={"providers": {"translations:de": {"order": ["google", "yandex"]}}},
        headers=AUTH,
    )
    client.patch("/api/settings", json={"default_target_langs": ["en"]}, headers=AUTH)
    providers = client.get("/api/settings", headers=AUTH).get_json()["providers"]
    assert providers["translations:de"]["order"] == ["google", "yandex"]


def test_other_kinds_stay_single_however_many_languages_exist(client, monkeypatch):
    _mock_catalogue(monkeypatch, {"translations": ["yandex"], "ipa": ["nst"]})
    client.patch("/api/settings", json={"default_target_langs": ["en", "de", "fr"]}, headers=AUTH)
    providers = client.get("/api/settings", headers=AUTH).get_json()["providers"]
    assert [k for k in providers if k.startswith("ipa")] == ["ipa"]
    assert [k for k in providers if k.startswith("ipa")] == ["ipa"]


def test_a_malformed_per_language_kind_is_rejected(client, monkeypatch):
    _mock_catalogue(monkeypatch, {"translations": ["yandex"]})
    resp = client.patch(
        "/api/settings",
        json={"providers": {"translations:NOT A LANG": {"order": ["yandex"]}}},
        headers=AUTH,
    )
    assert resp.status_code == 400


def test_a_language_configured_in_the_same_request_can_be_ordered(client, monkeypatch):
    """The Settings page writes the language list and an order for it in one
    session; the key must not be refused merely because the language was not
    stored when the request arrived."""
    _mock_catalogue(monkeypatch, {"translations": ["yandex", "google"]})
    resp = client.patch(
        "/api/settings",
        json={
            "default_target_langs": ["en", "sv"],
            "providers": {"translations:sv": {"order": ["google", "yandex"]}},
        },
        headers=AUTH,
    )
    assert resp.status_code == 200
    assert resp.get_json()["providers"]["translations:sv"]["order"] == ["google", "yandex"]


def test_target_languages_are_normalised_on_write(client, monkeypatch):
    """A target language is a provider-preference storage key since D4, so a
    duplicate would render the same list twice and an upper-cased one would
    be served by GET and refused by PATCH."""
    _mock_catalogue(monkeypatch, {"translations": ["yandex"]})
    resp = client.patch(
        "/api/settings",
        json={"default_target_langs": [" EN ", "de", "en", "", "DE"]},
        headers=AUTH,
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["default_target_langs"] == ["en", "de"]
    assert sorted(k for k in body["providers"] if k.startswith("translations:")) == [
        "translations:de",
        "translations:en",
    ]


# ------------------------------------- stabbur-prefill-and-settings-fixes --
# D5 (the sheet sentence count K) and D4 (the catalogue is reused for up to
# 60 s, and a failed fetch is never held).


# ------------------------------------------- ytdlp-client-unification -----


def test_youtube_clip_window_defaults_to_five_both_sides(client, monkeypatch):
    _mock_catalogue(monkeypatch, {})
    body = client.get("/api/settings", headers=AUTH).get_json()
    assert body["youtube_clip_before_sec"] == 5
    assert body["youtube_clip_after_sec"] == 5


def test_youtube_clip_window_before_and_after_are_independent(client, monkeypatch):
    """Not symmetrical — changing one must not move the other."""
    _mock_catalogue(monkeypatch, {})
    resp = client.patch("/api/settings", json={"youtube_clip_before_sec": 3}, headers=AUTH)
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["youtube_clip_before_sec"] == 3
    assert body["youtube_clip_after_sec"] == 5

    resp = client.patch("/api/settings", json={"youtube_clip_after_sec": 10}, headers=AUTH)
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["youtube_clip_before_sec"] == 3
    assert body["youtube_clip_after_sec"] == 10

    body = client.get("/api/settings", headers=AUTH).get_json()
    assert (body["youtube_clip_before_sec"], body["youtube_clip_after_sec"]) == (3, 10)


def test_youtube_clip_window_rejects_out_of_range_value(client, monkeypatch):
    _mock_catalogue(monkeypatch, {})
    assert client.patch("/api/settings", json={"youtube_clip_before_sec": 31}, headers=AUTH).status_code == 400
    assert client.patch("/api/settings", json={"youtube_clip_before_sec": 0}, headers=AUTH).status_code == 400


# note-list-filters NL7 (D165): Rows per page is an operator setting, same
# device everywhere, default 50.
def test_notes_rows_per_page_defaults_to_fifty(client, monkeypatch):
    _mock_catalogue(monkeypatch, {})
    body = client.get("/api/settings", headers=AUTH).get_json()
    assert body["notes_rows_per_page"] == 50


def test_notes_rows_per_page_accepts_only_the_four_choices(client, monkeypatch):
    _mock_catalogue(monkeypatch, {})
    for choice in (25, 50, 100, 200):
        resp = client.patch("/api/settings", json={"notes_rows_per_page": choice}, headers=AUTH)
        assert resp.status_code == 200, resp.get_json()
        assert resp.get_json()["notes_rows_per_page"] == choice
    assert client.patch("/api/settings", json={"notes_rows_per_page": 30}, headers=AUTH).status_code == 400

    body = client.get("/api/settings", headers=AUTH).get_json()
    assert body["notes_rows_per_page"] == 200
    assert client.patch("/api/settings", json={"youtube_clip_before_sec": "5"}, headers=AUTH).status_code == 400
    assert client.patch("/api/settings", json={"youtube_clip_after_sec": 31}, headers=AUTH).status_code == 400
    assert client.patch("/api/settings", json={"youtube_clip_after_sec": 0}, headers=AUTH).status_code == 400
    assert client.patch("/api/settings", json={"youtube_clip_after_sec": "5"}, headers=AUTH).status_code == 400


def test_two_settings_reads_within_the_window_make_one_catalogue_call(client, monkeypatch):
    calls = []

    def fake_get(path, timeout=20.0):
        calls.append(path)
        return 200, {"ipa": ["nst"]}

    settings_routes.reset_catalogue_cache()
    monkeypatch.setattr(smia_client, "get", fake_get)
    client.get("/api/settings", headers=AUTH)
    client.get("/api/settings", headers=AUTH)
    client.patch("/api/settings", json={"theme": "dark"}, headers=AUTH)
    assert calls == ["/providers"]


def test_a_failed_catalogue_fetch_is_not_cached(client, monkeypatch):
    """Caching a failure would keep reconciliation degraded for a minute
    after smia came back, turning a blip into a minute of lost providers."""
    state = {"up": False}

    def fake_get(path, timeout=20.0):
        if not state["up"]:
            raise smia_client.SmiaUnavailableError("down")
        return 200, {"ipa": ["nst"]}

    settings_routes.reset_catalogue_cache()
    monkeypatch.setattr(smia_client, "get", fake_get)
    assert client.get("/api/settings", headers=AUTH).get_json()["providers"]["ipa"]["order"] == []
    state["up"] = True
    assert client.get("/api/settings", headers=AUTH).get_json()["providers"]["ipa"]["order"] == ["nst"]




# ----------------------------------------------- stabbur-senses-model ------
# The Settings sections (prefill, definitions, ipa, audio, expressions), the
# new provider kinds and the providers a kind may no longer list.

SMIA_CATALOGUE = {
    "inflections": ["kaikki", "ordbank", "dictcc_api"],
    "ipa": ["kaikki", "nst"],
    "tts": ["dictcc_api", "kaikki", "pygmalion", "forvo", "filmot"],
    # ^ `forvo` is a real /tts provider since smia's `link-providers`, and
    # `filmot` is still link-only. Both are left in this fixture on purpose:
    # the exclusion test below has to see a catalogue that names the one
    # stabbur drops AND the one it must now keep.
    "translations": ["bing", "dictcc", "google", "lexin"],
    "definitions": ["dictcc_api", "dictcc_static", "google", "kaikki", "lexin", "ordbokene"],
    "expressions": ["dictcc_api", "dictcc_static", "kaikki", "lexin", "ordbokene"],
    "links": ["filmot", "forvo", "filmot_channels"],
}


def test_section_defaults(client, monkeypatch):
    """SM-B06 / SM15, SM23, SM30, SM36 defaults."""
    _mock_catalogue(monkeypatch, SMIA_CATALOGUE)
    body = client.get("/api/settings", headers=AUTH).get_json()
    assert body["prefill"] == {
        "on_open": {"triage": True, "editor": False},
        "inflection_gate": True,
        "auto_continue": {"triage": 0, "editor": 0},
        "next_tab_after_continue": {"triage": True, "editor": True},
        "stages": {"definitions": 2, "ipa": 2, "audio": 2, "expressions": 2},
    }
    assert body["definitions"]["grouping"] == "provider"
    assert body["definitions"]["prefill_senses"] == 3
    assert body["definitions"]["prefill_examples"] == 2
    langs = body["definitions"]["languages"]
    assert langs["ordbokene"] == ["nb"]
    assert langs["lexin"] == ["nb"]
    assert langs["dictcc_api"] == ["en", "de"]
    assert langs["kaikki"] == ["en"]
    assert langs["google"] == ["nb", "en", "de"]
    assert body["ipa"]["dialects"] == {
        "order": ["standard", "east", "southwest", "west", "central", "north"], "disabled": []
    }
    assert body["audio"]["dialects"]["order"][-1] == "unassigned"
    assert body["audio"]["dialects"]["order"][:6] == body["ipa"]["dialects"]["order"]
    assert body["expressions"] == {"grouping": "provider"}


def test_definition_languages_available_stay_when_unticked(client, monkeypatch):
    """SM-C13: the chips are what a provider RETURNS, so unticking dict.cc
    `de` leaves the `de` chip there (unticked)."""
    _mock_catalogue(monkeypatch, SMIA_CATALOGUE)
    assert client.patch(
        "/api/settings", json={"definitions": {"languages": {"dictcc_api": ["en"]}}}, headers=AUTH
    ).status_code == 200
    body = client.get("/api/settings", headers=AUTH).get_json()
    assert body["definitions"]["languages"]["dictcc_api"] == ["en"]
    avail = body["definition_languages_available"]
    assert avail["dictcc_api"] == ["en", "de"]
    assert avail["ordbokene"] == ["nb"]
    assert avail["google"] == ["nb", "en", "de"]
    assert set(avail) == set(body["providers"]["definitions"]["order"])


def test_new_kinds_and_default_provider_orders(client, monkeypatch):
    _mock_catalogue(monkeypatch, SMIA_CATALOGUE)
    providers = client.get("/api/settings", headers=AUTH).get_json()["providers"]
    # SM-C setup order; dictcc_static (catalogue-only) appended.
    assert providers["definitions"]["order"] == ["ordbokene", "lexin", "dictcc_api", "kaikki", "google", "dictcc_static"]
    assert providers["expressions"]["order"][:4] == ["ordbokene", "lexin", "dictcc_api", "kaikki"]
    assert providers["links"]["order"] == ["forvo", "filmot", "filmot_channels"]
    assert providers["translations:en"]["order"] == ["google", "bing"]
    assert "examples" not in providers


def test_excluded_providers_are_never_listed(client, monkeypatch):
    """SM17 (dict.cc out of inflections), SM33 (dict.cc and lexin out of
    translations), SM30 (the filmot providers out of /tts) — even when the
    catalogue or a stored order still names them.

    SM30 USED TO COVER `forvo` TOO, and that is exactly how it went wrong:
    smia gave forvo a real API (`link-providers`) and this list kept it out
    of Audio with no error and nothing to press, which read as a provider
    cache that would not refresh. The exclusion is now what it claims to be
    — providers that can only ever hand back a URL."""
    _mock_catalogue(monkeypatch, SMIA_CATALOGUE)
    client.patch(
        "/api/settings",
        json={"providers": {"translations:en": {"order": ["dictcc", "lexin", "bing", "google"]}}},
        headers=AUTH,
    )
    providers = client.get("/api/settings", headers=AUTH).get_json()["providers"]
    assert providers["inflections"]["order"] == ["kaikki", "ordbank"]
    assert providers["pos"]["order"] == ["kaikki", "ordbank"]
    assert providers["translations:en"]["order"] == ["bing", "google"]
    # filmot dropped, forvo kept: the catalogue names both.
    assert providers["tts"]["order"] == ["dictcc_api", "kaikki", "pygmalion", "forvo"]


def test_a_section_patch_is_partial_and_merges(client, monkeypatch):
    _mock_catalogue(monkeypatch, SMIA_CATALOGUE)
    resp = client.patch("/api/settings", json={"prefill": {"auto_continue": {"triage": 5}}}, headers=AUTH)
    assert resp.status_code == 200
    resp = client.patch("/api/settings", json={"prefill": {"stages": {"ipa": 1}}}, headers=AUTH)
    prefill = resp.get_json()["prefill"]
    assert prefill["auto_continue"] == {"triage": 5, "editor": 0}
    assert prefill["stages"] == {"definitions": 2, "ipa": 1, "audio": 2, "expressions": 2}
    assert prefill["on_open"] == {"triage": True, "editor": False}

    resp = client.patch(
        "/api/settings",
        json={"definitions": {"languages": {"dictcc_api": ["en"]}, "grouping": "pos", "prefill_senses": 2}},
        headers=AUTH,
    )
    d = resp.get_json()["definitions"]
    assert d["languages"]["dictcc_api"] == ["en"]
    assert d["languages"]["google"] == ["nb", "en", "de"]
    assert (d["grouping"], d["prefill_senses"], d["prefill_examples"]) == ("pos", 2, 2)


def test_ipa_and_audio_dialect_lists_are_independent(client, monkeypatch):
    """SM-D11."""
    _mock_catalogue(monkeypatch, SMIA_CATALOGUE)
    client.patch(
        "/api/settings",
        json={"audio": {"dialects": {"order": ["unassigned", "west"], "disabled": ["north"]}}},
        headers=AUTH,
    )
    body = client.get("/api/settings", headers=AUTH).get_json()
    assert body["audio"]["dialects"]["order"] == [
        "unassigned", "west", "standard", "east", "southwest", "central", "north"
    ]
    assert body["audio"]["dialects"]["disabled"] == ["north"]
    assert body["ipa"]["dialects"]["order"] == ["standard", "east", "southwest", "west", "central", "north"]


@pytest.mark.parametrize(
    "body",
    [
        {"prefill": {"auto_continue": {"triage": 31}}},
        {"prefill": {"auto_continue": {"triage": True}}},
        {"prefill": {"stages": {"inflections": 2}}},
        {"prefill": {"stages": {"ipa": 3}}},
        {"prefill": {"on_open": {"triage": "yes"}}},
        {"prefill": {"bogus": 1}},
        {"definitions": {"grouping": "expression"}},
        {"definitions": {"prefill_senses": 0}},
        {"definitions": {"languages": {"lexin": "nb"}}},
        {"definitions": {"languages": {"nosuchprovider": ["en"]}}},
        {"definitions": {"languages": {"lexin": ["fr"]}}},
        {"definitions": {"languages": {"ordbokene": ["en"]}}},
        {"ipa": {"dialects": {"order": ["unassigned"]}}},
        {"audio": {"dialects": {"order": ["east", "east"]}}},
        {"expressions": {"grouping": "pos"}},
        {"providers": {"examples": {"order": []}}},
    ],
)
def test_invalid_section_values_are_refused(client, monkeypatch, body):
    _mock_catalogue(monkeypatch, SMIA_CATALOGUE)
    assert client.patch("/api/settings", json=body, headers=AUTH).status_code == 400


# ------------------------------------------- refreshing the catalogue ------
#
# The catalogue is reused for CATALOGUE_TTL seconds and there was no handle
# on that timer: a provider smia had just gained did not appear, and the
# page had nothing to press. These cover the handle, and — just as
# important — that the answer distinguishes "stale" from "stabbur will not
# list this one, refresh as often as you like".

def test_refresh_re_asks_smia_within_the_ttl(client, monkeypatch):
    calls = []

    def fake_get(path, timeout=20.0):
        calls.append(path)
        # The second answer is what a provider appearing in smia looks like.
        if len(calls) == 1:
            return 200, {"tts": ["dictcc_api"], "ipa": ["nst"]}
        return 200, {"tts": ["dictcc_api", "forvo"], "ipa": ["nst"]}

    settings_routes.reset_catalogue_cache()
    monkeypatch.setattr(smia_client, "get", fake_get)

    assert client.get("/api/settings", headers=AUTH).get_json()["providers"]["tts"]["order"] == ["dictcc_api"]
    # A second read inside the TTL is served from the cache — that is the
    # behaviour being worked around, not a bug.
    client.get("/api/settings", headers=AUTH)
    assert len(calls) == 1

    body = client.post("/api/settings/providers/refresh", headers=AUTH).get_json()
    assert len(calls) == 2
    assert body["catalogue"]["tts"] == ["dictcc_api", "forvo"]
    assert body["settings"]["providers"]["tts"]["order"] == ["dictcc_api", "forvo"]


def test_refresh_reports_what_stabbur_itself_drops(client, monkeypatch):
    # The failure this closes: `filmot` is in smia's tts list and will NEVER
    # appear under Audio, for stabbur's own reasons. Without this, that is
    # indistinguishable from a cache that has not caught up.
    _mock_catalogue(monkeypatch, {"tts": ["dictcc_api", "forvo", "filmot"], "ipa": ["nst"]})
    body = client.post("/api/settings/providers/refresh", headers=AUTH).get_json()
    assert body["excluded"]["tts"] == ["filmot"]
    assert "forvo" not in body["excluded"].get("tts", [])
    assert body["settings"]["providers"]["tts"]["order"] == ["dictcc_api", "forvo"]


def test_refresh_says_so_when_smia_cannot_be_read(client, monkeypatch):
    settings_routes.reset_catalogue_cache()
    monkeypatch.setattr(
        smia_client, "get",
        lambda path, timeout=20.0: (_ for _ in ()).throw(smia_client.SmiaUnavailableError("down")),
    )
    resp = client.post("/api/settings/providers/refresh", headers=AUTH)
    assert resp.status_code == 502
    # Never "smia has no providers" — an empty catalogue read as an answer
    # is how a blip becomes a settings page that quietly lists nothing.
    assert "smia" in resp.get_json()["error"]


def test_refresh_query_param_on_the_plain_read(client, monkeypatch):
    calls = []

    def fake_get(path, timeout=20.0):
        calls.append(path)
        return 200, {"tts": ["dictcc_api"], "ipa": ["nst"]}

    settings_routes.reset_catalogue_cache()
    monkeypatch.setattr(smia_client, "get", fake_get)
    client.get("/api/settings", headers=AUTH)
    client.get("/api/settings", headers=AUTH)
    assert len(calls) == 1
    client.get("/api/settings?refresh=1", headers=AUTH)
    assert len(calls) == 2
