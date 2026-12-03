"""
path.py — the learning path (ore-learning-path).

A pure function of the catalogue, the cell map and the set of recorded
(exercise, dialect) pairs. Nothing is stored.

  STEP   = (exercise, mode, level 1..3), or (exercise, "record") last.
  ORDER  = one fixed order per dialect ("all" has its own), a function of the
           catalogue only (design §1, §3, §4):
           exercises of a type keep catalogue order; the j-th exercise of every
           type forms BLOCK j; a block is emitted stage-major (stage 1 for each
           exercise in type rotation, then stage 2, …), so a follow-up step
           returns a whole block-width later. A stage is (level, mode): levels
           1, 2, 3, and within a level the counted modes Match first.
  SHOWN  = the first LIMIT steps of ORDER that are not done. Because ORDER
           never depends on progress, doing step 1 removes it and leaves
           steps 2.. as they were; only out-of-order work removes steps from
           the middle.

A step is DONE when every recorded item of the exercise has a best streak ≥
its level in that mode (in "all": in every recorded dialect). The record step
is done when a record round exists, and is only offered once the exercise is
3/3 in every counted mode ("after it is 3/3", spec).
"""

from __future__ import annotations

from catalogue import DIALECTS
from mastery import DONE_RUN, MODE_ORDER, _pattern_class, available, counted_modes, streak

LIMIT = 10
TYPE_ROTATION = ["v", "c", "wa", "st", "cl"]
"""Intonation ("in", the LAC question→answer focus trials, e.g. "Går Jens i
skogen?") is deliberately NOT on the path (operator, 2026-12-03); it stays
playable from its own exercise page."""


def _ordered_modes(kind: str) -> list[str]:
    ms = counted_modes(kind)
    return [m for m in MODE_ORDER if m in ms] + [m for m in ms if m not in MODE_ORDER]


_CACHE: dict = {}
"""Everything that depends on the catalogue only is computed once per catalogue
(the catalogue is rebuilt only at boot). Keyed by identity; the value keeps the
catalogue alive so an id is never reused."""


def _memo(owner, key, fn):
    slot = _CACHE.setdefault(id(owner), (owner, {}))
    if slot[0] is not owner:
        slot = _CACHE[id(owner)] = (owner, {})
    if key not in slot[1]:
        slot[1][key] = fn()
    return slot[1][key]


def _partners(e: dict) -> dict[int, set[str]]:
    """Classification-set word index → the dialects in which a word of ANOTHER
    pattern is recorded (the same rule as mastery.partner_dialects, computed
    for the whole set in one pass instead of one scan per word)."""
    keys = e.get("ik", [])
    pos = {k: i for i, k in enumerate(keys)}
    words = {w[0]: w for w in (e.get("w") or []) if w[0] in pos}
    by_class: dict = {}
    for k, w in words.items():
        by_class.setdefault(_pattern_class(e, w), set()).update(available(e, pos[k]))
    out: dict[int, set[str]] = {}
    for i, k in enumerate(keys):
        if "|" in k:
            continue
        me = words.get(k)
        out[i] = set() if me is None else set().union(*(ds for c, ds in by_class.items() if c != _pattern_class(e, me)))
    return out


def item_cells(e: dict, dialects: list[str], owner=None) -> dict[int, list[str]]:
    """item index → the dialects (of `dialects`) it is practised in; items
    without any are left out. Classification-set words need a partner of
    another pattern in the dialect, as in mixed rounds."""
    partners = _partners(e) if e["k"] in ("wa", "st") else {}
    out: dict[int, list[str]] = {}
    for i in range(len(e.get("ik", []))):
        ps = partners.get(i)
        ds = [d for d in available(e, i) if d in dialects and (ps is None or d in ps)]
        if ds:
            out[i] = ds
    return out


def stages(e: dict) -> list[tuple]:
    """The exercise's steps in order: (mode, level) × 3 levels, then record."""
    out: list[tuple] = [(m, t) for t in range(1, DONE_RUN + 1) for m in _ordered_modes(e["k"])]
    if e["k"] != "in":                       # intonation has no Record & compare
        out.append(("record", None))
    return out


def canonical(catalogue, dialects: list[str]) -> list[tuple[dict, tuple]]:
    """The fixed order of (exercise, stage) for these dialects (cached)."""
    return _memo(catalogue, ("canon", tuple(dialects)), lambda: _canonical(catalogue, dialects))


def _canonical(catalogue, dialects: list[str]) -> list[tuple[dict, tuple]]:
    by_type: dict[str, list[dict]] = {k: [] for k in TYPE_ROTATION}
    for e in catalogue.exercises:
        if e["k"] in by_type and item_cells(e, dialects):
            by_type[e["k"]].append(e)
    out: list[tuple[dict, tuple]] = []
    j = 0
    while any(j < len(v) for v in by_type.values()):
        block = [by_type[k][j] for k in TYPE_ROTATION if j < len(by_type[k])]
        for s in range(max(len(stages(e)) for e in block)):
            for e in block:
                st = stages(e)
                if s < len(st):
                    out.append((e, st[s]))
        j += 1
    return out


def progress_of(cellmap, e: dict, mode: str, level: int, cells: dict[int, list[str]]) -> tuple[int, int]:
    """(items at `level`, items) — an item is at the level when every one of
    its dialect cells is."""
    done = sum(1 for i, ds in cells.items()
               if all(streak(cellmap.get((e["id"], e["ik"][i], mode, d), [])) >= level for d in ds))
    return done, len(cells)


def path_payload(catalogue, cellmap, dialect: str, recorded: set | None = None, limit: int = LIMIT) -> dict:
    """GET /api/v1/path?dialect=<name>|all"""
    recorded = recorded or set()
    dialects = list(DIALECTS) if dialect == "all" else [dialect]
    cache = _memo(catalogue, ("cells", tuple(dialects)), dict)
    steps, remaining = [], 0
    for e, (mode, level) in canonical(catalogue, dialects):
        cells = cache.setdefault(e["id"], item_cells(e, dialects))
        if mode == "record":
            if any((e["id"], d) in recorded for d in dialects):
                continue
            if any(progress_of(cellmap, e, m, DONE_RUN, cells)[0] < len(cells) for m in counted_modes(e["k"])):
                continue                     # not offered before every counted mode is 3/3
            done, total = 0, len(cells)
        else:
            done, total = progress_of(cellmap, e, mode, level, cells)
            if done >= total:
                continue
        remaining += 1
        if len(steps) < limit:
            steps.append({"ex": e["id"], "mode": mode, "level": level, "pairsDone": done, "pairsTotal": total,
                          "mixed": dialect == "all"})
    return {"dialect": dialect, "steps": steps, "remaining": remaining}
