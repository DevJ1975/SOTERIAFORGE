import { RenderMode, type ServerRoute } from '@angular/ssr';
import { HELP_ARTICLES } from './core/help-articles';

/** Every public page is prerendered, help articles included (one page per article and language). */
export const serverRoutes: ServerRoute[] = [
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
