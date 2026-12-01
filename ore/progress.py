"""
progress.py — every view of Øre's results, computed from `ore_answers` on
request (ore-progress spec; design §7: no denormalised counters until one is
measured slow). Pure functions over plain row dicts, so they are unit-tested
without a database.

A row is a dict with the Answer columns (see db/models.py), `at` an aware
datetime.
"""

from __future__ import annotations

from collections import Counter, OrderedDict, defaultdict
from datetime import datetime, timedelta, timezone

ACC_WINDOW = 40
"""An exercise's accuracy is over its most recent answers, so practice moves
the number; the whole history would freeze it after a few hundred items."""

TREND_ROUNDS = 12        # the detail page's sparkline ("last 12 rounds")
WEAK_MIN_ANSWERS = 3     # a pair needs this many answers to be called weak
WEAK_LIMIT = 12
CONFUSION_GRID = ('iː', 'ɪ', 'yː', 'ʏ', 'ʉː', 'ʉ', 'øː', 'œ')
"""The Progress confusion grid's rows and columns: the mockup's set."""
LISTENING = {"identify", "axb", "write", "tone", "focus", "focusq"}
"""Modes with a right answer. Record & compare is self-graded and counted
separately, as the Pronunciation line."""

VOWEL_ORDER = ['iː', 'ɪ', 'yː', 'ʏ', 'ʉː', 'ʉ', 'uː', 'ʊ', 'eː', 'e̞', 'øː', 'œ', 'ə', 'oː', 'ɒ̝',
               'æː', 'æ', 'ɑː', 'ɑ', 'æi', 'æʉ', 'øy', 'ɑi', 'ɔy']


def _pct(ok: int, n: int) -> int | None:
    return round(100 * ok / n) if n else None


def rounds_of(rows: list[dict]) -> "OrderedDict[str, list[dict]]":
    out: "OrderedDict[str, list[dict]]" = OrderedDict()
    for r in sorted(rows, key=lambda r: (r["at"], r["item"])):
        out.setdefault(r["round_id"], []).append(r)
    return out


def exercise_stats(rows: list[dict]) -> dict:
    """{exercise id: {acc, tries, trend, best: {mode: n/10}}}"""
    by_ex: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        if r["mode"] in LISTENING:
            by_ex[r["exercise_id"]].append(r)
    out = {}
    for ex, rs in by_ex.items():
        rs.sort(key=lambda r: r["at"])
        recent = rs[-ACC_WINDOW:]
        rounds = rounds_of(rs)
        trend = [_pct(sum(r["correct"] for r in g), len(g)) for g in rounds.values()][-TREND_ROUNDS:]
        best: dict[str, int] = {}
        for g in rounds.values():
            m = g[0]["mode"]
            score = round(10 * sum(r["correct"] for r in g) / max(1, g[0]["round_len"], len(g)))
            best[m] = max(best.get(m, 0), score)
        out[ex] = {"acc": _pct(sum(r["correct"] for r in recent), len(recent)), "tries": len(rs),
                   "trend": trend, "best": best}
    return out


def _pair(r: dict) -> tuple[str, str] | None:
    """The row's pair if it is two strings, else None — a malformed row is
    skipped, never allowed to fail a progress view."""
    p = r.get("pair")
    if isinstance(p, list) and len(p) == 2 and all(isinstance(w, str) for w in p):
        return tuple(sorted(p, key=str.lower))
    return None


def weak_pairs(rows: list[dict], kind_of) -> list[dict]:
    """Pairs ranked by miss rate (spec "Weak contrasts"): each with its last
    ten results and what its missed word is usually heard as."""
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        if r["mode"] not in ("identify", "axb", "write", "tone"):
            continue
        pair = _pair(r)
        if pair is None or not isinstance(r.get("target"), str):
            continue
        groups[(r["exercise_id"], pair)].append(r)
    out = []
    for (ex, pair), rs in groups.items():
        if len(rs) < WEAK_MIN_ANSWERS:
            continue
        rs.sort(key=lambda r: r["at"])
        misses = [r for r in rs if not r["correct"]]
        if not misses:
            continue
        missed_word = Counter(r["target"] for r in misses).most_common(1)[0][0]
        heard = Counter((r["choice"] if isinstance(r.get("choice"), str) else "") for r in misses if r["target"] == missed_word).most_common(1)[0][0]
        other = pair[1] if pair[0] == missed_word else pair[0]
        out.append({"ex": ex, "a": missed_word, "b": other, "miss": _pct(len(misses), len(rs)),
                    "n": len(rs), "heard": heard or other, "last": [bool(r["correct"]) for r in rs[-10:]],
                    "kind": kind_of(ex)})
    out.sort(key=lambda w: (-w["miss"], -w["n"]))
    return out[:WEAK_LIMIT]


