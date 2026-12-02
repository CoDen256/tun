"""
mastery.py — progress per dialect (ore-progress-per-dialect).

A CELL is (exercise, item key, mode, dialect). Its value is its BEST streak:
the longest run of correct answers (capped at 3) made after the item's latest
active reset. A miss never lowers it. It is DONE when that best run is 3. Everything is computed from `ore_answers` (and
`ore_pair_resets`) on request, like every other progress view (design §1):
no counters are stored.

Items are the catalogue's progress items (`e["ik"]`, `e["av"]`): a pair
("a|b"), a single word of a word-accent / stress classification set, or an
intonation trial group ("g:<file>"). `av` says in which dialects the item
has recordings; a dialect without them is N/A — never counted, never 0.

Roll-up (spec "Progress rolls up from cells to pairs, sounds and types"):
every level is an exact fraction of best-streak credit, rounded ONCE, half up (JavaScript's
Math.round) — the UI computes the same fractions and rounds the same way —
and 100% only when everything underneath is done (else at most 99):
  pair %      = mean over counted modes of best streak / 3
  exercise %  = mean pair fraction over the items recorded in that dialect
  sound %     = mean pair fraction over every pair the sound occurs in
  type %      = mean pair fraction over every recorded pair of that type
  dialect %   = mean type fraction
  All         = mean of the per-dialect fractions over the recorded dialects
"""

from __future__ import annotations

import math
import random
from collections import defaultdict

from catalogue import DIALECTS, group_key, pair_key

MODE_ORDER = ["axb", "identify", "write", "tone"]
"""Match before Identify, everywhere (spec "Match comes before Identify")."""

KINDS = ["v", "c", "cl", "wa", "st", "in"]
DONE_RUN = 3
HISTORY = 8          # recent answers kept per cell for the pair detail


def counted_modes(kind: str) -> list[str]:
    if kind == "in":
        return ["focus", "focusq"]
    if kind in ("wa", "st"):
        return ["axb", "identify", "write", "tone"]
    return ["axb", "identify", "write"]


def available(e: dict, i: int) -> list[str]:
    mask = e.get("av", [])[i] if i < len(e.get("av", [])) else 0
    return [d for k, d in enumerate(DIALECTS) if mask & (1 << k)]


# ---------------------------------------------------------------------------
# Which item an answer row belongs to
# ---------------------------------------------------------------------------

class ItemIndex:
    """Maps answer rows to (exercise id, item key). Built once per request."""

    def __init__(self, catalogue):
        self.cat = catalogue
        self.keys = {e["id"]: set(e.get("ik", [])) for e in catalogue.exercises}
        # intonation: a question text → the groups it occurs in; an answer
        # take (sentence|stressed word) → its group
        self.q_groups: dict[str, list[str]] = defaultdict(list)
        self.a_group: dict[str, str] = {}
        for g in catalogue.lac:
            gk = group_key(g)
            for q in g["q"]:
                if gk not in self.q_groups[q["t"]]:
                    self.q_groups[q["t"]].append(gk)
            for a in g["a"]:
                self.a_group[f"{a['t']}|{a['w']}"] = gk

    def item_of(self, row: dict) -> str | None:
        e = self.cat.by_id.get(row.get("exercise_id"))
        if e is None:
            return None
        keys = self.keys.get(e["id"], set())
        if e["k"] == "in":
            # Rows written before this change carry pair [question] or null;
            # either way the exercise and the target name the group.
            if row.get("mode") == "focusq" and isinstance(row.get("played_word"), str):
                gk = self.a_group.get(row["played_word"])
                if gk:
                    return gk
            groups = self.q_groups.get(row.get("target") if isinstance(row.get("target"), str) else "", [])
            return groups[0] if groups else None
        pair = row.get("pair")
        if isinstance(pair, list) and len(pair) == 2 and all(isinstance(w, str) for w in pair):
            k = pair_key(pair)
            if k in keys:
                return k
        target = row.get("target")
        if isinstance(target, str) and target in keys:   # classification sets: the word
            return target
        return None


# ---------------------------------------------------------------------------
# Cells
# ---------------------------------------------------------------------------

def active_resets(resets: list[dict]) -> dict[tuple[str, str], object]:
    """(exercise id, item key) → the time of its latest reset not undone."""
    out: dict[tuple[str, str], object] = {}
    for r in resets:
        if r.get("undone_at") is not None:
            continue
        k = (r["exercise_id"], r["pair_key"])
        if k not in out or r["at"] > out[k]:
            out[k] = r["at"]
    return out


