#!/usr/bin/env node
// DEVELOPER-ONLY fixture loader (sync-rotation-and-insights, design D9).
//
// The dev cluster's `userdata` table holds twelve synthetic accounts of
// roughly 1 KB each. Nothing on the Insights page — charts, deck filtering,
// the ceiling logic — nor anything about a 2.47 MB raw document can be
// observed against those. This loads one real exported account document into
// the DEV cluster under a clearly-marked dev uid so the acceptance criteria
// have something to be checked against.
//
// This is NOT a migration and must never become one: it is run by hand, it
// refuses to run anywhere that does not look like a developer's loopback
// stack, and it refuses any uid that is not visibly a fixture.
//
//   docker compose exec -T mjolnir-hub \
//     node bin/load-dev-fixture.js --apply - \
//     < tun-backup/userdata/3wEnqPaPO2cSg2WOqNt6FXuZZvC3.json
//
// `-` reads the document from stdin (the backup DATA repo is deliberately not
// mounted into this container); a path argument is read from disk instead.
// Without --apply it only reports what it would write.
import fs from "node:fs";
import { getPool, closePool } from "../src/db.js";

const DEFAULT_UID = "dev-fixture-operator-account";

function usage() {
  console.error(
    "usage: node bin/load-dev-fixture.js [--apply] [--uid <dev-fixture-...>] <path|->\n" +
      "  (no --apply: reports what would be written, writes nothing)"
  );
  process.exitCode = 2;
}

// The one hard gate. A production stack serves its real public base; a
// developer's stack serves loopback. There is no flag to override this.
function refuseOutsideDev() {
  const base = process.env.TUN_PUBLIC_BASE || "";
  let host = "";
  try {
    host = new URL(base).hostname;
  } catch {
    host = "";
  }
  if (host === "localhost" || host === "127.0.0.1" || host === "::1") return;
  throw new Error(
    `refusing to run: TUN_PUBLIC_BASE is ${JSON.stringify(base)}, which is not a loopback dev stack. ` +
      "This script seeds a developer fixture and must never touch a real deployment."
  );
}

async function main() {
  const argv = process.argv.slice(2);
  const apply = argv.includes("--apply");
  const uidAt = argv.indexOf("--uid");
  const uid = uidAt === -1 ? DEFAULT_UID : argv[uidAt + 1];
  const positional = argv.filter((a, i) => a !== "--apply" && a !== "--uid" && i !== uidAt + 1);
  const source = positional[0];

  if (!source) return usage();
  if (!uid || !uid.startsWith("dev-fixture-")) {
    console.error(`refusing uid ${JSON.stringify(uid)}: a fixture uid must start with "dev-fixture-"`);
    process.exitCode = 2;
    return;
  }

  refuseOutsideDev();

  const raw = source === "-" ? fs.readFileSync(0, "utf8") : fs.readFileSync(source, "utf8");
  const doc = JSON.parse(raw);
  if (!doc || typeof doc !== "object" || !Array.isArray(doc.totalCards)) {
    throw new Error("the document does not look like a userdata export (no totalCards array)");
  }

  const byDeckId = new Map();
  for (const c of doc.totalCards) byDeckId.set(c.DECK_ID, (byDeckId.get(c.DECK_ID) || 0) + 1);
  console.log(`document: ${(Buffer.byteLength(raw) / 1e6).toFixed(2)} MB · ${doc.totalCards.length} occurrence rows · ${byDeckId.size} deck codes`);
  console.log(`  archivedCards=${doc.archivedCards} inProgressCards=${doc.inProgressCards} decksStatus=${(doc.decksStatus || []).length}`);
  console.log(`target uid: ${uid}`);

  if (!apply) {
    console.log("dry run — pass --apply to write");
    return;
  }

  const pool = getPool();
  await pool.query(
    `INSERT INTO userdata (device_id, doc, updated_at) VALUES ($1, $2, now())
     ON CONFLICT (device_id) DO UPDATE SET doc = EXCLUDED.doc, updated_at = now()`,
    [uid, doc]
  );
  const { rows } = await pool.query(
    "SELECT jsonb_array_length(doc->'totalCards') AS n, pg_column_size(doc) AS bytes FROM userdata WHERE device_id = $1",
    [uid]
  );
  console.log(`wrote ${uid}: ${rows[0].n} rows, ${rows[0].bytes} bytes stored`);
}

main()
  .catch((err) => {
    console.error(err.message || err);
    process.exitCode = 1;
  })
  .finally(() => closePool());
