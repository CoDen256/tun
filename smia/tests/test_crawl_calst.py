"""
tests/test_crawl_calst.py — scripts/crawl_calst.py (calst-full-coverage):
word-list parsing, sampling to saturation, the per-sample cache key, dialect
discovery and the coverage report / exit code.

No network: the HTTP client is a fake that serves scripted bodies. These
tests need no database: the conftest autouse DB fixtures are shadowed.
"""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from scripts import crawl_calst as cc
from scripts import fetch_pygmalion_audio as fpa

FIX = Path(__file__).parent / "fixtures" / "calst"


@pytest.fixture(autouse=True)
def clean_db():  # shadows conftest: this module is DB-free
    yield


@pytest.fixture(autouse=True)
def fresh_registry():  # shadows conftest: this module is DB-free
    yield


def _body(words: list[str], dialect: str = "Oslo") -> str:
    """A LAS-shaped Details body holding `words`, one sound each."""
    entries = ",".join(
        f'{{wordID:{abs(hash(w)) % 100000},text:"{w}",translation:"",'
        f'sounds:[{{url:"/sfiles/Norwegian/Words_MP3/{dialect}_Normal_{w.upper()}X.mp3",'
        f'speed:"Normal"}}],soundGroup:0}}'
        for w in words
    )
    return f"<script>Calst.VocabExerciseData = [{{wordList:[{entries}]}}];</script>"


class FakeClient:
    """Serves `draws[sample]` for each Details request; records the calls."""

    def __init__(self, draws, status=200, raise_at=None):
        self.draws = draws
        self.status = status
        self.raise_at = raise_at
        self.calls = []
        self.network_calls = 0

    def request(self, method, path, data=None, *, dialect=cc.OSLO, sample=None, accept=None):
        self.calls.append((method, path, dict(data or {}), dialect, sample))
        if self.raise_at is not None and sample == self.raise_at:
            raise RuntimeError("ReadTimeout on POST (after retry)")
        draw = self.draws[min(sample, len(self.draws) - 1)]
        body = draw if isinstance(draw, str) else _body(draw)
        return {"status": self.status, "location": None, "body": body}


EX = {"exercise_id": 947, "wrid": 121, "vwrid": 0, "language": "no",
      "href": "/Exercise/no/947?wrid=121",
      "appearances": [{"title": "Tonelag 1C"}]}


# ─────────────────────────── parsing ───────────────────────────

def test_wordlist_with_doubled_assignment_is_parsed():
    words, variables, errors = cc.parse_words((FIX / "tonelag_wordlist.html").read_text())
    assert variables == ["WordList"]
    assert [w["text"] for w in words] == ["målende", "målene", "undrende", "undre"]
    assert words[0]["sounds"][0]["url"].endswith("Oslo_Normal_AAAA1111BBBB2222.mp3")
    assert errors == []


def test_vocab_exercise_data_is_parsed_and_shuffle_line_ignored():
    words, variables, _ = cc.parse_words((FIX / "las_vocab.html").read_text())
    assert variables == ["VocabExerciseData"]
    assert [w["text"] for w in words] == ["bindende", "bindene"]


def test_words_without_sounds_are_not_a_failure():
    c = FakeClient([(FIX / "tonelag_wordlist.html").read_text()])
    r = cc.sample_exercise(c, EX, cc.OSLO)
    assert r["status"] == "saturated"
    undre = [w for w in r["wordList"] if w["text"] == "undre"][0]
    assert undre["sounds"] == []


def test_empty_parse_is_a_failure_with_id_type_and_body_head():
    c = FakeClient([(FIX / "no_wordlist.html").read_text()])
    r = cc.sample_exercise(c, EX, cc.OSLO)
    assert r["status"] == "failed"
    assert r["samples"] == 1
    assert "no word list parsed" in r["error"]
    assert "type LAS" in r["error"]
    assert "Calst.SomethingNew" in r["error"]  # body head kept as a hint


# ─────────── an empty word list is this dialect's answer, not a failure ───────────
# CALST serves `wordList:[]` for an exercise a dialect has no recordings of
# (2026-11-26 crawl: 293 pronunciation-contrast exercises outside Oslo).

def test_a_present_but_empty_word_list_is_data_not_a_parse_failure():
    body = (FIX / "empty_wordlist.html").read_text()
    words, variables, errors = cc.parse_words(body)
    assert (words, errors) == ([], [])
    assert variables == ["VocabExerciseData"]  # the shape WAS understood