def cells(rows: list[dict], resets: list[dict], catalogue) -> dict[tuple, list[bool]]:
    """(exercise id, item key, mode, dialect) → correct flags, oldest first,
    of the answers after the item's active reset. Record & compare and any
    mode the exercise's kind does not count are left out."""
    idx = ItemIndex(catalogue)
    cut = active_resets(resets)
    out: dict[tuple, list[bool]] = defaultdict(list)
    for r in sorted(rows, key=lambda r: r["at"]):
        e = catalogue.by_id.get(r.get("exercise_id"))
        if e is None or r.get("mode") not in counted_modes(e["k"]):
            continue
        d = r.get("played_dialect")
        if d not in DIALECTS:
            continue
        key = idx.item_of(r)
        if key is None:
            continue
        c = cut.get((e["id"], key))
        if c is not None and r["at"] <= c:
            continue
        out[(e["id"], key, r["mode"], d)].append(bool(r["correct"]))
    return out


def streak(flags: list[bool]) -> int:
    """Best streak: the longest run of correct flags, capped at DONE_RUN."""
    best = n = 0
    for f in flags:
        n = n + 1 if f else 0
        best = max(best, n)
    return min(DONE_RUN, best)


def _run(flags: list[bool]) -> int:
    """The current trailing run of correct flags (uncapped)."""
    n = 0
    for f in reversed(flags):
        if not f:
            break
        n += 1
    return n


def is_done(flags: list[bool]) -> bool:
    return streak(flags) >= DONE_RUN


# ---------------------------------------------------------------------------
# Roll-up
# ---------------------------------------------------------------------------

def round_half_up(x: float) -> int:
    """JavaScript's Math.round (half up), not Python's round (half to even):
    the UI rounds with Math.round, so the server must agree to the unit."""
    return math.floor(x + 0.5)


def pct(frac):
    """A fraction of done (exact, 0..1) as the % shown, rounded ONCE.
    100 only when everything underneath is done; otherwise at most 99, so a
    rounding can never show a false 100% (fix round of ore-progress-per-dialect)."""
    if frac is None:
        return None
    if frac >= 1 - 1e-9:
        return 100
    return min(99, round_half_up(frac * 100))


def fmean(values):
    """Exact mean of the fractions that exist; None (N/A) when none do."""
    xs = [v for v in values if v is not None]
    return sum(xs) / len(xs) if xs else None


def mean(values):
    """Kept for callers that average shown %: the mean, rounded half up."""
    xs = [v for v in values if v is not None]
    return round_half_up(sum(xs) / len(xs)) if xs else None


class Rollup:
    """Every level is an EXACT fraction of best-streak credit, rounded once by `pct`.

      pair     = mean of best streak / 3 over counted modes
      exercise = mean pair fraction over its recorded pairs
      type     = mean pair fraction over ALL recorded pairs of that type
                 (not the mean of exercise %, which let a 5-pair set weigh as
                 much as a 238-word one)
      sound    = mean pair fraction over the pairs it occurs in
      dialect  = mean of its type fractions
      All      = mean over the recorded dialects

    Pairs count per exercise: identical words in two exercises are two
    pairs, because cells are per exercise. Each `x` method returns the
    fraction; the plain method returns the %.
    """

    def __init__(self, catalogue, cellmap):
        self.cat = catalogue
        self.c = cellmap
        self._memo: dict = {}

    def _m(self, key, fn):
        if key not in self._memo:
            self._memo[key] = fn()
        return self._memo[key]

    def pair_x(self, e: dict, i: int, d: str):
        def f():
            if d not in available(e, i):
                return None
            ms = counted_modes(e["k"])
            key = e["ik"][i]
            got = sum(streak(self.c.get((e["id"], key, m, d), [])) for m in ms)
            return got / (DONE_RUN * len(ms))
        return self._m(("p", e["id"], i, d), f)

    def _items(self, e):
        return range(len(e.get("ik", [])))

    def exercise_x(self, e, d):
        return self._m(("e", e["id"], d), lambda: fmean(self.pair_x(e, i, d) for i in self._items(e)))

    def contrasts_of(self, s):
        return [e for e in self.cat.exercises if e.get("a") == s or e.get("b") == s or e.get("g") == s]

    def sound_x(self, s, d):
        return self._m(("s", s, d), lambda: fmean(self.pair_x(e, i, d) for e in self.contrasts_of(s)
                                                   for i in self._items(e)))

    def kind_x(self, k, d):
        return self._m(("k", k, d), lambda: fmean(self.pair_x(e, i, d) for e in self.cat.exercises
                                                   if e["k"] == k for i in self._items(e)))

    def dialect_x(self, d):
        return self._m(("d", d), lambda: fmean(self.kind_x(k, d) for k in KINDS))

    # shown % (rounded once) ------------------------------------------------
    def pair(self, e, i, d):
        return pct(self.pair_x(e, i, d))

    def pair_all(self, e, i):
        return pct(fmean(self.pair_x(e, i, d) for d in DIALECTS))

    def exercise(self, e, d):
        return pct(self.exercise_x(e, d))

    def exercise_all(self, e):
        return pct(fmean(self.exercise_x(e, d) for d in DIALECTS))

    def sound(self, s, d):
        return pct(self.sound_x(s, d))

    def sound_all(self, s):
        return pct(fmean(self.sound_x(s, d) for d in DIALECTS))

    def kind(self, k, d):
        return pct(self.kind_x(k, d))

    def kind_all(self, k):
        return pct(fmean(self.kind_x(k, d) for d in DIALECTS))

    def dialect(self, d):
        return pct(self.dialect_x(d))

    def all(self):
        return pct(fmean(self.dialect_x(d) for d in DIALECTS))


