"""
scripts/normalize_stored.py — `normalize-stored`, the one operator-run
cleanup of notes stored before the current standards
(`notes-additional-features` NA2). Not a migration (design NA2.2): the IPA
rule lives only in smia (D151), and stabbur serves before it migrates
(D157), so a boot-time migration could not depend on smia being up.

For EVERY note row (hidden values included — it reads the stored columns,
never what the note's current type shows, D172):

  1. each value of each `senses[].definition[lang]` pill list, every
     language: every `{…}` group is removed with the space before it
     (smia DA5 `_no_braces`), and every `[…]` bracket made only of German
     case markers and connecting words is removed (smia AF1
     `is_case_label`). Both rules are FROZEN COPIES below, taken from
     smia/adapters/_dictcc_terms.py on 2026-12-15 — a one-time cleanup, so
     it is copied once and never kept in sync. Brackets with any other word
     (`[auf +Akk.]`) are kept. Pills that become equal by D173's comparison
     (`routes.notes.pill_key`) collapse to the first; a pill that becomes
     empty is dropped.
  2. `transcription` is replaced by smia's `POST /ipa/normalize` answer
     (D174's `¹` on monosyllables applies).

Modes (exactly one):
  --dry-run   writes nothing; prints each affected note (id, headword or
              text, each changed field as before -> after) and the totals.
  --apply     the same report, and writes each changed note in its OWN
              transaction, bumping `updated_at` so Mjølnir's changed-since
              pull sees it. Idempotent: a second --apply reports 0 notes.

If smia cannot be reached (or refuses), the IPA part fails LOUDLY — every
failure is printed and the exit status is 2 — and the definition part still
runs. Run inside the stabbur container:

  docker compose exec stabbur-backend python -m scripts.normalize_stored --dry-run
  docker compose exec stabbur-backend python -m scripts.normalize_stored --apply
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys

from sqlalchemy import select

import smia_client
from db.models import Note
from db.session import session_scope
from routes.notes import pill_key

# --- frozen copy of smia/adapters/_dictcc_terms.py (DA5 + AF1), 2026-12-15 --
_BRACE_WITH_SPACE_RE = re.compile(r"\s*\{[^}]*\}")
_BRACKET_WITH_SPACE_RE = re.compile(r"\s*\[([^\]]*)\]")


def _no_braces(text: str) -> str:
    """A `{…}` gender mark removed with the space before it (`Kerl {m},`
    -> `Kerl,`), and any stray brace with it (smia DA5)."""
    text = _BRACE_WITH_SPACE_RE.sub(" ", text)
    text = text.replace("{", " ").replace("}", " ")
    return " ".join(text.split()).replace(" ,", ",")


_CASE_MARKERS = frozenset({"nom.", "akk.", "dat.", "gen."})
_CASE_CONNECTORS = frozenset({
    "auch", "oder", "od.", "meist", "selten", "ugs.", "veraltet", "pl.", "im",
    "mit", "+",
    "seltener", "und",
})
_CASE_SPLIT_RE = re.compile(r"[\s,;/]+")


def is_case_label(label: str) -> bool:
    """`Akk.`, `+Dat.`, `Gen., ugs. auch Dat.` -> True; `ugs.` (no case
    marker), `auf +Akk.`, `in einer Schlange` -> False (smia AF1)."""
    tokens = [t for t in _CASE_SPLIT_RE.split((label or "").casefold()) if t]
    seen_case = False
    for token in tokens:
        bare = token.lstrip("+")
        if bare in _CASE_MARKERS:
            seen_case = True
        elif token not in _CASE_CONNECTORS:
            return False
    return seen_case
# --- end of the frozen copy ------------------------------------------------


def clean_pill(text: str) -> str:
    """One definition pill with its gender marks and case-only brackets gone:
    `Typ {m}` -> `Typ`; `sich [Akk.] verabschieden` -> `sich verabschieden`;
    `etw. [auf +Akk.]` is unchanged. A bracket's inner braces go first, as
    in smia (a `{m}` nested in a bracket is not a gender of the pill)."""
    if not isinstance(text, str):
        return text

    def bracket(m):
        inner = _no_braces(m.group(1))
        return " " if is_case_label(inner) else f" [{inner}]"

    out = _BRACKET_WITH_SPACE_RE.sub(bracket, text)
    out = _no_braces(out)
    return " ".join(out.split()).replace(" ,", ",").strip()


def clean_pill_list(pills):
    """(cleaned list, number of pills changed or removed). NA2.1: only pills
    that BECOME equal through cleaning collapse. Pills that were already
    equal and that cleaning leaves unchanged are all kept; a pill joining a
    group that cleaning touched (it changed, or an earlier equal one did)
    collapses into the group's first pill."""
    if not isinstance(pills, list):
        return pills, 0
    out, groups, touched = [], {}, 0  # groups: key -> "a changed pill is in it"
    for pill in pills:
        if not isinstance(pill, str):
            out.append(pill)
            continue
        cleaned = clean_pill(pill)
        changed = cleaned != pill
        if changed:
            touched += 1
        if not cleaned:
            continue
        key = pill_key(cleaned)
        if key in groups and (changed or groups[key]):
            if not changed:
                touched += 1  # an untouched pill merged into an earlier cleaned one
            continue
        groups[key] = groups.get(key, False) or changed
        out.append(cleaned)
    return out, touched


