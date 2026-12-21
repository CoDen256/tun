-- builder-audio-log-and-projector-refine: the other half of "each blob is
-- processed exactly once, ever". The loudness cache (024) removes the
-- ffmpeg MEASUREMENT on a second pass; what was left was one ffprobe per blob
-- (is it mp3?) and one ffmpeg gain-apply per lifted card — together most of a
-- warm pass. Both are pure functions of immutable, content-addressed inputs,
-- so they are memoised the same way and never invalidated:
--   kind 'mp3'  key <sha256>              value 'true' | 'false'
--   kind 'lift' key <pre-lift sha>:<gain in 1/100 dB>   value <lifted sha256>
-- An unreadable blob (ffprobe cannot parse it) is never stored. A 'lift' hit
-- is only trusted when the lifted file is actually on disk.
CREATE TABLE audio_derivation_memo (
  kind  TEXT NOT NULL,
  key   TEXT NOT NULL,
  value TEXT NOT NULL,
  PRIMARY KEY (kind, key)
);
