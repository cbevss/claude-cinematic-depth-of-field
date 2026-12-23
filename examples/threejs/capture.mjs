// Serve this folder on localhost, render each mode in headless Chrome and save
// PNGs. With --verify, also measure the lens pass against the thin-lens formula.
import { createReadStream, existsSync, mkdirSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { dirname, extname, join, normalize, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';

const here = dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
if (args.includes('--help')) {
  console.log('node capture.mjs [--out DIR] [--verify]\nNeeds npm install and an installed Google Chrome.');
  process.exit(0);
}
const out = resolve(args.includes('--out') ? args[args.indexOf('--out') + 1] : 'out');
mkdirSync(out, { recursive: true });

const types = { '.js': 'text/javascript', '.html': 'text/html' };
const server = createServer((request, response) => {
  const path = normalize(join(here, decodeURIComponent(new URL(request.url, 'http://localhost').pathname)));
  if (!path.startsWith(here + sep) || !existsSync(path)) { response.writeHead(404).end(); return; }
  response.writeHead(200, { 'content-type': types[extname(path)] ?? 'application/octet-stream' });
  createReadStream(path).pipe(response);
});
await new Promise((done) => server.listen(0, '127.0.0.1', done));
const base = `http://127.0.0.1:${server.address().port}/index.html`;

const browser = await chromium.launch({
  channel: 'chrome', headless: true, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
});
let failed = false;
try {
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => { if (m.type() === 'error' || /warn/i.test(m.type())) errors.push(m.text()); });
  const shoot = async (query) => {
    await page.goto(`${base}?${query}`);
    await page.waitForFunction(() => window.__result, null, { timeout: 120000 });
    const data = await page.evaluate(() => document.querySelector('canvas').toDataURL('image/png'));
    return Buffer.from(data.split(',')[1], 'base64');
  };
  for (const mode of ['sharp', 'lens', 'bokehpass', 'postprocessing']) {
    writeFileSync(join(out, `${mode}.png`), await shoot(`mode=${mode}`));
    console.log(`wrote ${mode}.png`);
  }
  writeFileSync(join(out, 'lens_hex.png'), await shoot('mode=lens&blades=6'));
  writeFileSync(join(out, 'lens_ratio2.png'), await shoot('mode=lens&ratio=2'));

  if (args.includes('--verify')) {
    // 10-90 % width of a defocused straight edge is 0.687 x the disc diameter.
    const cases = [{ focus: 0.6, edge: 1.5, fstop: 2.8 }, { focus: 0.9, edge: 0.6, fstop: 2.8 },
      { focus: 2.0, edge: 8.0, fstop: 1.4 }];
    const rows = [];
    for (const c of cases) {
      await shoot(`mode=edge&focus=${c.focus}&edge=${c.edge}&fstop=${c.fstop}`);
      const measured = await page.evaluate(() => {
        const source = document.querySelector('canvas');
        const canvas = Object.assign(document.createElement('canvas'), { width: source.width, height: source.height });
        const context = canvas.getContext('2d');
        context.drawImage(source, 0, 0);
        const { data, width, height } = context.getImageData(0, 0, canvas.width, canvas.height);
        const toLinear = (v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
        const profile = Array.from({ length: width }, (_, x) => {
          let sum = 0;
          for (let y = 60; y < height - 60; y++) sum += toLinear(data[(y * width + x) * 4] / 255);
          return sum / (height - 120);
        });
        const low = profile[0];
        const high = profile[width - 40];
        const cross = (level) => {
          const target = low + level * (high - low);
          const i = profile.findIndex((v) => v >= target);
          return i - 1 + (target - profile[i - 1]) / (profile[i] - profile[i - 1]);
        };
        return (cross(0.9) - cross(0.1)) / 0.687;
      });
      const lensMm = 85;
      const predicted = ((lensMm ** 2 / (c.fstop * (c.focus * 1000 - lensMm)))
        * Math.abs(1 - c.focus / c.edge) * 640) / 36;
      rows.push({ ...c, predicted_px: +predicted.toFixed(1), measured_px: +measured.toFixed(1),
        error_percent: +((100 * (measured - predicted)) / predicted).toFixed(1) });
    }
    console.table(rows);
    writeFileSync(join(out, 'verify.json'), JSON.stringify(rows, null, 2));
    if (rows.some((r) => Math.abs(r.error_percent) > 12)) failed = true;
  }
  const real = errors.filter((e) => !/GPU stall|ReadPixels/i.test(e));
  if (real.length) { console.error([...new Set(real)].join('\n')); failed = true; }
} finally {
  await browser.close();
  server.close();
}
process.exit(failed ? 1 : 0);