def clean_senses(senses):
    """(cleaned senses, pills touched, [(path, before, after)])."""
    if not isinstance(senses, list):
        return senses, 0, []
    out, total, changes = [], 0, []
    for i, sense in enumerate(senses):
        if not isinstance(sense, dict) or not isinstance(sense.get("definition"), dict):
            out.append(sense)
            continue
        new_def = {}
        for lang, pills in sense["definition"].items():
            cleaned, touched = clean_pill_list(pills)
            if touched:
                total += touched
                changes.append((f"senses[{i}].definition.{lang}", pills, cleaned))
            if cleaned or not isinstance(cleaned, list) or not pills:
                new_def[lang] = cleaned  # an already-empty list is left as it was
        out.append({**sense, "definition": new_def})
    return out, total, changes


class IpaNormalizer:
    """smia's /ipa/normalize, one call per distinct value. Failures are
    collected, never swallowed: the run reports them and exits 2."""

    def __init__(self):
        self.cache: dict[str, str] = {}
        self.failures: list[str] = []
        self.down = False

    def __call__(self, value):
        if not isinstance(value, str) or not value.strip():
            return value
        if value in self.cache:
            return self.cache[value]
        if self.down:
            return value
        try:
            status, body = smia_client.post("/ipa/normalize", {"ipa": value}, timeout=20.0)
        except smia_client.SmiaUnavailableError as exc:
            self.down = True
            self.failures.append(f"smia unreachable ({exc}) — every transcription left as stored")
            return value
        if status != 200 or not isinstance(body, dict) or not isinstance(body.get("ipa"), str):
            self.failures.append(f"/ipa/normalize {value!r} -> HTTP {status} {body!r}")
            return value
        self.cache[value] = body["ipa"]
        return body["ipa"]


def _show(value) -> str:
    return json.dumps(value, ensure_ascii=False)


def run(apply: bool, out=sys.stdout, err=sys.stderr) -> int:
    ipa = IpaNormalizer()
    with session_scope() as db:
        ids = [row[0] for row in db.execute(select(Note.id).order_by(Note.seq)).all()]

    notes_changed = pills_changed = ipa_changed = 0
    for note_id in ids:
        with session_scope() as db:
            note = db.get(Note, note_id, with_for_update=apply)
            if note is None:
                continue
            senses, touched, changes = clean_senses(note.senses or [])
            new_ipa = ipa(note.transcription)
            ipa_diff = new_ipa != note.transcription
            if not changes and not ipa_diff:
                continue
            notes_changed += 1
            pills_changed += touched
            label = note.headword or note.text
            print(f"{note.id}  #{note.seq}  {label}  ({note.type}, {note.status})", file=out)
            for path, before, after in changes:
                print(f"    {path}: {_show(before)} -> {_show(after)}", file=out)
            if ipa_diff:
                ipa_changed += 1
                print(f"    transcription: {_show(note.transcription)} -> {_show(new_ipa)}", file=out)
            if apply:
                if changes:
                    note.senses = senses
                if ipa_diff:
                    note.transcription = new_ipa
                note.updated_at = datetime.datetime.now(datetime.timezone.utc)
            # session_scope commits on exit: one transaction per note.

    mode = "applied" if apply else "dry run — nothing written"
    print(
        f"\n{notes_changed} note(s) affected · {pills_changed} definition pill(s) · "
        f"{ipa_changed} transcription(s) · {mode}",
        file=out,
    )
    if ipa.failures:
        print("\nIPA NORMALIZATION FAILED — transcriptions were NOT normalized:", file=err)
        for failure in ipa.failures:
            print(f"  {failure}", file=err)
        return 2
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="normalize-stored", description=__doc__.split("\n\n")[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="print what would change; write nothing")
    mode.add_argument("--apply", action="store_true", help="write the changes, one transaction per note")
    args = parser.parse_args(argv)
    return run(apply=args.apply)


if __name__ == "__main__":
    sys.exit(main())
