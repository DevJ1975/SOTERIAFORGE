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
  { path: 'help', redirectTo: 'support' },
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
  {
    path: 'dpa',
    data: { doc: 'dpa' },
    loadComponent: () => import('./pages/legal.component').then((m) => m.LegalComponent),
  },
  {
    path: 'subprocessors',
    data: { doc: 'subprocessors' },
    loadComponent: () => import('./pages/legal.component').then((m) => m.LegalComponent),
  },
  { path: 'legal', redirectTo: 'terms' },
  { path: '**', redirectTo: '' },
];
