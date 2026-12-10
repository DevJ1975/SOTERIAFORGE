import { RenderMode, type ServerRoute } from '@angular/ssr';

/**
 * How each page is served. Everything is pre-rendered at build time, except a
 * certificate check: its code is in the URL (from the certificate's QR code), so the
 * page renders in the browser and asks the API there.
 */
export const serverRoutes: ServerRoute[] = [
  { path: 'verify/:code', renderMode: RenderMode.Client },
  { path: '**', renderMode: RenderMode.Prerender },
];
