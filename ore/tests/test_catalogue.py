"""
ore-corpus spec: scope, stable ids, pairs, overrides, patterns, intonation.
Every number here is a measured fact about the committed corpus (design
"Measured data facts").
"""

from __future__ import annotations

import json
from collections import Counter

import catalogue as C


def by_title(cat, title):
    hits = [e for e in cat.exercises if e["t"] == title]
    assert len(hits) == 1, (title, len(hits))
    return hits[0]


def test_scope_counts(cat):
    kinds = Counter(e["k"] for e in cat.exercises)
    assert len(cat.exercises) == 299
    assert kinds["v"] + kinds["c"] == 255
    assert kinds["cl"] == 29
    assert kinds["wa"] == 9
    assert kinds["st"] == 5
    assert kinds["in"] == 1
    assert cat.stats["records"] == 312


def test_no_vocabulary(cat):
    titles = {e["t"] for e in cat.exercises}
    assert "The alphabet" not in titles and "Time 2" not in titles
    assert not any("alphabet" in t.lower() for t in titles)
    # NB acceptance 13 also names "helg", but "helg" is a word of the CLUSTER
    # set "tolk or toll" (hegg / helg), so it is legitimately in scope.


def test_ids_are_unique_and_stable(cat):
    ids = [e["id"] for e in cat.exercises]
    assert len(ids) == len(set(ids))
    clusters = [e for e in cat.exercises if e["k"] == "cl"]
    assert all(e["cid"] == 0 and e["id"].startswith("c") for e in clusters)
    import catalogue
    again = catalogue.build(log=lambda m: None, **catalogue.default_paths())
    assert [e["id"] for e in again.exercises] == ids


def test_two_lesson_exercises_collapse(cat):
    twice = [e for e in cat.exercises if len(e.get("Ls", [])) > 1]
    assert len(twice) == 13
    assert all(e["Ls"] == [7, 10] and e["g"] == "øː" for e in twice)
    assert len({e["id"] for e in twice}) == 13


def test_cluster_exercises_are_distinct(cat):
    a, b = by_title(cat, "seil or speil"), by_title(cat, "dunst or dust")
    assert a["id"] != b["id"]
    assert {w for p in a["p"] for w in p} != {w for p in b["p"] for w in p}


def test_named_pairs(cat):
    def pairs(t):
        return {tuple(sorted(p)) for p in by_title(cat, t)["p"]}
    assert ("ap", "av") in pairs("pʰ - ʋ final")
    assert ("vin", "vinn") in pairs("ɪ - i:")
    assert ("ski", "sky") in pairs("i: - y:")
    assert ("bindende", "bindene") in pairs("Tonelag 1C")


def test_pair_coverage_at_least_99_percent(cat):
    seg = [e for e in cat.exercises if e["k"] in ("v", "c")]
    words = sum(e["n"] for e in seg)
    paired = sum(2 * len(e["p"]) for e in seg)
    assert paired / words >= 0.99, (paired, words)
    for e in seg:   # unpaired words are kept, never dropped
        assert 2 * len(e["p"]) + len(e["x"]) == e["n"], e["t"]


def test_override_wins(tmp_path):
    paths = C.default_paths()
    ov = tmp_path / "ov.json"
    ov.write_text(json.dumps({"e126": {"unpair": [["gi", "hi"]], "pair": [["gi", "gjær"], ["hi", "her"]]}}))
    cat = C.build(log=lambda m: None, **{**paths, "overrides_path": ov})
    e = cat.by_id["e126"]
    assert e["t"] == "h - j initial"
    pairs = {tuple(sorted(p)) for p in e["p"]}
    assert ("gi", "hi") not in pairs
    assert ("gi", "gjær") in pairs and ("her", "hi") in pairs


def test_override_ignores_words_outside_the_pool():
    pairs, rest = C.apply_override([["a", "b"]], [], {"a", "b"}, {"pair": [["a", "zzz"]]})
    assert pairs == [["a", "b"]] and rest == []


