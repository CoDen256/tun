"""
ore-progress-per-dialect: cells, roll-ups, N/A, resets, mixed rounds — one
test per spec scenario, on the real catalogue.
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

import mastery as M
from tests.conftest import AUTH

T0 = datetime(2026, 12, 1, tzinfo=timezone.utc)


def ex(cat, title):
    return next(e for e in cat.exercises if e["t"] == title)


class Log:
    """Synthetic answer rows, one second apart."""

    def __init__(self):
        self.rows, self.t = [], T0

    def add(self, e, pair, mode, d, ok, target=None, **kw):
        self.t += timedelta(seconds=1)
        self.rows.append({"at": self.t, "exercise_id": e["id"], "mode": mode, "pair": list(pair) if pair else pair,
                          "target": target or (pair[0] if pair else None), "played_dialect": d,
                          "played_word": kw.get("played_word"), "correct": ok, "round_id": "r", "item": 0,
                          "round_len": 10, "choice": None, "grade": kw.get("grade")})


def idx(e, key):
    return e["ik"].index(key)


def test_three_in_a_row_counts_only_for_the_dialect_played(cat):
    e, L = ex(cat, "y: - i:"), Log()
    for _ in range(3):
        L.add(e, ["ski", "sky"], "axb", "Bergen", True)
    c = M.cells(L.rows, [], cat)
    assert M.is_done(c[(e["id"], "ski|sky", "axb", "Bergen")])
    assert (e["id"], "ski|sky", "axb", "Oslo") not in c


def test_a_miss_does_not_lower_the_best_streak(cat):
    e, L = ex(cat, "y: - i:"), Log()
    for ok in (True, True, False, False, False):
        L.add(e, ["ski", "sky"], "axb", "Bergen", ok)
    f = M.cells(L.rows, [], cat)[(e["id"], "ski|sky", "axb", "Bergen")]
    assert M.streak(f) == 2 and not M.is_done(f)


def test_done_stays_done(cat):
    e, L = ex(cat, "y: - i:"), Log()
    for ok in (True, True, True, False):
        L.add(e, ["ski", "sky"], "axb", "Bergen", ok)
    f = M.cells(L.rows, [], cat)[(e["id"], "ski|sky", "axb", "Bergen")]
    assert M.is_done(f) and M.streak(f) == 3


def test_best_streak_needs_consecutive_answers(cat):
    assert M.streak([True, False, True, False, True]) == 1
    assert M.streak([True] * 7) == 3


def test_partial_credit_rolls_up(cat):
    e, L = ex(cat, "y: - i:"), Log()
    for m, n in (("axb", 3), ("identify", 2)):
        for _ in range(n):
            L.add(e, ["ski", "sky"], m, "Oslo", True)
    for _ in range(4):
        L.add(e, ["ski", "sky"], "write", "Oslo", False)
    R = M.Rollup(cat, M.cells(L.rows, [], cat))
    assert R.pair(e, idx(e, "ski|sky"), "Oslo") == 56


def test_pair_rollup_two_of_three_modes(cat):
    e, L = ex(cat, "y: - i:"), Log()
    for m in ("axb", "identify"):
        for _ in range(3):
            L.add(e, ["ski", "sky"], m, "Oslo", True)
    R = M.Rollup(cat, M.cells(L.rows, [], cat))
    assert R.pair(e, idx(e, "ski|sky"), "Oslo") == 67


def test_record_and_compare_counts_for_nothing(cat):
    e, L = ex(cat, "y: - i:"), Log()
    for _ in range(5):
        L.add(e, ["ski", "sky"], "record", "Oslo", True, grade=2)
    assert M.cells(L.rows, [], cat) == {}


def test_na_is_not_missing_for_an_oslo_only_cluster(cat):
    e, L = ex(cat, "seil or speil"), Log()
    for i, key in enumerate(e["ik"]):
        pair = key.split("|")
        assert M.available(e, i) in (["Oslo"], [])
        for m in M.counted_modes("cl"):
            for _ in range(3):
                L.add(e, pair, m, "Oslo", True)
    R = M.Rollup(cat, M.cells(L.rows, [], cat))
    assert R.exercise(e, "Oslo") == 100
    assert R.exercise_all(e) == 100
    assert all(R.exercise(e, d) is None for d in M.DIALECTS if d != "Oslo")


def test_all_dialects_averages_over_recorded_dialects_only(cat):
    e = ex(cat, "y: - i:")
    i = idx(e, "bli|bly")
    rec = M.available(e, i)
    assert 0 < len(rec) < 8
    L = Log()
    for m in M.counted_modes("v"):
        for _ in range(3):
            L.add(e, ["bli", "bly"], m, rec[0], True)
    R = M.Rollup(cat, M.cells(L.rows, [], cat))
    assert R.pair(e, i, rec[0]) == 100
    missing = [d for d in M.DIALECTS if d not in rec]
    assert all(R.pair(e, i, d) is None for d in missing)
    assert R.pair_all(e, i) == M.pct(1 / len(rec))


def test_a_sound_is_the_mean_of_every_pair_it_occurs_in(cat):
    e, L = ex(cat, "y: - i:"), Log()
    for m in M.counted_modes("v"):
        for _ in range(3):
            L.add(e, ["ski", "sky"], m, "Oslo", True)
    R = M.Rollup(cat, M.cells(L.rows, [], cat))
    pairs = [R.pair_x(x, i, "Oslo") for x in R.contrasts_of("yː") for i in range(len(x["ik"]))]
    pairs = [p for p in pairs if p is not None]
    assert R.sound("yː", "Oslo") == M.pct(sum(pairs) / len(pairs)) > 0
    assert R.sound("yː", "Bergen") == 0


def test_matrix_follows_answers_in_one_dialect_only(cat):
    e, L = ex(cat, "y: - i:"), Log()
    before = M.Rollup(cat, M.cells([], [], cat))
    for m in M.counted_modes("v"):
        for _ in range(3):
            L.add(e, ["ski", "sky"], m, "Stavanger", True)
    after = M.Rollup(cat, M.cells(L.rows, [], cat))
    assert after.kind("v", "Stavanger") >= before.kind("v", "Stavanger")
    assert after.exercise(e, "Stavanger") > before.exercise(e, "Stavanger")
    for d in M.DIALECTS:
        if d != "Stavanger":
            assert after.kind("v", d) == before.kind("v", d)


def test_old_intonation_rows_without_a_pair_map_to_their_group(cat):
    e = next(x for x in cat.exercises if x["k"] == "in")
    g = next(g for g in cat.lac if g["q"][0]["t"] == "Sitter hunden på trappa?")
    L = Log()
    for _ in range(3):
        L.add(e, None, "focus", "Oslo", True, target="Sitter hunden på trappa?")
    L.add(e, ["Sitter hunden på trappa?"], "focus", "Oslo", True, target="Sitter hunden på trappa?")
    c = M.cells(L.rows, [], cat)
    key = f"g:{g['a'][0]['f']}"
    assert len(c[(e["id"], key, "focus", "Oslo")]) == 4


def test_mixed_round_is_longer_and_varied(cat):
    e = ex(cat, "y: - i:")
    r = M.mixed_round(cat, {}, e, "axb", 10, random.Random(1))
    assert r["size"] == 30 and len(r["items"]) == 30
    assert {x["key"] for x in r["items"]} == set(e["ik"])
    assert len({x["d"] for x in r["items"]}) >= 3
    for a, b in zip(r["items"], r["items"][1:]):
        assert a["d"] != b["d"]
    for x in r["items"]:
        assert x["d"] in M.available(e, x["i"])


def test_mixed_round_draws_only_unfinished_cells(cat):
    e, L = ex(cat, "y: - i:"), Log()
    i = idx(e, "ski|sky")
    for d in M.available(e, i):
        for _ in range(3):
            L.add(e, ["ski", "sky"], "axb", d, True)
    c = M.cells(L.rows, [], cat)
    for seed in range(5):
        r = M.mixed_round(cat, c, e, "axb", 20, random.Random(seed))
        assert all(x["key"] != "ski|sky" for x in r["items"])


def post(client, ex_id, pair, mode, d, ok, k):
    return client.post("/api/v1/answers", headers=AUTH, json={
        "round": "r", "item": k, "len": 10, "ex": ex_id, "mode": mode, "target": pair[0], "pair": pair,
        "played": {"word": pair[0], "d": d, "sex": "M", "f": "x.mp3"}, "choice": pair[0], "ok": ok,
        "setting": "mixed"})


def test_reset_and_undo_keep_the_answers(client, cat):
    e = ex(cat, "y: - i:")
    k = 0
    for _ in range(3):   # Match done in Oslo, Bergen, Trondheim → 33% each of 3 modes
        for d in ("Oslo",):
            assert post(client, e["id"], ["ski", "sky"], "axb", d, True, k).status_code == 201
            k += 1
    pct = lambda: next(i for i in client.get(f"/api/v1/mastery/exercise/{e['id']}", headers=AUTH)  # noqa: E731
                       .get_json()["items"] if i["key"] == "ski|sky")["pct"]["Oslo"]
    assert pct() == 33
    post(client, e["id"], ["ski", "sky"], "axb", "Oslo", False, 5)
    assert pct() == 33   # a miss never lowers it
    total = client.get("/api/v1/progress", headers=AUTH).get_json()["total"]
    r = client.post("/api/v1/pairs/reset", headers=AUTH, json={"ex": e["id"], "key": "ski|sky"})
    assert r.status_code == 201
    assert pct() == 0
    assert client.get("/api/v1/progress", headers=AUTH).get_json()["total"] == total
    assert client.post("/api/v1/pairs/undo", headers=AUTH,
                       json={"ex": e["id"], "key": "ski|sky", "id": r.get_json()["id"]}).status_code == 200
    assert pct() == 33
    # after a reset, new answers build from zero; history keeps the old round
    client.post("/api/v1/pairs/reset", headers=AUTH, json={"ex": e["id"], "key": "ski|sky"})
    post(client, e["id"], ["ski", "sky"], "axb", "Oslo", True, 9)
    cell = next(i for i in client.get(f"/api/v1/mastery/exercise/{e['id']}", headers=AUTH).get_json()["items"]
                if i["key"] == "ski|sky")["cells"]["axb"]["Oslo"]
    assert cell["streak"] == 1 and not cell["done"]
    assert client.get("/api/v1/progress", headers=AUTH).get_json()["history"]["rounds"]


def test_reset_rejects_unknown_items(client, cat):
    e = ex(cat, "y: - i:")
    assert client.post("/api/v1/pairs/reset", headers=AUTH, json={"ex": e["id"], "key": "x|y"}).status_code == 404
    assert client.post("/api/v1/pairs/undo", headers=AUTH, json={"ex": e["id"], "key": "ski|sky", "id": 1}).status_code == 409
    assert client.post("/api/v1/pairs/undo", headers=AUTH, json={"ex": e["id"], "key": "ski|sky"}).status_code == 400


def test_rollup_and_mixed_round_endpoints(client, cat):
    e = ex(cat, "y: - i:")
    for k in range(3):
        post(client, e["id"], ["ski", "sky"], "axb", "Bergen", True, k)
    r = client.get("/api/v1/mastery/rollup?dialect=Bergen", headers=AUTH).get_json()
    assert r["exercises"][e["id"]] > 0 and r["dialects"]["Oslo"] == 0
    assert client.get("/api/v1/mastery/rollup?dialect=Paris", headers=AUTH).status_code == 400
    cells = client.get("/api/v1/mastery", headers=AUTH).get_json()["cells"]
    assert cells[e["id"]]["ski|sky"]["axb"]["Bergen"] == {"s": 3, "r": 3, "h": [1, 1, 1]}
    m = client.get(f"/api/v1/mixed-round?ex={e['id']}&mode=axb&len=10", headers=AUTH).get_json()
    assert m["size"] == 30 and not any(x["key"] == "ski|sky" and x["d"] == "Bergen" for x in m["items"])
    assert client.get(f"/api/v1/mixed-round?ex={e['id']}&mode=record&len=10", headers=AUTH).status_code == 400


def test_match_comes_first():
    assert M.MODE_ORDER[0] == "axb" and M.counted_modes("v")[:2] == ["axb", "identify"]


def test_undo_reverts_only_its_own_reset(client, cat):
    e = ex(cat, "y: - i:")
    for k in range(3):
        post(client, e["id"], ["ski", "sky"], "axb", "Oslo", True, k)
    body = {"ex": e["id"], "key": "ski|sky"}
    first = client.post("/api/v1/pairs/reset", headers=AUTH, json=body).get_json()["id"]
    second = client.post("/api/v1/pairs/reset", headers=AUTH, json=body).get_json()["id"]
    assert client.post("/api/v1/pairs/undo", headers=AUTH, json={**body, "id": second}).status_code == 200
    # the first Clear's Undo is stale now: refused, the progress stays cleared
    assert client.post("/api/v1/pairs/undo", headers=AUTH, json={**body, "id": first}).status_code == 409
    item = next(i for i in client.get(f"/api/v1/mastery/exercise/{e['id']}", headers=AUTH).get_json()["items"]
                if i["key"] == "ski|sky")
    assert item["pct"]["Oslo"] == 0
    assert client.post("/api/v1/pairs/undo", headers=AUTH, json={**body, "id": second}).status_code == 409


def test_type_is_the_mean_over_every_recorded_pair_of_the_type(cat):
    e, L = ex(cat, "Tonelag 2A"), Log()
    assert len(e["p"]) == 5
    for key in e["ik"]:
        for m in M.counted_modes("wa"):
            for _ in range(3):
                L.add(e, key.split("|"), m, "Oslo", True)
    R = M.Rollup(cat, M.cells(L.rows, [], cat))
    assert R.exercise(e, "Oslo") == 100
    n = sum(1 for x in cat.exercises if x["k"] == "wa" for i in range(len(x["ik"])) if "Oslo" in M.available(x, i))
    assert R.kind("wa", "Oslo") == M.pct(5 / n) == 1      # not 11 (the mean of exercise %)


def test_rounding_is_half_up_once_and_never_a_false_100():
    assert M.round_half_up(66.5) == 67 and round(66.5) == 66        # Python's own would differ from JS
    assert M.pct((1 / 3 + 1) / 2) == 67                              # [33%, 100%] → 67, as Math.round
    assert M.pct(0.996) == 99 and M.pct(1.0) == 100                  # 99.6 is not done
    assert M.pct(None) is None


def test_no_false_100_up_the_rollup(cat):
    e, L = ex(cat, "Tonelag 1B"), Log()     # 53 pairs × 4 modes: one cell short of all
    skip = e["ik"][0]
    for key in e["ik"]:
        for m in M.counted_modes("wa"):
            if key == skip and m == "write":
                continue
            for _ in range(3):
                L.add(e, key.split("|"), m, "Oslo", True)
    R = M.Rollup(cat, M.cells(L.rows, [], cat))
    assert R.exercise_x(e, "Oslo") > 0.995               # rounds to 100 …
    assert R.exercise(e, "Oslo") == 99                   # … but is shown 99: not everything is done


def test_classification_items_need_an_other_pattern_partner_in_the_dialect(cat):
    e = ex(cat, "Tonelag 3A")
    r = M.mixed_round(cat, {}, e, "axb", 20, random.Random(3))
    for x in r["items"]:
        assert x["d"] in M.partner_dialects(e, x["i"])
    # a word with no other-pattern word recorded in a dialect is never offered there
    for i in range(len(e["ik"])):
        partners = M.partner_dialects(e, i)
        for c_i, d in M.unfinished(cat, {}, e, "axb"):
            if c_i == i:
                assert d in partners


# ---------------------------------------------------------------------------
# ore-learning-path
# ---------------------------------------------------------------------------

import path as P


def _fill(L, cat, e, mode, d, runs=3):
    """Answer every recorded item of `e` correctly `runs` times in `mode`/`d`."""
    for i, k in enumerate(e["ik"]):
        if d not in M.available(e, i):
            continue
        ps = M.partner_dialects(e, i)
        if ps is not None and d not in ps:
            continue
        pair = k.split("|") if "|" in k else None
        for _ in range(runs):
            L.add(e, pair, mode, d, True, target=None if pair else k)


def _list(cat, rows=(), d="Oslo", recorded=None):
    cm = M.cells(list(rows), [], cat)
    return P.path_payload(cat, cm, d, recorded)["steps"]


def _key(s):
    return (s["ex"], s["mode"], s["level"])


def test_path_has_ten_steps_matches_first_across_types(cat):
    steps = _list(cat)
    assert len(steps) == 10
    kinds = [cat.by_id[s["ex"]]["k"] for s in steps[:4]]
    assert len(set(kinds)) == len(kinds) > 1
    assert all(s["mode"] == "axb" and s["level"] == 1 for s in steps[:3])


def test_intonation_is_not_on_the_path(cat):
    for d in ("Oslo", "all"):
        full = P.path_payload(cat, {}, d, None, limit=10_000)["steps"]
        assert full and all(cat.by_id[s["ex"]]["k"] != "in" for s in full)


def test_path_is_deterministic(cat):
    assert _list(cat) == _list(cat)


def test_no_step_precedes_the_match_step_of_its_exercise(cat):
    seen = {}
    full = P.path_payload(cat, {}, "Oslo", None, limit=10_000)["steps"]
    for k, s in enumerate(full):
        if s["mode"] != "axb" and s["mode"] != "focus" and s["level"] == 1:
            assert (s["ex"], 1) in seen, s
        if s["mode"] in ("axb", "focus") and s["level"] == 1:
            seen[(s["ex"], 1)] = k
    # a follow-up (Identify) comes after at least 2 other rows following its Match row
    first = full[0]
    ident = next(k for k, s in enumerate(full) if s["ex"] == first["ex"] and s["mode"] == "identify" and s["level"] == 1)
    assert ident >= 3


def test_completing_step_one_leaves_the_rest_unchanged(cat):
    before = _list(cat)
    e = cat.by_id[before[0]["ex"]]
    L = Log()
    _fill(L, cat, e, before[0]["mode"], "Oslo")
    after = _list(cat, L.rows)
    assert [_key(s) for s in after[:9]] == [_key(s) for s in before[1:]]
    assert _key(after[9]) not in {_key(s) for s in before}


def test_a_step_not_reached_stays_first_with_a_pair_count(cat):
    before = _list(cat)
    e = cat.by_id[before[0]["ex"]]
    L = Log()
    k = e["ik"][0]
    pair = k.split("|") if "|" in k else None
    L.add(e, pair, before[0]["mode"], "Oslo", True, target=None if pair else k)
    after = _list(cat, L.rows)
    assert _key(after[0]) == _key(before[0]) and after[0]["pairsDone"] <= before[0]["pairsDone"] + 1


def test_out_of_order_work_removes_only_that_step(cat):
    before = _list(cat)
    e = cat.by_id[before[4]["ex"]]
    L = Log()
    _fill(L, cat, e, before[4]["mode"], "Oslo", runs=before[4]["level"])
    after = _list(cat, L.rows)
    keys = [_key(s) for s in after]
    assert _key(before[4]) not in keys
    rest = [_key(s) for s in before if _key(s) != _key(before[4])]
    assert keys[:len(rest)] == rest[:len(keys)]


def test_per_dialect_lists_only_recorded_exercises_and_ignore_other_dialects(cat):
    steps = _list(cat, d="Bergen")
    for s in steps:
        e = cat.by_id[s["ex"]]
        assert any("Bergen" in M.available(e, i) for i in range(len(e["ik"])))
    e = cat.by_id[steps[0]["ex"]]
    L = Log()
    _fill(L, cat, e, steps[0]["mode"], "Oslo")
    assert [_key(s) for s in _list(cat, L.rows, "Bergen")] == [_key(s) for s in steps]


def test_record_step_only_after_every_counted_mode_is_3_of_3(cat):
    e = cat.exercises[0] if cat.exercises[0]["k"] != "in" else next(x for x in cat.exercises if x["k"] != "in")
    full = lambda rows, rec=None: P.path_payload(cat, M.cells(rows, [], cat), "Oslo", rec, limit=10_000)["steps"]  # noqa: E731
    assert not any(s["ex"] == e["id"] and s["mode"] == "record" for s in full([]))
    L = Log()
    for m in M.counted_modes(e["k"]):
        _fill(L, cat, e, m, "Oslo")
    assert any(s["ex"] == e["id"] and s["mode"] == "record" for s in full(L.rows))
    assert not any(s["ex"] == e["id"] and s["mode"] == "record" for s in full(L.rows, {(e["id"], "Oslo")}))


def test_all_dialects_is_its_own_line_done_when_every_dialect_reaches_it(cat):
    cm = lambda rows: M.cells(rows, [], cat)  # noqa: E731
    first = P.path_payload(cat, cm([]), "all")["steps"][0]
    assert first["mixed"]
    e = cat.by_id[first["ex"]]
    L = Log()
    _fill(L, cat, e, first["mode"], "Oslo")
    again = P.path_payload(cat, cm(L.rows), "all")["steps"][0]
    assert _key(again) == _key(first)            # one dialect is not enough
    for d in M.DIALECTS:
        _fill(L, cat, e, first["mode"], d)
    assert _key(P.path_payload(cat, cm(L.rows), "all")["steps"][0]) != _key(first)


def test_lesson_round_is_restricted_to_pairs_below_the_level(cat):
    e = ex(cat, "y: - i:")
    L = Log()
    for _ in range(3):
        L.add(e, ["ski", "sky"], "axb", "Oslo", True)
    cm = M.cells(L.rows, [], cat)
    r = M.lesson_round(cat, cm, e, "axb", 10, 1, "Oslo")
    assert r["size"] == 10 and all(i["d"] == "Oslo" and i["key"] != "ski|sky" for i in r["items"])
    m = M.mixed_round(cat, cm, e, "axb", 5, level=1)
    assert all(not (i["key"] == "ski|sky" and i["d"] == "Oslo") for i in m["items"])


def test_path_endpoint_and_lesson_params(client, cat):
    r = client.get("/api/v1/path?dialect=Oslo", headers=AUTH).get_json()
    assert len(r["steps"]) == 10 and r["dialect"] == "Oslo"
    assert client.get("/api/v1/path?dialect=Paris", headers=AUTH).status_code == 400
    s = r["steps"][0]
    q = f"/api/v1/mixed-round?ex={s['ex']}&mode={s['mode']}&len=10&level={s['level']}&dialect=Oslo"
    assert client.get(q, headers=AUTH).get_json()["size"] == 10
    assert client.get(q.replace("level=1", "level=9"), headers=AUTH).status_code == 400