def pair_miss(rows: list[dict]) -> dict:
    """{exercise id: {"a|b": miss %}} for every answered pair — the thin bar
    under a pair on the exercise page."""
    tally: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for r in rows:
        if r["mode"] not in ("identify", "axb", "write", "tone"):
            continue
        pair = _pair(r)
        if pair is None:
            continue
        t = tally[r["exercise_id"]]["|".join(pair)]
        t[0] += 0 if r["correct"] else 1
        t[1] += 1
    return {ex: {k: round(100 * m / n) for k, (m, n) in d.items() if m} for ex, d in tally.items()}


def confusion(rows: list[dict], sound_of) -> dict:
    """Played sound → chosen sound, as % of the played sound's answers, for
    the vowel contrasts whose words the spelling orients (catalogue.orient)."""
    counts: dict[str, Counter] = defaultdict(Counter)
    for r in rows:
        if r["mode"] not in ("identify", "axb", "write"):
            continue
        if not isinstance(r.get("target"), str):
            continue
        ps = sound_of(r["exercise_id"], r["target"])
        cs = sound_of(r["exercise_id"], r["choice"] if isinstance(r.get("choice"), str) else "")
        if not ps or ps not in VOWEL_ORDER:
            continue
        counts[ps][cs if (cs and cs in VOWEL_ORDER) else ps] += 1
    # The grid is the mockup's FIXED set of sounds (CONFUSION_GRID), always the
    # same size; a cell nobody has answered stays empty. (It used to shrink to
    # the practised sounds, which blew the cells up.)
    cells = {}
    for r, c_counts in counts.items():
        tot = sum(c_counts.values())
        for c, n in c_counts.items():
            if r != c and tot:
                cells[f"{r}|{c}"] = round(100 * n / tot)
    return {"sounds": list(CONFUSION_GRID), "cells": cells}


def by_type(rows: list[dict], kind_of, kinds_total: dict) -> dict:
    """Accuracy and volume per exercise type, plus the Pronunciation line
    from the Record & compare self-grades."""
    per: dict[str, dict] = {}
    ex_rows: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        if r["mode"] in LISTENING:
            ex_rows[r["exercise_id"]].append(r)
    for k in ("v", "c", "cl", "wa", "st", "in"):
        exs = [ex for ex in ex_rows if kind_of(ex) == k]
        accs = []
        for ex in exs:
            rs = sorted(ex_rows[ex], key=lambda r: r["at"])[-ACC_WINDOW:]
            accs.append(sum(r["correct"] for r in rs) / len(rs))
        per[k] = {"acc": round(100 * sum(accs) / len(accs)) if accs else None,
                  "practised": len(exs), "total": kinds_total.get(k, 0),
                  "answers": sum(len(ex_rows[ex]) for ex in exs)}
    rec = [r for r in rows if r["mode"] == "record" and r.get("grade") is not None]
    g = Counter(r["grade"] for r in rec)
    per["pron"] = {"n": len(rec), "g0": g[0], "g1": g[1], "g2": g[2],
                   "acc": round(100 * sum(r["grade"] for r in rec) / (2 * len(rec))) if rec else None}
    return per


def history(rows: list[dict], now: datetime | None = None, days: int = 30) -> dict:
    """Rounds of the last `days` days, newest first; the client groups them by
    its own local day and draws the activity bars from the same list."""
    now = now or datetime.now(timezone.utc)
    since = now - timedelta(days=days)
    recent = [r for r in rows if r["at"] >= since]
    out = []
    for rid, g in rounds_of(recent).items():
        first = g[0]
        rec = first["mode"] == "record"
        out.append({"id": rid, "at": first["at"].isoformat(), "end": g[-1]["at"].isoformat(),
                    "ex": first["exercise_id"], "label": first.get("round_label"), "mode": first["mode"],
                    "ok": sum(r["correct"] for r in g), "n": len(g), "len": first["round_len"],
                    "setting": first.get("setting"),
                    "grades": [sum(1 for r in g if r.get("grade") == k) for k in range(3)] if rec else None})
    out.sort(key=lambda h: h["at"], reverse=True)
    return {"rounds": out, "answers": len(recent)}


def summary(rows: list[dict], catalogue, now: datetime | None = None) -> dict:
    kind_of = lambda ex: (catalogue.by_id.get(ex) or {}).get("k")  # noqa: E731

    def sound_of(ex, word):
        return catalogue.sound_of.get((ex, word))

    kinds_total = Counter(e["k"] for e in catalogue.exercises)
    return {
        "total": len(rows),
        "ex": exercise_stats(rows),
        "weak": weak_pairs(rows, kind_of),
        "pairmiss": pair_miss(rows),
        "confusion": confusion(rows, sound_of),
        "bytype": by_type(rows, kind_of, kinds_total),
        "history": history(rows, now),
    }
