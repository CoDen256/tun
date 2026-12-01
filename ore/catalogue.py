"""
catalogue.py — Øre's exercise catalogue, DERIVED at boot from smia's
read-only CALST corpus (ore-calst-clone design §2–§6).

Nothing here is stored: the catalogue is a pure function of three committed
files that smia owns and Øre only mounts read-only —

    providers/calst/calst_manifest.json        every exercise × 8 dialects
    providers/calst/calst_intonation.json      the LAC question→answer trials
    providers/pygmalion/audio/manifest.jsonl   CALST URL → local path → sha256

— plus two small files Øre owns and the operator edits by hand:

    pairs_override.json          the final say on minimal pairs (design §4.4)
    intonation_words.json        image name → stressed word (design §5)

Storing the catalogue in the database would put the same value in two places
(D151 in spirit), so it lives in memory, built once per process in a
background thread behind readiness (D157).
"""

from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
from collections import Counter, OrderedDict
from pathlib import Path

HERE = Path(__file__).resolve().parent

DIALECTS = ["Oslo", "Trondheim", "Stavanger", "Malm", "Bergen", "Sandnessjøen", "Elverum", "Tromsø"]
"""CALST's dialect order (meta.dialects_crawled), which is also the order of
the mockup's Voices panel and Settings cards."""

SCOPE = {"Sound clusters": "cl", "Word accent": "wa", "Stress": "st", "Intonation": "in"}
"""Section → kind. Every appearance whose part is "Sound Contrasts" is a
contrast (vowel `v` or consonant `c`); "Vocabulary" is out of scope."""

# ---------------------------------------------------------------------------
# Sound names. CALST spells some sounds differently in group titles, exercise
# titles and the IPA charts; the charts (the mockup's VOWELS / CONS) are the
# canonical spelling, so every title token is normalised to it.
# ---------------------------------------------------------------------------

TOKEN_NORM = {"tʰ": "t̪ʰ", "Ø": "∅", "e": "e̞", "o": "ɒ̝", "u": "ʊ", "y": "ʏ", "ø": "œ",
              "ʈ": "ʈʰ", "v": "ʋ", "ai": "ɑi", "oy": "ɔy"}

VOWEL_SOUNDS = {"iː", "ɪ", "yː", "ʏ", "ʉː", "ʉ", "uː", "ʊ", "eː", "e̞", "øː", "œ", "ə", "oː", "ɒ̝",
                "æː", "æ", "ɑː", "ɑ", "æi", "æʉ", "øy", "ɑi", "ɔy"}


def norm_sound(tok: str) -> str:
    tok = tok.strip().replace(":", "ː")
    return TOKEN_NORM.get(tok, tok)


TONE1 = {"L l r", "L r", "m L r"}
TONE2 = {"Fh1 fh2 r", "F r"}


def tone_class(pattern: str) -> int | None:
    """1 or 2 for CALST's tone patterns (design "Measured data facts"),
    None for anything else, including the empty pattern."""
    if pattern in TONE1:
        return 1
    if pattern in TONE2:
        return 2
    return None


# ---------------------------------------------------------------------------
# Spelling of each contrast sound, for pair reconstruction (design §4.2).
# A pair is "contrast-consistent" when replacing one spelling of sound A in
# one word by one spelling of sound B yields the other word. Norwegian
# orthography is many-to-many, so each sound lists every spelling CALST's
# pools use; a few context spellings (k before i/y for ç, sk before i/y for ʃ,
# g before i/y for j) are written out with their vowel.
# ---------------------------------------------------------------------------

