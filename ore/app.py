"""
app.py — Øre's HTTP surface (ore-calst-clone). One Flask process on
libs/pyservice, like shadow:

  /                         the trainer (ui/index.html — the accepted mockup)
  /static/<file>            its CSS and JS
  /manifest.webmanifest     the installable-app manifest, scoped to the
  /sw.js                    prefix AS SERVED, and its service worker
  /icons/<png>              192/512/maskable + apple-touch-icon
  /icon.svg                 libs/icons/ore.svg (D169)

  /api/v1/catalogue         the derived catalogue        } file-backed: work
  /api/v1/exercises/<id>/takes   one exercise's takes    } with the database
  /audio/<sha256>.mp3       a take, off the read-only mount } down (D157)

  /api/v1/settings          GET / PUT the single-row settings store
  /api/v1/answers           POST one answered item          } database-backed
  /api/v1/progress          GET every derived view          } (guarded)

  /_health                  200 when the catalogue is built AND the schema is
                            ready, 503 otherwise (degraded) — the probe.

The gateway strips /ore before forwarding (handle_path) and sends
X-Forwarded-Prefix: /ore; every URL the page uses is RELATIVE, so the only
place the prefix matters is the manifest's start_url/scope.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_file, send_from_directory
from pyservice.auth import register_auth
from pyservice.icon import register_icon
from pyservice.prefix import forwarded_prefix
from sqlalchemy import select

import catalogue as catalogue_mod
import mastery as mastery_mod
import path as path_mod
import progress as progress_mod
from db.models import Answer, PairReset, Settings
from db.session import get_sessionmaker

HERE = Path(__file__).resolve().parent
UI = HERE / "ui"
ICONS = HERE / "icons"

app = Flask(__name__, static_folder=None)
app.json.ensure_ascii = False
app.json.sort_keys = False

register_auth(app)
register_icon(app, "ore")

# The catalogue loads in the background (design "Risks": a 65–171 MB JSON
# takes seconds); until it is built the catalogue endpoints answer 503
# "loading" and the page shows its skeleton. bootstrap.py starts it; tests
# replace it.
LOADER = catalogue_mod.Loader(catalogue_mod.build_default)


def catalogue():
    cat = LOADER.catalogue
    if cat is None:
        resp = jsonify({"error": "catalogue loading", "loading": LOADER.error is None,
                        "detail": "The exercise catalogue is still being built from the corpus."
                        if LOADER.error is None else "The exercise catalogue could not be built."})
        resp.status_code = 503
        resp.headers["Retry-After"] = "2"
        abort(resp)
    return cat


# ── the page ──────────────────────────────────────────────────────────────

@app.route("/ping")
def ping():
    return jsonify({"ok": True})


@app.route("/")
def index():
    resp = send_file(UI / "index.html", mimetype="text/html")
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.route("/static/<path:name>")
def static_file(name):
    resp = send_from_directory(UI, name)
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.route("/icons/<path:name>")
def icon_png(name):
    resp = send_from_directory(ICONS, name)
    resp.headers["Cache-Control"] = "public, max-age=86400"
    return resp


# ── installable app (ore-trainer "installable", task 4.9) ─────────────────
# Same contract as shadow's and stabbur's manifest route (a route, so
# start_url/scope are the prefix AS SERVED; application/manifest+json set
# here). Unlike those two, the operator asked for a service worker as well:
# a pass-through one (sw.js), registered at the same scope, with no cache
# and no offline mode — only what the platform requires to install.

ORE_THEME = "#f6f6f3"        # --bg (light) in ui/app.css, as the page's theme-color meta
ORE_BACKGROUND = "#f6f6f3"


@app.route("/manifest.webmanifest")
def web_manifest():
    base = forwarded_prefix() + "/"
    body = {
        "name": "Øre",
        "short_name": "Øre",
        "description": "Norwegian listening and pronunciation trainer on the CALST corpus.",
        "id": base,
        "start_url": base,
        "scope": base,
        "display": "standalone",
        "theme_color": ORE_THEME,
        "background_color": ORE_BACKGROUND,
        "icons": [
            {"src": base + "icons/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": base + "icons/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": base + "icons/icon-maskable-512.png", "sizes": "512x512", "type": "image/png",
             "purpose": "maskable"},
        ],
    }
    resp = app.response_class(json.dumps(body, ensure_ascii=False), mimetype="application/manifest+json")
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.route("/sw.js")
def service_worker():
    resp = send_file(UI / "sw.js", mimetype="text/javascript")
    resp.headers["Cache-Control"] = "no-cache"
    # Served from the prefix root, so its default scope is the whole zone.
    resp.headers["Service-Worker-Allowed"] = forwarded_prefix() + "/"
    return resp


# ── catalogue and audio (file-backed; never guarded) ──────────────────────

@app.route("/api/v1/catalogue")
def api_catalogue():
    resp = jsonify(catalogue().index_payload())
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.route("/api/v1/exercises/<ex_id>/takes")
def api_takes(ex_id):
    cat = catalogue()
    if ex_id not in cat.by_id:
        return jsonify({"error": "no such exercise", "id": ex_id}), 404
    return jsonify(cat.takes.get(ex_id, {}))


_SHA = re.compile(r"^[0-9a-f]{64}$")


@app.route("/audio/<sha>.mp3")
def audio(sha):
    if not _SHA.match(sha):
        abort(404)
    path = catalogue().audio.get(sha)
    if not path or not os.path.isfile(path):
        # A take indexed at boot whose file has since gone: 404, which the
        # page turns into the error card with Retry / Skip (spec "Audio
        # failures are visible").
        return jsonify({"error": "take not found", "sha256": sha}), 404
    resp = send_file(path, mimetype="audio/mpeg", conditional=True, etag=sha)
    # Content-addressed: the bytes behind this URL can never change.
    resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return resp


# ── settings (single row, server-side: phone and desktop share them) ──────

DEFAULTS = {"dialect": "Oslo", "mixed": False, "autoplay": True, "len": 10, "theme": "system"}


def _settings_dict(row: Settings | None) -> dict:
    if row is None:
        return dict(DEFAULTS)
    return {"dialect": row.dialect, "mixed": row.mixed, "autoplay": row.autoplay,
            "len": row.round_len, "theme": row.theme}


@app.route("/api/v1/settings", methods=["GET"])
def get_settings():
    with get_sessionmaker()() as s:
        return jsonify(_settings_dict(s.get(Settings, 1)))


@app.route("/api/v1/settings", methods=["PUT", "PATCH"])
def put_settings():
    body = request.get_json(silent=True) or {}
    errors = []
    if "dialect" in body and body["dialect"] not in catalogue_mod.DIALECTS:
        errors.append("dialect")
    if "len" in body and body["len"] not in (5, 10, 20):
        errors.append("len")
    if "theme" in body and body["theme"] not in ("system", "light", "dark"):
        errors.append("theme")
    for k in ("mixed", "autoplay"):
        if k in body and not isinstance(body[k], bool):
            errors.append(k)
    if errors:
        return jsonify({"error": "invalid settings", "fields": errors}), 400
    with get_sessionmaker()() as s:
        row = s.get(Settings, 1)
        if row is None:
            row = Settings(id=1, dialect=DEFAULTS["dialect"], mixed=DEFAULTS["mixed"],
                           autoplay=DEFAULTS["autoplay"], round_len=DEFAULTS["len"], theme=DEFAULTS["theme"])
            s.add(row)
        if "dialect" in body:
            row.dialect = body["dialect"]
        if "mixed" in body:
            row.mixed = body["mixed"]
        if "autoplay" in body:
            row.autoplay = body["autoplay"]
        if "len" in body:
            row.round_len = body["len"]
        if "theme" in body:
            row.theme = body["theme"]
        s.commit()
        return jsonify(_settings_dict(row))


# ── answers and progress ──────────────────────────────────────────────────

MODES = {"identify", "axb", "write", "tone", "record", "focus", "focusq"}


@app.route("/api/v1/answers", methods=["POST"])
def post_answer():
    b = request.get_json(silent=True)
    if not isinstance(b, dict):
        return jsonify({"error": "invalid answer", "fields": ["body"]}), 400
    cat = LOADER.catalogue
    problems = []

    def is_int(v):          # bool is an int in Python; it is not one here
        return isinstance(v, int) and not isinstance(v, bool)

    def short_str(v, limit):
        return isinstance(v, str) and len(v) <= limit

    def opt_str(key, limit):
        if b.get(key) is not None and not short_str(b[key], limit):
            problems.append(key)

    if not short_str(b.get("round"), 64) or not b["round"]:
        problems.append("round")
    if not isinstance(b.get("ex"), str) or (cat is not None and b.get("ex") not in cat.by_id):
        problems.append("ex")
    if b.get("mode") not in MODES:
        problems.append("mode")
    if not short_str(b.get("target"), 500) or not b["target"]:
        problems.append("target")
    if not is_int(b.get("item")) or not is_int(b.get("len")) or not (0 <= b["item"] < 1000 and 0 < b["len"] <= 1000):
        problems.append("item/len")
    pair = b.get("pair")
    if pair is not None and not (isinstance(pair, list) and len(pair) == 2 and all(short_str(w, 200) for w in pair)):
        problems.append("pair")
    played = b.get("played")
    if played is not None:
        if (not isinstance(played, dict) or set(played) - {"word", "d", "sex", "f"}
                or not all(v is None or short_str(v, 500) for v in played.values())
                or played.get("sex") not in (None, "M", "F")):
            problems.append("played")
    opt_str("label", 200)
    opt_str("ref_d", 32)
    opt_str("choice", 500)
    opt_str("setting", 32)
    grade = b.get("grade")
    if b.get("mode") == "record":
        if not is_int(grade) or grade not in (0, 1, 2):
            problems.append("grade")
    else:
        if grade is not None:
            problems.append("grade")
        if not isinstance(b.get("ok"), bool):
            problems.append("ok")
    if problems:
        return jsonify({"error": "invalid answer", "fields": problems}), 400
    played = played or {}
    ok = (grade == 2) if b["mode"] == "record" else b["ok"]
    row = Answer(round_id=b["round"], round_label=b.get("label"), round_len=b["len"], item=b["item"],
                 exercise_id=b["ex"], mode=b["mode"], target=b["target"], pair=pair,
                 played_word=played.get("word"), played_dialect=played.get("d"), ref_dialect=b.get("ref_d"),
                 played_voice=(played.get("sex") or None), played_file=played.get("f"),
                 choice=b.get("choice"), grade=grade, correct=ok, setting=b.get("setting"))
    with get_sessionmaker()() as s:
        s.add(row)
        s.commit()
        return jsonify({"id": row.id}), 201


_COLUMNS = ["at", "round_id", "round_label", "round_len", "item", "exercise_id", "mode", "target", "pair",
            "played_word", "played_dialect", "played_voice", "choice", "grade", "correct", "setting"]


def all_rows() -> list[dict]:
    with get_sessionmaker()() as s:
        res = s.execute(select(*[getattr(Answer, c) for c in _COLUMNS]).order_by(Answer.at, Answer.id))
        rows = [dict(zip(_COLUMNS, r)) for r in res]
    for r in rows:
        if r["at"] is not None and r["at"].tzinfo is None:   # SQLite in tests
            from datetime import timezone
            r["at"] = r["at"].replace(tzinfo=timezone.utc)
    return rows


@app.route("/api/v1/progress")
def get_progress():
    return jsonify(progress_mod.summary(all_rows(), catalogue()))


# ── progress per dialect (ore-progress-per-dialect) ───────────────────────

def all_resets() -> list[dict]:
    with get_sessionmaker()() as s:
        res = s.execute(select(PairReset.exercise_id, PairReset.pair_key, PairReset.at, PairReset.undone_at))
        rows = [dict(zip(("exercise_id", "pair_key", "at", "undone_at"), r)) for r in res]
    from datetime import timezone
    for r in rows:   # SQLite in tests returns naive times
        for k in ("at", "undone_at"):
            if r[k] is not None and r[k].tzinfo is None:
                r[k] = r[k].replace(tzinfo=timezone.utc)
    return rows


def cellmap():
    return mastery_mod.cells(all_rows(), all_resets(), catalogue())


@app.route("/api/v1/mastery")
def get_mastery_cells():
    """Every non-empty cell, sparse; the UI rolls up from it."""
    return jsonify({"cells": mastery_mod.cells_payload(cellmap()), "modes": mastery_mod.MODE_ORDER})


@app.route("/api/v1/mastery/rollup")
def get_mastery_rollup():
    d = request.args.get("dialect", "all")
    if d != "all" and d not in catalogue_mod.DIALECTS:
        return jsonify({"error": "unknown dialect", "dialect": d}), 400
    return jsonify(mastery_mod.rollup_payload(catalogue(), cellmap(), d))


@app.route("/api/v1/mastery/exercise/<ex_id>")
def get_mastery_exercise(ex_id):
    cat = catalogue()
    e = cat.by_id.get(ex_id)
    if e is None:
        return jsonify({"error": "no such exercise", "id": ex_id}), 404
    return jsonify(mastery_mod.exercise_payload(cat, cellmap(), e))


def _item_body():
    b = request.get_json(silent=True)
    if not isinstance(b, dict):
        return None, (jsonify({"error": "invalid body"}), 400)
    e = catalogue().by_id.get(b.get("ex")) if isinstance(b.get("ex"), str) else None
    key = b.get("key")
    if e is None or not isinstance(key, str) or key not in e.get("ik", []):
        return None, (jsonify({"error": "no such item", "ex": b.get("ex"), "key": key}), 404)
    return (e, key), None


@app.route("/api/v1/pairs/reset", methods=["POST"])
def reset_pair():
    """Clear an item's progress in every dialect and mode. Answers stay."""
    got, err = _item_body()
    if err:
        return err
    e, key = got
    with get_sessionmaker()() as s:
        row = PairReset(exercise_id=e["id"], pair_key=key)
        s.add(row)
        s.commit()
        return jsonify({"id": row.id, "ex": e["id"], "key": key}), 201