def test_empty_word_list_yields_status_empty_in_one_sample():
    c = FakeClient([(FIX / "empty_wordlist.html").read_text()])
    r = cc.sample_exercise(c, EX, cc.OSLO)
    assert (r["status"], r["pool_size"], r["samples"]) == ("empty", 0, 1)
    assert "error" not in r
    assert len(c.calls) == 1  # settled; never retried


def test_empty_sample_is_cached_but_a_shapeless_one_is_not(tmp_path):
    empty = {"status": 200, "location": None, "body": (FIX / "empty_wordlist.html").read_text()}
    shapeless = {"status": 200, "location": None, "body": (FIX / "no_wordlist.html").read_text()}
    assert cc.is_good_sample(empty) and cc.is_empty_sample(empty)
    assert not cc.is_good_sample(shapeless) and not cc.is_empty_sample(shapeless)


def test_empty_does_not_fail_the_run_and_is_counted_separately(tmp_path):
    other = {**EX, "exercise_id": 935, "appearances": [{"title": "2 syllables"}]}

    class Mixed(FakeClient):
        def request(self, method, path, data=None, *, dialect=1, sample=None, accept=None):
            self.calls.append((method, path, dict(data or {}), dialect, sample))
            body = (FIX / ("empty_wordlist.html" if data["ExerciseId"] == 935
                           else "las_vocab.html")).read_text()
            return {"status": 200, "location": None, "body": body}

    code, report, doc = _run(tmp_path, Mixed([]), [EX, other])
    assert code == 0  # an empty dialect never fails the run
    assert "failures: 0" in report
    assert doc["failures"] == []
    assert "empty 1" in report and "empty = CALST served a word list with no words" in report
    assert [e["exercise_id"] for e in doc["exercises"]] == [947, 935]
    statuses = {d["status"] for e in doc["exercises"] if e["exercise_id"] == 935
                for d in e["dialects"]}
    assert statuses == {"empty"}


def test_retry_empty_ignores_a_cached_empty_sample(tmp_path):
    body = (FIX / "empty_wordlist.html").read_text()
    calls = []

    class Resp:
        status_code, headers, text = 200, {}, body
        def __init__(self): calls.append(1)

    for retry_empty, expected in ((False, 0), (True, 1)):
        c = cc.Client(cache_dir=tmp_path, retry_empty=retry_empty)
        c._fetch = lambda *a, **k: Resp()
        c._sleep = lambda: None
        calls.clear()
        rec = c.request("POST", "/Exercises/Details", DATA, sample=1, accept=cc.is_good_sample)
        if not retry_empty:  # first pass populates the cache
            assert len(calls) == 1
            c2 = cc.Client(cache_dir=tmp_path, retry_empty=False)
            c2._fetch = lambda *a, **k: Resp()
            c2._sleep = lambda: None
            calls.clear()
            rec = c2.request("POST", "/Exercises/Details", DATA, sample=1, accept=cc.is_good_sample)
        assert cc.is_empty_sample(rec)
        assert len(calls) == expected, f"retry_empty={retry_empty}"


# ─────────────────────────── sampling ───────────────────────────

def test_only_las_is_requested():
    c = FakeClient([["a", "b"]])
    cc.sample_exercise(c, EX, cc.OSLO)
    assert {call[2]["Type"] for call in c.calls} == {"LAS"}


def test_small_pool_stops_at_one_sample():
    c = FakeClient([[f"w{i}" for i in range(12)]])
    r = cc.sample_exercise(c, EX, cc.OSLO)
    assert (r["status"], r["pool_size"], r["samples"]) == ("saturated", 12, 1)
    assert len(c.calls) == 1


def test_saturation_needs_k_consecutive_zero_gain_samples():
    pool = [f"w{i:02d}" for i in range(40)]
    a, b = pool[:20], pool[20:]
    # sample 0: a; 1: a again (zero gain); 2: b (+20, resets the run); then
    # a/b alternate with zero gain until K(40, 20) is reached.
    k = cc.k_needed(40, 20)
    assert k > 1
    draws = [a, a, b] + [a if i % 2 else b for i in range(k + 5)]
    c = FakeClient(draws)
    r = cc.sample_exercise(c, EX, cc.OSLO)
    assert r["status"] == "saturated"
    assert r["pool_size"] == 40
    assert r["samples"] == 3 + k  # the zero gain at sample 1 was reset by sample 2
    assert [call[4] for call in c.calls] == list(range(3 + k))