GRAPHEMES = {
    "pʰ": ["p", "pp"], "b": ["b", "bb"], "ʋ": ["v", "hv", "w", "vv"], "f": ["f", "ff"],
    "t̪ʰ": ["t", "tt", "dt", "d"], "d̪": ["d", "dd"], "ʈʰ": ["rt", "rtt", "rdt"], "ɖ": ["rd", "rdd"],
    "kʰ": ["k", "kk", "ck"], "ɡ": ["g", "gg"], "h": ["h"], "j": ["j", "gj", "hj", "lj", "gi", "gy", "g"],
    "ɳ": ["rn", "rnn"], "n̪": ["n", "nn", "nd"], "ŋ": ["ng", "nk", "n"], "m": ["m", "mm"], "ŋn": ["gn"],
    "ʃ": ["sj", "skj", "ski", "sky", "rs", "sch", "sh", "s"], "s": ["s", "ss"],
    "ç": ["kj", "tj", "ki", "ky", "k"], "l": ["l", "ll"], "ɾ": ["r", "rr"], "ɭ": ["rl", "rll"],
    "∅": [""],
    "iː": ["i"], "ɪ": ["i"], "yː": ["y"], "ʏ": ["y"], "ʉː": ["u"], "ʉ": ["u"], "uː": ["o", "u"],
    "ʊ": ["o", "u"], "eː": ["e"], "e̞": ["e", "æ"], "øː": ["ø"], "œ": ["ø"], "ə": ["e"],
    "oː": ["å", "o"], "ɒ̝": ["å", "o"], "æː": ["æ", "e"], "æ": ["æ", "e"], "ɑː": ["a"], "ɑ": ["a"],
    "æi": ["ei", "eg"], "æʉ": ["au"], "øy": ["øy"], "ɑi": ["ai"], "ɔy": ["oy"],
}

VOWEL_LETTERS = set("aeiouyæøåéèêóòôáàü")


