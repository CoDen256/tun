"""Crawler: NTNU CALST (testcalst.hf.ntnu.no) -> providers/calst/calst_manifest.json.

Private research use only. Metadata only: no audio is downloaded (that is
`scripts.fetch_pygmalion_audio`'s job, which walks every `wordList` in the
manifest this writes).

    python -m scripts.crawl_calst                          # full crawl, every dialect
    python -m scripts.crawl_calst --exercises 947 937 \\
        --dialects 1 --out /tmp/x.json                     # smoke test
    python -m scripts.crawl_calst --limit 5 --out /tmp/y.json   # first 5 exercises
    python -m scripts.crawl_calst --intonation-only        # LAC only -> calst_intonation.json

A partial run (--exercises / --limit / --dialects) must name an --out other
than the default manifest, so it can never overwrite the full one. The same
rule guards providers/calst/calst_intonation.json (`--intonation-out`), but
there "partial" means partial for the INTONATION data: --dialects or a
non-default --max-samples. `--exercises 948` (or `--intonation-only`, which
skips LAS and leaves calst_manifest.json alone) still crawls every intonation
trial in every dialect, so it may write the default intonation file.

Walk:  /account/settings (the dialect list)
       /Home/Lessons -> /Home/Lesson/N -> (/Exercise/no/ID?wrid=N
                                           | /Home/LessonGroup/G -> /Exercise/no/ID?wrid=G)
       -> POST /Exercises/Details {ExerciseId, wrid, vwrid, Type=LAS}  (x samples x dialects)

calst-full-coverage (2026-11-23):

* CALST answers each Details request with a RANDOM draw of at most ~20 words
  from the exercise's pool, and all exercise types share one pool. So only
  `LAS` is requested (it answers for every exercise) and each
  (exercise, dialect) is SAMPLED TO SATURATION: a first response with fewer
  than RESPONSE_CAP words is the whole pool (1 request); otherwise sampling
  continues until `k_needed(pool, draw)` consecutive samples add no new word,
  or MAX_SAMPLES is hit (-> `unsaturated`, a failure).
* Every `Calst.<Name> = [ ... ]` array that carries word lists is parsed
  (incl. `Calst.WordList`, also in the `Calst.WordList = Calst.WordList = [`
  form). A 200 whose shape holds NO word list at all is a FAILURE, never an
  empty success. Only a sample that holds a word list is cached; a cached
  failing entry is ignored and re-requested, so a re-run never replays a
  failure.
* A 200 carrying a well-formed but EMPTY word list is `empty`, not failed
  (2026-11-26: every pronunciation-contrast exercise outside Oslo, 293 of
  them). The dialect simply has no recordings for that exercise; one sample
  settles it, it is cached like any answer, and it does not fail the run.
  `--retry-empty` re-asks for those, in case an emptiness was transient.
* Every Norwegian `L2_Dialect` offered in the settings page's `l2d` selector
  is crawled; the dialect travels in the cookie.
* A failure is isolated to its (exercise, dialect); timeouts are retried once
  with RETRY_TIMEOUT; a 429 honours Retry-After with exponential backoff;
  ABORT_AFTER consecutive failed requests abort the run (report printed,
  manifest not written, non-zero exit). The run ends with a coverage report and exits non-zero
  if any (exercise, dialect) is unsaturated or failed.

calst-intonation-trials (2026-11-30):

* The intonation exercise (948, "Intonation - Focus") keeps its STRUCTURE
  only in type `LAC`: `Calst.IntonationExerciseData = shuffle([...])`, a list
  of trials, each `wordList` = [question, answer x3] with exactly one answer
  `soundPosition: "CAnswer"`. So for every exercise in INTONATION_EXERCISES
  the crawler also requests `LAC` per dialect, sampled to saturation keyed by
  trialNumber (question only when a trial has none — corrected during build:
  keying by question folded trials 26/27, which share trial 25's question
  with different CAnswers), with the same cache / retry / failure
  isolation, and writes the trials VERBATIM to calst_intonation.json. A 200
  without parseable trials is a failure. LAC adds no audio: every take is
  already in the LAS pool; the report counts takes with no local file under
  providers/pygmalion/audio/.

Every HTTP response is cached gzipped under providers/calst/.cache/. A Details
sample is keyed by (request, dialect, sample index), so a re-run replays every
finished sample with zero network calls and never replays one sample as
another. The pre-2026-11-23 cache (keyed by the request alone, Oslo cookie)
is read as Oslo sample 0, and GET pages keep that legacy key (the lesson tree
does not depend on the dialect: /Home/Lessons is byte-identical for
L2_Dialect 1, 2 and 8).
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import html
import json
import math
import random
import re
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlparse

import requests

BASE = "https://testcalst.hf.ntnu.no"
UA = "smia-research-crawler/0.2 (private research)"
OUT_DIR = Path(__file__).resolve().parent.parent / "providers" / "calst"
CACHE_DIR = OUT_DIR / ".cache"
OUT_FILE = OUT_DIR / "calst_manifest.json"
INTONATION_FILE = OUT_DIR / "calst_intonation.json"
AUDIO_DIR = OUT_DIR.parent / "pygmalion" / "audio"  # where fetch_pygmalion_audio puts takes

TYPE = "LAS"
OSLO = 1
RESPONSE_CAP = 20  # a first response with fewer words than this is the whole pool
MISS_EPSILON = 0.001  # tolerated chance that one still-unseen word survives K zero-gain draws
K_MIN = 2
MAX_SAMPLES = 500
TIMEOUT = 30
RETRY_TIMEOUT = 90
PACE = (0.5, 1.0)  # seconds between network requests (start to start, at least)
LAC_TYPE = "LAC"
INTONATION_EXERCISES = frozenset({948})  # exercises whose structure lives in LAC
LAC_PACE = (1.0, 2.0)  # the LAC phase is a handful of new requests: be gentler
BACKOFF_429 = (5, 4, 300)  # first wait (s), attempts, max wait (s) — doubled each time
ABORT_AFTER = 50  # consecutive failed requests that abort the whole run


class CrawlAborted(RuntimeError):
    pass


def retry_after(value: str | None) -> float:
    """Seconds from a Retry-After header (delta-seconds form; an HTTP date
    or garbage counts as 0, i.e. the backoff schedule decides)."""
    try:
        return max(0.0, float(value)) if value is not None else 0.0
    except ValueError:
        return 0.0


def cookie_for(dialect: int | str) -> str:
    return f"IL1=en; L1=61; L2_Dialect={dialect}; L2_LanguageId=1; L2_Id=552"


# ---------------------------------------------------------------- HTTP + cache
def cache_key(method: str, path: str, data: dict | None,
              dialect: int = OSLO, sample: int | None = None) -> str:
    """The legacy key (request only) for GETs and for Oslo sample 0 — that is
    exactly what the pre-2026-11-23 cache holds; every other sample gets the
    dialect and the sample index in its key."""
    if sample is None or (dialect == OSLO and sample == 0):
        material = [method, path, data]
    else:
        material = [method, path, data, {"dialect": dialect, "sample": sample}]
    return hashlib.sha256(json.dumps(material, sort_keys=True).encode()).hexdigest()[:32]


class Client:
    def __init__(self, cache_dir: Path = CACHE_DIR, retry_empty: bool = False) -> None:
        self.cache_dir = cache_dir
        # Ask CALST again for samples cached as an empty word list, in case an
        # emptiness was the server's bad day rather than the dialect's truth.
        self.retry_empty = retry_empty
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": UA})
        self.last = 0.0
        self.pace = PACE
        self.network_calls = 0
        self.consecutive_failures = 0

    def _sleep(self) -> None:
        wait = random.uniform(*self.pace) - (time.monotonic() - self.last)
        if wait > 0:
            time.sleep(wait)

    def _fetch(self, method: str, url: str, data: dict | None, dialect: int,
               timeout: float) -> requests.Response:
        first, attempts, cap = BACKOFF_429
        for attempt in range(attempts + 1):
            self._sleep()
            self.last = time.monotonic()
            self.network_calls += 1
            self.s.cookies.clear()  # the cookie header below is the only state
            r = self.s.request(method, url, data=data, timeout=timeout, allow_redirects=False,
                               headers={"Cookie": cookie_for(dialect)})
            self.last = time.monotonic()
            if r.status_code != 429 or attempt == attempts:
                break
            wait = min(cap, max(retry_after(r.headers.get("Retry-After")), first * 2 ** attempt))
            print(f"  ! HTTP 429 on {method} {url}; backing off {wait:.0f}s", file=sys.stderr)
            time.sleep(wait)
        if r.status_code == 429 or r.status_code >= 500:
            raise RuntimeError(f"HTTP {r.status_code} on {method} {url}")
        return r

    def request(self, method: str, path: str, data: dict | None = None, *,
                dialect: int = OSLO, sample: int | None = None, accept=None) -> dict:
        """Returns {status, location, body}, cached (see cache_key) only if
        `accept(rec)` (default: HTTP 200) holds — a failure is never cached,
        and an already-cached entry that fails `accept` is treated as absent.
        A failed first attempt is retried once with RETRY_TIMEOUT; a second
        failure raises RuntimeError. Tracks consecutive failed requests."""
        accept = accept or (lambda rec: rec["status"] == 200)
        cf = self.cache_dir / f"{cache_key(method, path, data, dialect, sample)}.json.gz"
        if cf.exists():
            rec = json.loads(gzip.decompress(cf.read_bytes()))
            if accept(rec) and not (self.retry_empty and is_empty_sample(rec)):
                return rec

        url = urljoin(BASE, path)
        try:
            try:
                r = self._fetch(method, url, data, dialect, TIMEOUT)
            except (requests.RequestException, RuntimeError) as first:
                print(f"  ! {method} {path} {data or ''} d={dialect}: {first}; "
                      f"retrying with {RETRY_TIMEOUT}s timeout", file=sys.stderr)
                time.sleep(5)
                try:
                    r = self._fetch(method, url, data, dialect, RETRY_TIMEOUT)
                except requests.RequestException as e:
                    raise RuntimeError(f"{e.__class__.__name__} on {method} {url} (after retry)") from e
        except RuntimeError:
            self.consecutive_failures += 1
            raise
        rec = {"status": r.status_code, "location": r.headers.get("Location"), "body": r.text}
        if not accept(rec):
            self.consecutive_failures += 1
            return rec
        self.consecutive_failures = 0
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        tmp = cf.with_suffix(".tmp")
        tmp.write_bytes(gzip.compress(json.dumps(rec).encode()))
        tmp.replace(cf)
        return rec


# ------------------------------------------------------------------ HTML walk
TOKEN_RE = re.compile(
    r"<h(?P<lvl>[1-3])[^>]*>(?P<h>.*?)</h(?P=lvl)>"
    r"|<a\s[^>]*?href=\"(?P<href>[^\"]+)\"[^>]*>(?P<a>.*?)</a>",
    re.S | re.I,
)


def _text(fragment: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def parse_page(page: str) -> list[dict]:
    """Document-order stream of links, each tagged with the headings above it."""
    heads = {"1": "", "2": "", "3": ""}
    out = []
    for m in TOKEN_RE.finditer(page):
        if m["lvl"]:
            heads[m["lvl"]] = _text(m["h"])
            for deeper in "23"[int(m["lvl"]) - 1 :]:  # h1 resets h2/h3, h2 resets h3
                if deeper > m["lvl"]:
                    heads[deeper] = ""
        else:
            out.append(
                {
                    "href": html.unescape(m["href"]),
                    "title": _text(m["a"]),
                    "h1": heads["1"],
                    "h2": heads["2"],
                    "h3": heads["3"],
                }
            )
    return out


def get_page(c: Client, path: str) -> list[dict]:
    rec = c.request("GET", path)
    if rec["status"] != 200:
        raise RuntimeError(f"GET {path} -> {rec['status']}")
    return parse_page(rec["body"])


_L2D_SELECT = re.compile(r"<select[^>]*\bname=\"l2d\"[^>]*>(.*?)</select>", re.S | re.I)
_OPTGROUP = re.compile(r"<optgroup\s+label=\"([^\"]*)\"\s*>(.*?)</optgroup>", re.S | re.I)
_OPTION = re.compile(r"<option[^>]*\bvalue=\"(\d+)\"[^>]*>(.*?)</option>", re.S | re.I)


def parse_dialects(page: str, language: str = "Norwegian") -> list[dict]:
    """The `L2_Dialect` values CALST offers for `language`, from the settings
    page's target-language selector (`<select name="l2d">`, one optgroup per
    language). Raises if the selector is missing — a silent empty list would
    crawl nothing and look like success."""
    m = _L2D_SELECT.search(page)
    if not m:
        raise RuntimeError("settings page has no l2d selector; cannot discover dialects")
    found = {}
    for g in _OPTGROUP.finditer(m[1]):
        if _text(g[1]) != language:
            continue
        for o in _OPTION.finditer(g[2]):
            found[int(o[1])] = _text(o[2])
    if not found:
        raise RuntimeError(f"l2d selector has no {language} options")
    return [{"dialect_id": k, "name": v} for k, v in sorted(found.items())]


def discover_dialects(c: Client) -> list[dict]:
    rec = c.request("GET", "/account/settings")
    if rec["status"] != 200:
        raise RuntimeError(f"GET /account/settings -> {rec['status']}")
    return parse_dialects(rec["body"])


# ----------------------------------------------------- JS literal -> JSON
# `Calst.X = [` and the chained `Calst.X = Calst.X = [` form.
_ARRAY_ASSIGN = re.compile(r"Calst\.(\w+)\s*=\s*(?:Calst\.\w+\s*=\s*)*\[")


def _array_at(js: str, start: int) -> str | None:
    """The bracket-balanced array literal starting at js[start] == '['."""
    depth, i, in_str, esc = 0, start, False, False
    while i < len(js):
        ch = js[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                return js[start : i + 1]
        i += 1
    return None


def _quote_keys(lit: str) -> str:
    """Quote bare object keys outside string literals: {a:1} -> {"a":1}."""
    out, i, n = [], 0, len(lit)
    while i < n:
        ch = lit[i]
        if ch == '"':
            j, esc = i + 1, False
            while j < n:
                if esc:
                    esc = False
                elif lit[j] == "\\":
                    esc = True
                elif lit[j] == '"':
                    break
                j += 1
            out.append(lit[i : j + 1])
            i = j + 1
        elif ch.isalpha() or ch == "_":
            j = i
            while j < n and (lit[j].isalnum() or lit[j] == "_"):
                j += 1
            word = lit[i:j]
            k = j
            while k < n and lit[k] in " \t\r\n":
                k += 1
            if k < n and lit[k] == ":":
                out.append(f'"{word}"')
            else:
                out.append(word)  # true / false / null / undefined
            i = j
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def iter_wordlists(obj):
    """Every `wordList` array at any depth (the same walk the extractor in
    scripts.fetch_pygmalion_audio does)."""
    if isinstance(obj, dict):
        wl = obj.get("wordList")
        if isinstance(wl, list):
            yield wl
        for v in obj.values():
            yield from iter_wordlists(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from iter_wordlists(v)


def parse_words(body: str) -> tuple[list[dict], list[str], list[str]]:
    """(word entries, variables that held word lists, parse errors) from every
    `Calst.<Name> = [ ... ]` array in the body. A word entry is any wordList
    element with a non-empty `text`.

    A variable is recorded when its array carries a `wordList` AT ALL, even an
    empty one. CALST answers an exercise a dialect has no recordings for with a
    well-formed `Calst.VocabExerciseData = [{wordList:[],…}]` (every
    pronunciation-contrast exercise outside Oslo, 2026-11-26 crawl: 293 of
    them), and that is DATA — an empty pool — not a parse failure. No words AND
    no variable is the real failure: a body whose shape we cannot read."""
    words, variables, errors = [], [], []
    for m in _ARRAY_ASSIGN.finditer(body):
        lit = _array_at(body, m.end() - 1)
        if lit is None:
            errors.append(f"{m[1]}: unterminated array")
            continue
        try:
            value = json.loads(_quote_keys(lit))
        except json.JSONDecodeError as e:
            if "wordList" in lit:  # only a word-list-shaped array matters
                errors.append(f"{m[1]}: {e} :: {lit[:120]}")
            continue
        wordlists = list(iter_wordlists(value))
        if wordlists:
            words.extend(w for wl in wordlists for w in wl
                         if isinstance(w, dict) and w.get("text"))
            if m[1] not in variables:
                variables.append(m[1])
    return words, variables, errors


def is_good_sample(rec: dict) -> bool:
    """A Details response worth caching: HTTP 200 whose body holds a word list.

    An EMPTY word list counts: it is this dialect's real answer for that
    exercise, so caching it keeps a re-run free instead of re-requesting every
    empty pair. `--retry-empty` ignores those cache entries when the emptiness
    itself is in doubt."""
    if rec["status"] != 200:
        return False
    words, variables, _ = parse_words(rec["body"] or "")
    return bool(words or variables)


def is_empty_sample(rec: dict) -> bool:
    """A 200 whose word list is present but holds no word — the answer CALST
    gives for a dialect that has no recordings of an exercise."""
    if rec.get("status") != 200:
        return False
    words, variables, _ = parse_words(rec.get("body") or "")
    return bool(variables) and not words


def _word_key(w: dict) -> str:
    return f"{w.get('wordID', '')}\x1f{w['text']}"


# ---------------------------------------------------------------- sampling
def k_needed(pool: int, draw: int, epsilon: float = MISS_EPSILON) -> int:
    """Consecutive zero-gain samples required before calling a pool saturated.

    The hardest case is exactly one unseen word, i.e. a true pool of pool+1.
    One draw of `draw` words misses it with probability 1 - draw/(pool+1); K
    misses in a row happen with probability <= epsilon. Grows with the pool
    (epsilon 0.001: 94 words, draws of 20 -> 30 samples; a 20-word pool
    drawn whole -> 3)."""
    p_miss = 1 - draw / (pool + 1)
    if p_miss <= 0:
        return K_MIN
    return max(K_MIN, math.ceil(math.log(epsilon) / math.log(p_miss)))


def sample_exercise(c, ex: dict, dialect: int, max_samples: int = MAX_SAMPLES) -> dict:
    """Sample one (exercise, dialect) to saturation. Never raises for a
    request failure: the result's `status` is saturated / unsaturated /
    failed, and a failed result keeps whatever pool was seen before."""
    data = {"ExerciseId": ex["exercise_id"], "wrid": ex["wrid"], "vwrid": ex["vwrid"], "Type": TYPE}
    pool: dict[str, dict] = {}
    variables: list[str] = []
    samples = zero_run = draw = 0
    status, error = "unsaturated", None
    for i in range(max_samples):
        try:
            rec = c.request("POST", "/Exercises/Details", data, dialect=dialect, sample=i,
                            accept=is_good_sample)
        except Exception as e:  # noqa: BLE001 — isolate to this (exercise, dialect)
            status, error = "failed", f"sample {i}: {e}"
            break
        samples += 1
        if rec["status"] != 200:
            status = "failed"
            error = f"sample {i}: HTTP {rec['status']} type {TYPE} location {rec.get('location')}"
            break
        words, vars_, errors = parse_words(rec["body"])
        for v in vars_:
            if v not in variables:
                variables.append(v)
        if not words:
            if vars_:
                # A well-formed but EMPTY wordList: this dialect has no
                # recordings for this exercise. Data, not a failure — one
                # sample settles it and nothing is retried.
                status = "empty"
                break
            status = "failed"
            head = " ".join((rec["body"] or "")[:300].split())
            error = (f"sample {i}: HTTP 200 but no word list parsed, type {TYPE}"
                     f"{'; ' + '; '.join(errors) if errors else ''}; body: {head}")
            break
        distinct = {_word_key(w) for w in words}
        draw = max(draw, len(distinct))
        gain = 0
        for w in words:
            k = _word_key(w)
            have = pool.get(k)
            if have is None:
                pool[k] = {**w, "sounds": list(w.get("sounds") or [])}
                gain += 1
            else:  # union the sounds of a word seen again
                urls = {s.get("url") for s in have["sounds"]}
                have["sounds"] += [s for s in (w.get("sounds") or []) if s.get("url") not in urls]
        # the RAW entry count: a capped draw of 20 can repeat a word, and
        # 18 distinct of 20 entries is a capped draw, not a small pool
        if i == 0 and len(words) < RESPONSE_CAP:
            status = "saturated"
            break
        zero_run = 0 if gain else zero_run + 1
        if i > 0 and zero_run >= k_needed(len(pool), draw):
            status = "saturated"
            break
    word_list = sorted(pool.values(), key=lambda w: (w["text"].casefold(), w["text"], str(w.get("wordID", ""))))
    for w in word_list:
        w["sounds"] = sorted(w["sounds"], key=lambda s: str(s.get("url", "")))
    out = {
        "dialect_id": dialect,
        "status": status,
        "pool_size": len(pool),
        "samples": samples,
        "max_draw": draw,
        "variables": variables,
        "wordList": word_list,
    }
    if error:
        out["error"] = error
    return out


# ------------------------------------------------------- intonation (LAC)
# `Calst.IntonationExerciseData = shuffle([` — the shuffle is client-side.
_INTONATION_ASSIGN = re.compile(r"Calst\.IntonationExerciseData\s*=\s*(?:shuffle\s*\(\s*)?\[")
_TAKE_BASENAME = re.compile(r"^([A-Za-z]+)_(?:Normal|Slow)_[^./]+\.mp3$", re.I)


def parse_trials(body: str) -> tuple[list[dict], str | None]:
    """(trials, error) from a LAC Details body. A trial is CALST's object,
    untouched; it must carry a `wordList` list. No assignment, an unparseable
    literal, or zero trials is an error — never an empty success."""
    m = _INTONATION_ASSIGN.search(body or "")
    if not m:
        return [], "no Calst.IntonationExerciseData"
    lit = _array_at(body, m.end() - 1)
    if lit is None:
        return [], "IntonationExerciseData: unterminated array"
    try:
        value = json.loads(_quote_keys(lit))
    except json.JSONDecodeError as e:
        return [], f"IntonationExerciseData: {e} :: {lit[:120]}"
    trials = [t for t in value if isinstance(t, dict) and isinstance(t.get("wordList"), list)
              and t["wordList"]]
    if not trials:
        return [], "IntonationExerciseData holds no trial"
    if len(trials) != len(value):
        return [], f"IntonationExerciseData: {len(value) - len(trials)} element(s) without a wordList"
    return trials, None


def is_good_lac_sample(rec: dict) -> bool:
    """A LAC response worth caching: HTTP 200 with parseable trials."""
    return rec["status"] == 200 and parse_trials(rec["body"] or "")[1] is None


def trial_question(trial: dict) -> dict:
    """The trial's question entry (stressPattern "Questions"), else its first."""
    wl = trial["wordList"]
    return next((w for w in wl if isinstance(w, dict) and w.get("stressPattern") == "Questions"), wl[0])