@app.route("/api/v1/pairs/undo", methods=["POST"])
def undo_reset():
    """Undo ONE reset: the one whose id the reset call returned. Refused (409)
    unless it is still that item's latest reset and not yet undone — so an
    old Undo can never revert a later Clear."""
    got, err = _item_body()
    if err:
        return err
    e, key = got
    rid = (request.get_json(silent=True) or {}).get("id")
    if not isinstance(rid, int) or isinstance(rid, bool):
        return jsonify({"error": "invalid undo", "fields": ["id"]}), 400
    with get_sessionmaker()() as s:
        latest = s.execute(select(PairReset).where(PairReset.exercise_id == e["id"], PairReset.pair_key == key)
                           .order_by(PairReset.at.desc(), PairReset.id.desc()).limit(1)).scalar_one_or_none()
        if latest is None or latest.id != rid or latest.undone_at is not None:
            return jsonify({"error": "not the latest active reset of this item", "ex": e["id"], "key": key,
                            "id": rid}), 409
        from db.models import _now
        latest.undone_at = _now()
        s.commit()
        return jsonify({"id": latest.id, "undone": True})


@app.route("/api/v1/mixed-round")
def get_mixed_round():
    """A mixed round: unfinished (item × dialect) cells of one exercise and
    mode, up to 3 × the round length, dialects spread (design §5)."""
    cat = catalogue()
    e = cat.by_id.get(request.args.get("ex", ""))
    mode = request.args.get("mode", "")
    try:
        length = int(request.args.get("len", "10"))
    except ValueError:
        length = 0
    if e is None or mode not in mastery_mod.counted_modes(e["k"]) or length not in (5, 10, 20):
        return jsonify({"error": "invalid mixed round", "ex": request.args.get("ex"), "mode": mode}), 400
    # ore-learning-path: a path lesson restricts the round to the cells below a level
    lv = request.args.get("level")
    level, dialect = mastery_mod.DONE_RUN, request.args.get("dialect")
    if lv is not None:
        if lv not in ("1", "2", "3") or (dialect is not None and dialect not in catalogue_mod.DIALECTS):
            return jsonify({"error": "invalid mixed round", "level": lv, "dialect": dialect}), 400
        level = int(lv)
    if dialect is not None:
        return jsonify(mastery_mod.lesson_round(cat, cellmap(), e, mode, length, level, dialect))
    return jsonify(mastery_mod.mixed_round(cat, cellmap(), e, mode, length, level=level))


@app.route("/api/v1/path")
def get_path():
    """The next 10 steps of the curriculum for a dialect or "all" (ore-learning-path)."""
    d = request.args.get("dialect", "all")
    if d != "all" and d not in catalogue_mod.DIALECTS:
        return jsonify({"error": "unknown dialect", "dialect": d}), 400
    rows = all_rows()
    recorded = {(r["exercise_id"], r["played_dialect"]) for r in rows if r["mode"] == "record"}
    cm = mastery_mod.cells(rows, all_resets(), catalogue())
    return jsonify(path_mod.path_payload(catalogue(), cm, d, recorded))


@app.route("/api/<path:rest>")
def api_404(rest):
    return jsonify({"error": "not found", "path": "/api/" + rest}), 404
