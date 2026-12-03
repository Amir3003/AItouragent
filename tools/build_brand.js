// Regenerates the Altolite AI brand assets from ONE vector definition of the bird mark:
//   static/favicon.svg, static/apple-touch-icon.png, static/brand/{avatar-light,avatar-dark,avatar-gradient,logo-showcase}.png
// Usage (Playwright must be installed): NODE_PATH=$(npm root -g) node tools/build_brand.js
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '..');

// ── The mark: a spread wing (4 feathers, up-left) + a capital "A" whose right leg is a bird's neck ending in a head
// with the beak to the right, and whose crossbar is a smooth rising arc. 48x48 design grid. ─────────────────────────
const feather = (rx, ry, deg, len, w, bend) => {
  const a = (deg * Math.PI) / 180;
  const ux = Math.cos(a), uy = -Math.sin(a);            // direction (y grows downwards)
  const nx = uy, ny = -ux;                                // normal: the outer (lower-left) side of the fan
  const f = (t, off) => [rx + ux * len * t + nx * off, ry + uy * len * t + ny * off].map((v) => +v.toFixed(2)).join(' ');
  return `M${rx} ${ry}C${f(0.22, w * 1.0 + bend * 0.3)} ${f(0.7, w * 1.3 + bend * 0.9)} ${f(0.97, w * 0.55 + bend * 1.5)}`
    + `C${f(1.03, w * 0.1 + bend * 1.7)} ${f(1.02, -w * 0.2 + bend * 1.6)} ${f(0.93, -w * 0.3 + bend * 1.3)}`
    + `C${f(0.6, -w * 1.0 + bend * 0.4)} ${f(0.3, -w * 0.9)} ${rx} ${ry}Z`;
};
// four primary feathers fanning up-left from the wing root (angle, length, half-width, curl)
const WING = [[96, 27.5, 2.9, 1.2], [118, 26, 3.0, 1.5], [140, 22.5, 2.9, 1.6], [162, 18, 2.7, 1.5]]
  .map(([deg, len, w, bend]) => feather(18.4, 37.2, deg, len, w, bend)).join('');
// "A": straight left leg + apex + straight right leg (which becomes the bird's neck), rising arc as the crossbar
const A_LEGS = 'M19.6 41.4L29.6 7.4L39 35.4';
const A_BAR = 'M21.6 38.3C29 38.2 33.2 32.4 35.6 25.4';
const HEAD = 'M39.4 32.4C42.2 32.4 44.2 34.5 44.2 37.1C44.2 39.7 42.2 41.8 39.4 41.8C36.6 41.8 34.6 39.7 34.6 37.1C34.6 34.5 36.6 32.4 39.4 32.4Z'
  + 'M40.8 35.1a1.1 1.1 0 1 0 0 2.2a1.1 1.1 0 1 0 0-2.2Z'                          // eye (even-odd hole)
  ;
const BEAK = 'M43 34.6L47.8 37.4L43.1 39.8Z';                                       // beak, pointing right (separate shape: no even-odd hole)
const GRAD = '<linearGradient id="altolite-grad" gradientUnits="userSpaceOnUse" x1="18" y1="6" x2="46" y2="42"><stop offset="0" stop-color="#0EA5E9"/><stop offset="1" stop-color="#0284C7"/></linearGradient>';
const defs = `<defs>
${GRAD}
<path id="altolite-wing" d="${WING}"/>
<g id="altolite-a" fill="none" stroke-width="4.4" stroke-linecap="round" stroke-linejoin="round"><path d="${A_LEGS}"/><path d="${A_BAR}" stroke-width="3.2"/></g>
<g id="altolite-head"><path fill-rule="evenodd" d="${HEAD}"/><path d="${BEAK}"/></g>
</defs>`;

// Colour variants of the same three shapes.
const markBody = (v) => {
  const c = {
    light: { wing: '#0F172A', ink: 'url(#altolite-grad)', op: 1 },     // for light backgrounds
    white: { wing: '#FFFFFF', ink: '#FFFFFF', op: 0.72 },              // for dark / gradient backgrounds
  }[v];
  return `<use href="#altolite-wing" fill="${c.wing}" opacity="${c.op}"/>
<use href="#altolite-a" stroke="${c.ink}"/>
<use href="#altolite-head" fill="${c.ink}"/>`;
};
const tileBody = (r) => `<rect width="48" height="48" rx="${r}" fill="#fff"/>
<g transform="translate(24 24) scale(.84) translate(-25.2 -24)">
${markBody('light')}
</g>`;