def _trial_key(trial: dict) -> str:
    """A LAC trial's identity: its trialNumber. NOT its question — CALST
    serves trials 25/26/27 with one question ("Anne drar om et kvarter.") and
    three different CAnswers, and the operator's rule is to keep CALST's data
    as it is (corrected during build, 2026-12-01: keying by question folded
    26 and 27 away). The question is the fallback only for a trial with no
    trialNumber."""
    n = trial.get("trialNumber")
    if isinstance(n, int) and not isinstance(n, bool):
        return f"n:{n}"
    q = trial_question(trial)
    return f"id:{q['wordID']}" if q.get("wordID") else f"text:{q.get('text', '')}"


def sample_intonation(c, ex: dict, dialect: int, max_samples: int = MAX_SAMPLES) -> dict:
    """Sample one (intonation exercise, dialect) with type LAC to saturation,
    keyed by trialNumber (`_trial_key`). Never raises for a request failure.
    A trial seen again is kept as first seen (verbatim)."""
    data = {"ExerciseId": ex["exercise_id"], "wrid": ex["wrid"], "vwrid": ex["vwrid"],
            "Type": LAC_TYPE}
    pool: dict[str, dict] = {}
    samples = zero_run = draw = 0
    status, error = "unsaturated", None
    for i in range(max_samples):
        try:
            rec = c.request("POST", "/Exercises/Details", data, dialect=dialect, sample=i,
                            accept=is_good_lac_sample)
        except Exception as e:  # noqa: BLE001 — isolate to this (exercise, dialect)
            status, error = "failed", f"sample {i}: {e}"
            break
        samples += 1
        if rec["status"] != 200:
            status = "failed"
            error = f"sample {i}: HTTP {rec['status']} type {LAC_TYPE} location {rec.get('location')}"
            break
        trials, err = parse_trials(rec["body"])
        if err:
            status = "failed"
            head = " ".join((rec["body"] or "")[:300].split())
            error = f"sample {i}: HTTP 200 but {err}, type {LAC_TYPE}; body: {head}"
            break
        draw = max(draw, len({_trial_key(t) for t in trials}))
        gain = 0
        for t in trials:
            k = _trial_key(t)
            if k not in pool:
                pool[k] = t
                gain += 1
        if i == 0 and len(trials) < RESPONSE_CAP:
            status = "saturated"
            break
        zero_run = 0 if gain else zero_run + 1
        if i > 0 and zero_run >= k_needed(len(pool), draw):
            status = "saturated"
            break
    trials = [pool[k] for k in sorted(
        pool, key=lambda k: (pool[k].get("trialNumber") if isinstance(pool[k].get("trialNumber"), int)
                             else 1 << 30, k))]
    out = {
        "dialect_id": dialect,
        "status": status,
        "trial_count": len(trials),
        "samples": samples,
        "max_draw": draw,
        "trials": trials,
    }
    if error:
        out["error"] = error
    return out


