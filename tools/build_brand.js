// Regenerates the Altolite AI brand assets from ONE vector definition of the bird mark:
//   static/favicon.svg, static/apple-touch-icon.png, static/brand/{avatar-light,avatar-dark,avatar-gradient,logo-showcase}.png
// Usage (Playwright must be installed): NODE_PATH=$(npm root -g) node tools/build_brand.js
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '..');
const BIRD = 'M3 21.6C8.2 21 12.9 18 16.5 13.2C19.2 9 22.8 6 28.6 4.4C26.8 9.8 23.6 15.8 18.6 20.2C15 23.4 10.8 24.8 7.4 24.4L4.6 26.8L5.6 23.4C4.6 22.8 3.8 22.3 3 21.6Z';
const WING = 'M12.4 17.8C11.2 12.6 8 7.8 3.4 4.8C8.4 4.8 13 7.8 16 14.2Z';
const GRAD = '<linearGradient id="altolite-grad" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0EA5E9"/><stop offset="1" stop-color="#0284C7"/></linearGradient>';

// Rounded tile (header, footer, favicon): white bird, navy far wing.
const tileBody = (r) => `<rect width="32" height="32" rx="${r}" fill="url(#altolite-grad)"/>
<use href="#altolite-wing" fill="#0F172A" opacity=".8"/>
<use href="#altolite-bird" fill="#fff"/>`;
const defs = `<defs>
${GRAD}
<path id="altolite-bird" d="${BIRD}"/>
<path id="altolite-wing" d="${WING}"/>
</defs>`;

const favicon = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">
<title>Altolite AI</title>
${defs}
${tileBody(9)}
</svg>
`;
fs.writeFileSync(path.join(ROOT, 'static/favicon.svg'), favicon);

// <symbol> for index.html (header + footer share it)
const symbol = `    <symbol id="logo-mark" viewBox="0 0 32 32">
      ${defs.replace(/\n/g, '\n      ')}
      ${tileBody(9).replace(/\n/g, '\n      ')}
    </symbol>`;
const htmlPath = path.join(ROOT, 'static/index.html');
let html = fs.readFileSync(htmlPath, 'utf8');
html = html.replace(/ {4}<symbol id="logo-mark"[\s\S]*?<\/symbol>/, symbol);
fs.writeFileSync(htmlPath, html);

// Square 1024px avatars: no rounded corners (Telegram / Instagram crop to a circle themselves).
// The bird is ~64% of the canvas and centred, so it survives a circular crop with a wide margin.
const VB = '-4.2 -4.9 40 40';
const avatar = (kind) => {
  const cfg = {
    light: {
      bg: `background:#F8FAFC;`,
      glow: 'radial-gradient(circle at 72% 22%, rgba(14,165,233,.26), transparent 55%), radial-gradient(circle at 18% 88%, rgba(56,189,248,.18), transparent 50%)',
      body: 'url(#g-body)', wing: '#0F172A', wingOp: 0.82,
      defs: `<linearGradient id="g-body" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0EA5E9"/><stop offset="1" stop-color="#0284C7"/></linearGradient>`,
    },
    dark: {
      bg: `background:#0F172A;`,
      glow: 'radial-gradient(circle at 70% 25%, rgba(45,212,191,.22), transparent 55%), radial-gradient(circle at 20% 85%, rgba(14,165,233,.20), transparent 55%)',
      body: '#FFFFFF', wing: 'url(#g-wing)', wingOp: 1,
      defs: `<linearGradient id="g-wing" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#5EEAD4"/><stop offset="1" stop-color="#22D3EE"/></linearGradient>`,
    },
    gradient: {
      bg: `background:linear-gradient(135deg,#0EA5E9,#0284C7);`,
      glow: 'radial-gradient(circle at 72% 20%, rgba(255,255,255,.22), transparent 50%)',
      body: '#FFFFFF', wing: '#FFFFFF', wingOp: 0.7,
      defs: '',
    },
  }[kind];
  return `<!doctype html><meta charset="utf-8"><style>html,body{margin:0}.a{width:1024px;height:1024px;${cfg.bg}position:relative;overflow:hidden}.a i{position:absolute;inset:0;background:${cfg.glow}}.a svg{position:absolute;inset:0;width:100%;height:100%}</style>
<div class="a"><i></i><svg viewBox="${VB}"><defs>${cfg.defs}</defs>
<path d="${WING}" fill="${cfg.wing}" opacity="${cfg.wingOp}"/>
<path d="${BIRD}" fill="${cfg.body}"/></svg></div>`;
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
<h1>Altolite AI — brand pack</h1><p class="s">Bird in flight: one vector mark, three 1024×1024 avatars (square, no rounding — Telegram and Instagram crop to a circle).</p>
<svg width="0" height="0" style="position:absolute">${defs}</svg>
<div class="row">
 <div class="card"><img class="sq" src="${urls.light}">${circle(urls.light)}avatar-light.png</div>
 <div class="card"><img class="sq" src="${urls.dark}">${circle(urls.dark)}avatar-dark.png</div>
 <div class="card"><img class="sq" src="${urls.gradient}">${circle(urls.gradient)}avatar-gradient.png</div>
 <div>
  <div class="lab">Header lockup</div>
  <div class="lock"><svg viewBox="0 0 32 32">${tileBody(9)}</svg><span>Altolite<b>AI</b></span></div>
  <div class="lab" style="margin-top:34px">Mark at 96 / 48 / 32 / 20 / 16 px</div>
  <div class="tile">${[96, 48, 32, 20, 16].map((s) => `<svg width="${s}" height="${s}" viewBox="0 0 32 32">${tileBody(9)}</svg>`).join('')}</div>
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
  await touch.setContent(`<!doctype html><style>html,body{margin:0}svg{display:block;width:180px;height:180px}</style><svg viewBox="0 0 32 32">${defs}${tileBody(0)}</svg>`);
  await touch.screenshot({ path: path.join(ROOT, 'static/apple-touch-icon.png') });
  const sheet = await browser.newPage({ viewport: { width: 1600, height: 690 }, deviceScaleFactor: 1 });
  await sheet.setContent(showcase(out));
  await sheet.waitForTimeout(300);
  await sheet.screenshot({ path: path.join(ROOT, 'static/brand/logo-showcase.png') });
  await browser.close();
  console.log('brand assets written');
})();
