import { Routes } from '@angular/router';
import { authGuard, superadminGuard } from '@assurance/auth';
import {
  AccessReviewComponent,
  AuditLogComponent,
  ForbiddenComponent,
  ForgotPasswordComponent,
  LoginComponent,
  SecurityComponent,
  SetPasswordComponent,
} from '@assurance/auth-ui';

export const appRoutes: Routes = [
  { path: 'login', component: LoginComponent },
  // Private superadmin sign-in, reached only at /door#<FORGE_SUPERADMIN_DOOR_KEY>.
  { path: 'door', component: LoginComponent, data: { superadminDoor: true } },
  { path: 'forgot-password', component: ForgotPasswordComponent },
  { path: 'reset-password', component: SetPasswordComponent },
  {
    path: 'accept-invite',
    component: SetPasswordComponent,
    data: { mode: 'invite' },
  },
  { path: 'forbidden', component: ForbiddenComponent },
  { path: 'security', component: SecurityComponent, canActivate: [authGuard] },
  {
    path: '',
    canActivate: [authGuard, superadminGuard],
    loadComponent: () =>
      import('./pages/dashboard.component').then((m) => m.SuperadminDashboardComponent),
  },
  {
    path: 'tenants',
    canActivate: [authGuard, superadminGuard],
    loadComponent: () => import('./pages/tenants.component').then((m) => m.TenantsComponent),
  },
  {
    // Invite anyone to any organization (copy-and-paste link or email); reset the demo.
    path: 'invites',
    canActivate: [authGuard, superadminGuard],
    loadComponent: () => import('./pages/invites.component').then((m) => m.InvitesComponent),
  },
  {
    // Email log: how sending is set up, every email sent or queued, test send, do-not-send list.
    path: 'email',
    canActivate: [authGuard, superadminGuard],
    loadComponent: () => import('./pages/email.component').then((m) => m.EmailComponent),
  },
  {
    // Soteria Forge to every company (or chosen ones): app Messages + push notifications.
    path: 'announcements',
    canActivate: [authGuard, superadminGuard],
    loadComponent: () =>
      import('./pages/announcements.component').then((m) => m.PlatformAnnouncementsComponent),
  },
  {
    path: 'analytics',
    canActivate: [authGuard, superadminGuard],
    loadComponent: () => import('./pages/analytics.component').then((m) => m.AnalyticsComponent),
  },
  {
    path: 'library',
    canActivate: [authGuard, superadminGuard],
    loadComponent: () => import('./pages/library.component').then((m) => m.LibraryComponent),
  },
  {
    path: 'library/:id',
    canActivate: [authGuard, superadminGuard],
    loadComponent: () =>
      import('./pages/library-editor.component').then((m) => m.LibraryEditorComponent),
  },
  {
    // Support tickets from learners (apps/support): inbox, how-to guide, one ticket.
    path: 'support',
    canActivate: [authGuard, superadminGuard],
    data: {
      showTenant: true,
      lede: 'Every organization’s tickets. Replies show as Soteria Forge support.',
    },
    loadComponent: () =>
      import('./pages/support/support-lib.pages').then((m) => m.SupportInboxComponent),
  },
  {
    path: 'support/guide',
    canActivate: [authGuard, superadminGuard],
    data: { audience: 'staff', backLabel: 'Support tickets' },
    loadComponent: () =>
      import('./pages/support/support-lib.pages').then((m) => m.SupportGuideComponent),
  },
  {
    path: 'support/:number',
    canActivate: [authGuard, superadminGuard],
    data: { backLabel: 'Support tickets' },
    loadComponent: () =>
      import('./pages/support/support-lib.pages').then((m) => m.SupportThreadComponent),
  },
  {
    // Ideas from every organization's board (apps/suggestions). Opens on "This app"
    // feedback: that is the part about our product. Other topics are one menu away.
    path: 'ideas',
    canActivate: [authGuard, superadminGuard],
    data: {
      heading: 'Ideas and app feedback',
      showTenant: true,
      defaultCategory: 'app',
      lede: 'Ideas from every organization’s Ideas board. “This app” is feedback about Soteria Forge; answers you write show as Soteria Forge.',
    },
    loadComponent: () =>
      import('./pages/support/support-lib.pages').then((m) => m.IdeasManageComponent),
  },
  {
    path: 'ideas/guide',
    canActivate: [authGuard, superadminGuard],
    data: {
      topic: 'ideas',
      audience: 'staff',
      backLink: '/ideas',
      backLabel: 'Ideas and app feedback',
      assetBase: 'assets/ideas-guide',
    },
    loadComponent: () =>
      import('./pages/support/support-lib.pages').then((m) => m.SupportGuideComponent),
  },
  {
    path: 'ideas/:id',
    canActivate: [authGuard, superadminGuard],
    data: { backLabel: 'Ideas and app feedback' },
    loadComponent: () =>
      import('./pages/support/support-lib.pages').then((m) => m.IdeaDetailComponent),
  },
  {
    // Error log (apps/errorlog): server errors and app crashes, kept per tenant.
    path: 'errors',
    canActivate: [authGuard, superadminGuard],
    data: {
      platform: true,
      lede: 'Every organization’s errors: Forge server failures and app crashes. Open one for the technical detail.',
    },
    loadComponent: () =>
      import('./pages/support/support-lib.pages').then((m) => m.ErrorLogComponent),
  },
  {
    path: 'audit',
    component: AuditLogComponent,
    canActivate: [authGuard, superadminGuard],
    data: { platform: true },
  },
  {
    path: 'access-review',
    component: AccessReviewComponent,
    canActivate: [authGuard, superadminGuard],
    data: { platform: true },
  },
  {
    // In-app wiki: step-by-step guides with screenshots and FAQs (EN/ES).
    path: 'wiki',
    canActivate: [authGuard, superadminGuard],
    loadComponent: () => import('./pages/wiki.page').then((m) => m.WikiPageComponent),
  },
  {
    path: 'wiki/:slug',
    canActivate: [authGuard, superadminGuard],
    loadComponent: () => import('./pages/wiki.page').then((m) => m.WikiPageComponent),
  },
  { path: '**', redirectTo: '' },
];