def take_urls(trials: list[dict]) -> list[str]:
    """Every sound URL in the trials (questions and answers), in order, once."""
    seen: dict[str, None] = {}
    for wl in iter_wordlists(trials):
        for w in wl:
            for snd in (w.get("sounds") or []) if isinstance(w, dict) else []:
                if snd.get("url"):
                    seen.setdefault(snd["url"], None)
    return list(seen)


def local_take(url: str, audio_dir: Path = AUDIO_DIR) -> Path | None:
    """Where fetch_pygmalion_audio stores a CALST take: <audio>/<prefix>/<basename>
    (the filename's dialect prefix is the directory). None if unrecognised."""
    base = url.rsplit("/", 1)[-1]
    m = _TAKE_BASENAME.match(base)
    return audio_dir / m[1] / base if m else None


def intonation_report(rows: list[tuple[dict, dict, dict]], network_calls: int, out=sys.stdout,
                      audio_dir: Path = AUDIO_DIR, missing_expected: list[int] = ()) -> list[dict]:
    """The LAC lines, the failures and the takes with no local file. Returns
    the failures (a take missing locally is listed, not a failure)."""
    p = lambda s="": print(s, file=out)  # noqa: E731
    p()
    p("== CALST intonation (LAC) report ==")
    for ex, d, r in rows:
        p(f"LAC ex {ex['exercise_id']:>5} wrid {ex['wrid']:>4} vwrid {ex['vwrid']:>3} "
          f"{d['name']:<14} trials {r['trial_count']:>3} samples {r['samples']:>3} "
          f"{r['status']:<11} {title_of(ex)}")
    failures = [
        {"exercise_id": ex["exercise_id"], "wrid": ex["wrid"], "vwrid": ex["vwrid"],
         "title": title_of(ex), "dialect_id": d["dialect_id"], "dialect": d["name"],
         "type": LAC_TYPE, "status": r["status"], "trial_count": r["trial_count"],
         "samples": r["samples"], "error": r.get("error")}
        for ex, d, r in rows if r["status"] != "saturated"
    ]
    failures += [{"exercise_id": e, "type": LAC_TYPE, "status": "not discovered",
                  "error": f"intonation exercise {e} not found in the lesson tree"}
                 for e in missing_expected]
    urls = sorted({u for *_, r in rows for u in take_urls(r["trials"])})
    missing = [u for u in urls if not ((lp := local_take(u, audio_dir)) and lp.is_file())]
    p(f"LAC totals: {len(rows)} (exercise, dialect), "
      f"{sum(1 for *_, r in rows if r['status'] == 'saturated')} saturated")
    p(f"LAC takes: {len(urls)} URLs, {len(missing)} missing locally under {audio_dir}")
    for u in missing:
        p(f"  ? missing take {u}")
    p(f"LAC failures: {len(failures)}")
    for f in failures:
        p(f"  ! LAC ex {f['exercise_id']} {f.get('dialect', '')} [{f['status']}]"
          + (f": {f['error']}" if f["error"] else ""))
    p(f"network calls: {network_calls}")
    return failures


