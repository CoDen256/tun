-- builder-audio-log-and-projector-refine: two additive objects, both owned by
-- mjolnir-builder (the hub only runs the migration — it is the one migrating
-- service for this database). Nothing existing is altered or dropped.
--
-- audio_loudness_cache: sha256 -> measured integrated LUFS. A blob is
-- content-addressed, so its loudness can never change and an entry is never
-- invalidated (not even by the loudness RULE changing — the rule changes what
-- is decided from a measurement, never the measurement). A failed measurement
-- is never stored as a value.
CREATE TABLE audio_loudness_cache (
  sha256       TEXT PRIMARY KEY,
  lufs         REAL NOT NULL,
  measured_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- audio_lift_log: append-only, one row per card per publish in which the
-- loudness rule actually lifted that card's published clip. Self-contained:
-- both hashes are kept so an entry is auditionable without the card's
-- present state. No backfill — past lifts are deliberately not invented.
CREATE TABLE audio_lift_log (
  id               BIGSERIAL PRIMARY KEY,
  card_id          TEXT NOT NULL,
  build_id         TEXT NOT NULL,
  lifted_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  loudness_before  REAL,
  gain_db          REAL NOT NULL,
  loudness_after   REAL,
  source_sha256    TEXT NOT NULL,
  published_sha256 TEXT NOT NULL
);
CREATE INDEX audio_lift_log_build ON audio_lift_log (build_id, id);
CREATE INDEX audio_lift_log_recent ON audio_lift_log (id DESC);
