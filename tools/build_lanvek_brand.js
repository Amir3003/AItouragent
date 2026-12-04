// Regenerates the Lanvek AI brand assets from the single vector mark below (120x120 grid, centre of the artwork at 58/59.5):
//   static/favicon.svg, static/favicon.ico, static/apple-touch-icon.png,
//   static/brand/{logo-mark-light.svg, logo-mark-white.svg, avatar-light.png, avatar-dark.png}
// and writes tools/lanvek_symbol.txt, the <symbol> used inline by static/index.html and static/admin.html.
// Usage (Playwright installed): NODE_PATH=$(npm root -g) node tools/build_lanvek_brand.js
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '..');
// Variation 01.A, refined: a slim L with softly rounded top and a shaded bend (3D fold) + a light coral-to-orange arrow that hooks under the stem, crosses it diagonally and lifts off to the upper right.
const L_PATH = 'M36 26C36 23 38 21 41 21H44.5C47.5 21 49.5 23 49.5 26V82H80C86.6 82 91.5 86.5 91.5 90C91.5 94.5 88.5 98 84 98H38Q36 98 36 96Z';
const ARROW = 'M15 64C17 90 56 90 94.1 42.5L98.4 46.15L100.9 24.9L81.1 31.65L84 34.1C50 56 20 76 15 64Z';
const DEFS = `<defs>
<linearGradient id="lanvek-l" x1="36" y1="21" x2="80" y2="98" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#4F46E5"/><stop offset="1" stop-color="#2563EB"/></linearGradient>
<linearGradient id="lanvek-a" x1="15" y1="64" x2="104" y2="21" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#FF5E3A"/><stop offset="1" stop-color="#FF9500"/></linearGradient>
<radialGradient id="lanvek-fold" cx="49.5" cy="82" r="17" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#1B1A6E" stop-opacity=".5"/><stop offset="1" stop-color="#1B1A6E" stop-opacity="0"/></radialGradient>
<linearGradient id="lanvek-shade" x1="0" y1="82" x2="0" y2="98" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#1B1A6E" stop-opacity="0"/><stop offset="1" stop-color="#1B1A6E" stop-opacity=".28"/></linearGradient>
</defs>`;
const STROKE = 'stroke-width="1.6" stroke-linejoin="round"';   // softens the arrow corners
const mark = (mono) => mono
  ? `<path d="${L_PATH}" fill="${mono}" fill-opacity=".55"/><path d="${ARROW}" fill="${mono}" stroke="${mono}" ${STROKE}/>`
  : `<path d="${L_PATH}" fill="url(#lanvek-l)"/><path d="${L_PATH}" fill="url(#lanvek-shade)"/><path d="${L_PATH}" fill="url(#lanvek-fold)"/><path d="${ARROW}" fill="url(#lanvek-a)" stroke="url(#lanvek-a)" ${STROKE}/>`;
// the artwork spans x 15..101, y 21..98 (centre 58/59.5); centre it on a size x size tile and scale its longer side (86) to `share` of the tile
const place = (size, share) => { const k = (size * share) / 86; return `translate(${size / 2} ${size / 2}) scale(${k.toFixed(5)}) translate(-58 -59.5)`; };
const tile = (inner) => `<rect x=".5" y=".5" width="47" height="47" rx="11" fill="#FFFFFF" stroke="#E2E8F0"/>\n<g transform="${place(48, 0.6)}">${inner}</g>`;

const write = (rel, s) => fs.writeFileSync(path.join(ROOT, rel), s);
write('static/favicon.svg', `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48">\n<title>Lanvek AI</title>\n${DEFS}\n${tile(mark())}\n</svg>\n`);
const bare = (inner, defs = '') => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="6 7.5 104 104">\n<title>Lanvek AI</title>\n${defs}\n${inner}\n</svg>\n`;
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
  fs.writeFileSync(path.join(ROOT, 'static/brand/avatar-dark.png'), await shot(page('#0B1F3A', 1024, 0.5, 0, mark()), 1024));
  fs.writeFileSync(path.join(ROOT, 'static/apple-touch-icon.png'), await shot(page('#FFFFFF', 180, 0.56, 0, mark()), 180));
  const icos = [];
  for (const s of [16, 32, 48]) icos.push({ size: s, buf: await shot(page('#FFFFFF', s, 0.66, Math.round(s * 0.23), mark()), s, true) });
  fs.writeFileSync(path.join(ROOT, 'static/favicon.ico'), ico(icos));
  await b.close();
  console.log('brand assets written');
})();
