"""
mastery.py — progress per dialect (ore-progress-per-dialect).

A CELL is (exercise, item key, mode, dialect). It is DONE when the last 3
answers in it, made after the item's latest active reset, are all correct;
a miss resets the streak. Everything is computed from `ore_answers` (and
`ore_pair_resets`) on request, like every other progress view (design §1):
no counters are stored.

Items are the catalogue's progress items (`e["ik"]`, `e["av"]`): a pair
("a|b"), a single word of a word-accent / stress classification set, or an
intonation trial group ("g:<file>"). `av` says in which dialects the item
has recordings; a dialect without them is N/A — never counted, never 0.

Roll-up (spec "Progress rolls up from cells to pairs, sounds and types"),
rounded at each level exactly as the UI does it:
  pair %      = done counted modes / counted modes
  exercise %  = mean pair % over the items recorded in that dialect
  sound %     = mean pair % over every pair the sound occurs in
  type %      = mean exercise % over the type's exercises
  dialect %   = mean type %
  All         = mean of the per-dialect % over the recorded dialects
"""

from __future__ import annotations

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
    n = 0
    for f in reversed(flags):
        if not f:
            break
        n += 1
    return min(DONE_RUN, n)


def is_done(flags: list[bool]) -> bool:
    return len(flags) >= DONE_RUN and all(flags[-DONE_RUN:])


# ---------------------------------------------------------------------------
# Roll-up
# ---------------------------------------------------------------------------

def mean(values):
    xs = [v for v in values if v is not None]
    return round(sum(xs) / len(xs)) if xs else None


class Rollup:
    def __init__(self, catalogue, cellmap):
        self.cat = catalogue
        self.c = cellmap
        self._memo: dict = {}

    def _m(self, key, fn):
        if key not in self._memo:
            self._memo[key] = fn()
        return self._memo[key]

    def pair(self, e: dict, i: int, d: str):
        def f():
            if d not in available(e, i):
                return None
            ms = counted_modes(e["k"])
            key = e["ik"][i]
            done = sum(1 for m in ms if is_done(self.c.get((e["id"], key, m, d), [])))
            return round(done / len(ms) * 100)
        return self._m(("p", e["id"], i, d), f)

    def pair_all(self, e, i):
        return self._m(("pa", e["id"], i), lambda: mean(self.pair(e, i, d) for d in DIALECTS))

    def exercise(self, e, d):
        return self._m(("e", e["id"], d), lambda: mean(self.pair(e, i, d) for i in range(len(e.get("ik", [])))))

    def exercise_all(self, e):
        return self._m(("ea", e["id"]), lambda: mean(self.exercise(e, d) for d in DIALECTS))

    def contrasts_of(self, s):
        return [e for e in self.cat.exercises if e.get("a") == s or e.get("b") == s or e.get("g") == s]

    def sound(self, s, d):
        return self._m(("s", s, d), lambda: mean(self.pair(e, i, d) for e in self.contrasts_of(s)
                                                  for i in range(len(e.get("ik", [])))))

    def sound_all(self, s):
        return self._m(("sa", s), lambda: mean(self.sound(s, d) for d in DIALECTS))

    def kind(self, k, d):
        return self._m(("k", k, d), lambda: mean(self.exercise(e, d) for e in self.cat.exercises if e["k"] == k))

    def kind_all(self, k):
        return self._m(("ka", k), lambda: mean(self.kind(k, d) for d in DIALECTS))

    def dialect(self, d):
        return self._m(("d", d), lambda: mean(self.kind(k, d) for k in KINDS))

    def all(self):
        return self._m(("all",), lambda: mean(self.dialect(d) for d in DIALECTS))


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
    {ex: {key: {mode: {dialect: [last flags]}}}}; the UI rolls up from it."""
    out: dict = {}
    for (ex, key, m, d), f in cellmap.items():
        if f:
            out.setdefault(ex, {}).setdefault(key, {}).setdefault(m, {})[d] = [1 if x else 0 for x in f[-HISTORY:]]
    return out


# ---------------------------------------------------------------------------
# Mixed rounds (design §5)
# ---------------------------------------------------------------------------

def unfinished(catalogue, cellmap, e: dict, mode: str) -> list[tuple[int, str]]:
    """(item index, dialect) cells of `mode` that have recordings and are not done."""
    out = []
    for i, key in enumerate(e.get("ik", [])):
        for d in available(e, i):
            if not is_done(cellmap.get((e["id"], key, mode, d), [])):
                out.append((i, d))
    return out


def mixed_round(catalogue, cellmap, e: dict, mode: str, length: int, rng: random.Random | None = None) -> dict:
    """Up to 3 × `length` unfinished cells, spread over every item first and
    over dialects within an item, then ordered so that neither the dialect
    nor the item repeats back to back where that can be avoided."""
    rng = rng or random.Random()
    cand = unfinished(catalogue, cellmap, e, mode)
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
