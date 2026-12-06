"""
adapters/_examples.py — the shared `/examples` candidate contract
(design E1-E5).

Every candidate is

    {example, type, pos?, sense?, translations?, expression_examples?,
     audio?, source?}

- `example` (E1) — the field used to be `text`. The normaliser and the
  dedup operate on it.
- `type` (E3) is required and comes from ONE vocabulary shared by every
  provider: `expression` · `example` · `quotation` · `sentence`. stabbur
  stores only `example`.
- everything else is display-only; a field a provider cannot fill is
  omitted, never a placeholder. `translations` is `{en?, de?}` with
  same-sense texts joined `/` inside one language (E2).

**`limit` counts non-expression candidates only** (E5). Every provider
ranks expressions first, so a `limit` of 3-5 could otherwise be filled by
expressions alone and leave the caller's "other examples" count
unfillable. Expressions come back in full, capped at 10 per response.
"""

from __future__ import annotations

EXPRESSION = "expression"
EXAMPLE = "example"
QUOTATION = "quotation"
SENTENCE = "sentence"

TYPES = (EXPRESSION, EXAMPLE, QUOTATION, SENTENCE)

EXPRESSION_CAP = 10


def finish(candidates: list[dict], limit: int) -> dict:
    """E5's limit rule, plus the invariant that expressions lead."""
    expressions = [c for c in candidates if c.get("type") == EXPRESSION][:EXPRESSION_CAP]
    rest = [c for c in candidates if c.get("type") != EXPRESSION][: max(0, int(limit))]
    return {"candidates": expressions + rest}


def join_translations(values) -> str | None:
    """Same-sense texts within one language, joined `/` with no spaces —
    the separator `/translations` already uses (E2)."""
    kept = [v.strip() for v in values if v and v.strip()]
    kept = list(dict.fromkeys(kept))
    return "/".join(kept) if kept else None