def build_intonation(todo, dialects, results, failures, offered=None) -> dict:
    names = {d["dialect_id"]: d["name"] for d in dialects}
    exercises = []
    for ex in todo:
        per = [{"dialect": names[d["dialect_id"]], **r} for d in dialects
               if (r := results.get((ex["exercise_id"], ex["wrid"], ex["vwrid"], d["dialect_id"])))
               is not None]
        exercises.append({k: ex[k] for k in ("exercise_id", "wrid", "vwrid", "language", "href")}
                         | {"title": title_of(ex), "dialects": per})
    return {
        "meta": {
            "source": BASE,
            "cookie": cookie_for("<dialect_id>"),
            "type_requested": LAC_TYPE,
            "variable": "Calst.IntonationExerciseData",
            "dialects_offered": offered if offered is not None else dialects,
            "dialects_crawled": dialects,
            "sampling": {"key": "question wordID, or text when 0",
                         "response_cap": RESPONSE_CAP, "miss_epsilon": MISS_EPSILON,
                         "k_min": K_MIN, "max_samples": MAX_SAMPLES},
            "note": "private research; metadata only; trials verbatim as CALST serves them "
                    "(wordList = [question, answer x3], one answer soundPosition CAnswer); "
                    "crawl date = this file's git history",
        },
        "exercises": exercises,
        "failures": failures,
    }