def sounds_of(catalogue) -> list[str]:
    out = []
    for e in catalogue.exercises:
        for s in (e.get("g"), e.get("a"), e.get("b")):
            if s and s not in out:
                out.append(s)
    return out


def rollup_payload(catalogue, cellmap, dialect: str) -> dict:
    """GET /api/v1/mastery/rollup?dialect=<name>|all"""
    R = Rollup(catalogue, cellmap)
    if dialect == "all":
        ex = {e["id"]: R.exercise_all(e) for e in catalogue.exercises}
        snd = {s: R.sound_all(s) for s in sounds_of(catalogue)}
        types = {k: R.kind_all(k) for k in KINDS}
        overall = R.all()
    else:
        ex = {e["id"]: R.exercise(e, dialect) for e in catalogue.exercises}
        snd = {s: R.sound(s, dialect) for s in sounds_of(catalogue)}
        types = {k: R.kind(k, dialect) for k in KINDS}
        overall = R.dialect(dialect)
    return {"dialect": dialect, "pct": overall, "dialects": {d: R.dialect(d) for d in DIALECTS},
            "all": R.all(), "types": types, "exercises": ex, "sounds": snd}


def exercise_payload(catalogue, cellmap, e: dict) -> dict:
    """GET /api/v1/mastery/exercise/<id>: the cell map of one exercise."""
    R = Rollup(catalogue, cellmap)
    items = []
    for i, key in enumerate(e.get("ik", [])):
        av = available(e, i)
        modes = {}
        for m in counted_modes(e["k"]):
            modes[m] = {}
            for d in av:
                f = cellmap.get((e["id"], key, m, d), [])
                modes[m][d] = {"streak": streak(f), "done": is_done(f), "last": f[-HISTORY:]}
        items.append({"key": key, "recorded": av, "pct": {d: R.pair(e, i, d) for d in DIALECTS},
                      "all": R.pair_all(e, i), "cells": modes})
    return {"id": e["id"], "modes": counted_modes(e["k"]), "items": items}


def cells_payload(cellmap) -> dict:
    """GET /api/v1/mastery: every non-empty cell, sparse —
    {ex: {key: {mode: {dialect: {"s": best streak, "r": current run, "h": [last flags]}}}}};
    the UI rolls up from it. `s` is sent (not derived from `h`) because the
    best streak may lie further back than the kept history."""
    out: dict = {}
    for (ex, key, m, d), f in cellmap.items():
        if f:
            out.setdefault(ex, {}).setdefault(key, {}).setdefault(m, {})[d] = {
                "s": streak(f), "r": _run(f), "h": [1 if x else 0 for x in f[-HISTORY:]]}
    return out


# ---------------------------------------------------------------------------
# Mixed rounds (design §5)
# ---------------------------------------------------------------------------

