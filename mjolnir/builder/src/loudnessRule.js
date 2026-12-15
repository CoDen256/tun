// AP3/task 3.1: the loudness rule, persisted alongside `builder_config`'s
// `schedule` (D-H3's own pattern) — a different key in the same table, read
// fresh on every use so a rule change takes effect on the very next publish
// with no process restart (D165: the stored row is authoritative, a `.env`
// value would only ever be a first-boot seed, and this rule has no `.env`
// seed at all — the defaults below ARE the seed).
import { DEFAULT_LOUDNESS_RULE } from "./audioSnapshot.js";

export { DEFAULT_LOUDNESS_RULE };

export async function getLoudnessRule(pool) {
  const { rows } = await pool.query("SELECT value FROM builder_config WHERE key = 'audio_rule'");
  if (rows.length === 0) return { ...DEFAULT_LOUDNESS_RULE };
  // Merge over the defaults rather than trusting the stored row alone — a
  // rule saved before a later change added a fifth number (none exists
  // today, but the same guard costs nothing) would otherwise read as
  // `undefined` for the missing one instead of falling back.
  return { ...DEFAULT_LOUDNESS_RULE, ...rows[0].value };
}

export async function setLoudnessRule(pool, rule) {
  const merged = {
    liftFloor: Number(rule.liftFloor),
    target: Number(rule.target),
    maxGain: Number(rule.maxGain),
    silenceFloor: Number(rule.silenceFloor),
  };
  for (const [key, value] of Object.entries(merged)) {
    if (!Number.isFinite(value)) throw new Error(`loudness rule's "${key}" must be a number, got ${rule[key]}`);
  }
  await pool.query(
    "INSERT INTO builder_config (key, value) VALUES ('audio_rule', $1) ON CONFLICT (key) DO UPDATE SET value = $1",
    [JSON.stringify(merged)]
  );
  return merged;
}
