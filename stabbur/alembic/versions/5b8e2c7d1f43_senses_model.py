"""the senses model (stabbur-senses-model SM10) — once, in place

- `lemma` is renamed to `headword`; values are kept exactly as they are
  (adding `å` to old verbs is the later normalisation package's job, SM8).
- `senses` and `unsorted_examples` (JSONB arrays, default []) are added.
- Word and expression notes: every `translations` row and every `examples`
  sentence fold into ONE sense. `definition[lang]` is that language's rows
  joined with " / " in stored order; the sense's `examples` are the old
  sentences as {nb: sentence}, in order. `translations` is then emptied.
  A note with neither gets no sense.
- Listening, pronunciation and grammar notes: `examples` are DELETED
  (operator-approved data removal, 2026-12-10); `translations` untouched.
- The `examples` column is dropped.
- No note is deleted: the row count is asserted equal before and after.

`downgrade` refuses — the fold is lossy in reverse (which row was which
translation, which examples were deleted) and the operator ruled it one-way.

Revision ID: 5b8e2c7d1f43
Revises: 4a7d9e1c2b36
Create Date: 2026-12-10 00:00:00.000000

"""
import json
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '5b8e2c7d1f43'
down_revision: Union[str, None] = '4a7d9e1c2b36'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SENSE_TYPES = ('word', 'expression')
JOIN = ' / '


def fold_into_sense(translations, examples):
    """SM10's fold, as a pure function (tests import it). Returns the one
    sense, or None for a note with no translation text and no example."""
    definition = {}
    for row in translations or []:
        if not isinstance(row, dict):
            continue
        text = (row.get('text') or '').strip()
        if not text:
            continue
        # lowercased and trimmed: `EN` and `en` are one language, not two keys
        lang = (row.get('lang') or '').strip().lower()
        definition[lang] = f"{definition[lang]}{JOIN}{text}" if lang in definition else text
    sentences = [
        {'nb': e.strip()} for e in (examples or []) if isinstance(e, str) and e.strip()
    ]
    if not definition and not sentences:
        return None
    sense = {'definition': definition, 'examples': sentences}
    return sense


def upgrade() -> None:
    bind = op.get_bind()
    before = bind.execute(sa.text('SELECT count(*) FROM notes')).scalar()

    op.alter_column('notes', 'lemma', new_column_name='headword')
    op.add_column('notes', sa.Column('senses', postgresql.JSONB(), nullable=False, server_default='[]'))
    op.add_column(
        'notes', sa.Column('unsorted_examples', postgresql.JSONB(), nullable=False, server_default='[]')
    )

    rows = bind.execute(
        sa.text('SELECT id, type, translations, examples FROM notes WHERE type IN :types')
        .bindparams(sa.bindparam('types', expanding=True)),
        {'types': list(SENSE_TYPES)},
    ).all()
    for note_id, _type, translations, examples in rows:
        sense = fold_into_sense(translations, examples)
        # updated_at is deliberately NOT bumped: this is a storage move, not
        # an edit, and a `since` pull should not see every note as changed.
        bind.execute(
            sa.text(
                "UPDATE notes SET senses = CAST(:senses AS jsonb), translations = '[]'::jsonb WHERE id = :id"
            ),
            {'senses': json.dumps([sense] if sense else [], ensure_ascii=False), 'id': note_id},
        )

    # Listening, pronunciation and grammar: examples deleted with the column
    # (operator-approved); their translations are not touched.
    op.drop_column('notes', 'examples')

    after = bind.execute(sa.text('SELECT count(*) FROM notes')).scalar()
    if after != before:
        raise RuntimeError(f'senses migration changed the notes count ({before} -> {after}); aborting')


def downgrade() -> None:
    raise RuntimeError(
        'the senses migration (5b8e2c7d1f43) is one-way: translations folded into senses and the '
        'examples deleted on listening/pronunciation/grammar notes cannot be restored. Restore the '
        'pre-migration database dump instead.'
    )
