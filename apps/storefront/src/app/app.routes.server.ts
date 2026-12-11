import { RenderMode, type ServerRoute } from '@angular/ssr';
import { HELP_ARTICLES } from './core/help-articles';

/**
 * How each page is served. Every public page is prerendered at build time, help
 * articles included (one page per article and language), except a certificate
 * check: its code is in the URL (from the certificate's QR code), so the page
 * renders in the browser and asks the API there.
 */
export const serverRoutes: ServerRoute[] = [
  { path: 'verify/:code', renderMode: RenderMode.Client },
  {
    path: 'support/help/es/:slug',
    renderMode: RenderMode.Prerender,
    getPrerenderParams: async () => HELP_ARTICLES.map((a) => ({ slug: a.slug })),
  },
  {
    path: 'support/help/:slug',
    renderMode: RenderMode.Prerender,
    getPrerenderParams: async () => HELP_ARTICLES.map((a) => ({ slug: a.slug })),
  },
  { path: '**', renderMode: RenderMode.Prerender },
];
