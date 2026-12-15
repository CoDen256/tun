"""
scripts/seed_additional_features.py — the DEV seed that
openspec/changes/notes-additional-features/acceptance.md is verified
against. Writes the database directly (not the HTTP API) on purpose: notes
D and E must hold OLD-notation IPA (`/ˈkɑːlv/`, `[ˈʋâtnə̌]`), which a save
through the API would now normalise (NA3).

Run inside the dev stabbur container (it is COPYed into the image):

  docker exec smia-stabbur-backend-1 python -m scripts.seed_additional_features --dev
  docker exec smia-stabbur-backend-1 python -m scripts.seed_additional_features --dev --no-word-drafts   # criterion 36
  docker exec smia-stabbur-backend-1 python -m scripts.seed_additional_features --dev --unstash          # undo the stash only

Every run RESETS: every DRAFT this seed ever created (marked
`origin=import`, `import_ref.source = "seed:notes-additional-features"`,
a marker that travels with content through replace/move) is hard-deleted
and created afresh. A READY note is never deleted (D176), not even a seed
one: a seed-marked ready note is reset IN PLACE (same id, seq, type and
`ready`) to the content of a ready seed note of its type, and any left over
is stashed. So the run is repeatable after the acceptance flows consumed
drafts or replaced ready notes.

Notes that are NOT the seed's are never deleted. A non-seed note that would
collide with a seed note (same type and same identity key, e.g. an older
dev `å vaske` draft or a tester-created `å lyge`) is STASHED — its
`source_lang` becomes `stash:<lang>`, which hides it from every same-language
picker, similar/identical check and replace list — and `--unstash` puts every
stashed note back. `--no-word-drafts` additionally stashes every remaining
word draft (seed ones included) for criterion 36's empty state.

Refuses unless `--dev` is given AND the container runs with
`STABBUR_DEV_SEED=1`, which only stabbur/compose.override.yaml sets — and
that file is loaded only by a standalone `cd stabbur && docker compose up`,
never by the root (live) stack. It also refuses a database holding more
than 25 ready notes that are not the seed's (the dev database holds 2; a
live one holds far more) — this must never touch production.
"""

from __future__ import annotations

import argparse
import datetime
import os
import sys

from sqlalchemy import func, select

import similarity
from db.models import Note
from db.session import session_scope
from routes.notes import REFILL_FIELDS

MARK = "seed:notes-additional-features"
STASH = "stash:"
MAX_FOREIGN_READY = 25

VERB = "verb"
NOUN = "substantiv"


def _verb(inf, pres, pret, perf):
    return {"infinitiv": inf, "presens": pres, "preteritum": pret, "perfektum": perf}


def _sense(lang_pills=None, complement=None, **kw):
    sense = {"definition": dict(lang_pills or {}, **kw), "examples": []}
    if complement:
        sense["complement"] = complement
    return sense