def test_zero_gain_then_gain_keeps_sampling():
    # the live probe: zero gain was followed by +4 — one zero must not stop it
    base = [f"w{i:02d}" for i in range(20)]
    later = base[:16] + ["x1", "x2", "x3", "x4"]
    draws = [base, base, later] + [base] * 30
    r = cc.sample_exercise(FakeClient(draws), EX, cc.OSLO)
    assert r["status"] == "saturated"
    assert r["pool_size"] == 24
    assert {"x1", "x4"} <= {w["text"] for w in r["wordList"]}


def test_unsaturated_at_request_cap():
    # every sample brings two new words: never saturates
    draws = [[f"s{i}_{j}" for j in range(18)] + [f"n{i}a", f"n{i}b"] for i in range(10)]
    c = FakeClient(draws)
    r = cc.sample_exercise(c, EX, cc.OSLO, max_samples=10)
    assert r["status"] == "unsaturated"
    assert r["samples"] == 10
    assert len(c.calls) == 10


def test_k_grows_with_the_pool():
    assert cc.k_needed(20, 20) == 3  # epsilon 0.001
    assert cc.k_needed(94, 20) == 30
    assert cc.k_needed(94, 20) >= 10
    assert cc.k_needed(94, 20) > cc.k_needed(40, 20)


def test_request_failure_is_isolated_and_keeps_partial_pool():
    c = FakeClient([[f"w{i}" for i in range(20)]] * 5, raise_at=1)
    r = cc.sample_exercise(c, EX, cc.OSLO)
    assert r["status"] == "failed"
    assert r["pool_size"] == 20
    assert "sample 1" in r["error"]


def test_non_200_is_a_failure():
    r = cc.sample_exercise(FakeClient([["a"]], status=300), EX, cc.OSLO)
    assert r["status"] == "failed"
    assert "HTTP 300" in r["error"]


# ─────────────────────────── cache key ───────────────────────────

def test_cache_key_distinct_per_dialect_and_sample():
    data = {"ExerciseId": 947, "wrid": 121, "vwrid": 0, "Type": "LAS"}
    keys = {cc.cache_key("POST", "/Exercises/Details", data, d, s)
            for d in (1, 2, 5) for s in range(4)}
    assert len(keys) == 12


def test_oslo_sample_zero_reuses_the_legacy_key():
    import hashlib
    data = {"ExerciseId": 947, "wrid": 121, "vwrid": 0, "Type": "LAS"}
    legacy = hashlib.sha256(json.dumps(["POST", "/Exercises/Details", data],
                                       sort_keys=True).encode()).hexdigest()[:32]
    assert cc.cache_key("POST", "/Exercises/Details", data, cc.OSLO, 0) == legacy
    assert cc.cache_key("GET", "/Home/Lessons", None) == hashlib.sha256(
        json.dumps(["GET", "/Home/Lessons", None], sort_keys=True).encode()).hexdigest()[:32]
    assert cc.cache_key("POST", "/Exercises/Details", data, 2, 0) != legacy


def test_cached_samples_replay_without_network(tmp_path):
    import gzip
    data = {"ExerciseId": 947, "wrid": 121, "vwrid": 0, "Type": "LAS"}
    rec = {"status": 200, "location": None, "body": _body(["a"])}
    for d, s in ((1, 0), (2, 3)):
        f = tmp_path / f"{cc.cache_key('POST', '/Exercises/Details', data, d, s)}.json.gz"
        f.write_bytes(gzip.compress(json.dumps(rec).encode()))
    c = cc.Client(cache_dir=tmp_path)
    c._fetch = lambda *a, **k: pytest.fail("network used")  # type: ignore[assignment]
    assert c.request("POST", "/Exercises/Details", data, dialect=1, sample=0) == rec
    assert c.request("POST", "/Exercises/Details", data, dialect=2, sample=3) == rec
    assert c.network_calls == 0


# ─────────────────────────── dialects ───────────────────────────

def test_dialects_parsed_from_settings_selector():
    ds = cc.parse_dialects((FIX / "settings.html").read_text())
    assert ds == [{"dialect_id": 1, "name": "Oslo"},
                  {"dialect_id": 2, "name": "Trondheim"},
                  {"dialect_id": 6, "name": "Sandnessjøen"}]