def run_intonation(c, todo, dialects, out_file: Path, max_samples: int = MAX_SAMPLES,
                   report_out=sys.stdout, offered: list[dict] | None = None,
                   audio_dir: Path = AUDIO_DIR, missing_expected: list[int] = ()) -> int:
    """LAC-sample every (intonation exercise, dialect), write the intonation
    file, print its report. Returns the exit code (0 clean, 1 failures,
    2 nothing crawled, 3 aborted — the file is not written for 2 and 3)."""
    if not todo or not dialects:
        if missing_expected:
            intonation_report([], c.network_calls, report_out, audio_dir, missing_expected)
            return 1
        return 0  # no intonation exercise selected: nothing to do, nothing to write
    results, rows, aborted = {}, [], None
    if hasattr(c, "pace"):
        c.pace = LAC_PACE
    total, n = len(todo) * len(dialects), 0
    try:
        for d in dialects:
            for ex in todo:
                n += 1
                r = sample_intonation(c, ex, d["dialect_id"], max_samples)
                results[(ex["exercise_id"], ex["wrid"], ex["vwrid"], d["dialect_id"])] = r
                print(f"[LAC {n}/{total}] ex={ex['exercise_id']} wrid={ex['wrid']} {d['name']}: "
                      f"trials {r['trial_count']} samples {r['samples']} {r['status']} "
                      f"(net {c.network_calls})", file=sys.stderr)
                if getattr(c, "consecutive_failures", 0) >= ABORT_AFTER:
                    raise CrawlAborted(f"{c.consecutive_failures} consecutive failed requests")
    except CrawlAborted as e:
        aborted = str(e)
    for ex in todo:
        for d in dialects:
            r = results.get((ex["exercise_id"], ex["wrid"], ex["vwrid"], d["dialect_id"]))
            if r is not None:
                rows.append((ex, d, r))
    failures = intonation_report(rows, c.network_calls, report_out, audio_dir, missing_expected)
    if aborted:
        print(f"ABORTED: {aborted}; intonation file not written", file=report_out)
        return 3
    doc = build_intonation(todo, dialects, results, failures, offered)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_file.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                   encoding="utf-8")
    tmp.replace(out_file)
    print(f"wrote {out_file} ({out_file.stat().st_size / 1e3:.0f} kB)", file=report_out)
    return 1 if failures else 0