# key -> note. Keys are the acceptance criteria's letters / words.
NOTES = {
    # NA2 (criteria 7-12)
    "A": dict(type="word", text="fyr", headword="en fyr", pos=NOUN, status="draft",
              senses=[_sense(de=["Kerl {m}", "Typ {m}"])]),
    "B": dict(type="word", text="å ta avskjed", headword="å ta avskjed", pos=VERB, status="draft",
              senses=[_sense(de=["sich [Akk.] verabschieden"])]),
    "C": dict(type="word", text="typen", headword="en type", pos=NOUN, status="draft",
              senses=[_sense(de=["Typ {m}", "Typ"])]),
    "D": dict(type="word", text="kalv", headword="en kalv", pos=NOUN, status="draft",
              transcription="/ˈkɑːlv/", senses=[_sense(de=["Kalb"])]),
    "E": dict(type="word", text="å vatne", headword="å vatne", pos=VERB, status="draft",
              transcription="[ˈʋâtnə̌]", senses=[_sense(de=["gießen"])]),
    "AUF": dict(type="word", text="å håpe", headword="å håpe", pos=VERB, status="draft",
                senses=[_sense(de=["etw. [auf +Akk.] hoffen"])]),
    "F": dict(type="listening", text="fyren der borte", status="draft",
              translations=[{"lang": "en", "text": "that guy over there"}],
              senses=[_sense(de=["Typ {m}"])]),
    # NA4 (criterion 15)
    "gull": dict(type="word", text="gull", headword="et gull", pos=NOUN, status="draft"),
    # NA5 (criteria 18-27)
    "lyve": dict(type="word", text="å lyve", headword="å lyve", pos=VERB, status="draft",
                 inflections=_verb("å lyve", "lyver", "løy", "har løyet"), senses=[_sense(en=["to lie"])]),
    "lyge": dict(type="word", text="å lyge", headword="å lyge", pos=VERB, status="draft"),
    "vedlegge": dict(type="word", text="å vedlegge", headword="å vedlegge", pos=VERB, status="draft",
                     inflections=_verb("å vedlegge", "vedlegger", "vedla", "har vedlagt"),
                     senses=[_sense(de=["beifügen"])]),
    # NA6 (criteria 28-37)
    "hus": dict(type="word", text="hus", headword="et hus", pos=NOUN, status="ready",
                inflections={"article": "et", "sg_indef": "hus", "sg_def": "huset", "pl_indef": "hus", "pl_def": "husene"},
                senses=[_sense(en=["house"], de=["Haus"])]),
    "huset": dict(type="word", text="huset", headword="et hus", pos=NOUN, status="ready",
                  transcription="²hʉːsə", senses=[_sense(en=["the house"])]),
    "farvel": dict(type="word", text="å ta farvel", headword="å ta farvel", pos=VERB, status="ready",
                   senses=[_sense(de=["sich verabschieden"], complement="(med noen/noe)")]),
    "rengjore": dict(type="word", text="å rengjøre", headword="å rengjøre", pos=VERB, status="ready",
                     inflections=_verb("å rengjøre", "rengjør", "rengjorde", "har rengjort"),
                     senses=[_sense(de=["reinigen"], en=["to clean"])]),
    "vaske": dict(type="word", text="å vaske", headword="å vaske", pos=VERB, status="draft",
                  inflections=_verb("å vaske", "vasker", "vasket/vaska", "har vasket"),
                  senses=[_sense(en=["to wash"], de=["waschen"])],
                  unsorted_examples=[{"nb": "Jeg må vaske bilen."}]),
    "skylle": dict(type="word", text="å skylle", headword="å skylle", pos=VERB, status="draft",
                   senses=[_sense(de=["spülen"])]),
    "torke": dict(type="word", text="å tørke", headword="å tørke", pos=VERB, status="draft",
                  senses=[_sense(de=["trocknen"])]),
}


def _is_seed(note: Note) -> bool:
    return isinstance(note.import_ref, dict) and note.import_ref.get("source") == MARK


def _guard(db):
    foreign_ready = [
        n for n in db.scalars(select(Note).where(Note.status == "ready")).all() if not _is_seed(n)
    ]
    if len(foreign_ready) > MAX_FOREIGN_READY:
        sys.exit(
            f"refusing: {len(foreign_ready)} ready notes that are not this seed's — "
            "this does not look like the dev database"
        )


def unstash(db) -> int:
    rows = db.scalars(select(Note).where(Note.source_lang.like(f"{STASH}%"))).all()
    for n in rows:
        n.source_lang = n.source_lang[len(STASH):] or "no"
    return len(rows)


def _seed_note(key: str, data: dict) -> Note:
    return Note(
        source_lang="no",
        origin="import",
        import_ref={"source": MARK, "key": key},
        translations=data.get("translations", []),
        inflections=data.get("inflections", {}),
        variants=[],
        senses=data.get("senses", []),
        unsorted_examples=data.get("unsorted_examples", []),
        **{k: v for k, v in data.items() if k in ("type", "text", "headword", "pos", "status", "transcription")},
    )


