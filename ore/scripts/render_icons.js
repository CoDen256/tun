// ore/scripts/render_icons.js — renders Øre's PWA icons (task 4.9) from the
// one mark, libs/icons/ore.svg (D169). bin/render-icon-png.mjs cannot: it
// understands straight-line paths only, and the ear is drawn with curves.
// So this rasterises the SVG with a real browser, in the Playwright image
// (no browser libraries on the host, and no CI to install them in — D152):
//
//   docker run --rm -v "$PWD":/repo:ro -v "$PWD/ore/icons":/out \
//     -v "$PWD/ore/scripts":/w -w /w mcr.microsoft.com/playwright:v1.49.1-noble \
//     sh -c 'npm i -s playwright@1.49.1 >/dev/null 2>&1; node render_icons.js'
//
// The PNGs are committed; this is how they were made, not a build step.
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const svg = fs.readFileSync('/repo/libs/icons/ore.svg', 'utf8');
  const b = await chromium.launch();
  for (const [name, size, mask] of [['icon-192.png',192,false],['icon-512.png',512,false],['icon-maskable-512.png',512,true]]) {
    const p = await b.newPage({ viewport: { width: size, height: size } });
    // maskable: full-bleed disc colour behind the mark, mark inside the 80% safe zone
    const inner = mask ? `<div style="width:${size}px;height:${size}px;background:linear-gradient(135deg,#8F87FF,#3B2FC9);display:flex;align-items:center;justify-content:center"><div style="width:${size*0.8}px;height:${size*0.8}px">${svg.replace('<svg ','<svg style="width:100%;height:100%" ')}</div></div>`
                      : `<div style="width:${size}px;height:${size}px">${svg.replace('<svg ','<svg style="width:100%;height:100%" ')}</div>`;
    await p.setContent(`<html><body style="margin:0;background:transparent">${inner}</body></html>`);
    await p.screenshot({ path: '/out/' + name, omitBackground: !mask, clip: { x: 0, y: 0, width: size, height: size } });
  }
  await b.close();
})();
