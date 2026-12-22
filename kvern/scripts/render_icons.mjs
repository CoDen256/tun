// kvern/scripts/render_icons.mjs — kvern's PWA icons (task 4.8), rendered
// from the one mark, libs/icons/kvern.svg (D169).
//
// bin/render-icon-png.mjs cannot do it: it understands straight-line paths
// only, and the millstone's spokes are quadratic curves. ore's answer was
// Playwright inside a container; this host has a Chrome and Playwright's
// bundled driver does not run on it (NixOS: the driver's greenlet wants a
// libstdc++ that is not on the default path), so this drives Chrome's own
// headless screenshot instead. No dependency at all, and the same result.
//
//   node kvern/scripts/render_icons.mjs
//   CHROME=/path/to/chrome node kvern/scripts/render_icons.mjs
//
// The PNGs are COMMITTED. This is how they were made, not a build step —
// there is no CI here to run it (D152).
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const ROOT = path.resolve(import.meta.dirname, "..", "..");
const OUT = path.join(ROOT, "kvern", "icons");
const CHROME = process.env.CHROME || "google-chrome";

const svg = fs
  .readFileSync(path.join(ROOT, "libs", "icons", "kvern.svg"), "utf8")
  .replace(/<!--[\s\S]*?-->/g, "")
  .trim()
  .replace("<svg ", '<svg style="width:100%;height:100%;display:block" ');

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "kvern-icons-"));
fs.mkdirSync(OUT, { recursive: true });

for (const [name, size, maskable] of [
  ["icon-192.png", 192, false],
  ["icon-512.png", 512, false],
  // maskable: the mark's own teal full-bleed behind it, the drawing inside
  // the 80% safe zone, so a circular mask never cuts the millstone.
  ["icon-maskable-512.png", 512, true],
]) {
  const inner = maskable
    ? `<div style="width:${size}px;height:${size}px;background:linear-gradient(135deg,#2bb3ad,#00595e);display:flex;align-items:center;justify-content:center"><div style="width:${size * 0.8}px;height:${size * 0.8}px">${svg}</div></div>`
    : `<div style="width:${size}px;height:${size}px">${svg}</div>`;
  const page = path.join(tmp, name + ".html");
  fs.writeFileSync(page, `<html><body style="margin:0;background:transparent">${inner}</body></html>`);
  const args = ["--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                `--screenshot=${path.join(OUT, name)}`, `--window-size=${size},${size}`];
  if (!maskable) args.push("--default-background-color=00000000");
  execFileSync(CHROME, [...args, "file://" + page], { stdio: "inherit" });
}
fs.rmSync(tmp, { recursive: true, force: true });
