"""
app.py — kvern's HTTP surface. One Flask process on `libs/pyservice`, like
ore and shadow:

  /                         the search page (ui/index.html — the approved
  /static/<file>            mockup, implemented), its CSS and JS
  /manifest.webmanifest     the installable-app manifest, scoped to the
  /sw.js                    prefix AS SERVED, and its service worker
  /icons/<png>              192/512/maskable
  /icon.svg                 libs/icons/kvern.svg (D169)

  /api/search ...           the search page's data      } see API.md
  /api/shows, /api/show/..  the library and show page   }
  /api/crawler ...          progress, and the operator's wishes
  /api/settings ...         the settings page
  /api/links                the one route another service calls (K15)

  /_health                  200 when the schema is ready, 503 otherwise.

THE PAGE IS NEVER GUARDED. With the database down, `/` and its assets still
load and the page says in one line what is unavailable (spec "Problems are
said in one line"); only `/api/*` answers 503. That is the opposite of the
defect P50 records, where a UI shell moved to the prefix root and the
exemption list went on naming `/ui` — so the exemption here is expressed as
"guard the API", not as "exempt the page", and a new page route cannot fall
outside it by being added.

THE GATEWAY strips `/kvern` before forwarding (handle_path) and sends
X-Forwarded-Prefix: /kvern; every URL the page uses is RELATIVE, so the only
places the prefix matters are the manifest's start_url/scope and the search
address `/api/links` hands to smia.
"""

from __future__ import annotations

import json
from pathlib import Path

from flask import Flask, jsonify, send_file, send_from_directory
from pyservice.auth import register_auth
from pyservice.icon import register_icon
from pyservice.prefix import forwarded_prefix

import paths
from api import catalogue_api, crawler_api, links_api, search_api, settings_api
from search.engine import Engine
from search.index_store import SearchIndex

HERE = Path(__file__).resolve().parent
UI = HERE / "ui"
ICONS = HERE / "icons"

#: --bg in ui/app.css, light. The page's own theme-color meta carries the
#: same value; it is written there by hand because a <meta> cannot read CSS,
#: and the test asserts the two agree rather than trusting them to.
KVERN_THEME = "#ffffff"
KVERN_BACKGROUND = "#ffffff"

app = Flask(__name__, static_folder=None)
app.json.ensure_ascii = False
app.json.sort_keys = False

register_auth(app)
register_icon(app, "kvern")

# One index handle for the process. It is read-only, it survives the index
# not existing yet (nothing crawled), and it re-opens itself when the crawler
# swaps a rebuilt index in — see search/index_store.py.
app.extensions["kvern"] = {"engine": Engine(SearchIndex(paths.INDEX_DIR))}

for blueprint in (search_api.bp, catalogue_api.bp, crawler_api.bp, settings_api.bp, links_api.bp):
    app.register_blueprint(blueprint)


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


@app.route("/manifest.webmanifest")
def web_manifest():
    base = forwarded_prefix() + "/"
    body = {
        "name": "kvern",
        "short_name": "kvern",
        "description": "Search what was said on NRK television.",
        "id": base,
        "start_url": base,
        "scope": base,
        "display": "standalone",
        "theme_color": KVERN_THEME,
        "background_color": KVERN_BACKGROUND,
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
    resp.headers["Service-Worker-Allowed"] = forwarded_prefix() + "/"
    return resp


@app.route("/ping")
def ping():
    return jsonify({"ok": True})