def test_override_logs_an_unpair_that_matches_nothing():
    logged = []
    pairs, rest = C.apply_override([["a", "b"]], [], {"a", "b"}, {"unpair": [["a", "c"]]}, logged.append)
    assert pairs == [["a", "b"]] and rest == []
    assert logged and "matches no pair" in logged[0]


def test_tone_classes():
    for p in ("L l r", "L r", "m L r"):
        assert C.tone_class(p) == 1
    for p in ("Fh1 fh2 r", "F r"):
        assert C.tone_class(p) == 2
    assert C.tone_class("") is None


def test_patterns_exposed_for_prosody_only(cat):
    e = by_title(cat, "Tonelag 1C")
    tp = {w[0]: w[1] for w in e["w"]}
    assert C.tone_class(tp["bindene"]) == 1 and C.tone_class(tp["bindende"]) == 2
    contrast = by_title(cat, "ɪ - i:")
    assert "w" not in contrast
    assert all(e.get("w") is None for e in cat.exercises if e["k"] in ("v", "c", "cl"))


def test_classification_sets_have_no_pairs(cat):
    for t in ("Tonelag 3A", "Tonelag 3B", "Tonelag 4A", "Tonelag 4B", "3 syllables"):
        assert by_title(cat, t)["p"] == [], t
    assert len(by_title(cat, "Tonelag 1C")["p"]) == 48
    assert len(by_title(cat, "Word pairs")["p"]) >= 20


def test_intonation_groups(cat):
    sizes = sorted(len(g["q"]) for g in cat.lac)
    assert sizes == [3] * 10
    assert sum(sizes) == 30
    katten = next(g for g in cat.lac if g["q"][0]["t"] == "Sitter hunden på trappa?")
    assert [a["w"] for a in katten["a"]] == ["katten", "sitter", "trappa"]
    assert [(q["t"], q["c"]) for q in katten["q"]] == [
        ("Sitter hunden på trappa?", 0), ("Ligger katten på trappa?", 1), ("Sitter katten på stolen?", 2)]
    # CALST's oddity kept as-is: three trials share the "question" (a
    # statement), each with a different correct take
    stray = next(g for g in cat.lac if g["q"][0]["t"] == "Anne drar om et kvarter.")
    assert [q["t"] for q in stray["q"]] == ["Anne drar om et kvarter."] * 3
    assert sorted(q["c"] for q in stray["q"]) == [0, 1, 2]
    assert [a["t"] for a in stray["a"]] == ["Ivar så henne.", "Han så naboen.", "Han så henne på bussen."]
    tolv = next(g for g in cat.lac if g["a"][2]["img"] == "12.00")
    assert tolv["a"][2]["w"] == "tolv"
    assert all(a["take"] and q["take"] for g in cat.lac for a in g["a"] for q in g["q"])


def test_takes_by_dialect_and_voice(cat):
    e = by_title(cat, "y: - i:")
    takes = cat.takes[e["id"]]["ski"]
    assert {t["d"] for t in takes} >= {"Oslo", "Bergen"}
    assert {t["sex"] for t in takes} == {"M", "F"}
    for t in takes:
        assert t["u"].startswith("audio/") and t["u"][6:-4] in cat.audio
    cl = by_title(cat, "seil or speil")
    assert {t["d"] for ts in cat.takes[cl["id"]].values() for t in ts} == {"Oslo"}


def test_contrast_sounds(cat):
    e = by_title(cat, "y: - i:")
    assert (e["a"], e["b"], e["k"]) == ("yː", "iː", "v")
    e = by_title(cat, "pʰ - b initial")
    assert (e["g"], e["a"], e["b"], e["pos"], e["k"]) == ("pʰ", "pʰ", "b", "initial", "c")


def test_orientation_for_confusion(cat):
    e = by_title(cat, "y: - i:")
    assert cat.sound_of[(e["id"], "ski")] == "iː"
    assert cat.sound_of[(e["id"], "sky")] == "yː"