def _pattern_class(e: dict, w: list) -> object:
    """A classification-set word's class: tone 1 / 2 (0 = no pattern) for
    word accent, the stress pattern for stress — the UI's `cls`."""
    if e["k"] == "wa":
        return (1 if w[1].startswith(("L", "m L")) else 2) if w[1] else 0   # the UI's isT1
    return w[2]


def partner_dialects(e: dict, i: int) -> set[str] | None:
    """For a single-word item of a classification set: the dialects in which
    some word of ANOTHER pattern is recorded, so a drill can pair it with
    something to tell apart. None for a real pair (no constraint)."""
    keys = e.get("ik", [])
    if "|" in keys[i] or e["k"] not in ("wa", "st"):
        return None
    words = e.get("w") or []
    me = next((w for w in words if w[0] == keys[i]), None)
    if me is None:
        return set()
    out: set[str] = set()
    for j, w in enumerate(words):
        if w[0] != me[0] and _pattern_class(e, w) != _pattern_class(e, me) and w[0] in keys:
            out.update(available(e, keys.index(w[0])))
    return out


def unfinished(catalogue, cellmap, e: dict, mode: str, level: int = DONE_RUN,
               dialect: str | None = None) -> list[tuple[int, str]]:
    """(item index, dialect) cells of `mode` that have recordings and whose
    best streak is below `level` (default: not done); only `dialect` if given. A classification-set word counts only in dialects where a word of
    another pattern is recorded too — never a same-word "pair"."""
    out = []
    for i, key in enumerate(e.get("ik", [])):
        partners = partner_dialects(e, i)
        for d in available(e, i):
            if dialect is not None and d != dialect:
                continue
            if partners is not None and d not in partners:
                continue
            if streak(cellmap.get((e["id"], key, mode, d), [])) < level:
                out.append((i, d))
    return out


def lesson_round(catalogue, cellmap, e: dict, mode: str, length: int, level: int, dialect: str,
                 rng: random.Random | None = None) -> dict:
    """A single-dialect path lesson (ore-learning-path §5): `length` items from
    the pairs still below `level` in `dialect`, furthest behind first, cycling
    through them again if the round is longer than the lagging set. Same item
    shape as a mixed round."""
    rng = rng or random.Random()
    cand = unfinished(catalogue, cellmap, e, mode, level, dialect)
    rng.shuffle(cand)
    cand.sort(key=lambda c: streak(cellmap.get((e["id"], e["ik"][c[0]], mode, c[1]), [])))
    items = [cand[k % len(cand)] for k in range(length)] if cand else []
    return {"size": len(items), "left": len(cand),
            "items": [{"i": i, "key": e["ik"][i], "d": d} for i, d in items]}


def mixed_round(catalogue, cellmap, e: dict, mode: str, length: int, rng: random.Random | None = None,
                level: int = DONE_RUN) -> dict:
    """Up to 3 × `length` unfinished cells, spread over every item first and
    over dialects within an item, then ordered so that neither the dialect
    nor the item repeats back to back where that can be avoided."""
    rng = rng or random.Random()
    cand = unfinished(catalogue, cellmap, e, mode, level)
    size = min(3 * length, len(cand))
    by_item: dict[int, list[str]] = defaultdict(list)
    for i, d in cand:
        by_item[i].append(d)
    items = list(by_item)
    rng.shuffle(items)
    for i in items:
        rng.shuffle(by_item[i])
    # round-robin over items: every item before any item twice; within an
    # item, its dialects in shuffled order, so dialects vary per item
    picked: list[tuple[int, str]] = []
    depth = 0
    while len(picked) < size:
        progressed = False
        for i in items:
            if depth < len(by_item[i]) and len(picked) < size:
                picked.append((i, by_item[i][depth]))
                progressed = True
        if not progressed:
            break
        depth += 1
    # order: avoid the same dialect or item twice in a row where possible
    rng.shuffle(picked)
    ordered: list[tuple[int, str]] = []
    pool = picked[:]
    while pool:
        last = ordered[-1] if ordered else None
        j = next((k for k, c in enumerate(pool) if not last or (c[1] != last[1] and c[0] != last[0])),
                 next((k for k, c in enumerate(pool) if not last or c[1] != last[1]), 0))
        ordered.append(pool.pop(j))
    return {"size": size, "left": len(cand),
            "items": [{"i": i, "key": e["ik"][i], "d": d} for i, d in ordered]}
