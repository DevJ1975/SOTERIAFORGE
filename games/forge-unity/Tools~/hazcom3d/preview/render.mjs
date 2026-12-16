// Screenshot a HazCom 3D layout with three.js (no Unity needed).
//   node render.mjs <three dir> <out.png> layout=storeroom stand=door [spot=<id>] [yaw=..]
// <three dir> is an installed `three` npm package (npm i three in any folder).
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const here = path.dirname(fileURLToPath(import.meta.url));
const project = path.resolve(here, '../../..');
const [threeDir, out, ...params] = process.argv.slice(2);
// A request path joined onto a root, or null if it would escape the root ("../").
const within = (root, rel) => {
  const base = path.resolve(root);
  const file = path.resolve(base, '.' + path.sep + rel);
  return file === base || file.startsWith(base + path.sep) ? file : null;
};
const types = {
  '.html': 'text/html',
  '.js': 'text/javascript',
  '.json': 'application/json',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
};
const server = http
  .createServer((req, res) => {
    let url;
    try {
      url = decodeURIComponent(req.url.split('?')[0]);
    } catch {
      url = '';
    }
    const file =
      url === '/'
        ? path.join(here, 'preview.html')
        : url.startsWith('/three/')
          ? within(threeDir, url.slice(7))
          : url.startsWith('/project/')
            ? within(project, url.slice(9))
            : null;
    if (!file || !fs.existsSync(file) || !fs.statSync(file).isFile()) {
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