# ------------------------------------------------------------------- crawl
def discover(c: Client) -> tuple[list[dict], dict]:
    """Returns (lessons, exercise_index). exercise_index is keyed by
    (exercise_id, wrid, vwrid) so an exercise linked twice is fetched once."""
    lessons, index = [], {}

    def add_exercise(link: dict, lesson: dict, group: dict | None) -> None:
        u = urlparse(link["href"])
        m = re.match(r"^/Exercise/([^/]+)/(\d+)$", u.path, re.I)
        if not m:
            return
        q = parse_qs(u.query)
        key = (int(m[2]), int(q.get("wrid", ["0"])[0]), int(q.get("vwrid", ["0"])[0]))
        entry = index.setdefault(
            key,
            {
                "exercise_id": key[0],
                "wrid": key[1],
                "vwrid": key[2],
                "language": m[1],
                "href": link["href"],
                "appearances": [],
            },
        )
        entry["appearances"].append(
            {
                "lesson_id": lesson["lesson_id"],
                "lesson_title": lesson["title"],
                "lesson_level": lesson["level"],
                "group_id": group["group_id"] if group else None,
                "group_title": group["title"] if group else None,
                "part": link["h2"],
                "section": link["h3"],
                "title": link["title"],
            }
        )

    for ln in get_page(c, "/Home/Lessons"):
        m = re.match(r"^/Home/Lesson/(\d+)$", ln["href"], re.I)
        if m:
            lessons.append(
                {"lesson_id": int(m[1]), "title": ln["title"], "level": ln["h1"], "groups": []}
            )
    print(f"lessons: {len(lessons)}")

    for lesson in lessons:
        for ln in get_page(c, f"/Home/Lesson/{lesson['lesson_id']}"):
            gm = re.match(r"^/Home/LessonGroup/(\d+)$", ln["href"], re.I)
            if gm:
                g = {
                    "group_id": int(gm[1]),
                    "title": ln["title"],
                    "part": ln["h2"],
                    "section": ln["h3"],
                }
                lesson["groups"].append(g)
                for gl in get_page(c, f"/Home/LessonGroup/{g['group_id']}"):
                    add_exercise(gl, lesson, g)
            else:
                add_exercise(ln, lesson, None)
    print(f"exercises: {len(index)}")
    return lessons, index