def _lev(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _strip_accents(s: str) -> str:
    return s.translate(str.maketrans("éèêóòôáàü", "eeeooaaau"))


def _collapse(s: str) -> str:
    return re.sub(r"(.)\1+", r"\1", s)


def _cframe(w: str) -> str:
    """Consonant frame: vowels as one slot, doubled letters collapsed. Two
    words with one frame differ only in their vowel (and its length)."""
    s = "".join("V" if c in VOWEL_LETTERS else c for c in w)
    return re.sub("V+", "V", _collapse(s))


def _vframe(w: str) -> str:
    # "øg"/"eg" before n is the diphthong øy/æi (døgn, tegn).
    w = re.sub(r"([eø])g(?=n)", r"\1y", w)
    return "".join(c for c in w if c in VOWEL_LETTERS)


SAME_SOUND = [("skj", "sj"), ("hv", "v"), ("ck", "k")]


def _soundalike(w: str) -> str:
    """Spellings of one sound folded together, for the length rule only."""
    for a, b in SAME_SOUND:
        w = w.replace(a, b)
    return w


def _replaces(u: str, v: str, ga: list[str], gb: list[str]) -> bool:
    """True when some spelling of A inside u, replaced by some spelling of B,
    gives exactly v."""
    for a in ga:
        if a == "":
            positions = range(len(u) + 1)
        else:
            positions = [m.start() for m in re.finditer(re.escape(a), u)]
        for i in positions:
            head, tail = u[:i], u[i + len(a):]
            for b in gb:
                if a == b:
                    continue
                if head + b + tail == v:
                    return True
    return False


def _contrast_consistent(u: str, v: str, a: str, b: str) -> bool:
    ga, gb = GRAPHEMES.get(a), GRAPHEMES.get(b)
    if ga is None or gb is None:
        return False
    if _replaces(u, v, ga, gb) or _replaces(v, u, ga, gb):
        return True
    # Vowel length (iː vs ɪ, ɑː vs ɑ, …) is spelled in the CONSONANT that
    # follows: vin / vinn. Same letters, one doubled.
    # Also by an added consonant: il / ild, fol / fold, sen / send.
    if a in VOWEL_SOUNDS and b in VOWEL_SOUNDS and set(ga) & set(gb):
        su, sv = _soundalike(u), _soundalike(v)
        if _collapse(su) == _collapse(sv) and u != v:
            return True
        if _vframe(su) == _vframe(sv) and _lev(su, sv) == 1 and len(su) != len(sv):
            return True
    return False


LONG = {"iː", "yː", "ʉː", "uː", "eː", "øː", "oː", "æː", "ɑː"}


def orient(u: str, v: str, a: str, b: str) -> tuple[str, str] | None:
    """Which word of a contrast pair carries sound A: (word_with_a,
    word_with_b), or None when the spelling does not say. Used only for the
    Progress confusion grid, which is about sounds, not words."""
    x, y = u.lower(), v.lower()
    ga, gb = GRAPHEMES.get(a), GRAPHEMES.get(b)
    if ga is None or gb is None:
        return None
    if _replaces(x, y, ga, gb) and not _replaces(y, x, ga, gb):
        return (u, v)
    if _replaces(y, x, ga, gb) and not _replaces(x, y, ga, gb):
        return (v, u)
    # Length: the word with the longer consonant carries the short vowel.
    if (a in LONG) != (b in LONG) and set(ga) & set(gb):
        sx, sy = _soundalike(x), _soundalike(y)
        if len(sx) != len(sy):
            longer_cons = u if len(sx) > len(sy) else v
            other = v if longer_cons == u else u
            short = b if a in LONG else a
            return (longer_cons, other) if short == a else (other, longer_cons)
    return None


def _greedy(words: list[dict], score) -> tuple[list[list[str]], list[str]]:
    """Best-first matching. `words` carry `text` and `id` (CALST wordID);
    `score(u, v)` returns None for "never pair" or a number, higher better.
    ID adjacency is the last tie-break, as design §4.3 orders it."""
    cand = []
    for i in range(len(words)):
        for j in range(i + 1, len(words)):
            s = score(words[i], words[j])
            if s is None:
                continue
            adj = 1.0 / (1 + abs(words[i]["id"] - words[j]["id"]))
            cand.append((s, adj, -i, -j, i, j))
    cand.sort(reverse=True)
    used: set[int] = set()
    pairs = []
    for _s, _adj, _ni, _nj, i, j in cand:
        if i in used or j in used:
            continue
        used.update((i, j))
        pairs.append([words[i]["text"], words[j]["text"]])
    rest = [w["text"] for k, w in enumerate(words) if k not in used]
    return pairs, rest


def pair_contrast(words: list[dict], a: str, b: str, kind: str) -> tuple[list[list[str]], list[str]]:
    """Design §4.2–4.3: the contrast's sounds and the spelling decide; ID
    adjacency only breaks ties. Words with no plausible partner stay unpaired."""

    def score(u, v):
        x, y = u["text"].lower(), v["text"].lower()
        if x == y:
            return None
        d = _lev(x, y)
        s = 0.0
        consistent = _contrast_consistent(x, y, a, b)
        if consistent:
            s += 20
        # A pair must differ in the CLASS of segment the contrast is about:
        # bein / grein share every vowel letter, so they cannot carry a vowel
        # contrast; labb / nabb share every consonant but one that is not
        # the contrast's. The length rule (vin / vinn) is part of
        # `consistent`, so it survives this.
        if not consistent:
            if kind == "v" and _vframe(x) == _vframe(y):
                return None
            if kind == "c" and _cframe(x) == _cframe(y) and _vframe(x) != _vframe(y):
                return None
        if kind == "v" and _cframe(x) == _cframe(y):
            s += 10
        if kind == "c" and _vframe(x) == _vframe(y):
            s += 6
        s += max(0, 4 - d) * 2
        # Below this a pair is neither sound- nor spelling-related, only two
        # leftover words; keep them unpaired rather than invent a contrast.
        if s < 2:
            return None
        return s

    return _greedy(words, score)


def pair_cluster(words: list[dict], title: str) -> tuple[list[list[str]], list[str]]:
    """Clusters: the title ("seil or speil") is itself one pair and names the
    edit (insert `p`); pairs in the pool are words one such edit apart."""
    m = re.match(r"^\s*(.+?)\s+or\s+(.+?)\s*$", title)
    edit_a = edit_b = None
    if m:
        p, q = m.group(1).lower(), m.group(2).lower()
        i = 0
        while i < min(len(p), len(q)) and p[i] == q[i]:
            i += 1
        j = 0
        while j < min(len(p), len(q)) - i and p[-1 - j] == q[-1 - j]:
            j += 1
        edit_a, edit_b = p[i:len(p) - j], q[i:len(q) - j]

    def score(u, v):
        x, y = u["text"].lower(), v["text"].lower()
        if x == y:
            return None
        d = _lev(x, y)
        s = 0.0
        if edit_a is not None and (_replaces(x, y, [edit_a], [edit_b]) or _replaces(y, x, [edit_a], [edit_b])):
            s += 20
        if d > 2 and s == 0:
            return None
        s += max(0, 4 - d) * 2
        return s

    return _greedy(words, score)


def pair_prosody(words: list[dict], key: str) -> tuple[list[list[str]], list[str]]:
    """Word accent / stress (design §4.1): a pair exists only where the two
    words' patterns differ AND their spellings are a minimal pair. Most of
    these sets are classification sets and yield no pairs at all — the
    unpaired remainder is not shown as "unpaired" for them, since pairing is
    not what those sets are for."""

    def score(u, v):
        x, y = u["text"].lower(), v["text"].lower()
        if x == y or u[key] == v[key]:
            return None
        d = _lev(x, y)
        if d > 2:
            return None
        # Minimal means one edit once accents and doubled letters are set
        # aside: parti / party, kaffe / kafé, skaler / skaller — but not
        # datter / sitter, two words that merely look alike.
        nd = _lev(_collapse(_strip_accents(x)), _collapse(_strip_accents(y)))
        if nd > 1:
            return None
        return 10.0 - d * 3 - nd

    return _greedy(words, score)


# ---------------------------------------------------------------------------
# Intonation (design §5)
# ---------------------------------------------------------------------------

def _image_name(path: str) -> str:
    base = os.path.basename(path or "")
    return re.sub(r"(_stort)?\.(gif|png|jpe?g)$", "", base, flags=re.I)


def stressed_word(sentence: str, image: str, mapping: dict) -> str:
    """The answer take's stressed word, read from its image name: a mapped
    name first, then a word of the sentence the name starts with (or that
    starts with the name), else ''."""
    words = [re.sub(r"[.,?!]", "", w) for w in sentence.split()]
    if image in mapping:
        want = mapping[image]
        for w in words:
            if w.lower() == want.lower():
                return w
        return want
    stem = image.split("_")[0].lower()
    if stem:
        for w in words:
            lw = w.lower()
            if lw.startswith(stem) or (len(lw) >= 3 and stem.startswith(lw)):
                return w
    return ""


def _find_trials(doc) -> list[dict]:
    """The LAC trial objects, whatever the wrapper. Tolerates the design
    probe's shape ({"source","trials"}) and the crawler's per-dialect shape
    (a list or a mapping of dialects, each with its own "trials"). Oslo is
    preferred, because only Oslo has audio (design "Context")."""
    if isinstance(doc, list):
        if doc and isinstance(doc[0], dict) and "wordList" in doc[0]:
            return doc
        found = []
        for item in doc:
            found.extend(_find_trials(item))
        return found
    if not isinstance(doc, dict):
        return []
    if isinstance(doc.get("trials"), list) and (not doc["trials"] or "wordList" in doc["trials"][0]):
        return doc["trials"]
    for key in ("dialects", "by_dialect", "dialect"):
        sub = doc.get(key)
        if isinstance(sub, dict):
            items = sorted(sub.items(), key=lambda kv: kv[0] != "Oslo")
            for _name, val in items:
                t = _find_trials(val)
                if t:
                    return t
        if isinstance(sub, list):
            items = sorted(sub, key=lambda d: (d.get("dialect") or d.get("name")) != "Oslo" if isinstance(d, dict) else True)
            for val in items:
                t = _find_trials(val)
                if t:
                    return t
    for key in ("exercises", "exercise", "data", "lac"):
        if key in doc:
            t = _find_trials(doc[key])
            if t:
                return t
    return []


# ---------------------------------------------------------------------------
# The catalogue
# ---------------------------------------------------------------------------

class Catalogue:
    def __init__(self):
        self.exercises: list[dict] = []          # client-facing, in CALST order
        self.by_id: dict[str, dict] = {}
        self.takes: dict[str, dict[str, list]] = {}   # ex id → word → [take]
        self.audio: dict[str, str] = {}          # sha256 → absolute file path
        self.lac: list[dict] = []                # intonation trial groups
        self.stats: dict = {}
        self.sound_of: dict[tuple[str, str], str] = {}  # (ex id, word) → sound

    # client payload ---------------------------------------------------------
    def index_payload(self) -> dict:
        return {"exercises": self.exercises, "lac": self.lac, "stats": self.stats}


def _lesson_number(title: str) -> int:
    m = re.search(r"(\d+)", title or "")
    return int(m.group(1)) if m else 0


def _level_letter(level: str) -> str:
    return (level or "?")[0].upper()


def pair_key(words) -> str:
    """A pair's identity inside its exercise (ore-progress-per-dialect design
    §2): the words sorted case-insensitively, joined by '|'. A single word
    (an item of a word-accent / stress classification set) is its own key."""
    return "|".join(sorted(words, key=str.lower))


def group_key(group: dict) -> str:
    """An intonation trial group's key: its first answer take's file name,
    stable as long as the committed trials are."""
    return "g:" + (group["a"][0].get("f") or group["a"][0]["t"])


def dialect_mask(dialects) -> int:
    """A set of dialect names as a bitmask over DIALECTS (bit k = DIALECTS[k])."""
    return sum(1 << k for k, d in enumerate(DIALECTS) if d in dialects)


def stable_id(rec: dict) -> str:
    """Design §3: CALST's exercise_id when non-zero; (wrid, vwrid) for the
    29 cluster exercises that all carry exercise_id 0."""
    if rec["exercise_id"]:
        return f"e{rec['exercise_id']}"
    return f"c{rec['wrid']}-{rec['vwrid']}"


def _load_audio_index(audio_root: Path) -> dict[str, dict]:
    """URL filename → {path, sha256} for every take smia downloaded and that
    still exists on disk. A take whose file is missing is excluded."""
    index = {}
    manifest = audio_root / "manifest.jsonl"
    with manifest.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if rec.get("status") != "ok" or not rec.get("path") or not rec.get("sha256"):
                continue
            name = os.path.basename(rec.get("url") or rec["path"])
            full = audio_root / rec["path"]
            if not full.is_file():
                continue
            index[name] = {"path": str(full), "sha256": rec["sha256"]}
    return index


def _take(sound: dict, dialect: str, audio_index: dict, cat: Catalogue) -> dict | None:
    name = os.path.basename(sound.get("url") or "")
    hit = audio_index.get(name)
    if not hit:
        return None
    cat.audio[hit["sha256"]] = hit["path"]
    return {"d": dialect, "sex": "F" if (sound.get("sex") or "").lower().startswith("f") else "M",
            "f": name, "u": f"audio/{hit['sha256']}.mp3"}


def load_overrides(path: Path) -> dict:
    if not path.is_file():
        return {}
    doc = json.loads(path.read_text(encoding="utf-8"))
    return {k: v for k, v in doc.items() if not k.startswith("_")}


def apply_override(pairs: list[list[str]], rest: list[str], pool: set[str], ov: dict, log=None) -> tuple[list, list]:
    """The hand-kept file wins over the heuristic (design §4.4):
    `unpair` removes pairs, `pair` forces pairs (breaking whatever pair
    either word was in; the abandoned partners become unpaired)."""
    pairs = [list(p) for p in pairs]
    rest = list(rest)

    def drop_pair_of(word):
        for p in list(pairs):
            if word in p:
                pairs.remove(p)
                for w in p:
                    if w not in rest:
                        rest.append(w)

    for p in ov.get("unpair", []):
        hit = [q for q in pairs if set(q) == set(p)]
        if not hit and log:
            log(f"override unpair {p!r} matches no pair — ignored")
        for q in hit:
            pairs.remove(q)
            rest.extend(w for w in q if w not in rest)
    for p in ov.get("pair", []):
        if len(p) != 2 or not all(w in pool for w in p):
            if log:
                log(f"override pair {p!r} names a word outside the pool — ignored")
            continue
        for w in p:
            drop_pair_of(w)
        for w in p:
            if w in rest:
                rest.remove(w)
        pairs.append(list(p))
    return pairs, rest


def build(manifest_path: Path, audio_root: Path, intonation_path: Path | None,
          overrides_path: Path | None = None, words_path: Path | None = None, log=None) -> Catalogue:
    log = log or (lambda m: print(f"[ore catalogue] {m}", file=sys.stderr, flush=True))
    t0 = time.time()
    cat = Catalogue()
    audio_index = _load_audio_index(audio_root)
    overrides = load_overrides(overrides_path) if overrides_path else {}

    with open(manifest_path, encoding="utf-8") as fh:
        manifest = json.load(fh)

    records = []
    for rec in manifest.get("exercises", []):
        app = rec["appearances"][0]
        part = (app.get("part") or "").lower()
        if app.get("section") in SCOPE:
            kind = SCOPE[app["section"]]
        elif part == "sound contrasts":
            kind = "contrast"
        else:
            continue
        records.append((rec, kind))

    # Design §3: collapse the records that share a non-zero exercise_id (the
    # ø: group, listed in two lessons) — after asserting their pools agree.
    groups: "OrderedDict[str, list]" = OrderedDict()
    for rec, kind in records:
        groups.setdefault(stable_id(rec), []).append((rec, kind))

    for ore_id, recs in groups.items():
        rec, kind = recs[0]
        if len(recs) > 1:
            def pools(r):
                return [sorted(w["text"] for w in d["wordList"]) for d in r["dialects"]]
            first = pools(rec)
            for other, _k in recs[1:]:
                if pools(other) != first:
                    raise RuntimeError(f"exercise {ore_id} is listed twice with DIFFERENT pools — "
                                       "the collapse rule (design §3) no longer holds")
        apps = []
        for r, _k in recs:
            for a in r["appearances"]:
                apps.append({"L": _lesson_number(a.get("lesson_title")), "wrid": r["wrid"]})
        app = rec["appearances"][0]
        title = rec["title"]
        dialects = {d["dialect"]: d for d in rec["dialects"]}
        oslo = dialects.get("Oslo") or rec["dialects"][0]
        pool = oslo["wordList"]
        e = {
            "i": len(cat.exercises), "id": ore_id, "cid": rec["exercise_id"],
            "L": min(a["L"] for a in apps), "lv": _level_letter(app.get("lesson_level")),
            "t": title, "n": len(pool),
        }
        if len(apps) > 1:
            e["Ls"] = sorted({a["L"] for a in apps})

        if kind == "contrast":
            parts = title.split(" - ")
            a_tok = parts[0]
            rest_toks = (parts[1] if len(parts) > 1 else "").split()
            b_tok = rest_toks[0] if rest_toks else ""
            pos = rest_toks[1] if len(rest_toks) > 1 else ""
            g = norm_sound((app.get("group_title") or "").replace("Sound:", "").strip() or a_tok)
            a, b = norm_sound(a_tok), norm_sound(b_tok)
            k = "v" if (a in VOWEL_SOUNDS and (b in VOWEL_SOUNDS or b == "∅")) or g in VOWEL_SOUNDS else "c"
            e.update({"k": k, "g": g, "a": a, "b": b, "pos": pos})
        else:
            e["k"] = kind

        # takes, per dialect, for the words of the Oslo pool -------------
        texts = [w["text"] for w in pool]
        tk: dict[str, list] = {t: [] for t in texts}
        seen_u: dict[str, set] = {t: set() for t in texts}
        dn, ds = [], []
        for dname in DIALECTS:
            d = dialects.get(dname)
            if not d:
                dn.append(0)
                ds.append(0)
                continue
            dn.append(len(d["wordList"]))
            with_take = 0
            for w in d["wordList"]:
                got = False
                for s in w.get("sounds", []):
                    t = _take(s, dname, audio_index, cat)
                    if not t:
                        continue
                    got = True
                    if w["text"] in tk and t["u"] not in seen_u[w["text"]]:
                        seen_u[w["text"]].add(t["u"])
                        tk[w["text"]].append(t)
                with_take += got
            ds.append(with_take)
        e["dn"], e["ds"] = dn, ds
        if e["k"] != "in":
            cat.takes[ore_id] = tk

        # pairs ------------------------------------------------------------
        words = [{"text": w["text"], "id": w.get("wordID") or 0, "tp": w.get("tonePattern") or "",
                  "sp": w.get("stressPattern") or ""} for w in pool]
        if e["k"] in ("v", "c"):
            p, x = pair_contrast(words, e["a"], e["b"], e["k"])
        elif e["k"] == "cl":
            p, x = pair_cluster(words, title)
        elif e["k"] == "wa":
            p, x = pair_prosody(words, "tp")
        elif e["k"] == "st":
            p, x = pair_prosody(words, "sp")
        else:
            p, x = [], []
        ov = overrides.get(ore_id)
        if ov:
            p, x = apply_override(p, x, set(texts), ov, log)
        p = [sorted(q, key=str.lower) for q in p]
        p.sort(key=lambda q: (q[0].lower(), q[1].lower()))
        e["p"] = p
        if e["k"] in ("v", "c", "cl"):
            e["x"] = x
        if e["k"] in ("wa", "st"):
            e["w"] = [[w["text"], w["tp"], w["sp"]] for w in sorted(words, key=lambda w: w["text"].lower())]
        if e["k"] == "in":
            e["w"] = [[w["text"], w["sp"]] for w in sorted(words, key=lambda w: w["text"])]

        if e["k"] in ("v", "c"):
            for q in p:
                o = orient(q[0], q[1], e["a"], e["b"])
                if o:
                    cat.sound_of[(ore_id, o[0])] = e["a"]
                    cat.sound_of[(ore_id, o[1])] = e["b"]

        # Progress items (ore-progress-per-dialect): the pairs, or for a
        # word-accent / stress classification set with no pairs, each word.
        # `av` = per item, the dialects in which EVERY word of it has a local
        # take ("has recordings", design "Context"), as a bitmask.
        if e["k"] != "in":
            has = {t: {x["d"] for x in tk.get(t, [])} for t in texts}
            items = [list(q) for q in e["p"]] if (e["p"] or e["k"] not in ("wa", "st")) \
                else [[w[0]] for w in e.get("w", [])]
            e["ik"] = [pair_key(q) for q in items]
            e["av"] = [dialect_mask(set.intersection(*[has.get(w, set()) for w in q])) for q in items]

        cat.exercises.append(e)
        cat.by_id[ore_id] = e

    # intonation ---------------------------------------------------------
    mapping = {}
    if words_path and words_path.is_file():
        mapping = {k: v for k, v in json.loads(words_path.read_text(encoding="utf-8")).items() if not k.startswith("_")}
    if intonation_path and intonation_path.is_file():
        with open(intonation_path, encoding="utf-8") as fh:
            trials = _find_trials(json.load(fh))
        cat.lac = build_lac(trials, mapping, audio_index, cat, log)
        # An intonation group "has recordings" in a dialect when every take of
        # it does; every LAC take is an Oslo take (smia's crawl), so: Oslo.
        ex_in = next((x for x in cat.exercises if x["k"] == "in"), None)
        if ex_in is not None:
            ex_in["ik"] = [group_key(g) for g in cat.lac]
            ex_in["av"] = [dialect_mask({"Oslo"}) if all(x.get("take") for x in g["a"] + g["q"]) else 0
                           for g in cat.lac]
    else:
        log(f"no intonation trials at {intonation_path} — the intonation exercise has no Focus material")

    seg = [e for e in cat.exercises if e["k"] in ("v", "c")]
    words_total = sum(e["n"] for e in seg)
    paired = sum(2 * len(e["p"]) for e in seg)
    cat.stats = {
        "exercises": len(cat.exercises),
        "records": len(records),
        "kinds": dict(Counter(e["k"] for e in cat.exercises)),
        "contrast_words": words_total, "contrast_paired": paired,
        "takes": len(cat.audio), "trials": sum(len(g["q"]) for g in cat.lac),
        "seconds": round(time.time() - t0, 1),
    }
    log(f"built: {cat.stats}")
    return cat


def build_lac(trials: list[dict], mapping: dict, audio_index: dict, cat: Catalogue, log) -> list[dict]:
    """Design §5: group trials that share the same three answer takes. Each
    group keeps CALST's data verbatim — sentence mixes, a statement as a
    "question", non-diagonal correct marks."""
    groups: "OrderedDict[tuple, dict]" = OrderedDict()
    seen_numbers = set()
    for tr in sorted(trials, key=lambda t: t.get("trialNumber") or 0):
        n = tr.get("trialNumber")
        if n in seen_numbers:
            continue
        seen_numbers.add(n)
        wl = tr.get("wordList") or []
        qs = [w for w in wl if (w.get("stressPattern") or "") == "Questions"]
        ans = [w for w in wl if (w.get("stressPattern") or "") == "Answers"]
        if not qs or len(ans) < 2:
            continue
        q = qs[0]
        a_takes = []
        for w in ans:
            s = (w.get("sounds") or [{}])[0]
            a_takes.append((w, _take(s, "Oslo", audio_index, cat), os.path.basename(s.get("url") or "")))
        key = tuple(x[2] for x in a_takes)
        c = next((k for k, (w, _t, _f) in enumerate(a_takes) if (w.get("soundPosition") or "") == "CAnswer"), -1)
        g = groups.get(key)
        if g is None:
            g = {"a": [], "q": []}
            for w, take, fname in a_takes:
                img = _image_name(w.get("image") or "")
                sw = stressed_word(w["text"], img, mapping)
                if not sw:
                    log(f"no stressed word for image {img!r} in {w['text']!r} — add it to intonation_words.json")
                g["a"].append({"t": w["text"], "w": sw, "img": img, "f": fname, "take": take})
            groups[key] = g
        qs0 = (q.get("sounds") or [{}])[0]
        g["q"].append({"t": q["text"], "c": c, "n": n, "f": os.path.basename(qs0.get("url") or ""),
                       "take": _take(qs0, "Oslo", audio_index, cat)})
    return list(groups.values())


# ---------------------------------------------------------------------------
# Background loading behind readiness (D157)
# ---------------------------------------------------------------------------

class Loader:
    def __init__(self, build_fn):
        self._build = build_fn
        self._done = threading.Event()
        self.catalogue: Catalogue | None = None
        self.error: BaseException | None = None

    def start(self):
        threading.Thread(target=self._run, name="ore-catalogue", daemon=True).start()

    def _run(self):
        try:
            self.catalogue = self._build()
        except BaseException as err:  # noqa: BLE001 — reported by readiness
            self.error = err
            print(f"[ore catalogue] FAILED: {err!r}", file=sys.stderr, flush=True)
        finally:
            self._done.set()

    def ready(self) -> bool:
        return self.catalogue is not None

    def wait(self, timeout=None) -> bool:
        self._done.wait(timeout)
        return self.ready()


def default_paths() -> dict:
    providers = Path(os.environ.get("ORE_PROVIDERS_DIR", str(HERE.parent / "smia" / "providers")))
    return {
        "manifest_path": providers / "calst" / "calst_manifest.json",
        "intonation_path": providers / "calst" / "calst_intonation.json",
        "audio_root": Path(os.environ.get("ORE_AUDIO_DIR", str(providers / "pygmalion" / "audio"))),
        "overrides_path": HERE / "pairs_override.json",
        "words_path": HERE / "intonation_words.json",
    }


def build_default(log=None) -> Catalogue:
    return build(log=log, **default_paths())