def reset(db) -> list[str]:
    removed = 0
    seed_ready = []
    for n in db.scalars(select(Note).order_by(Note.seq)).all():
        if not _is_seed(n):
            continue
        if n.status == "draft":
            db.delete(n)
            removed += 1
        else:
            seed_ready.append(n)  # D176: never deleted — reset in place below
    db.flush()
    # Stash the non-seed notes that collide with a seed note.
    keys = {(d["type"], similarity.identity_key(d["text"])) for d in NOTES.values()}
    stashed = []
    for n in db.scalars(select(Note).where(Note.source_lang == "no", Note.deleted_at.is_(None))).all():
        if not _is_seed(n) and (n.type, similarity.identity_key(n.text)) in keys:
            n.source_lang = f"{STASH}{n.source_lang}"
            stashed.append(f"#{n.seq} {n.type} {n.status} {n.text!r}")
    now = datetime.datetime.now(datetime.timezone.utc)
    created, reused = [], 0
    for key, data in NOTES.items():
        fresh = _seed_note(key, data)
        if data["status"] == "ready":
            # Prefer the ready note that still holds this key's content, then
            # any spare seed ready note of the same type (its content was
            # replaced by a seed draft's).
            match = next((n for n in seed_ready if n.import_ref.get("key") == key and n.type == data["type"]), None)
            match = match or next(
                (n for n in seed_ready if n.type == data["type"] and n.import_ref.get("key") not in _ready_keys()), None
            )
            if match is not None:
                seed_ready.remove(match)
                for field in REFILL_FIELDS:
                    setattr(match, field, getattr(fresh, field))
                match.source_lang = "no"
                match.updated_at = now
                created.append((key, match))
                reused += 1
                continue
        db.add(fresh)
        created.append((key, fresh))
    for n in seed_ready:  # spare seed ready notes: out of the way, not deleted
        n.source_lang = f"{STASH}{n.source_lang.removeprefix(STASH)}"
        stashed.append(f"#{n.seq} {n.type} {n.status} {n.text!r} (spare seed note)")
    db.flush()
    print(
        f"removed {removed} earlier seed draft(s); reset {reused} seed ready note(s) in place; "
        f"stashed {len(stashed)} note(s)"
    )
    for s in stashed:
        print(f"  stashed {s}")
    for key, note in created:
        print(f"  {key:9} #{note.seq:<4} {note.id}  {note.type:10} {note.status:5}  {note.text}")
    return stashed


def _ready_keys() -> set[str]:
    return {k for k, d in NOTES.items() if d["status"] == "ready"}


def stash_word_drafts(db) -> int:
    rows = db.scalars(
        select(Note).where(Note.type == "word", Note.status == "draft", Note.source_lang == "no")
    ).all()
    for n in rows:
        n.source_lang = f"{STASH}{n.source_lang}"
    return len(rows)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="notes-additional-features dev seed (resets on every run)")
    parser.add_argument("--dev", action="store_true", help="required: confirms this is the dev database")
    parser.add_argument("--unstash", action="store_true", help="only put every stashed note back, then stop")
    parser.add_argument("--no-word-drafts", action="store_true", help="after seeding, stash every word draft (criterion 36)")
    args = parser.parse_args(argv)
    if not args.dev:
        sys.exit("refusing: pass --dev to confirm this is the dev database")
    if os.environ.get("STABBUR_DEV_SEED") != "1":
        sys.exit(
            "refusing: STABBUR_DEV_SEED=1 is not set — it is set only by stabbur/compose.override.yaml, "
            "i.e. the standalone dev stack (`cd stabbur && docker compose up`), never the live one"
        )
    with session_scope() as db:
        _guard(db)
        if args.unstash:
            print(f"unstashed {unstash(db)} note(s)")
            return 0
        unstash(db)
        reset(db)
        if args.no_word_drafts:
            print(f"stashed {stash_word_drafts(db)} word draft(s) — run with --unstash (or reseed) to restore")
        total = db.scalar(select(func.count()).select_from(Note))
        print(f"done · {total} notes in the database")
    return 0


if __name__ == "__main__":
    sys.exit(main())
