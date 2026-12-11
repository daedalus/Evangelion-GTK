#!/usr/bin/env node
// Render a contact sheet of the Evangelion icon theme with Playwright/Chromium.
// usage: node build/icons-preview.js [out.png]      (default: icons-preview.png)
const fs = require("fs"), path = require("path");
const { chromium } = require("playwright");

const ROOT = path.join(__dirname, "..");
const THEME = path.join(ROOT, "icons", "Evangelion");
const OUT = process.argv[2] || path.join(ROOT, "icons-preview.png");
const real = (ctx) => fs.readdirSync(path.join(THEME, ctx))
  .filter((f) => f.endsWith(".svg") && !fs.lstatSync(path.join(THEME, ctx, f)).isSymbolicLink()).sort();

let body = "";
for (const ctx of ["apps", "places", "devices", "mimetypes", "status"]) {
  body += `<h2>${ctx.toUpperCase()}</h2><div class=g>` + real(`scalable/${ctx}`).map((f) =>
    `<figure><img src="file://${THEME}/scalable/${ctx}/${f}" width=64 height=64><figcaption>${f.slice(0, -4)}</figcaption></figure>`).join("") + "</div>";
}
const conv = path.join(THEME, "converted");
if (fs.existsSync(conv)) {
  const files = [];
  (function walk(d) { for (const f of fs.readdirSync(d).sort()) { const q = path.join(d, f); fs.statSync(q).isDirectory() ? walk(q) : files.push(q); } })(conv);
  body += `<h2>CONVERTED (${files.length})</h2><div class=g>` + files.slice(0, 120).map((f) =>
    `<figure><img src="file://${f}" width=48 height=48><figcaption>${path.basename(f).replace(/\.(svg|png)$/, "")}</figcaption></figure>`).join("") + "</div>";
}
let sym = [];
for (const ctx of ["actions", "status", "places", "devices", "apps"])
  sym.push(...real(`symbolic/${ctx}`).filter((f) => !/battery-level-\d+-/.test(f) || /level-(0|20|50|80|100)-/.test(f))
    .map((f) => `symbolic/${ctx}/${f}`));
body += `<h2>SYMBOLIC</h2><div class=sg>` + sym.map((p) => `<img src="file://${THEME}/${p}" width=24 height=24>`).join("") + "</div>";

const html = `<html><body><style>
body{background:#060405;margin:0;padding:24px 28px;font-family:'Share Tech Mono','DejaVu Sans Mono',monospace;width:1240px}
body::before{content:"";position:fixed;inset:0;background:repeating-linear-gradient(#f0872412 0 1px,transparent 1px 4px);pointer-events:none}
h1{color:#f08724;letter-spacing:4px;font-size:22px;margin:0 0 4px;border-bottom:1px solid #f0872480;padding-bottom:8px}
h2{color:#f4e8dc9e;font-size:12px;letter-spacing:3px;margin:18px 0 8px}
.g{display:flex;flex-wrap:wrap;gap:6px 4px} figure{margin:0;width:94px;text-align:center}
figcaption{color:#f4e8dc9e;font-size:8.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sg{display:flex;flex-wrap:wrap;gap:10px}
</style><h1>EVANGELION // ICON THEME</h1>${body}</body></html>`;
const tmp = path.join(ROOT, ".icons-preview.html");
fs.writeFileSync(tmp, html);
(async () => {
  const b = await chromium.launch({ args: ["--allow-file-access-from-files"] });
  const pg = await b.newPage({ viewport: { width: 1296, height: 800 }, deviceScaleFactor: +(process.env.SCALE || 1) });
  await pg.goto("file://" + tmp); await pg.waitForTimeout(500);
  await pg.screenshot({ path: OUT, fullPage: true });
  await b.close(); fs.unlinkSync(tmp); console.log(OUT);
})();