def test_missing_dialect_selector_is_loud():
    with pytest.raises(RuntimeError):
        cc.parse_dialects("<html>no selector</html>")


# ─────────────────────────── report + exit code ───────────────────────────

DIALECTS = [{"dialect_id": 1, "name": "Oslo"}]


def _run(tmp_path, client, todo, **kw):
    out = io.StringIO()
    code = cc.run(client, [], todo, DIALECTS, tmp_path / "m.json", report_out=out, **kw)
    return code, out.getvalue(), json.loads((tmp_path / "m.json").read_text())


def test_clean_run_exits_zero_and_manifest_is_extractable(tmp_path):
    c = FakeClient([(FIX / "tonelag_wordlist.html").read_text()])
    code, report, doc = _run(tmp_path, c, [EX])
    assert code == 0
    assert "failures: 0" in report
    assert "ex   947" in report and "pool    4 samples   1 saturated" in report
    assert "Tonelag 1C" in report
    assert "dialects found: 1=Oslo" in report
    assert "only Oslo is offered" in report
    assert "network calls: 0" in report
    assert doc["failures"] == []
    assert "skipped" not in doc
    # the unchanged extractor still finds every word and sound
    rows, skipped = fpa.build_calst_inventory(doc, set(), {})
    assert {r["word"] for r in rows} == {"målende", "målene"}
    assert skipped == []


def test_empty_parse_makes_the_run_exit_non_zero(tmp_path):
    other = {**EX, "exercise_id": 935, "appearances": [{"title": "Stress, 2 syllables"}]}

    class Mixed(FakeClient):
        def request(self, method, path, data=None, *, dialect=1, sample=None, accept=None):
            body = (FIX / ("no_wordlist.html" if data["ExerciseId"] == 935
                           else "las_vocab.html")).read_text()
            return {"status": 200, "location": None, "body": body}

    code, report, doc = _run(tmp_path, Mixed([]), [EX, other])
    assert code == 1
    assert "failures: 1" in report
    assert "! ex 935" in report
    assert [f["exercise_id"] for f in doc["failures"]] == [935]
    # the failing exercise is still in the manifest, not dropped
    assert [e["exercise_id"] for e in doc["exercises"]] == [947, 935]


def test_unsaturated_makes_the_run_exit_non_zero(tmp_path):
    draws = [[f"s{i}_{j}" for j in range(20)] for i in range(5)]
    code, report, doc = _run(tmp_path, FakeClient(draws), [EX], max_samples=3)
    assert code == 1
    assert "unsaturated" in report


def test_manifest_is_deterministic(tmp_path):
    draws = [[f"w{i:02d}" for i in range(20)][::-1]] * 5
    _, _, _ = _run(tmp_path, FakeClient(draws), [EX])
    first = (tmp_path / "m.json").read_bytes()
    _run(tmp_path, FakeClient(draws), [EX])
    assert (tmp_path / "m.json").read_bytes() == first
    words = json.loads(first)["exercises"][0]["dialects"][0]["wordList"]
    assert [w["text"] for w in words] == sorted(w["text"] for w in words)


def test_report_lists_offered_dialects_when_crawl_is_restricted(tmp_path):
    offered = DIALECTS + [{"dialect_id": 2, "name": "Trondheim"}]
    _, report, doc = _run(tmp_path, FakeClient([["a"]]), [EX], offered=offered)
    assert "dialects found: 1=Oslo, 2=Trondheim" in report
    assert "dialects crawled (restricted): 1=Oslo" in report
    assert "only Oslo is offered" not in report
    assert doc["meta"]["dialects_offered"] == offered


# ─────────────────────────── review fixes (round 1) ───────────────────────────

def test_capped_draw_with_repeats_keeps_sampling():
    # 20 raw entries, 18 distinct: a capped draw, not a small pool (cf. 941)
    body = (FIX / "capped_with_repeats.html").read_text()
    words, _, _ = cc.parse_words(body)
    assert len(words) == 20 and len({w["text"] for w in words}) == 18
    more = [f"new{i:02d}" for i in range(20)]
    c = FakeClient([body] + [more] * 20)
    r = cc.sample_exercise(c, EX, cc.OSLO)
    assert r["samples"] > 1
    assert r["pool_size"] == 18 + 20
    assert r["status"] == "saturated"


