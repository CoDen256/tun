"""
db/models.py — what Øre remembers (ore-progress spec; design §7).

Two tables and nothing else:

  ore_answers   append-only, one row per answered item. Every progress view
                (accuracy, trend, weak pairs, confusion, history, By type) is
                computed from it on request; there are no denormalised
                counters until one is measured slow.
  ore_settings  ONE row (id = 1): the operator's settings, shared by every
                device (Øre is single-user, like shadow — D168).

Exercises are referenced by their stable Øre id (catalogue.stable_id), and
an answer keeps the words that were played and chosen rather than a pair
id, so history stays meaningful if a re-crawl shifts the reconstructed
pairs (design "Risks").
"""

from __future__ import annotations

from sqlalchemy import JSON, Boolean, CheckConstraint, Column, DateTime, Index, Integer, SmallInteger, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import declarative_base
from datetime import datetime, timezone


def _now():
    # Set by the app, to the microsecond, on BOTH tables: the reset cut-off
    # compares answer times with reset times, and SQLite's CURRENT_TIMESTAMP
    # (the unit tests) has one-second resolution.
    return datetime.now(timezone.utc)

Base = declarative_base()


class Answer(Base):
    __tablename__ = "ore_answers"

    id = Column(Integer, primary_key=True)
    at = Column(DateTime(timezone=True), nullable=False, default=_now, server_default=func.now(), index=True)
    round_id = Column(String(64), nullable=False, index=True)
    round_label = Column(Text)          # "Weak pairs", "… · misses"; NULL for a plain round
    round_len = Column(Integer, nullable=False)
    item = Column(Integer, nullable=False)  # position in the round, 0-based
    exercise_id = Column(String(32), nullable=False, index=True)
    mode = Column(String(16), nullable=False)
    target = Column(Text, nullable=False)   # the word / question / answer take the item is about
    # JSONB on Postgres (the migration); plain JSON lets the unit tests run on
    # SQLite without a cluster.
    pair = Column(JSON().with_variant(JSONB(), "postgresql"))  # the item's pair (or the options offered)
    played_word = Column(Text)
    played_dialect = Column(String(32))
    ref_dialect = Column(String(32))        # cross-dialect Match: the A/B reference dialect (null = same as played)
    played_voice = Column(String(1))        # M / F
    played_file = Column(Text)
    choice = Column(Text)                   # what was picked or typed
    grade = Column(SmallInteger)            # Record & compare: 0 miss, 1 close, 2 match
    correct = Column(Boolean, nullable=False)
    setting = Column(String(32))            # the dialect setting at the time, or "mixed"

    __table_args__ = (
        CheckConstraint("grade IS NULL OR grade BETWEEN 0 AND 2", name="ore_answers_grade_range"),
        # migration b1f2a3c4d5e6: the per-cell scan of progress per dialect
        Index("ix_ore_answers_cell", "exercise_id", "mode", "played_dialect", "at"),
    )


class Settings(Base):
    __tablename__ = "ore_settings"

    id = Column(SmallInteger, primary_key=True)
    dialect = Column(String(32), nullable=False)
    mixed = Column(Boolean, nullable=False)
    autoplay = Column(Boolean, nullable=False)
    round_len = Column(SmallInteger, nullable=False)
    theme = Column(String(8), nullable=False)
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        CheckConstraint("id = 1", name="ore_settings_single_row"),
        CheckConstraint("round_len IN (5, 10, 20)", name="ore_settings_round_len"),
        CheckConstraint("theme IN ('system', 'light', 'dark')", name="ore_settings_theme"),
    )


class PairReset(Base):
    """A cleared pair's progress (ore-progress-per-dialect design §3).

    Progress ignores answers up to `at` of the item's latest reset that is
    not undone; Undo sets `undone_at`. Answers are never deleted, so History,
    accuracy and backups keep them."""

    __tablename__ = "ore_pair_resets"

    id = Column(Integer, primary_key=True)
    exercise_id = Column(String(32), nullable=False)
    pair_key = Column(Text, nullable=False)
    at = Column(DateTime(timezone=True), nullable=False, default=_now, server_default=func.now())
    undone_at = Column(DateTime(timezone=True))

    __table_args__ = (Index("ix_ore_pair_resets_item", "exercise_id", "pair_key"),)
