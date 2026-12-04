// Regenerates the Lanvek brand assets from the single vector mark below (120x120 grid, centre of the artwork at 63/57):
//   static/favicon.svg, static/favicon.ico, static/apple-touch-icon.png,
//   static/brand/{logo-mark-light.svg, logo-mark-white.svg, avatar-light.png, avatar-dark.png}
// and writes tools/lanvek_symbol.txt, the <symbol> used inline by static/index.html and static/admin.html.
// Usage (Playwright installed): NODE_PATH=$(npm root -g) node tools/build_lanvek_brand.js
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '..');
const BACK = 'M24 38C24 25.8497 33.8497 16 46 16C52.5 16 58 20.5 58 27V74C58 86.1503 48.1503 96 36 96C29.3726 96 24 90.6274 24 84V38Z';
const FRONT = 'M38 27C38 20.9249 42.9249 16 49 16C55.0751 16 60 20.9249 60 27V68C60 72.4183 63.5817 76 68 76H91C97.0751 76 102 80.9249 102 87C102 93.0751 97.0751 98 91 98H62C48.7452 98 38 87.2548 38 74V27Z';
const DEFS = `<defs>
<linearGradient id="lanvek-back" x1="36" y1="18" x2="36" y2="96" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#3B49DF"/><stop offset="1" stop-color="#1E298A"/></linearGradient>
<linearGradient id="lanvek-front" x1="38" y1="24" x2="100" y2="96" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#FF5E3A"/><stop offset="1" stop-color="#FF9500"/></linearGradient>
<linearGradient id="lanvek-dot" x1="66" y1="42" x2="88" y2="64" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#FF8A00"/><stop offset="1" stop-color="#FF5232"/></linearGradient>
</defs>`;
const mark = (mono) => mono
  ? `<path d="${BACK}" fill="${mono}" fill-opacity=".55"/><path d="${FRONT}" fill="${mono}"/><circle cx="78" cy="52" r="11.5" fill="${mono}"/>`
  : `<path d="${BACK}" fill="url(#lanvek-back)"/><path d="${FRONT}" fill="url(#lanvek-front)"/><circle cx="78" cy="52" r="11.5" fill="url(#lanvek-dot)"/>`;
// the artwork spans x 24..102, y 16..98: centre it on a size x size tile and scale its longer side to `share` of the tile
const place = (size, share) => { const k = (size * share) / 82; return `translate(${size / 2} ${size / 2}) scale(${k.toFixed(5)}) translate(-63 -57)`; };
const tile = (inner) => `<rect x=".5" y=".5" width="47" height="47" rx="11" fill="#FFFFFF" stroke="#E2E8F0"/>\n<g transform="${place(48, 0.6)}">${inner}</g>`;

const write = (rel, s) => fs.writeFileSync(path.join(ROOT, rel), s);
write('static/favicon.svg', `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48">\n<title>Lanvek</title>\n${DEFS}\n${tile(mark())}\n</svg>\n`);
const bare = (inner, defs = '') => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="18 10 90 94">\n<title>Lanvek</title>\n${defs}\n${inner}\n</svg>\n`;
write('static/brand/logo-mark-light.svg', bare(mark(), DEFS));
write('static/brand/logo-mark-white.svg', bare(mark('#FFFFFF')));
write('tools/lanvek_symbol.txt', `<symbol id="logo-mark" viewBox="0 0 48 48">\n${DEFS}\n${tile(mark())}\n</symbol>\n`);

const page = (bg, size, share, radius, inner) => `<!doctype html><meta charset="utf-8"><style>html,body{margin:0}body{width:${size}px;height:${size}px;background:${bg};${radius ? `border-radius:${radius}px;overflow:hidden;` : ''}}svg{display:block}</style>
<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}">${DEFS}<g transform="${place(size, share)}">${inner}</g></svg>`;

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
