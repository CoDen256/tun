// builder-audio-log-and-projector-refine: the two small stores behind the
// Audio page — the permanent loudness measurement cache and the read side of
// the append-only lift log. (The log's WRITE lives in mint.js's
// `recordPublishedAudio`, in the same transaction that moves the card's
// published hash.)

// `{get, put}` for `ensureBlobsPresent`'s `loudnessCache`. Keyed by blob
// sha256, which is the content hash — so an entry can never go stale.
export function makeLoudnessCache(pool) {
  return {
    async get(sha256) {
      const { rows } = await pool.query("SELECT lufs FROM audio_loudness_cache WHERE sha256 = $1", [sha256]);
      return rows.length ? rows[0].lufs : null;
    },
    async put(sha256, lufs) {
      await pool.query(
        "INSERT INTO audio_loudness_cache (sha256, lufs) VALUES ($1, $2) ON CONFLICT (sha256) DO NOTHING",
        [sha256, lufs]
      );
    },
    // The derivation memo (025): pure functions of immutable inputs.
    async getMemo(kind, key) {
      const { rows } = await pool.query("SELECT value FROM audio_derivation_memo WHERE kind = $1 AND key = $2", [kind, key]);
      return rows.length ? rows[0].value : null;
    },
    async putMemo(kind, key, value) {
      await pool.query(
        "INSERT INTO audio_derivation_memo (kind, key, value) VALUES ($1, $2, $3) ON CONFLICT (kind, key) DO NOTHING",
        [kind, key, value]
      );
    },
  };
}

// The log grouped by build, newest build first, with each build's card
// count. Bounded to the most recent `buildLimit` builds (design: no
// pagination — a build that lifted the whole corpus is one group, and older
// history beyond the limit stays in the table untouched).
export async function readLiftLog(pool, { buildLimit = 20 } = {}) {
  const { rows: builds } = await pool.query(
    `SELECT build_id, count(*)::int AS card_count, min(lifted_at) AS lifted_at, max(id) AS last_id
     FROM audio_lift_log GROUP BY build_id ORDER BY max(id) DESC LIMIT $1`,
    [buildLimit]
  );
  if (builds.length === 0) return [];
  const { rows: entries } = await pool.query(
    `SELECT id, card_id, build_id, lifted_at, loudness_before, gain_db, loudness_after, source_sha256, published_sha256
     FROM audio_lift_log WHERE build_id = ANY($1) ORDER BY id`,
    [builds.map((b) => b.build_id)]
  );
  const byBuild = new Map(builds.map((b) => [b.build_id, { buildId: b.build_id, liftedAt: b.lifted_at, cardCount: b.card_count, entries: [] }]));
  for (const e of entries) {
    byBuild.get(e.build_id).entries.push({
      id: Number(e.id),
      cardId: e.card_id,
      liftedAt: e.lifted_at,
      loudnessBefore: e.loudness_before,
      gainDb: e.gain_db,
      loudnessAfter: e.loudness_after,
      sourceSha256: e.source_sha256,
      publishedSha256: e.published_sha256,
    });
  }
  return builds.map((b) => byBuild.get(b.build_id));
}
