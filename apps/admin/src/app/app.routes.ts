import { Routes } from '@angular/router';
import { authGuard, tenantGuard, roleGuard } from '@assurance/auth';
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
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin', 'instructor')],
    loadComponent: () =>
      import('./pages/admin-dashboard.component').then((m) => m.AdminDashboardComponent),
  },
  {
    path: 'members',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin', 'instructor')],
    loadComponent: () => import('./pages/members.component').then((m) => m.MembersComponent),
  },
  {
    path: 'branding',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin', 'instructor')],
    loadComponent: () => import('./pages/branding.component').then((m) => m.BrandingComponent),
  },
  {
    path: 'site-profile',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin', 'instructor')],
    loadComponent: () =>
      import('./pages/site-profile.component').then((m) => m.SiteProfileComponent),
  },
  {
    path: 'courses',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin', 'instructor')],
    loadChildren: () => import('./courses.routes').then((m) => m.courseRoutes),
  },
  {
    path: 'quizzes',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin', 'instructor')],
    loadComponent: () => import('./pages/quizzes.component').then((m) => m.QuizzesComponent),
  },
  {
    path: 'quizzes/:id',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin', 'instructor')],
    loadComponent: () => import('./pages/quiz-editor.component').then((m) => m.QuizEditorComponent),
  },
  {
    path: 'games',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin', 'instructor')],
    loadComponent: () => import('./pages/games.component').then((m) => m.GamesComponent),
  },
  {
    path: 'games/:id',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin', 'instructor')],
    loadComponent: () => import('./pages/game-editor.component').then((m) => m.GameEditorComponent),
  },
  {
    path: 'knowledge',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin')],
    loadComponent: () => import('./pages/knowledge.component').then((m) => m.KnowledgeComponent),
  },
  {
    path: 'coach-review',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin', 'instructor')],
    loadComponent: () =>
      import('./pages/coach-review.component').then((m) => m.CoachReviewComponent),
  },
  {
    path: 'standards',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin', 'instructor')],
    loadComponent: () => import('./pages/standards.component').then((m) => m.StandardsComponent),
  },
  {
    // Messages to the company's people, in the app's Messages and as push notifications.
    path: 'announcements',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin')],
    loadComponent: () =>
      import('./pages/announcements.component').then((m) => m.AnnouncementsComponent),
  },
  {
    path: 'lrs',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin')],
    loadComponent: () => import('./pages/lrs.component').then((m) => m.LrsComponent),
  },
  {
    path: 'reports',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin', 'instructor')],
    loadComponent: () => import('./pages/reports.component').then((m) => m.ReportsComponent),
  },
  {
    path: 'client-report',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin')],
    loadComponent: () =>
      import('./pages/client-report.component').then((m) => m.ClientReportComponent),
  },
  {
    path: 'analytics',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin', 'instructor')],
    loadComponent: () => import('./pages/analytics.component').then((m) => m.AnalyticsComponent),
  },
  {
    path: 'cohorts',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin', 'instructor')],
    loadComponent: () => import('./pages/cohorts.component').then((m) => m.CohortsComponent),
  },
  {
    path: 'badges',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin', 'instructor')],
    loadComponent: () => import('./pages/badges.component').then((m) => m.BadgesComponent),
  },
  {
    path: 'arcade',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin')],
    loadComponent: () =>
      import('./pages/arcade-settings.component').then((m) => m.ArcadeSettingsComponent),
  },
  {
    path: 'practical',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin', 'instructor')],
    loadComponent: () => import('./pages/practical.component').then((m) => m.PracticalComponent),
  },
  {
    path: 'floor-checks',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin', 'instructor')],
    loadComponent: () =>
      import('./pages/floor-checks.component').then((m) => m.FloorChecksComponent),
  },
  {
    path: 'training-matrix',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin', 'instructor')],
    loadComponent: () =>
      import('./pages/training-matrix.component').then((m) => m.TrainingMatrixComponent),
  },
  {
    // Support tickets from learners (apps/support): inbox, how-to guide, one ticket.
    path: 'support',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin')],
    loadComponent: () =>
      import('./pages/support/support-lib.pages').then((m) => m.SupportInboxComponent),
  },
  {
    path: 'support/guide',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin')],
    data: { audience: 'staff', backLabel: 'Support tickets' },
    loadComponent: () =>
      import('./pages/support/support-lib.pages').then((m) => m.SupportGuideComponent),
  },
  {
    path: 'support/:number',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin')],
    data: { backLabel: 'Support tickets' },
    loadComponent: () =>
      import('./pages/support/support-lib.pages').then((m) => m.SupportThreadComponent),
  },
  {
    // The Ideas board (apps/suggestions): ideas from learners, how-to guide, one idea
    // (with the "Manage this idea" panel).
    path: 'ideas',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin')],
    loadComponent: () =>
      import('./pages/support/support-lib.pages').then((m) => m.IdeasManageComponent),
  },
  {
    path: 'ideas/guide',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin')],
    data: {
      topic: 'ideas',
      audience: 'staff',
      backLink: '/ideas',
      backLabel: 'Ideas board',
      assetBase: 'assets/ideas-guide',
    },
    loadComponent: () =>
      import('./pages/support/support-lib.pages').then((m) => m.SupportGuideComponent),
  },
  {
    path: 'ideas/:id',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin')],
    data: { backLabel: 'Ideas board' },
    loadComponent: () =>
      import('./pages/support/support-lib.pages').then((m) => m.IdeaDetailComponent),
  },
  {
    // Error log (apps/errorlog): server errors and app crashes, kept per tenant.
    path: 'errors',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin')],
    loadComponent: () =>
      import('./pages/support/support-lib.pages').then((m) => m.ErrorLogComponent),
  },
  {
    path: 'audit',
    component: AuditLogComponent,
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin')],
  },
  {
    path: 'access-review',
    component: AccessReviewComponent,
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin')],
  },
  {
    // In-app wiki: step-by-step guides with screenshots and FAQs (EN/ES).
    path: 'wiki',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin', 'instructor')],
    loadComponent: () => import('./pages/wiki.page').then((m) => m.WikiPageComponent),
  },
  {
    path: 'wiki/:slug',
    canActivate: [authGuard, tenantGuard, roleGuard('tenant_admin', 'instructor')],
    loadComponent: () => import('./pages/wiki.page').then((m) => m.WikiPageComponent),
  },
  { path: '**', redirectTo: '' },
];