def test_empty_todo_or_dialects_exits_non_zero_without_writing(tmp_path):
    out = tmp_path / "m.json"
    assert cc.run(FakeClient([["a"]]), [], [], DIALECTS, out, report_out=io.StringIO()) == 2
    assert cc.run(FakeClient([["a"]]), [], [EX], [], out, report_out=io.StringIO()) == 2
    assert not out.exists()


@pytest.fixture
def offline_main(monkeypatch, tmp_path):
    # no intonation exercise in this tree: the LAC phase has nothing to do
    monkeypatch.setattr(cc, "INTONATION_EXERCISES", frozenset())
    monkeypatch.setattr(cc, "INTONATION_FILE", tmp_path / "intonation-default.json")
    monkeypatch.setattr(cc, "Client", lambda *a, **k: FakeClient([["a"]]))
    monkeypatch.setattr(cc, "discover_dialects", lambda c: [
        {"dialect_id": 1, "name": "Oslo"}, {"dialect_id": 2, "name": "Trondheim"}])
    monkeypatch.setattr(cc, "discover", lambda c: ([{"lesson_id": 1}], {(947, 121, 0): EX}))


def test_unknown_dialect_id_is_an_error(offline_main, tmp_path):
    assert cc.main(["--dialects", "1", "42", "--out", str(tmp_path / "x.json")]) == 2
    assert not (tmp_path / "x.json").exists()


def test_unknown_exercise_id_is_an_error(offline_main, tmp_path):
    assert cc.main(["--exercises", "947", "9999", "--out", str(tmp_path / "x.json")]) == 2
    assert not (tmp_path / "x.json").exists()


def test_empty_discovery_is_an_error(offline_main, monkeypatch, tmp_path):
    monkeypatch.setattr(cc, "discover", lambda c: ([], {}))
    assert cc.main(["--out", str(tmp_path / "x.json")]) == 2
    assert not (tmp_path / "x.json").exists()


@pytest.mark.parametrize("args", [["--limit", "5"], ["--exercises", "947"], ["--dialects", "1"],
                                  ["--max-samples", "3"]])
def test_partial_run_refuses_the_default_manifest(offline_main, args):
    with pytest.raises(SystemExit) as e:
        cc.main(args)
    assert e.value.code == 2
    with pytest.raises(SystemExit):
        cc.main(args + ["--out", str(cc.OUT_FILE)])


def test_partial_run_with_explicit_out_writes_it(offline_main, tmp_path):
    out = tmp_path / "x.json"
    assert cc.main(["--exercises", "947", "--dialects", "1", "--out", str(out)]) == 0
    assert out.exists()


class _Resp:
    def __init__(self, status, body="", headers=None):
        self.status_code, self.text, self.headers = status, body, headers or {}


def _client(tmp_path, monkeypatch, responses):
    """A real Client whose session serves `responses` in order; no sleeping."""
    monkeypatch.setattr(cc.time, "sleep", lambda s: None)
    monkeypatch.setattr(cc, "PACE", (0, 0))
    c = cc.Client(cache_dir=tmp_path)
    seen = []

    def fake(method, url, **kw):
        seen.append((method, url))
        return responses.pop(0)

    c.s.request = fake
    return c, seen


DATA = {"ExerciseId": 947, "wrid": 121, "vwrid": 0, "Type": "LAS"}


def test_failing_responses_are_not_cached(tmp_path, monkeypatch):
    c, seen = _client(tmp_path, monkeypatch, [
        _Resp(302, headers={"Location": "/Account/Login"}),
        _Resp(200, (FIX / "no_wordlist.html").read_text()),
        _Resp(200, _body(["a"])),
    ])
    for _ in range(3):
        c.request("POST", "/Exercises/Details", DATA, dialect=2, sample=1,
                  accept=cc.is_good_sample)
    assert len(seen) == 3  # the 302 and the empty 200 were re-requested
    assert len(list(tmp_path.glob("*.json.gz"))) == 1
    rec = c.request("POST", "/Exercises/Details", DATA, dialect=2, sample=1,
                    accept=cc.is_good_sample)
    assert len(seen) == 3 and "text" in rec["body"]  # the good one replays


