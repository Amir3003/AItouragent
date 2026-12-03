// Regenerates the Altolite AI brand assets from ONE hand-built vector definition (tools/mark_geometry.js):
//   static/favicon.svg, static/favicon.ico, static/apple-touch-icon.png,
//   static/brand/{logo-mark-light.svg, logo-mark-white.svg, avatar-light.png, avatar-dark.png, avatar-gradient.png, logo-showcase.png}
// plus tools/mark_metrics.json (measured framing of the avatars, asserted by the tests).
// Usage (Playwright + Pillow installed): NODE_PATH=$(npm root -g) node tools/build_brand.js
const fs = require('fs');
const os = require('os');
const path = require('path');
const { chromium } = require('playwright');
const G = require('./mark_geometry');

const ROOT = path.resolve(__dirname, '..');
const A_HEIGHT = 0.515;     // height of the letter A as a share of the avatar canvas
const FREE_FIELD = 0.22;    // free space between the mark and the edge of the canvas / circular crop

const paths = (arr) => arr.map((p) => `<path d="${p.d}"${p.evenodd ? ' fill-rule="evenodd"' : ''}/>`).join('');
const GRAD = '<linearGradient id="altolite-grad" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0EA5E9"/><stop offset="1" stop-color="#0284C7"/></linearGradient>';
const group = (id, arr) => `<g id="${id}" fill="currentColor" stroke="currentColor" stroke-width="${G.STROKE}" stroke-linejoin="round">${paths(arr)}</g>`;
const defs = `<defs>
${GRAD}
${group('altolite-wing', G.wing)}
${group('altolite-a', G.a)}
</defs>`;
// One flat colour per version: navy #0F172A for light backgrounds, white for dark / gradient ones.
const markUses = (colour, transform = '') => `<g${transform ? ` transform="${transform}"` : ''}>
<use href="#altolite-wing" color="${colour}"/>
<use href="#altolite-a" color="${colour}"/>
</g>`;

// ── raster measurement of the design (units -> pixels at 10 px/unit) ─────────────────────────────────────────────────
const U0 = -20, SPAN = 140, PX = 10;
async function measure(page, inner) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${SPAN * PX}" height="${SPAN * PX}" viewBox="${U0} ${U0} ${SPAN} ${SPAN}">${defs}${inner}</svg>`;
  return page.evaluate(async ({ svg, N }) => {
    const img = new Image();
    img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
    await img.decode();
    const c = document.createElement('canvas'); c.width = c.height = N;
    const ctx = c.getContext('2d'); ctx.drawImage(img, 0, 0, N, N);
    const d = ctx.getImageData(0, 0, N, N).data;
    let n = 0, sx = 0, sy = 0, x0 = 1e9, x1 = -1, y0 = 1e9, y1 = -1;
    const xs = [], ys = [];
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
      if (d[(y * N + x) * 4 + 3] > 127) { n++; sx += x; sy += y; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; if ((x + y) % 7 === 0) { xs.push(x); ys.push(y); } }
    }
    return { n, cx: sx / n, cy: sy / n, x0, x1, y0, y1, xs, ys };
  }, { svg, N: SPAN * PX });
}
const toUnits = (px) => px / PX + U0;