def title_of(ex: dict) -> str:
    return ex["appearances"][0]["title"] if ex.get("appearances") else ""


def coverage_report(rows: list[tuple[dict, dict, dict]], dialects: list[dict],
                    network_calls: int, out=sys.stdout,
                    offered: list[dict] | None = None) -> list[dict]:
    """Print one line per (exercise, dialect), the dialects found and the
    failure list. Returns the failures (empty == clean run)."""
    p = lambda s="": print(s, file=out)  # noqa: E731
    p()
    p("== CALST coverage report ==")
    offered = dialects if offered is None else offered
    fmt = lambda ds: ", ".join(f"{d['dialect_id']}={d['name']}" for d in ds)  # noqa: E731
    p("dialects found: " + fmt(offered))
    if offered != dialects:
        p("dialects crawled (restricted): " + fmt(dialects))
    if [d["dialect_id"] for d in offered] == [OSLO]:
        p("only Oslo is offered: no non-Oslo voice can exist")
    for ex, d, r in rows:
        p(f"ex {ex['exercise_id']:>5} wrid {ex['wrid']:>4} vwrid {ex['vwrid']:>3} "
          f"{d['name']:<14} pool {r['pool_size']:>4} samples {r['samples']:>3} "
          f"{r['status']:<11} {title_of(ex)}")
    failures = [
        {"exercise_id": ex["exercise_id"], "wrid": ex["wrid"], "vwrid": ex["vwrid"],
         "title": title_of(ex), "dialect_id": d["dialect_id"], "dialect": d["name"],
         "status": r["status"], "pool_size": r["pool_size"], "samples": r["samples"],
         "error": r.get("error")}
        for ex, d, r in rows if r["status"] not in ("saturated", "empty")
    ]
    counts = {s: sum(1 for *_, r in rows if r["status"] == s)
              for s in ("saturated", "empty", "unsaturated", "failed")}
    p(f"totals: {len(rows)} (exercise, dialect) — " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    if counts["empty"]:
        p(f"  ({counts['empty']} empty = CALST served a word list with no words: that dialect "
          f"has no recordings for that exercise. Not a failure; --retry-empty re-asks.)")
    p(f"failures: {len(failures)}")
    for f in failures:
        p(f"  ! ex {f['exercise_id']} wrid {f['wrid']} {f['dialect']} [{f['status']}] "
          f"pool {f['pool_size']} samples {f['samples']} — {f['title']}"
          + (f": {f['error']}" if f["error"] else ""))
    p(f"network calls: {network_calls}")
    return failures


def build_manifest(lessons, todo, dialects, results, failures, offered=None) -> dict:
    names = {d["dialect_id"]: d["name"] for d in dialects}
    exercises = []
    for ex in todo:
        per = []
        for d in dialects:
            r = results.get((ex["exercise_id"], ex["wrid"], ex["vwrid"], d["dialect_id"]))
            if r is not None:
                per.append({"dialect": names[d["dialect_id"]], **r})
        exercises.append({**ex, "title": title_of(ex), "dialects": per})
    return {
        "meta": {
            "source": BASE,
            "cookie": cookie_for("<dialect_id>"),
            "type_requested": TYPE,
            "dialects_offered": offered if offered is not None else dialects,
            "dialects_crawled": dialects,
            "sampling": {
                "response_cap": RESPONSE_CAP,
                "miss_epsilon": MISS_EPSILON,
                "k_min": K_MIN,
                "max_samples": MAX_SAMPLES,
            },
            "note": "private research; metadata only; crawl date = this file's git history",
        },
        "lessons": lessons,
        "exercises": exercises,
        "failures": failures,
    }


def run(c, lessons, todo, dialects, out_file: Path, max_samples: int = MAX_SAMPLES,
        report_out=sys.stdout, offered: list[dict] | None = None) -> int:
    """Sample every (exercise, dialect), write the manifest, print the
    report. Returns the process exit code."""
    if not todo or not dialects:
        print(f"nothing to crawl ({len(todo)} exercises x {len(dialects)} dialects); "
              f"manifest not written", file=report_out)
        return 2
    results, rows = {}, []
    total = len(todo) * len(dialects)
    n = 0
    aborted = None
    try:
        for d in dialects:  # dialect-major: Oslo completes first
            for ex in todo:
                n += 1
                r = sample_exercise(c, ex, d["dialect_id"], max_samples)
                results[(ex["exercise_id"], ex["wrid"], ex["vwrid"], d["dialect_id"])] = r
                print(f"[{n}/{total}] ex={ex['exercise_id']} wrid={ex['wrid']} {d['name']}: "
                      f"pool {r['pool_size']} samples {r['samples']} {r['status']} "
                      f"(net {c.network_calls})", file=sys.stderr)
                if getattr(c, "consecutive_failures", 0) >= ABORT_AFTER:
                    raise CrawlAborted(f"{c.consecutive_failures} consecutive failed requests "
                                       f"(last: ex {ex['exercise_id']} {d['name']})")
    except CrawlAborted as e:
        aborted = str(e)
    for ex in todo:
        for d in dialects:
            r = results.get((ex["exercise_id"], ex["wrid"], ex["vwrid"], d["dialect_id"]))
            if r is not None:
                rows.append((ex, d, r))

    failures = coverage_report(rows, dialects, c.network_calls, out=report_out, offered=offered)
    if aborted:
        print(f"ABORTED: {aborted}; {total - len(rows)} (exercise, dialect) not crawled; "
              f"manifest not written — re-run to resume from cache", file=report_out)
        return 3
    if not rows:
        print("no (exercise, dialect) crawled; manifest not written", file=report_out)
        return 2
    doc = build_manifest(lessons, todo, dialects, results, failures, offered)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_file.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(out_file)
    print(f"wrote {out_file} ({out_file.stat().st_size / 1e6:.1f} MB)", file=report_out)
    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exercises", type=int, nargs="+", help="only these exercise ids")
    ap.add_argument("--limit", type=int, help="only the first N exercises")
    ap.add_argument("--dialects", type=int, nargs="+", help="only these L2_Dialect ids")
    ap.add_argument("--max-samples", type=int, default=MAX_SAMPLES)
    ap.add_argument("--retry-empty", action="store_true",
                    help="re-ask CALST for samples cached as an empty word list")
    ap.add_argument("--out", type=Path, help=f"manifest path (default {OUT_FILE}; "
                    "required, and different, for a partial run)")
    ap.add_argument("--intonation-only", action="store_true",
                    help="request only LAC for the intonation exercise(s); write only the "
                    "intonation file (the LAS manifest is not touched)")
    ap.add_argument("--intonation-out", type=Path,
                    help=f"intonation trials path (default {INTONATION_FILE}; required, and "
                    "different, when --dialects or --max-samples restricts the crawl)")
    args = ap.parse_args(argv)
    partial = bool(args.exercises or args.limit or args.dialects
                   or args.max_samples != MAX_SAMPLES)
    out = args.out or OUT_FILE
    if partial and out.resolve() == OUT_FILE.resolve() and not args.intonation_only:
        ap.error("a partial run (--exercises/--limit/--dialects/--max-samples) needs an --out "
                 "other than the default manifest")
    if args.intonation_only and args.out:
        ap.error("--intonation-only writes no LAS manifest; use --intonation-out")
    # The intonation file is partial only if it lacks a dialect or a sample;
    # --exercises/--limit either keep an intonation exercise whole or drop it.
    intonation_partial = bool(args.dialects or args.max_samples != MAX_SAMPLES)
    intonation_out = args.intonation_out or INTONATION_FILE
    # A non-default --out names a scratch run: its intonation file goes beside
    # it, never over the committed default (corrected during build).
    if not args.intonation_out and args.out and out.resolve() != OUT_FILE.resolve():
        intonation_out = out.with_name(out.stem + ".intonation.json")
    if intonation_partial and intonation_out.resolve() == INTONATION_FILE.resolve():
        if args.intonation_only or args.intonation_out:
            ap.error("--dialects/--max-samples restrict the intonation crawl: it needs an "
                     "--intonation-out other than the default")
        intonation_out = out.with_name(out.stem + ".intonation.json")

    c = Client(retry_empty=args.retry_empty)
    offered = discover_dialects(c)
    print("dialects offered: " + ", ".join(f"{d['dialect_id']}={d['name']}" for d in offered))
    dialects = offered
    if args.dialects:
        unknown = sorted(set(args.dialects) - {d["dialect_id"] for d in offered})
        if unknown:
            print(f"error: dialect id(s) not offered: {unknown}", file=sys.stderr)
            return 2
        dialects = [d for d in offered if d["dialect_id"] in args.dialects]
    lessons, index = discover(c)
    if not lessons or not index:
        print(f"error: discovery found {len(lessons)} lessons, {len(index)} exercises; "
              f"refusing to write an empty manifest", file=sys.stderr)
        return 2
    todo = sorted(index.values(), key=lambda e: (e["wrid"], e["exercise_id"], e["vwrid"]))
    if args.exercises:
        unknown = sorted(set(args.exercises) - {e["exercise_id"] for e in todo})
        if unknown:
            print(f"error: exercise id(s) not found: {unknown}", file=sys.stderr)
            return 2
        todo = [e for e in todo if e["exercise_id"] in args.exercises]
    if args.limit:
        todo = todo[: args.limit]
    intonation = [e for e in todo if e["exercise_id"] in INTONATION_EXERCISES]
    # a run that was not narrowed to some exercises must find every intonation exercise
    missing = ([] if args.exercises or args.limit else
               sorted(INTONATION_EXERCISES - {e["exercise_id"] for e in todo}))
    code = 0
    if not args.intonation_only:
        print(f"crawling {len(todo)} exercises x {len(dialects)} dialects")
        code = run(c, lessons, todo, dialects, out, args.max_samples, offered=offered)
    if code == 3:
        print("LAS run aborted; LAC phase skipped — re-run to resume from cache", file=sys.stderr)
        return code
    print(f"crawling LAC for {len(intonation)} intonation exercise(s) x {len(dialects)} dialects")
    lac = run_intonation(c, intonation, dialects, intonation_out, args.max_samples,
                         offered=offered, missing_expected=missing)
    return max(code, lac)


if __name__ == "__main__":
    sys.exit(main())
