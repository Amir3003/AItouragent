// Regenerates the Lanvek AI brand assets from the single vector mark below (120x120 grid, centre of the artwork at 59.5/59.5):
//   static/favicon.svg, static/favicon.ico, static/apple-touch-icon.png,
//   static/brand/{logo-mark-light.svg, logo-mark-white.svg, avatar-light.png, avatar-dark.png}
// and writes tools/lanvek_symbol.txt, the <symbol> used inline by static/index.html and static/admin.html.
// Usage (Playwright installed): NODE_PATH=$(npm root -g) node tools/build_lanvek_brand.js
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '..');
// Variation 01.A: one solid L (rounded foot) + a thick coral-to-orange arrow that hooks in under the stem, crosses it diagonally and takes off to the upper right.
const L_PATH = 'M35 21H50.6V80H80C86.6 80 91.5 85 91.5 91C91.5 95 88 98 84 98H35Z';
const ARROW = 'M15 64C17 90 56 90 94 42.6L100.8 48.2L104 21L78.7 29.6L83 33.2C50 56 20 76 15 64Z';
const DEFS = `<defs>
<linearGradient id="lanvek-l" x1="35" y1="21" x2="75" y2="98" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#3B49DF"/><stop offset="1" stop-color="#1D267D"/></linearGradient>
<linearGradient id="lanvek-a" x1="15" y1="64" x2="104" y2="21" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#FF5E3A"/><stop offset="1" stop-color="#FF9500"/></linearGradient>
</defs>`;
// dark grounds (avatar-dark only): same hues, but the lower half of the L is lifted so it does not melt into the navy background
const DEFS_DARK = DEFS.replace('stop-color="#1D267D"', 'stop-color="#3341B8"').replace('stop-color="#3B49DF"', 'stop-color="#5565F2"');
const mark = (mono) => mono
  ? `<path d="${L_PATH}" fill="${mono}" fill-opacity=".55"/><path d="${ARROW}" fill="${mono}"/>`
  : `<path d="${L_PATH}" fill="url(#lanvek-l)"/><path d="${ARROW}" fill="url(#lanvek-a)"/>`;
// the artwork spans x 15..104, y 21..98 (centre 59.5/59.5); centre it on a size x size tile and scale its longer side (89) to `share` of the tile
const place = (size, share) => { const k = (size * share) / 89; return `translate(${size / 2} ${size / 2}) scale(${k.toFixed(5)}) translate(-59.5 -59.5)`; };
const tile = (inner) => `<rect x=".5" y=".5" width="47" height="47" rx="11" fill="#FFFFFF" stroke="#E2E8F0"/>\n<g transform="${place(48, 0.6)}">${inner}</g>`;

const write = (rel, s) => fs.writeFileSync(path.join(ROOT, rel), s);
write('static/favicon.svg', `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48">\n<title>Lanvek AI</title>\n${DEFS}\n${tile(mark())}\n</svg>\n`);
const bare = (inner, defs = '') => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="7.5 7.5 104 104">\n<title>Lanvek AI</title>\n${defs}\n${inner}\n</svg>\n`;
write('static/brand/logo-mark-light.svg', bare(mark(), DEFS));
write('static/brand/logo-mark-white.svg', bare(mark('#FFFFFF')));
write('tools/lanvek_symbol.txt', `<symbol id="logo-mark" viewBox="0 0 48 48">\n${DEFS}\n${tile(mark())}\n</symbol>\n`);

const page = (bg, size, share, radius, inner, defs = DEFS) => `<!doctype html><meta charset="utf-8"><style>html,body{margin:0}body{width:${size}px;height:${size}px;background:${bg};${radius ? `border-radius:${radius}px;overflow:hidden;` : ''}}svg{display:block}</style>
<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}">${defs}<g transform="${place(size, share)}">${inner}</g></svg>`;

function ico(pngs) {                                                // PNG-in-ICO container
  const head = Buffer.alloc(6); head.writeUInt16LE(1, 2); head.writeUInt16LE(pngs.length, 4);
  let off = 6 + 16 * pngs.length; const dir = [];
  for (const { size, buf } of pngs) {
    const e = Buffer.alloc(16); e[0] = size; e[1] = size; e.writeUInt16LE(1, 4); e.writeUInt16LE(32, 6); e.writeUInt32LE(buf.length, 8); e.writeUInt32LE(off, 12);
    dir.push(e); off += buf.length;
  }
  return Buffer.concat([head, ...dir, ...pngs.map((p) => p.buf)]);
}

(async () => {
  const b = await chromium.launch();
  const shot = async (html, size, omitBg) => {
    const p = await b.newPage({ viewport: { width: size, height: size } });
    await p.setContent(html); const buf = await p.screenshot({ omitBackground: !!omitBg, type: 'png' }); await p.close(); return buf;
  };
  fs.writeFileSync(path.join(ROOT, 'static/brand/avatar-light.png'), await shot(page('#F8FAFC', 1024, 0.5, 0, mark()), 1024));
  fs.writeFileSync(path.join(ROOT, 'static/brand/avatar-dark.png'), await shot(page('#0B1F3A', 1024, 0.5, 0, mark(), DEFS_DARK), 1024));
  fs.writeFileSync(path.join(ROOT, 'static/apple-touch-icon.png'), await shot(page('#FFFFFF', 180, 0.56, 0, mark()), 180));
  const icos = [];
  for (const s of [16, 32, 48]) icos.push({ size: s, buf: await shot(page('#FFFFFF', s, 0.66, Math.round(s * 0.23), mark()), s, true) });
  fs.writeFileSync(path.join(ROOT, 'static/favicon.ico'), ico(icos));
  await b.close();
  console.log('brand assets written');
})();
