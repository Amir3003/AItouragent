// Regenerates the Altolite AI brand assets from the approved logo (tools/reference/altolite-final.png), vectorised by
// tools/vectorize_logo.py into tools/mark_path.json:
//   static/favicon.svg, static/favicon.ico, static/apple-touch-icon.png,
//   static/brand/{logo-mark-light.svg, logo-mark-white.svg, avatar-light.png, avatar-dark.png, avatar-gradient.png, logo-showcase.png}
// Avatars keep the exact scale and margins of the approved picture: the square avatar frame is the picture without its screenshot border.
// Usage (Playwright + Pillow installed): NODE_PATH=$(npm root -g) node tools/build_brand.js
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '..');
const M = JSON.parse(fs.readFileSync(path.join(__dirname, 'mark_path.json'), 'utf8'));
const [CX, CY, CW, CH] = M.crop;                                  // avatar frame, in source px
const [bx0, by0, bx1, by1] = M.bbox;                              // extent of the mark, in source px
const bw = bx1 - bx0, bh = by1 - by0, bcx = (bx0 + bx1) / 2, bcy = (by0 + by1) / 2;

const GRAD = '<linearGradient id="altolite-grad" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0EA5E9"/><stop offset="1" stop-color="#0284C7"/></linearGradient>';
// The mark lives in source-px coordinates; wrapped in a <g> that fits it into a 48x48 tile (centred, 66% of the tile).
const k = (48 * 0.66) / Math.max(bw, bh);
const tf = `translate(${(24 - bcx * k).toFixed(4)} ${(24 - bcy * k).toFixed(4)}) scale(${k.toFixed(6)})`;
const defs = `<defs>
${GRAD}
<path id="altolite-mark" fill-rule="evenodd" d="${M.d}"/>
</defs>`;
const use = (colour, transform = '') => `<use href="#altolite-mark" color="${colour}" fill="currentColor"${transform ? ` transform="${transform}"` : ''}/>`;
const tileBody = (r) => `<rect width="48" height="48" rx="${r}" fill="url(#altolite-grad)"/>\n${use('#FFFFFF', tf)}`;
const wrap = (inner, vb = '0 0 48 48') => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${vb}">\n<title>Altolite AI</title>\n${defs}\n${inner}\n</svg>\n`;
const pad = 0.06 * Math.max(bw, bh);
const bare = (c) => wrap(use(c), `${(bx0 - pad).toFixed(2)} ${(by0 - pad).toFixed(2)} ${(bw + 2 * pad).toFixed(2)} ${(bh + 2 * pad).toFixed(2)}`);

// Avatars: the approved picture's own frame (same scale, same margins); only the background / mark colour change per version.
const VB = `${CX} ${CY} ${CW} ${CH}`;
const avatar = (kind) => {
  const cfg = {
    light: { bg: 'background:#F8FAFC;', glow: 'radial-gradient(circle at 72% 22%, rgba(186,230,253,.85), transparent 58%), radial-gradient(circle at 18% 88%, rgba(224,242,254,.9), transparent 55%)', ink: '#0F172A' },
    dark: { bg: 'background:#0F172A;', glow: 'radial-gradient(circle at 70% 25%, rgba(45,212,191,.16), transparent 55%), radial-gradient(circle at 20% 85%, rgba(14,165,233,.16), transparent 55%)', ink: '#FFFFFF' },
    gradient: { bg: 'background:linear-gradient(180deg,#0EA5E9,#0284C7);', glow: 'none', ink: '#FFFFFF' },
  }[kind];
  return `<!doctype html><meta charset="utf-8"><style>html,body{margin:0}.a{width:1024px;height:1024px;${cfg.bg}position:relative;overflow:hidden}.a i{position:absolute;inset:0;background:${cfg.glow}}.a svg{position:absolute;inset:0;width:100%;height:100%}</style>
<div class="a"><i></i><svg viewBox="${VB}">${defs}${use(cfg.ink)}</svg></div>`;
};

(async () => {
  const browser = await chromium.launch();
  fs.mkdirSync(path.join(ROOT, 'static/brand'), { recursive: true });
  fs.writeFileSync(path.join(ROOT, 'static/favicon.svg'), wrap(tileBody(11)));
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

  const metrics = {
    source: 'tools/reference/altolite-final.png', frame_px: [CX, CY, CW, CH], mark_bbox_px: M.bbox,
    margins_share: { left: +((bx0 - CX) / CW).toFixed(4), right: +((CX + CW - bx1) / CW).toFixed(4), top: +((by0 - CY) / CH).toFixed(4), bottom: +((CY + CH - by1) / CH).toFixed(4) },
    avatar_viewBox: VB,
  };
  fs.writeFileSync(path.join(__dirname, 'mark_metrics.json'), JSON.stringify(metrics, null, 1) + '\n');
  console.log(JSON.stringify(metrics));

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
<h1>Altolite AI — brand pack</h1><p class="s">The approved emblem, vectorised 1:1 (clean Bézier curves): one flat colour per version, three 1024×1024 avatars (square, no rounding — Telegram and Instagram crop to a circle).</p>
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
