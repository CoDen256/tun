"""definitions become pill lists (senses-editor-rehaul SR1/SR2)

A sense's `definition[lang]` used to be one string, synonyms joined by
" / " (the only join this codebase ever produced, `5b8e2c7d1f43` SM10).
D173 (`sense-synonym-lists` + `senses-editor-rehaul`) makes it a LIST of
pills so `a duck` can compare equal to `duck`, one synonym can move alone,
and one can be dropped. This migration, once, in place:

- splits every stored `definition[lang]` STRING on " / " (space, slash,
  space) into its parts;
- trims each part; an empty part is dropped;
- drops a part that is an equal PILL (SR1: trimmed, case-folded, one
  leading `a`/`an`/`the`/`to`/`der`/`die`/`das`/`ein`/`eine` dropped) of one
  already kept for that language;
- `,`, `;` and a bare `/` are NOT split — `jdn./etw.` and `riktig, korrekt`
  survive as a single pill.

Applies to every note's `senses`, whatever the note's TYPE (SM7: a hidden
value is still migrated) — there is one `notes` table, so this is a plain
sweep over every row, not filtered by `type`.

A `definition[lang]` that is already a list (nothing should be, pre-deploy,
but defensive) is left as given. No note is deleted; row count is asserted
unchanged.

`downgrade` joins the lists back with " / " (SR2) — this migration, unlike
`5b8e2c7d1f43`, is reversible in the sense the operator asked for. It is
still lossy exactly where the upgrade was: a pill-equality duplicate the
upgrade dropped (SR1, e.g. "a duck" beside "duck") does not reappear.

Revision ID: a3f9c2d7e1b4
Revises: 5b8e2c7d1f43
Create Date: 2026-12-14 00:00:00.000000

"""
import json
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'a3f9c2d7e1b4'
down_revision: Union[str, None] = '5b8e2c7d1f43'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SPLIT = ' / '
JOIN = ' / '
# SR1: one leading article/"to" is ignored when comparing two pills.
PILL_ARTICLES = ('a', 'an', 'the', 'to', 'der', 'die', 'das', 'ein', 'eine')


def pill_key(text: str) -> str:
    """notes-schema "Pills compare ignoring case and a leading article":
    trimmed, case-folded, one leading article/"to" dropped. The shared
    equality rule — `a duck` and `duck` key the same."""
    key = ' '.join((text or '').split()).lower()
    for article in PILL_ARTICLES:
        prefix = f'{article} '
        if key.startswith(prefix) and len(key) > len(prefix):
            return key[len(prefix):]
    return key


def split_definition_value(value):
    """One definition[lang] value, split into pills (SR2). A string is
    split on " / " only; parts are trimmed, empty parts dropped, and a part
    whose pill-key equals one already kept is dropped too. A non-string
    value (already a list, e.g. a note written after deploy) is returned
    unchanged. Returns (pills, changed)."""
    if not isinstance(value, str):
        return value, False
    parts = [p.strip() for p in value.split(SPLIT)]
    out = []
    seen = set()
    for part in parts:
        if not part:
            continue
        key = pill_key(part)
        if key in seen:
            continue
        seen.add(key)
        out.append(part)
    return out, True


def split_senses(senses):
    """Returns (senses, changed) — a note whose senses need no change is
    returned untouched so its `updated_at` stays meaningful."""
    if not isinstance(senses, list):
        return senses, False
    changed = False
    out = []
    for sense in senses:
        if not isinstance(sense, dict):
            out.append(sense)
            continue
        definition = sense.get('definition')
        if not isinstance(definition, dict):
            out.append(sense)
            continue
        new_definition = {}
        sense_changed = False
        for lang, value in definition.items():
            pills, did_change = split_definition_value(value)
            new_definition[lang] = pills
            sense_changed = sense_changed or did_change
        if sense_changed:
            changed = True
            out.append({**sense, 'definition': new_definition})
        else:
            out.append(sense)
    return out, changed


def upgrade() -> None:
    bind = op.get_bind()
    before = bind.execute(sa.text('SELECT count(*) FROM notes')).scalar()

    rows = bind.execute(sa.text('SELECT id, senses FROM notes')).all()
    for note_id, senses in rows:
        new_senses, changed = split_senses(senses)
        if not changed:
            continue
        # updated_at is deliberately NOT bumped — a storage-shape move, not
        # an operator edit (same reasoning as 5b8e2c7d1f43 / f7a2c9d4e3b1).
        bind.execute(
            sa.text("UPDATE notes SET senses = CAST(:senses AS jsonb) WHERE id = :id"),
            {'senses': json.dumps(new_senses, ensure_ascii=False), 'id': note_id},
        )

    after = bind.execute(sa.text('SELECT count(*) FROM notes')).scalar()
    if after != before:
        raise RuntimeError(f'definition-pills migration changed the notes count ({before} -> {after}); aborting')


def join_senses(senses):
    if not isinstance(senses, list):
        return senses
    out = []
    for sense in senses:
        if not isinstance(sense, dict) or not isinstance(sense.get('definition'), dict):
            out.append(sense)
            continue
        joined = {
            lang: (JOIN.join(pills) if isinstance(pills, list) else pills)
            for lang, pills in sense['definition'].items()
        }
        out.append({**sense, 'definition': joined})
    return out


def downgrade() -> None:
    bind = op.get_bind()
    rows = bind.execute(sa.text('SELECT id, senses FROM notes')).all()
    for note_id, senses in rows:
        if not isinstance(senses, list) or not senses:
            continue
        bind.execute(
            sa.text("UPDATE notes SET senses = CAST(:senses AS jsonb) WHERE id = :id"),
            {'senses': json.dumps(join_senses(senses), ensure_ascii=False), 'id': note_id},
        )