def test_cached_failing_entry_is_re_requested(tmp_path, monkeypatch):
    import gzip
    bad = {"status": 200, "location": None, "body": (FIX / "no_wordlist.html").read_text()}
    f = tmp_path / f"{cc.cache_key('POST', '/Exercises/Details', DATA, 1, 0)}.json.gz"
    f.write_bytes(gzip.compress(json.dumps(bad).encode()))
    c, seen = _client(tmp_path, monkeypatch, [_Resp(200, _body(["a"]))])
    rec = c.request("POST", "/Exercises/Details", DATA, dialect=1, sample=0,
                    accept=cc.is_good_sample)
    assert len(seen) == 1 and cc.is_good_sample(rec)
    assert cc.is_good_sample(json.loads(gzip.decompress(f.read_bytes())))


def test_429_honours_retry_after_with_backoff(tmp_path, monkeypatch):
    waits = []
    c, seen = _client(tmp_path, monkeypatch, [
        _Resp(429, headers={"Retry-After": "40"}), _Resp(429), _Resp(200, _body(["a"]))])
    monkeypatch.setattr(cc.time, "sleep", lambda s: waits.append(s))
    rec = c.request("POST", "/Exercises/Details", DATA, dialect=1, sample=5,
                    accept=cc.is_good_sample)
    assert rec["status"] == 200 and len(seen) == 3
    first, _, _ = cc.BACKOFF_429
    assert [w for w in waits if w >= first] == [40, first * 2]


def test_consecutive_failures_counted_and_reset(tmp_path, monkeypatch):
    c, _ = _client(tmp_path, monkeypatch, [_Resp(302), _Resp(404), _Resp(200, _body(["a"]))])
    for _ in range(2):
        c.request("POST", "/Exercises/Details", DATA, sample=1, accept=cc.is_good_sample)
    assert c.consecutive_failures == 2
    c.request("POST", "/Exercises/Details", DATA, sample=1, accept=cc.is_good_sample)
    assert c.consecutive_failures == 0


def test_circuit_breaker_aborts_without_writing(tmp_path):
    class Down(FakeClient):
        def request(self, *a, **k):
            self.consecutive_failures = getattr(self, "consecutive_failures", 0) + 1
            raise RuntimeError("ConnectionError (after retry)")

    todo = [{**EX, "exercise_id": i} for i in range(cc.ABORT_AFTER + 5)]
    out = io.StringIO()
    code = cc.run(Down([]), [], todo, DIALECTS, tmp_path / "m.json", report_out=out)
    assert code == 3
    assert "ABORTED" in out.getvalue()
    assert f"failures: {cc.ABORT_AFTER}" in out.getvalue()
    assert not (tmp_path / "m.json").exists()


def test_default_max_samples_is_not_partial(offline_main, monkeypatch, tmp_path):
    monkeypatch.setattr(cc, "OUT_FILE", tmp_path / "default.json")
    assert cc.main(["--max-samples", str(cc.MAX_SAMPLES)]) == 0
    assert (tmp_path / "default.json").exists()


# ─────────────────────────── intonation trials (LAC) ───────────────────────────
# lac_intonation_oslo.html is a real cached LAC response body (exercise 948,
# wrid 123, Oslo), taken from providers/calst/.cache/ (calst-intonation-trials).

LAC_BODY = FIX / "lac_intonation_oslo.html"
EX948 = {"exercise_id": 948, "wrid": 123, "vwrid": 0, "language": "no",
         "href": "/Exercise/no/948?wrid=123", "appearances": [{"title": "Intonation - Focus"}]}


class LacClient:
    """Serves one body (or `bodies[dialect]`) for every Details request."""

    def __init__(self, body, status=200):
        self.body, self.status = body, status
        self.calls, self.network_calls = [], 0

    def request(self, method, path, data=None, *, dialect=cc.OSLO, sample=None, accept=None):
        self.calls.append((method, path, dict(data or {}), dialect, sample))
        body = self.body(dialect) if callable(self.body) else self.body
        return {"status": self.status, "location": None, "body": body}


def _no_sounds(body: str) -> str:
    """The same trials as a non-Oslo dialect serves them: `sounds: []`."""
    trials, _ = cc.parse_trials(body)
    for t in trials:
        for w in t["wordList"]:
            w["sounds"] = []
    return "Calst.IntonationExerciseData = shuffle(" + json.dumps(trials) + ");"


def _by_question(trials):
    return {cc.trial_question(t)["text"]: t for t in trials}


