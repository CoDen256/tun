// The archive listing against a real temporary git repository. `git` is
// wrapped by a script on PATH that records every call, so "computed nothing"
// is observed from the outside rather than through a hook in the code.
import test from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "backup-console-"));
const clone = path.join(tmp, "clone");
const bin = path.join(tmp, "bin");
const callLog = path.join(tmp, "calls");
const failFlag = path.join(tmp, "fail-patches");
fs.mkdirSync(path.join(clone, "userdata"), { recursive: true });
fs.mkdirSync(bin);

const realGit = execFileSync("sh", ["-c", "command -v git"], { encoding: "utf8" }).trim();
const git = (...args) => execFileSync(realGit, ["-C", clone, ...args], { encoding: "utf8" });

fs.writeFileSync(path.join(bin, "git"), `#!/bin/sh
printf '%s\\n' "$*" | tr -d '\\036\\037' >> '${callLog}'
case " $* " in *" -p "*) if [ -e '${failFlag}' ]; then echo 'patch refused' >&2; exit 1; fi ;; esac
exec '${realGit}' "$@"
`, { mode: 0o755 });
process.env.PATH = `${bin}:${process.env.PATH}`;
process.env.BACKUP_CLONE_DIR = clone;
const { accountHistory } = await import("../src/state.js");

test.after(() => fs.rmSync(tmp, { recursive: true, force: true }));

// The git calls made by `fn`, split into all of them and those that diff.
async function callsDuring(fn) {
  fs.writeFileSync(callLog, "");
  const result = await fn();
  const all = fs.readFileSync(callLog, "utf8").split("\n").filter(Boolean);
  return { result, all, patches: all.filter((c) => / -p /.test(c)) };
}

let clock = 1_790_000_000;
function commitDoc(uid, sessions, cards) {
  const lines = cards.map((id) => `        {\n            "ID": "${id}"\n        }`).join(",\n");
  fs.writeFileSync(
    path.join(clone, "userdata", `${uid}.json`),
    `{\n    "totalCards": [\n${lines}\n    ],\n    "completedSessions": ${sessions}\n}\n`
  );
  return commitAll(`backup ${uid} ${sessions}`);
}
function commitAll(subject) {
  clock += 3600;
  git("add", "-A");
  execFileSync(realGit, ["-C", clone, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", subject], {
    env: { ...process.env, GIT_AUTHOR_DATE: `${clock} +0000`, GIT_COMMITTER_DATE: `${clock} +0000` },
  });
  return git("rev-parse", "HEAD").trim();
}
git("init", "-q");

test("lists each version with what it changed, the first one included, newest first", async () => {
  const first = commitDoc("a", 1, ["C1", "C2"]);
  commitDoc("other", 5, ["C9"]); // must not appear in a's listing
  const second = commitDoc("a", 2, ["C1", "C2", "C3"]);
  const short = (sha) => git("rev-parse", "--short", sha).trim();

  // What the single `git log -p` call this replaced returned.
  assert.deepEqual(await accountHistory("a"), {
    ok: true,
    uid: "a",
    file: "userdata/a.json",
    present: true,
    commits: [
      {
        sha: second, short: short(second), epoch: 1_790_010_800, subject: "backup a 2",
        added: 4, deleted: 1, cardsAdded: 1, cardsRemoved: 0,
        fields: { completedSessions: { from: "1", to: "2" } }, created: false,
      },
      {
        sha: first, short: short(first), epoch: 1_790_003_600, subject: "backup a 1",
        added: 11, deleted: 0, cardsAdded: 2, cardsRemoved: 0,
        fields: { totalCards: { from: null, to: "(structure)" }, completedSessions: { from: null, to: "1" } }, created: true,
      },
    ],
    truncated: false,
  });
});

test("a second listing diffs nothing; one new commit diffs only that commit", async () => {
  commitDoc("b", 1, ["C1"]);
  commitDoc("b", 2, ["C1"]);
  const one = await callsDuring(() => accountHistory("b"));
  assert.equal(one.patches.length, 1);

  const two = await callsDuring(() => accountHistory("b"));
  assert.equal(two.patches.length, 0);
  assert.deepEqual(two.result, one.result);

  const sha = commitDoc("b", 3, ["C1"]);
  const three = await callsDuring(() => accountHistory("b"));
  assert.equal(three.patches.length, 1);
  assert.deepEqual(three.patches[0].match(/[0-9a-f]{40}/g), [sha]);
  assert.deepEqual(three.result.commits[0].fields.completedSessions, { from: "2", to: "3" });
  assert.deepEqual(three.result.commits.slice(1), one.result.commits);
});

test("simultaneous listings share one computation", async () => {
  commitDoc("c", 1, ["C1"]);
  commitDoc("c", 2, ["C1"]);
  const { result, patches } = await callsDuring(() => Promise.all([accountHistory("c"), accountHistory("c")]));
  assert.equal(patches.length, 1);
  assert.equal(result[0].commits.length, 2);
  assert.deepEqual(result[0], result[1]);
});

test("a failed computation is reported and not remembered", async () => {
  commitDoc("d", 1, ["C1"]);
  fs.writeFileSync(failFlag, "");
  const failed = await accountHistory("d");
  fs.rmSync(failFlag);
  assert.equal(failed.ok, false);
  assert.match(failed.reason, /patch refused/);

  const { result, patches } = await callsDuring(() => accountHistory("d"));
  assert.equal(result.ok, true);
  assert.equal(result.commits[0].created, true);
  assert.equal(patches.length, 1);
});

test("summaries: false computes no diff, and a pruned account is listed but not present", async () => {
  commitDoc("e", 1, ["C1"]);
  fs.rmSync(path.join(clone, "userdata", "e.json"));
  const pruned = commitAll("prune e");
  const { result, patches } = await callsDuring(() => accountHistory("e", { summaries: false }));
  assert.equal(patches.length, 0);
  assert.equal(result.present, false);
  assert.deepEqual(result.commits.map((c) => Object.keys(c)), [["sha", "short", "epoch", "subject"], ["sha", "short", "epoch", "subject"]]);
  assert.equal(result.commits[0].sha, pruned);
});

test("GET /api/exports/history honours summaries=0", async (t) => {
  process.env.INTERNAL_TOKEN ||= "test-token";
  const { createServer } = await import("../src/server.js");
  const server = createServer();
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  t.after(() => server.close());
  commitDoc("f", 1, ["C1"]);
  const get = (query) => fetch(`http://127.0.0.1:${server.address().port}/api/exports/history?uid=f${query}`, {
    headers: { "X-Tun-Operator": "1", Connection: "close" },
  }).then((r) => r.json());

  const bare = await callsDuring(() => get("&summaries=0"));
  assert.equal(bare.patches.length, 0);
  assert.equal(bare.result.commits.length, 1);
  const full = await callsDuring(() => get(""));
  assert.equal(full.patches.length, 1);
  assert.equal(full.result.commits[0].cardsAdded, 1);
});
