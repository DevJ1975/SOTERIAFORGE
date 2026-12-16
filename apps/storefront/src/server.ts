import {
  AngularNodeAppEngine,
  createNodeRequestHandler,
  isMainModule,
  writeResponseToNodeResponse,
} from '@angular/ssr/node';
import express from 'express';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const serverDistFolder = dirname(fileURLToPath(import.meta.url));
const browserDistFolder = resolve(serverDistFolder, '../browser');

const app = express();
const angularApp = new AngularNodeAppEngine({
  // Railway's proxy sets these; host-based tenant resolution needs the original
  // host. Only safe behind a proxy that overwrites them — see
  // https://angular.dev/best-practices/security#configuring-trusted-proxy-headers
  trustProxyHeaders: ['x-forwarded-host', 'x-forwarded-proto'],
});

/**
 * Liveness for Railway's health check. It runs before the Angular engine, whose
 * allowed-hosts check (NG_ALLOWED_HOSTS) rejects the checker's Host header.
 */
app.get('/healthz', (_req, res) => {
  res.type('text/plain').send('ok');
});

/**
 * Apple's "associated domains" file, so the Forge iPhone/iPad app can use the same
 * passkeys (Face ID / Touch ID sign-in) as the website. Passkeys belong to the root
 * domain (PASSKEY_RP_ID), which is this storefront, so Apple fetches the file from here.
 *
 * FORGE_APPLE_APP_IDS lists the apps allowed to use them as "<Team ID>.<bundle id>",
 * comma separated (for example "ABCDE12345.com.soteriaforge.learner"). The Team ID only
 * exists once the Apple developer account does, so until the variable is set this
 * answers 404 and the app falls back to password / email-code sign-in.
 */
app.get('/.well-known/apple-app-site-association', (_req, res) => {
  const apps = (process.env['FORGE_APPLE_APP_IDS'] ?? '')
    .split(',')
    .map((id) => id.trim())
    .filter((id) => /^[A-Z0-9]{10}\.[A-Za-z0-9.-]+$/.test(id));
  if (!apps.length) {
    res.status(404).type('text/plain').send('Not found');
    return;
  }
  // Apple's CDN caches this file; an hour keeps a Team ID change from taking a day.
  res
    .type('application/json')
    .set('Cache-Control', 'public, max-age=3600')
    .send(JSON.stringify({ webcredentials: { apps } }));
});

/** Serve static browser assets. */
app.use(
  express.static(browserDistFolder, {
    maxAge: '1y',
    index: false,
    redirect: false,
  }),
);

/** All remaining requests are handled by Angular SSR (incremental hydration). */
app.use((req, res, next) => {
  angularApp
    .handle(req)
    .then((response) => (response ? writeResponseToNodeResponse(response, res) : next()))
    .catch(next);
});

/** Node entry: Railway (`node server/server.mjs`) and local dev. */
if (isMainModule(import.meta.url)) {
  const port = process.env['PORT'] || 4000;
  app.listen(port, () => {
    console.log(`Storefront SSR listening on http://localhost:${port}`);
  });
}

export const reqHandler = createNodeRequestHandler(app);
export { join }; // re-exported for adapters that resolve asset paths