def test_lac_fixture_parses_into_well_formed_trials():
    trials, err = cc.parse_trials(LAC_BODY.read_text())
    # CALST serves 30 trials; 25/26/27 share one question (wordID 11346), each
    # with a different CAnswer. Keyed by trialNumber all 30 are distinct.
    assert err is None and len(trials) == 30
    assert len({cc._trial_key(t) for t in trials}) == 30
    for t in trials:
        wl = t["wordList"]
        assert [w["stressPattern"] for w in wl] == ["Questions", "Answers", "Answers", "Answers"]
        assert sum(w["soundPosition"] == "CAnswer" for w in wl) == 1
    q = _by_question(trials)
    correct = lambda text: next(w["image"] for w in q[text]["wordList"]  # noqa: E731
                                if w["soundPosition"] == "CAnswer")
    assert correct("Løper jenta i skogen?") == "/sfiles/pictures/gaa_stort.gif"
    assert correct("Sitter hunden på trappa?").endswith("katt_hode_stort.gif")
    assert "Anne drar om et kvarter." in q  # verbatim, no clean-up


def test_lac_sampling_saturates_by_trial_number_and_asks_for_lac():
    c = LacClient(LAC_BODY.read_text())
    r = cc.sample_intonation(c, EX948, cc.OSLO)
    assert r["status"] == "saturated" and r["trial_count"] == 30
    assert "folded_trial_numbers" not in r  # nothing is folded: CALST's data as-is
    same_q = [t["trialNumber"] for t in r["trials"]
              if cc.trial_question(t)["text"] == "Anne drar om et kvarter."]
    assert same_q == [25, 26, 27]
    assert r["samples"] == 1 + cc.k_needed(30, 30)  # 30 >= RESPONSE_CAP: confirm it
    assert {call[2]["Type"] for call in c.calls} == {"LAC"}
    assert [t["trialNumber"] for t in r["trials"]] == sorted(t["trialNumber"] for t in r["trials"])
    assert cc.trial_question(r["trials"][0])["text"] == "Sitter hunden på trappa?"


def test_lac_without_intonation_data_is_a_failure_and_not_cached(tmp_path):
    body = "\n".join(l for l in LAC_BODY.read_text().splitlines()
                     if "IntonationExerciseData" not in l)
    assert not cc.is_good_lac_sample({"status": 200, "body": body})
    out = io.StringIO()
    code = cc.run_intonation(LacClient(body), [EX948], DIALECTS, tmp_path / "i.json",
                             report_out=out, audio_dir=tmp_path)
    assert code == 1
    assert "LAC failures: 1" in out.getvalue()
    assert "no Calst.IntonationExerciseData" in out.getvalue()
    assert json.loads((tmp_path / "i.json").read_text())["failures"][0]["exercise_id"] == 948


def test_intonation_run_writes_every_dialect_and_counts_missing_takes(tmp_path):
    body = LAC_BODY.read_text()
    dialects = DIALECTS + [{"dialect_id": 2, "name": "Trondheim"}]
    c = LacClient(lambda d: body if d == cc.OSLO else _no_sounds(body))
    audio = tmp_path / "audio"
    urls = cc.take_urls(cc.parse_trials(body)[0])
    assert len(urls) == 58  # questions + answer takes, shared ones once
    for u in urls[1:]:  # every take but one is local
        p = cc.local_take(u, audio)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x")
    assert cc.local_take(urls[0], audio).parent.name == "Oslo"
    out, f = io.StringIO(), tmp_path / "i.json"
    assert cc.run_intonation(c, [EX948], dialects, f, report_out=out, audio_dir=audio) == 0
    report = out.getvalue()
    assert "LAC ex   948 wrid  123 vwrid   0 Oslo" in report and "Trondheim" in report
    assert "1 missing locally" in report and f"missing take {urls[0]}" in report
    doc = json.loads(f.read_text())
    per = doc["exercises"][0]["dialects"]
    assert [d["dialect"] for d in per] == ["Oslo", "Trondheim"]
    assert all(d["trial_count"] == 30 and d["status"] == "saturated" for d in per)
    assert all(w["sounds"] == [] for t in per[1]["trials"] for w in t["wordList"])
    assert doc["meta"]["type_requested"] == "LAC" and doc["failures"] == []
    first = f.read_bytes()
    cc.run_intonation(c, [EX948], dialects, f, report_out=io.StringIO(), audio_dir=audio)
    assert f.read_bytes() == first  # deterministic
    # the kept trials are what CALST sent, verbatim
    assert per[0]["trials"] == sorted(cc.parse_trials(body)[0], key=lambda t: t["trialNumber"])
    assert "folded" not in report


