// The CI-job pattern (02-services.md): builder writes a row, picks it up,
// writes status back; builder's UI polls (task 4.12). No row at all is
// written for a no-op run (no newly-eligible notes anywhere, D91) — "no build_jobs row
// and no publish" is the spec's own wording for that case.
export async function createBuildJob(pool) {
  const { rows } = await pool.query(
    "INSERT INTO build_jobs (status, started_at) VALUES ('running', now()) RETURNING id"
  );
  return rows[0].id;
}

// `buildId` links this job to the batch it actually published (Run log UI —
// "Published b000012"); omitted only by the forecast/dry-run path, which
// never calls this at all.
export async function markSucceeded(pool, id, buildId) {
  await pool.query("UPDATE build_jobs SET status = 'succeeded', finished_at = now(), build_id = $2 WHERE id = $1", [
    id,
    buildId,
  ]);
}

// Surfaced in builder's UI (task 4.12) — most recent jobs first.
export async function recentBuildJobs(pool, limit = 10) {
  const { rows } = await pool.query(
    "SELECT id, status, requested_at, started_at, finished_at, error, build_id FROM build_jobs ORDER BY requested_at DESC LIMIT $1",
    [limit]
  );
  return rows;
}

export async function getBuildJob(pool, id) {
  const { rows } = await pool.query(
    "SELECT id, status, requested_at, started_at, finished_at, error, build_id FROM build_jobs WHERE id = $1",
    [id]
  );
  return rows[0] || null;
}

// AP1/task 4.1-4.2: trigger 4, the 2026-10-26 escape hatch, restated
// precisely rather than approximated by "has anything ever been minted".
// The regression it guards was a mint that committed successfully while the
// publish step that was supposed to follow it failed — so "minted content
// exists that no successful publish has shipped" is exactly "the most
// recent build job did not succeed". `null` (no build job has ever run)
// also reads as "nothing to retry" — there is no minted-but-unshipped
// content before the very first run.
export async function lastBuildUnsuccessful(pool) {
  const [last] = await recentBuildJobs(pool, 1);
  return !!last && last.status !== "succeeded";
}

export async function markFailed(pool, id, error) {
  await pool.query("UPDATE build_jobs SET status = 'failed', finished_at = now(), error = $1 WHERE id = $2", [
    String(error && error.message ? error.message : error),
    id,
  ]);
}
