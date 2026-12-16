// Screenshot a Construction 3D (Site Walk) layout with three.js (no Unity needed).
//   node render.mjs <three dir> <out.png> layout=edge-work stand=middle [spot=<id>] [yaw=..]
// Same server as Tools~/hazcom3d/preview/render.mjs; this one serves site.html, which
// knows the open-site keys (deck with holes, building below, sun, pipes, tilt).
// <three dir> is an installed `three` npm package (npm i three in any folder).
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const here = path.dirname(fileURLToPath(import.meta.url));
const project = path.resolve(here, '../../..');
const [threeDir, out, ...params] = process.argv.slice(2);
// The only files the page may load: the page itself, three.js, and the HazCom 3D
// Construction 3D layouts and art, and the Poly Haven assets. Listed once at start; a request is looked up in
// this list, never joined onto a folder, so no request path can reach another file.
const served = new Map([['/', path.join(here, 'site.html')]]);
const walk = (dir, prefix) => {
  if (!fs.existsSync(dir)) return;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const abs = path.join(dir, entry.name);
    const url = `${prefix}/${entry.name}`;
    if (entry.isDirectory()) walk(abs, url);
    else served.set(url, abs);
  }
};
walk(path.join(threeDir, 'build'), '/three/build');
walk(path.join(threeDir, 'examples', 'jsm'), '/three/examples/jsm');
for (const rel of [
  'Assets/ForgeGames/Construction3D',
  'Assets/ForgeGames/Art/Construction3D',
  'Assets/ForgeGames/ThirdParty/PolyHaven',
])
  walk(path.join(project, rel), `/project/${rel}`);
const types = {
  '.html': 'text/html',
  '.js': 'text/javascript',
  '.json': 'application/json',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.hdr': 'application/octet-stream',
  '.gltf': 'model/gltf+json',
  '.bin': 'application/octet-stream',
};
const server = http
  .createServer((req, res) => {
    let url;
    try {
      url = decodeURIComponent(req.url.split('?')[0]);
    } catch {
      url = '';
    }
    const file = served.get(url);
    if (!file) {
      res.writeHead(404);
      return res.end();
    }
    res.writeHead(200, { 'content-type': types[path.extname(file)] || 'application/octet-stream' });
    fs.createReadStream(file).pipe(res);
  })
  .listen(0, '127.0.0.1'); // only this machine's browser, never the network
const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const browser = await chromium.launch({
  executablePath: process.env.PW_CHROMIUM || undefined,
  args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
});
const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
page.on('console', (m) => m.type() === 'error' && console.error(m.text()));
page.on('pageerror', (e) => console.error(e.message));
await page.goto(`http://127.0.0.1:${server.address().port}/?${params.join('&')}`);
await page.waitForFunction(() => document.title === 'ready', null, { timeout: 180000 });
await page.screenshot({ path: out });
await browser.close();
server.close();
console.log('wrote', out);