def test_lac_replays_from_cache_without_network(tmp_path, monkeypatch):
    c, seen = _client(tmp_path, monkeypatch, [_Resp(200, LAC_BODY.read_text())] * 10)
    monkeypatch.setattr(cc, "LAC_PACE", (0, 0))
    cc.run_intonation(c, [EX948], DIALECTS, tmp_path / "a.json", report_out=io.StringIO(),
                      audio_dir=tmp_path)
    n = len(seen)
    assert n == 1 + cc.k_needed(30, 30)
    out = io.StringIO()
    c2, seen2 = _client(tmp_path, monkeypatch, [])
    assert cc.run_intonation(c2, [EX948], DIALECTS, tmp_path / "b.json", report_out=out,
                             audio_dir=tmp_path) == 0
    assert seen2 == [] and "network calls: 0" in out.getvalue()
    assert (tmp_path / "a.json").read_bytes() == (tmp_path / "b.json").read_bytes()


@pytest.fixture
def offline_lac(monkeypatch, tmp_path):
    body = LAC_BODY.read_text()

    class Both(FakeClient):
        def request(self, method, path, data=None, **kw):
            if (data or {}).get("Type") == "LAC":
                return {"status": 200, "location": None, "body": body}
            return super().request(method, path, data, **kw)

    monkeypatch.setattr(cc, "Client", lambda *a, **k: Both([["a"]]))
    monkeypatch.setattr(cc, "discover_dialects", lambda c: DIALECTS)
    monkeypatch.setattr(cc, "discover", lambda c: (
        [{"lesson_id": 1}], {(947, 121, 0): EX, (948, 123, 0): EX948}))
    monkeypatch.setattr(cc, "OUT_FILE", tmp_path / "manifest.json")
    monkeypatch.setattr(cc, "INTONATION_FILE", tmp_path / "intonation.json")
    monkeypatch.setattr(cc, "AUDIO_DIR", tmp_path / "audio")
    return tmp_path


def test_full_run_writes_both_files(offline_lac):
    assert cc.main([]) == 0
    assert (offline_lac / "manifest.json").exists()
    assert json.loads((offline_lac / "intonation.json").read_text())["exercises"][0]["exercise_id"] == 948


def test_intonation_only_leaves_the_las_manifest_alone(offline_lac):
    assert cc.main(["--intonation-only"]) == 0
    assert (offline_lac / "intonation.json").exists()
    assert not (offline_lac / "manifest.json").exists()


def test_exercise_948_alone_is_whole_for_the_intonation_file(offline_lac):
    # --exercises 948 keeps the intonation crawl whole, so the committed
    # default may be written — when no scratch --out is named.
    assert cc.main(["--exercises", "948", "--intonation-out", str(cc.INTONATION_FILE),
                    "--out", str(offline_lac / "x.json")]) == 0
    assert (offline_lac / "intonation.json").exists()


def test_a_scratch_out_puts_the_intonation_file_beside_it(offline_lac):
    out = offline_lac / "x.json"
    assert cc.main(["--exercises", "948", "--out", str(out)]) == 0
    assert out.exists() and (offline_lac / "x.intonation.json").exists()
    assert not (offline_lac / "intonation.json").exists()


def test_an_aborted_las_run_skips_the_lac_phase(offline_lac, monkeypatch):
    calls = []
    monkeypatch.setattr(cc, "run", lambda *a, **k: 3)
    monkeypatch.setattr(cc, "run_intonation", lambda *a, **k: calls.append(1) or 0)
    assert cc.main([]) == 3
    assert calls == []


def test_dialect_restricted_run_never_writes_the_default_intonation_file(offline_lac):
    with pytest.raises(SystemExit):
        cc.main(["--intonation-only", "--dialects", "1"])
    out = offline_lac / "x.json"
    assert cc.main(["--dialects", "1", "--out", str(out)]) == 0
    assert not (offline_lac / "intonation.json").exists()
    assert (offline_lac / "x.intonation.json").exists()


def test_undiscovered_intonation_exercise_fails_a_full_run(offline_lac, monkeypatch):
    monkeypatch.setattr(cc, "discover", lambda c: ([{"lesson_id": 1}], {(947, 121, 0): EX}))
    assert cc.main([]) == 1
