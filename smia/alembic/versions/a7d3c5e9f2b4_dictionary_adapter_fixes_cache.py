"""dictionary-adapter-fixes: purge the stale dict.cc / ordbokene cache rows

`dictionary-adapter-fixes` (DA1-DA5) changes what dict.cc and ordbokene
answer on `/definitions` and `/expressions` (complement senses, the "Se:"
leak, every `brukt som <pos>` spelling, relation placeholders, the gloss
rule, `<…>` marks, nested gender marks), and what dict.cc answers on `/tts`
(`gull <Au>` is an exact match now). Rows cached before the change describe
the old shape and would be served forever, so they are deleted.

Scoped to exactly the affected (kind, provider) pairs rather than bumping a
kind-wide cache version: a kind-wide bump would also re-run every other
provider of `/tts`, `elevenlabs` among them, which costs a paid synthesis
per word. The cache is disposable; nothing else is touched.

Runs after the service is already serving (D157), so for the few seconds
between boot and this migration an old row can still be served — the same
window every earlier cache purge had.

Revision ID: a7d3c5e9f2b4
Revises: b8d2e4f6a1c3
"""

from typing import Sequence, Union

from alembic import op

revision: str = "a7d3c5e9f2b4"
down_revision: Union[str, None] = "b8d2e4f6a1c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "DELETE FROM lookup_cache WHERE "
        "(kind IN ('definitions', 'expressions') "
        " AND provider IN ('dictcc_api', 'dictcc_static', 'ordbokene')) "
        "OR (kind = 'tts' AND provider = 'dictcc_api')"
    )


def downgrade() -> None:
    # Nothing to restore: the purged rows are a cache. The previous code
    # simply re-fills them in its own shape on the next lookup.
    pass
