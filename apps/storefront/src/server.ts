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
