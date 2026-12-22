"""
tests/fixtures.py — the mockup's world, seeded straight into kvern.

TWO WAYS TO GET THERE, AND WHY BOTH EXIST.

  * `tests/standin/` + the real crawler is the honest route, and it is what
    `tests/test_crawler.py` uses: it proves the crawl itself.
  * THIS file puts the same data — the same `tests/standin/fixture.json`, so
    there is one corpus and not two — directly into the database, the
    subtitle files and the index. It is for the tests that are about
    something else: the API's shapes, the ranking, the pages. A crawl of 155
    programmes at the speed the spec allows takes ten minutes, and paying
    that to test a popover would mean the popover never gets tested.

Both end at the same screen, which is `MOCKUP_WORLD` in `tests/standin/`:
`loftet` expired WITH its subtitles, `syng` ignored. Seeding that end state
here rather than re-deriving it is deliberate — if the two definitions
drifted, "the same query gives the same screen in both" would stop meaning
anything.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

import paths
from db.models import Category, Ignore, Programme, Season, Show, WordForm
from search import schema as S
from search.index_store import IndexWriter
from subs import store as subs_store
from tests.standin import FIXTURE_PATH, INITIAL_OVERRIDES, webvtt

#: The mockup's own word-form table, verbatim from its `FORMS` string.
#:
#: NOT the real Ordbank, and deliberately: importing 1.08 million forms takes
#: about eight seconds and is proven by `tests/test_forms.py` against the
#: real files. What the tests in this file are about is the RANKING and the
#: API, which need the forms of a handful of words and nothing else. Taking
#: them from the mockup keeps the seeded world and the approved screen
#: agreeing about what `gå` matches.
MOCKUP_FORMS = """gå går gikk gått gående gjekk|hund hunden hunder hundene hundar hundane|
fisk fisken fisker fiskene|fiske fisker fisket fiska|bil bilen biler bilene|
tryne trynet tryner trynene|si sier sa sagt seier|se ser så sett|
komme kommer kom kommet kjem|ta tar tok tatt|bli blir ble blitt|
være er var vært vere vore|ha har hadde hatt|få får fikk fått|
gjøre gjør gjorde gjort gjer|vite vet visste visst veit|kjøre kjører kjørte kjørt|
snakke snakker snakket snakka|høre hører hørte hørt høyre|spise spiser spiste spist|
tenke tenker tenkte tenkt|tro tror trodde trodd|båt båten båter båtene|
hus huset husene|snø snøen|kaffe kaffen kaffi|natt natta natten netter|
år året årene|dag dagen dager dagene|folk folket|kveld kvelden kvelder|
låse låser låste låst|sove sover sov sovet|ord ordet ordene|isen is|
reise reiser reiste reist|lære lærer lærte lært|menneske mennesket mennesker menneskene|
dør døra døren dører|måte måten måter|sommer sommeren somrer|vinter vinteren vintre|
glemme glemmer glemte glemt|kjenne kjenner kjente kjent|nabo naboen naboer|
sau sauen sauer sauene|fin fint fine finere fineste|stor stort store større største|
god godt gode bedre best|liten lita lite små mindre minst"""


def seed_word_forms(session) -> int:
    """The small dictionary the API and ranking tests need.

    Deduplicated before the insert: a form may appear twice inside one
    paradigm in the mockup's own string, and `word_forms` is unique on
    (form, paradigm) exactly so the real importer cannot double-count.
    """
    pairs = set()
    for index, group in enumerate(MOCKUP_FORMS.replace("\n", " ").split("|")):
        for form in group.split():
            pairs.add((form.strip().lower(), f"mock:{index}"))
    session.bulk_save_objects(
        [WordForm(form=form, paradigm=paradigm) for form, paradigm in sorted(pairs)]
    )
    session.flush()
    return len(pairs)


#: The mockup's episode states, in the database's vocabulary.
STATE = {"sub": "subtitled", "none": "none", "geo": "geo", "exp": "expired", "soon": "upcoming"}
SHOW_STATE = {"sub": "sub", "none": "none", "geo": "geo", "exp": "exp", "soon": "soon"}


def load() -> dict:
    return json.loads(Path(FIXTURE_PATH).read_text(encoding="utf-8"))


def seed(session, index_dir=None, art_base: str = "") -> dict:
    """Fill a migrated, empty `kvern` with the mockup's world.

    `art_base` is where the pictures live — the stand-in's `/img/` while
    testing, NRK's own image host in the field. kvern stores a URL and
    nothing else either way (design.md), so this is the only place that has
    to know.
    """
    data = load()
    paths.ensure_dirs()
    seed_word_forms(session)

    for position, name in enumerate(data["cats"]):
        session.merge(Category(id=name, name=name, search_pos=position, crawl_pos=position,
                               search_on=True, crawl_on=True))

    episodes_by_show: dict = {}
    for episode in data["episodes"]:
        episodes_by_show.setdefault(episode["show"], []).append(episode)

    for show in data["shows"]:
        eps = episodes_by_show.get(show["id"], [])
        # `loftet` is expired in the mockup but HOLDS its subtitles: kvern
        # downloaded them while it could, and the nightly check later found
        # the programme gone. INITIAL_OVERRIDES is the stand-in's record of
        # that same fact, read here so the two cannot disagree.
        session.merge(
            Show(
                id=show["id"],
                title=show["title"],
                category_id=show["cat"],
                description=show["description"] or "",
                image_url=f"{art_base}/img/{show['art']}.svg" if art_base else None,
                original_title=show["originalTitle"],
                kind="series",
                series_type="standard",
                year_from=show["years"][0],
                year_to=show["years"][1],
                state=SHOW_STATE.get(show["state"], "sub"),
                language="nn" if show["nn"] else "nb",
                translated="yes" if show["tr"] else "no",
                ignored=False,
                seasons_pending=0,
                # Seeded data stands for a FINISHED crawl, so the crawler
                # page must not call its total an estimate: `_estimate`
                # counts a show as read only once it has been checked.
                last_checked_at=datetime.now(timezone.utc),
            )
        )
        for number in sorted({e["seasonNumber"] for e in eps}):
            session.merge(Season(id=f"{show['id']}:{number}", show_id=show["id"],
                                 nrk_id=str(number), number=number, sort_index=number, fetched=True))
    session.flush()

    writer = IndexWriter(index_dir or paths.INDEX_DIR)
    lines_indexed = 0
    for episode in data["episodes"]:
        show = next(s for s in data["shows"] if s["id"] == episode["show"])
        state = STATE[episode["state"]]
        lines = episode["lines"]
        # The override is about AVAILABILITY, not about whether kvern holds
        # the file: an expired programme keeps its subtitles.
        if episode["id"] in INITIAL_OVERRIDES:
            lines = lines or []
        aired = date.fromisoformat(episode["airedOn"]) if episode.get("airedOn") else None
        sha = None
        if lines:
            sha = subs_store.store_original(episode["id"], webvtt(lines).encode("utf-8"))
            subs_store.store_tracks(episode["id"], {"subtitles": [{"label": "Norsk - på all tale"}]})
        session.merge(
            Programme(
                id=episode["id"],
                show_id=episode["show"],
                season_id=f"{episode['show']}:{episode['seasonNumber']}",
                title=episode.get("datedLabel") or f"S{episode['seasonNumber']} E{episode['episodeNumber']}",
                season_number=episode["seasonNumber"],
                episode_number=episode["episodeNumber"],
                dated=episode["dated"],
                aired_on=aired,
                year=episode["year"],
                duration_seconds=episode["minutes"] * 60,
                state=state,
                geo_blocked=state == "geo",
                subtitle_sha256=sha,
                line_count=len(lines),
                language="nn" if show["nn"] else "nb",
                translated="yes" if show["tr"] else "no",
            )
        )
        if lines:
            docs = [
                S.LineDoc(
                    prog=episode["id"], show=episode["show"], cat=show["cat"], year=episode["year"],
                    ord=S.sort_ord(episode["year"], aired.month if aired else 1,
                                   aired.day if aired else 1, episode["episodeNumber"]),
                    nn=show["nn"], tr=show["tr"], expired=state == "expired",
                    ms=line["ms"], i=i, text=line["t"],
                )
                for i, line in enumerate(lines)
            ]
            lines_indexed += writer.replace_programme(episode["id"], docs)
    writer.commit()
    writer.close()

    # The one piece of OPERATOR state the mockup starts with.
    for show in data["shows"]:
        if show["ignoredInMockup"]:
            session.merge(Ignore(scope="show", nrk_id=show["id"]))
            row = session.get(Show, show["id"])
            if row is not None:
                row.ignored = True
    session.commit()
    return {"shows": len(data["shows"]), "programmes": len(data["episodes"]), "lines": lines_indexed}
