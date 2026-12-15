// AP2/task 5: a scheduled tick that decided not to publish, recorded so a
// quiet scheduler is distinguishable from a stopped one (design.md AP2).
// Deliberately its own table, not a `build_jobs` row: that table's contract
// is phases and an outcome, and a tick that did nothing has neither.
export async function recordNoOpTick(pool, reason) {
  await pool.query("INSERT INTO no_op_ticks (reason) VALUES ($1)", [reason]);
}

export async function recentNoOpTicks(pool, limit = 20) {
  const { rows } = await pool.query("SELECT id, at, reason FROM no_op_ticks ORDER BY at DESC LIMIT $1", [limit]);
  return rows;
}
