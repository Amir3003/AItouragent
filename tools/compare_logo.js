const { chromium } = require('playwright'); const fs=require('fs'); const path=require('path');
// Usage: NODE_PATH=$(npm root -g) node tools/compare_logo.js . tools/reference/before-after.png
const [,, ROOT, OUT] = process.argv;
const m = JSON.parse(fs.readFileSync(path.join(ROOT,'tools/mark_path.json')));
const o = m.overlay; const [cx0,cy0,cx1,cy1]=o.crop; const k=o.up*o.scale;
const ref = 'data:image/png;base64,'+fs.readFileSync(path.join(ROOT,'tools/reference/altolite-reference.png')).toString('base64');
const imgTag = `<image href="${ref}" x="${o.ox - cx0*k}" y="${o.oy - cy0*k}" width="${218*k}" height="${106*k}" style="image-rendering:auto"/>`;
const clip = `<clipPath id="c"><rect width="48" height="48"/></clipPath>`;
const panel = (inner,label)=>`<div style="text-align:center;font:14px sans-serif"><svg width="480" height="480" viewBox="0 0 48 48" style="background:#99d1f7"><defs>${clip}</defs><g clip-path="url(#c)">${inner}</g></svg><div>${label}</div></div>`;
const html = `<body style="margin:0;padding:16px;background:#fff;display:flex;gap:16px">
${panel(imgTag,'Было: эталон (скриншот)')}
${panel(`<path d="${m.d}" fill="#0b3140" fill-rule="evenodd"/>`,'Стало: векторный путь')}
${panel(imgTag+`<path d="${m.d}" fill="none" stroke="#ff2d55" stroke-width=".12" fill-rule="evenodd"/>`,'Наложение контура')}</body>`;
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1520,height:560}});await p.setContent(html);await p.screenshot({path:OUT});await b.close();})();
