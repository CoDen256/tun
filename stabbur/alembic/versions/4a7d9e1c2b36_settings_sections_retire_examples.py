"""settings sections; retire the examples settings and prefill_timing

stabbur-senses-model (tasks 2.2, 3.5, 3.7, 4.5, 6.3). Runs BEFORE the senses
migration so that one stays the head: `alembic downgrade -1` from head then
reaches the senses migration and refuses (SM-A06).

- Five nullable JSONB columns, one per Settings section (prefill,
  definitions, ipa, audio, expressions). NULL means "every default"; the
  defaults live in settings_store.py (operator-settings D2).
- `prefill_timing` ("on_open"/"on_demand") was Triage's prefill-on-open. It
  becomes `prefill_prefs.on_open.triage`, carried over when it was set, and
  the column is dropped so the value lives in one place.
- `/examples` is gone from smia (senses-and-expressions), so its three
  settings and their CHECKs are dropped (task 3.7).

Revision ID: 4a7d9e1c2b36
Revises: d94c7e2b5a81
Create Date: 2026-12-10 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '4a7d9e1c2b36'
down_revision: Union[str, None] = 'd94c7e2b5a81'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SECTIONS = ('prefill_prefs', 'definitions_prefs', 'ipa_prefs', 'audio_prefs', 'expressions_prefs')


def upgrade() -> None:
    for name in SECTIONS:
        op.add_column('settings', sa.Column(name, postgresql.JSONB(), nullable=True))
    op.execute(
        "UPDATE settings SET prefill_prefs = jsonb_build_object('on_open', "
        "jsonb_build_object('triage', prefill_timing <> 'on_demand')) "
        "WHERE prefill_timing IS NOT NULL"
    )
    op.drop_constraint('ck_settings_prefill_timing', 'settings', type_='check')
    op.drop_column('settings', 'prefill_timing')

    op.drop_constraint('ck_settings_examples_count_within_sheet_count', 'settings', type_='check')
    op.drop_constraint('ck_settings_examples_sheet_count', 'settings', type_='check')
    op.drop_constraint('ck_settings_examples_max_providers', 'settings', type_='check')
    op.drop_constraint('ck_settings_examples_count', 'settings', type_='check')
    op.drop_column('settings', 'examples_sheet_count')
    op.drop_column('settings', 'examples_max_providers')
    op.drop_column('settings', 'examples_count')


def downgrade() -> None:
    # The examples values are not recoverable (they were dropped); the
    # columns come back NULL, which reads as their old defaults.
    op.add_column('settings', sa.Column('examples_count', sa.Integer(), nullable=True))
    op.add_column('settings', sa.Column('examples_max_providers', sa.Integer(), nullable=True))
    op.add_column('settings', sa.Column('examples_sheet_count', sa.Integer(), nullable=True))
    op.create_check_constraint(
        'ck_settings_examples_count', 'settings', 'examples_count IS NULL OR examples_count BETWEEN 1 AND 10'
    )
    op.create_check_constraint(
        'ck_settings_examples_max_providers', 'settings',
        'examples_max_providers IS NULL OR examples_max_providers BETWEEN 1 AND 10',
    )
    op.create_check_constraint(
        'ck_settings_examples_sheet_count', 'settings',
        'examples_sheet_count IS NULL OR examples_sheet_count BETWEEN 1 AND 10',
    )
    op.create_check_constraint(
        'ck_settings_examples_count_within_sheet_count', 'settings',
        'examples_count IS NULL OR examples_sheet_count IS NULL OR examples_count <= examples_sheet_count',
    )
    op.add_column('settings', sa.Column('prefill_timing', sa.Text(), nullable=True))
    op.create_check_constraint(
        'ck_settings_prefill_timing', 'settings',
        "prefill_timing IS NULL OR prefill_timing IN ('on_open', 'on_demand')",
    )
    op.execute(
        "UPDATE settings SET prefill_timing = CASE WHEN (prefill_prefs->'on_open'->>'triage')::boolean "
        "THEN 'on_open' ELSE 'on_demand' END WHERE prefill_prefs->'on_open' ? 'triage'"
    )
    for name in SECTIONS:
        op.drop_column('settings', name)
