import { Routes } from '@angular/router';

export const appRoutes: Routes = [
  {
    path: '',
    loadComponent: () => import('./pages/landing.component').then((m) => m.LandingComponent),
  },
  {
    path: 'catalog',
    loadComponent: () => import('./pages/catalog.component').then((m) => m.CatalogComponent),
  },
  {
    path: 'contact',
    loadComponent: () => import('./pages/contact.component').then((m) => m.ContactComponent),
  },
  {
    path: 'demo',
    loadComponent: () => import('./pages/contact.component').then((m) => m.ContactComponent),
  },
  { path: 'trial', redirectTo: 'demo' },
  {
    path: 'login',
    loadComponent: () =>
      import('./pages/student-login.component').then((m) => m.StudentLoginComponent),
  },
  { path: 'student-login', redirectTo: 'login' },
  {
    path: 'support',
    loadComponent: () => import('./pages/support.component').then((m) => m.SupportComponent),
  },
  {
    path: 'support/help',
    loadComponent: () => import('./pages/help-center.component').then((m) => m.HelpCenterComponent),
  },
  {
    path: 'support/help/es',
    data: { lang: 'es' },
    loadComponent: () => import('./pages/help-center.component').then((m) => m.HelpCenterComponent),
  },
  {
    path: 'support/help/es/:slug',
    data: { lang: 'es' },
    loadComponent: () =>
      import('./pages/help-article.component').then((m) => m.HelpArticleComponent),
  },
  {
    path: 'support/help/:slug',
    loadComponent: () =>
      import('./pages/help-article.component').then((m) => m.HelpArticleComponent),
  },
  { path: 'help', redirectTo: 'support/help' },
  { path: 'ayuda', redirectTo: 'support/help/es' },
  {
    path: 'verify',
    loadComponent: () => import('./pages/verify.component').then((m) => m.VerifyComponent),
  },
  {
    path: 'verify/:code',
    loadComponent: () => import('./pages/verify.component').then((m) => m.VerifyComponent),
  },
  {
    path: 'privacy',
    data: { doc: 'privacy' },
    loadComponent: () => import('./pages/legal.component').then((m) => m.LegalComponent),
  },
  {
    path: 'terms',
    data: { doc: 'terms' },
    loadComponent: () => import('./pages/legal.component').then((m) => m.LegalComponent),
  },
  { path: '**', redirectTo: '' },
];