const wrap = (inner, extra = '') => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"${extra}>
<title>Altolite AI</title>
${defs}
${inner}
</svg>
`;
fs.writeFileSync(path.join(ROOT, 'static/favicon.svg'), wrap(tileBody(11)));
fs.mkdirSync(path.join(ROOT, 'static/brand'), { recursive: true });
fs.writeFileSync(path.join(ROOT, 'static/brand/logo-mark-light.svg'), wrap(markBody('light')));
fs.writeFileSync(path.join(ROOT, 'static/brand/logo-mark-white.svg'), wrap(markBody('white')));

// <symbol> for index.html (header + footer share it)
const symbol = `    <symbol id="logo-mark" viewBox="0 0 48 48">
      ${defs.replace(/\n/g, '\n      ')}
      ${tileBody(11).replace(/\n/g, '\n      ')}
    </symbol>`;
const htmlPath = path.join(ROOT, 'static/index.html');
let html = fs.readFileSync(htmlPath, 'utf8');
html = html.replace(/ {4}<symbol id="logo-mark"[\s\S]*?<\/symbol>/, symbol);
html = html.split('<svg viewBox="0 0 32 32" focusable="false"><use href="#logo-mark"/></svg>').join('<svg viewBox="0 0 48 48" focusable="false"><use href="#logo-mark"/></svg>');
fs.writeFileSync(htmlPath, html);

// Square 1024px avatars: no rounded corners (Telegram / Instagram crop to a circle themselves).
// The bird is ~64% of the canvas and centred, so it survives a circular crop with a wide margin.
const VB = '-9 -9.5 70 70';   // mark (~46 wide) is ~65% of the canvas and centred
const avatar = (kind) => {
  const cfg = {
    light: {
      bg: `background:#F8FAFC;`,
      glow: 'radial-gradient(circle at 72% 22%, rgba(14,165,233,.26), transparent 55%), radial-gradient(circle at 18% 88%, rgba(56,189,248,.18), transparent 50%)',
      wing: '#0F172A', wingOp: 1, ink: 'url(#altolite-grad)', defs: GRAD,
    },
    dark: {
      bg: `background:#0F172A;`,
      glow: 'radial-gradient(circle at 70% 25%, rgba(45,212,191,.22), transparent 55%), radial-gradient(circle at 20% 85%, rgba(14,165,233,.20), transparent 55%)',
      wing: 'url(#g-wing)', wingOp: 1, ink: '#FFFFFF',
      defs: `<linearGradient id="g-wing" gradientUnits="userSpaceOnUse" x1="3" y1="9" x2="20" y2="35"><stop offset="0" stop-color="#5EEAD4"/><stop offset="1" stop-color="#22D3EE"/></linearGradient>`,
    },
    gradient: {
      bg: `background:linear-gradient(135deg,#0EA5E9,#0284C7);`,
      glow: 'radial-gradient(circle at 72% 20%, rgba(255,255,255,.22), transparent 50%)',
      wing: '#FFFFFF', wingOp: 0.72, ink: '#FFFFFF', defs: '',
    },
  }[kind];
  return `<!doctype html><meta charset="utf-8"><style>html,body{margin:0}.a{width:1024px;height:1024px;${cfg.bg}position:relative;overflow:hidden}.a i{position:absolute;inset:0;background:${cfg.glow}}.a svg{position:absolute;inset:0;width:100%;height:100%}</style>
<div class="a"><i></i><svg viewBox="${VB}"><defs>${cfg.defs}</defs>
<path d="${WING}" fill="${cfg.wing}" opacity="${cfg.wingOp}"/>
<g fill="none" stroke="${cfg.ink}" stroke-width="4.4" stroke-linecap="round" stroke-linejoin="round"><path d="${A_LEGS}"/><path d="${A_BAR}" stroke-width="3.2"/></g>
<path d="${HEAD}" fill="${cfg.ink}" fill-rule="evenodd"/><path d="${BEAK}" fill="${cfg.ink}"/></svg></div>`;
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
<h1>Altolite AI — brand pack</h1><p class="s">Wing + “A” with a bird’s head: one vector mark, three 1024×1024 avatars (square, no rounding — Telegram and Instagram crop to a circle).</p>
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

(async () => {
  const browser = await chromium.launch();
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
