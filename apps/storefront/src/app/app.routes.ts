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
