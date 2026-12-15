-- builder-audio-and-publish-fixes (AP3/AP5): per-card record of the audio
-- actually shipped, so AP1's trigger 3 ("would this card's audio resolve to
-- a different hash than the one last published") and the Ship strips
-- drawer/Audio page can both read it without re-deriving every clip on
-- every page render. Mirrors `audio_sha256` (added task 4.10, P4) in being
-- added once a real need surfaced rather than part of the original schema.
ALTER TABLE card_slots ADD COLUMN published_audio_sha256 TEXT;
ALTER TABLE card_slots ADD COLUMN published_loudness_before REAL;
ALTER TABLE card_slots ADD COLUMN published_loudness_after REAL;
ALTER TABLE card_slots ADD COLUMN published_gain_db REAL;
ALTER TABLE card_slots ADD COLUMN audio_lifted BOOLEAN NOT NULL DEFAULT FALSE;
-- The build id of the publish that most recently changed this card's final
-- (post-trim/transcode/lift) audio hash — compared against the most recent
-- successful build id to decide whether THIS publish, specifically, is what
-- changed it, which is what the ship-strips marker (AP5) reports.
ALTER TABLE card_slots ADD COLUMN audio_changed_at_build TEXT;

-- AP2: a scheduled tick that decided not to publish. Deliberately not a
-- build_jobs row — that table's contract is phases and an outcome, and a
-- no-op tick has neither (design.md AP2). A separate, append-only log so a
-- quiet scheduler is distinguishable from a stopped one.
CREATE TABLE no_op_ticks (
  id      SERIAL PRIMARY KEY,
  at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  reason  TEXT NOT NULL
);