(async () => {
  const browser = await chromium.launch();
  const mp = await browser.newPage({ viewport: { width: 400, height: 400 } });
  const A = await measure(mp, markUses('#000').replace('<use href="#altolite-wing" color="#000"/>\n', ''));
  const ALL = await measure(mp, markUses('#000'));

  // ── avatars: the letter A is 52% of the canvas tall and its centre of mass sits exactly at (512, 512) ──
  const aH = (A.y1 - A.y0 + 1) / PX;                       // height of A in design units
  const s = (1024 * A_HEIGHT) / aH;                         // canvas px per design unit
  const acx = toUnits(A.cx + 0.5), acy = toUnits(A.cy + 0.5);
  const size = 1024 / s;
  const VB = `${(acx - size / 2).toFixed(4)} ${(acy - size / 2).toFixed(4)} ${size.toFixed(4)} ${size.toFixed(4)}`;
  const reach = Math.max(...ALL.xs.map((x, i) => Math.hypot(toUnits(x) - acx, toUnits(ALL.ys[i]) - acy))) * s;
  const box = {                                              // free space to each canvas edge, as a share of 1024
    left: (512 - (acx - toUnits(ALL.x0)) * s) / 1024, right: (512 - (toUnits(ALL.x1 + 1) - acx) * s) / 1024,
    top: (512 - (acy - toUnits(ALL.y0)) * s) / 1024, bottom: (512 - (toUnits(ALL.y1 + 1) - acy) * s) / 1024,
  };
  const metrics = {
    canvas: 1024, a_height_share: +(aH * s / 1024).toFixed(4), a_centroid_px: [512, 512],
    farthest_px_from_centre: +reach.toFixed(1), circle_free_share: +(1 - reach / 512).toFixed(4),
    box_free_share: Object.fromEntries(Object.entries(box).map(([k, v]) => [k, +v.toFixed(4)])),
    avatar_viewBox: VB,
  };
  fs.writeFileSync(path.join(__dirname, 'mark_metrics.json'), JSON.stringify(metrics, null, 1) + '\n');
  console.log(JSON.stringify(metrics));

  // ── tile (header, footer, favicon, touch icon): gradient + the whole mark, centred on its bounding box ──
  const bx = (toUnits(ALL.x0) + toUnits(ALL.x1 + 1)) / 2, by = (toUnits(ALL.y0) + toUnits(ALL.y1 + 1)) / 2;
  const span = Math.max(toUnits(ALL.x1 + 1) - toUnits(ALL.x0), toUnits(ALL.y1 + 1) - toUnits(ALL.y0));
  const k = (48 * 0.66) / span;
  const tf = `translate(${(24 - bx * k).toFixed(3)} ${(24 - by * k).toFixed(3)}) scale(${k.toFixed(5)})`;
  const tileBody = (r) => `<rect width="48" height="48" rx="${r}" fill="url(#altolite-grad)"/>\n${markUses('#FFFFFF', tf)}`;
  const wrap = (inner, vb = '0 0 48 48') => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${vb}">\n<title>Altolite AI</title>\n${defs}\n${inner}\n</svg>\n`;
  fs.mkdirSync(path.join(ROOT, 'static/brand'), { recursive: true });
  fs.writeFileSync(path.join(ROOT, 'static/favicon.svg'), wrap(tileBody(11)));
  const bare = (c) => wrap(markUses(c), `${(bx - span / 2 - 4).toFixed(2)} ${(by - span / 2 - 4).toFixed(2)} ${(span + 8).toFixed(2)} ${(span + 8).toFixed(2)}`);
  fs.writeFileSync(path.join(ROOT, 'static/brand/logo-mark-light.svg'), bare('#0F172A'));
  fs.writeFileSync(path.join(ROOT, 'static/brand/logo-mark-white.svg'), bare('#FFFFFF'));
  const symbol = `    <symbol id="logo-mark" viewBox="0 0 48 48">
      ${defs.replace(/\n/g, '\n      ')}
      ${tileBody(11).replace(/\n/g, '\n      ')}
    </symbol>`;
  const htmlPath = path.join(ROOT, 'static/index.html');
  let html = fs.readFileSync(htmlPath, 'utf8');
  html = html.replace(/ {4}<symbol id="logo-mark"[\s\S]*?<\/symbol>/, symbol);
  fs.writeFileSync(htmlPath, html);

  // ── avatars ──
  const avatar = (kind) => {
    const cfg = {
      light: { bg: 'background:#F8FAFC;', glow: 'radial-gradient(circle at 72% 22%, rgba(186,230,253,.85), transparent 58%), radial-gradient(circle at 18% 88%, rgba(224,242,254,.9), transparent 55%)', ink: '#0F172A' },
      dark: { bg: 'background:#0F172A;', glow: 'radial-gradient(circle at 70% 25%, rgba(45,212,191,.16), transparent 55%), radial-gradient(circle at 20% 85%, rgba(14,165,233,.16), transparent 55%)', ink: '#FFFFFF' },
      gradient: { bg: 'background:linear-gradient(135deg,#0EA5E9,#0284C7);', glow: 'radial-gradient(circle at 72% 20%, rgba(255,255,255,.22), transparent 50%)', ink: '#FFFFFF' },
    }[kind];
    return `<!doctype html><meta charset="utf-8"><style>html,body{margin:0}.a{width:1024px;height:1024px;${cfg.bg}position:relative;overflow:hidden}.a i{position:absolute;inset:0;background:${cfg.glow}}.a svg{position:absolute;inset:0;width:100%;height:100%}</style>
<div class="a"><i></i><svg viewBox="${VB}">${defs}${markUses(cfg.ink)}</svg></div>`;
  };

  const circle = (file) => `<div class="c"><img src="${file}"></div>`;
  const showcase = (urls) => `<!doctype html><meta charset="utf-8"><style>
*{box-sizing:border-box}body{margin:0;width:1600px;height:690px;background:#F8FAFC;color:#0F172A;font-family:"Space Grotesk","DejaVu Sans",Arial,sans-serif;padding:56px 64px}
h1{margin:0 0 4px;font-size:34px}p.s{margin:0 0 34px;color:#475569;font-size:17px}
.row{display:flex;gap:44px;align-items:flex-end;margin-bottom:38px}.card{text-align:center;font-size:15px;color:#334155}
.card img.sq{width:300px;height:300px;display:block;border-radius:0;box-shadow:0 10px 30px rgba(15,23,42,.18);margin-bottom:12px}
.c{width:132px;height:132px;border-radius:50%;overflow:hidden;margin:6px auto 8px;box-shadow:0 6px 18px rgba(15,23,42,.2)}.c img{width:100%;height:100%;display:block}
.tile{display:flex;gap:26px;align-items:flex-end}.tile svg{display:block;border-radius:22%;box-shadow:0 6px 16px rgba(2,132,199,.35)}
.lock{display:flex;align-items:center;gap:14px;font-size:34px;font-weight:700}.lock b{color:#0284C7}.lock svg{width:56px;height:56px;border-radius:14px;box-shadow:0 6px 16px rgba(2,132,199,.35)}
.lab{font-size:15px;color:#475569;margin-bottom:10px}
</style>
<h1>Altolite AI — brand pack</h1><p class="s">Hand-built vector mark (smooth Bézier curves): one flat colour per version, three 1024×1024 avatars (square, no rounding — Telegram and Instagram crop to a circle).</p>
<svg width="0" height="0" style="position:absolute">${defs}</svg>
<div class="row">
 <div class="card"><img class="sq" src="${urls.light}">${circle(urls.light)}avatar-light.png</div>
 <div class="card"><img class="sq" src="${urls.dark}">${circle(urls.dark)}avatar-dark.png</div>
 <div class="card"><img class="sq" src="${urls.gradient}">${circle(urls.gradient)}avatar-gradient.png</div>
 <div>
  <div class="lab">Header lockup</div>
  <div class="lock"><svg viewBox="0 0 48 48">${tileBody(11)}</svg><span>Altolite<b>AI</b></span></div>
  <div class="lab" style="margin-top:34px">Mark at 96 / 48 / 32 / 20 / 16 px</div>
  <div class="tile">${[96, 48, 32, 20, 16].map((s) => `<svg width="${s}" height="${s}" viewBox="0 0 48 48">${tileBody(11)}</svg>`).join('')}</div>
 </div>
</div>`;

    const page = await browser.newPage({ viewport: { width: 1024, height: 1024 }, deviceScaleFactor: 1 });
  const out = {};
  for (const kind of ['light', 'dark', 'gradient']) {
    await page.setContent(avatar(kind));
    const file = path.join(ROOT, `static/brand/avatar-${kind}.png`);
    await page.screenshot({ path: file, clip: { x: 0, y: 0, width: 1024, height: 1024 } });
    out[kind] = 'data:image/png;base64,' + fs.readFileSync(file).toString('base64');
  }
  // apple-touch-icon: full-bleed square (iOS rounds it itself)
  const touch = await browser.newPage({ viewport: { width: 180, height: 180 }, deviceScaleFactor: 1 });
  await touch.setContent(`<!doctype html><style>html,body{margin:0}svg{display:block;width:180px;height:180px}</style><svg viewBox="0 0 48 48">${defs}${tileBody(0)}</svg>`);
  await touch.screenshot({ path: path.join(ROOT, 'static/apple-touch-icon.png') });
  // favicon.ico (16/32/48/64 px) from a 256px render of the tile; Pillow does the ICO packing
  const big = await browser.newPage({ viewport: { width: 256, height: 256 }, deviceScaleFactor: 1 });
  await big.setContent(`<!doctype html><style>html,body{margin:0;background:transparent}svg{display:block;width:256px;height:256px}</style><svg viewBox="0 0 48 48">${defs}${tileBody(11)}</svg>`);
  const tmp = path.join(require('os').tmpdir(), 'altolite-fav256.png');
  await big.screenshot({ path: tmp, omitBackground: true });
  require('child_process').execFileSync('python3', ['-c',
    'import sys;from PIL import Image;Image.open(sys.argv[1]).convert("RGBA").save(sys.argv[2],sizes=[(16,16),(32,32),(48,48),(64,64)])',
    tmp, path.join(ROOT, 'static/favicon.ico')]);
  const sheet = await browser.newPage({ viewport: { width: 1600, height: 690 }, deviceScaleFactor: 1 });
  await sheet.setContent(showcase(out));
  await sheet.waitForTimeout(300);
  await sheet.screenshot({ path: path.join(ROOT, 'static/brand/logo-showcase.png') });
  await browser.close();
  console.log('brand assets written');
})();
