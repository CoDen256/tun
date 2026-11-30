"""
ore-progress spec: answers stored server-side, settings server-side, and the
derived views (accuracy, weak pairs, confusion, By type, history).
"""

from __future__ import annotations

from tests.conftest import AUTH


def post(client, **kw):
    body = {"round": "r1", "item": 0, "len": 5, "ex": "e184", "mode": "identify", "target": "ski",
            "pair": ["ski", "sky"], "played": {"word": "ski", "d": "Oslo", "sex": "M", "f": "x.mp3"},
            "choice": "ski", "ok": True, "setting": "Oslo"}
    body.update(kw)
    return client.post("/api/v1/answers", json=body, headers=AUTH)


def test_answers_need_the_operator_or_internal_credential(client):
    assert client.post("/api/v1/answers", json={}).status_code == 401
    assert client.get("/api/v1/progress").status_code == 401


def test_settings_default_and_persist(client):
    r = client.get("/api/v1/settings", headers=AUTH)
    assert r.get_json() == {"dialect": "Oslo", "mixed": False, "autoplay": True, "len": 10, "theme": "system"}
    r = client.put("/api/v1/settings", json={"len": 5, "dialect": "Bergen", "theme": "dark"}, headers=AUTH)
    assert r.status_code == 200
    assert client.get("/api/v1/settings", headers=AUTH).get_json()["len"] == 5
    assert client.put("/api/v1/settings", json={"len": 7}, headers=AUTH).status_code == 400
    assert client.put("/api/v1/settings", json={"dialect": "Paris"}, headers=AUTH).status_code == 400


def test_answer_validation(client):
    assert post(client, mode="dance").status_code == 400
    assert post(client, ex="nope").status_code == 400
    assert post(client, mode="record", grade=None).status_code == 400
    assert post(client, mode="record", grade=2, ok=False).status_code == 201


def test_one_row_per_answer_and_accuracy(client, cat):
    ex = next(e for e in cat.exercises if e["t"] == "y: - i:")["id"]
    for k, ok in enumerate([True, False, True, True, False]):
        assert post(client, ex=ex, item=k, ok=ok, choice="ski" if ok else "sky").status_code == 201
    p = client.get("/api/v1/progress", headers=AUTH).get_json()
    assert p["total"] == 5
    assert p["ex"][ex]["acc"] == 60 and p["ex"][ex]["tries"] == 5
    assert p["ex"][ex]["best"]["identify"] == 6
    assert p["history"]["rounds"][0]["ok"] == 3 and p["history"]["rounds"][0]["n"] == 5


def test_weak_pair_usually_heard_as(client, cat):
    ex = next(e for e in cat.exercises if e["t"] == "y: - i:")["id"]
    for k, ok in enumerate([False, False, True, False, False]):
        post(client, ex=ex, item=k, ok=ok, choice="ski" if ok else "sky")
    weak = client.get("/api/v1/progress", headers=AUTH).get_json()["weak"]
    w = next(w for w in weak if {w["a"], w["b"]} == {"ski", "sky"})
    assert w["a"] == "ski" and w["heard"] == "sky" and w["miss"] == 80
    assert w["last"] == [False, False, True, False, False]
    assert w["kind"] == "v"


def test_confusion_cell(client, cat):
    ex = next(e for e in cat.exercises if e["t"] == "y: - i:")["id"]
    for k in range(4):
        post(client, ex=ex, item=k, ok=False, choice="sky")
    c = client.get("/api/v1/progress", headers=AUTH).get_json()["confusion"]
    assert c["cells"]["iː|yː"] == 100


def test_pronunciation_line_counts_self_grades(client, cat):
    ex = next(e for e in cat.exercises if e["t"] == "pʰ - ʋ final")["id"]
    for k, g in enumerate([2] * 6 + [1] * 3 + [0]):
        assert post(client, ex=ex, item=k, len=10, mode="record", grade=g, target="av",
                     choice=None, ok=None).status_code == 201
    pron = client.get("/api/v1/progress", headers=AUTH).get_json()["bytype"]["pron"]
    assert (pron["g2"], pron["g1"], pron["g0"], pron["n"]) == (6, 3, 1, 10)


def test_catalogue_and_takes_endpoints(client, cat):
    r = client.get("/api/v1/catalogue", headers=AUTH)
    body = r.get_json()
    assert len(body["exercises"]) == 299 and len(body["lac"]) == 10
    ex = next(e for e in cat.exercises if e["t"] == "y: - i:")["id"]
    takes = client.get(f"/api/v1/exercises/{ex}/takes", headers=AUTH).get_json()
    t = takes["ski"][0]
    a = client.get("/" + t["u"], headers=AUTH)
    assert a.status_code == 200 and a.mimetype == "audio/mpeg"
    assert "immutable" in a.headers["Cache-Control"]
    assert client.get("/audio/" + "0" * 64 + ".mp3", headers=AUTH).status_code == 404


def test_catalogue_loading_is_503(db_url, monkeypatch):
    import app as app_mod
    monkeypatch.setattr(app_mod.LOADER, "catalogue", None)
    r = app_mod.app.test_client().get("/api/v1/catalogue", headers=AUTH)
    assert r.status_code == 503 and r.get_json()["loading"] is True
