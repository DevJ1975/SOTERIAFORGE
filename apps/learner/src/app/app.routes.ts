import { Routes } from '@angular/router';
import { authGuard, tenantGuard } from '@assurance/auth';
import {
  EmailCodeSignInComponent,
  ForbiddenComponent,
  ForgotPasswordComponent,
  LoginComponent,
  SecurityComponent,
  SetPasswordComponent,
} from '@assurance/auth-ui';
import type { SfCrumb } from '@assurance/ui';
import { environment } from '../environments/environment';
import { dispatchLaunchGuard } from './pages/dispatch/dispatch-launch';
import type { LessonComponent } from './pages/lesson/lesson.component';

/**
 * Route `data` keys read by the Forge shell in AppComponent:
 *  - `crumbs`:  breadcrumb trail (last = current page)
 *  - `sfShell`: 'none' renders without rail/top bar (auth pages);
 *               'dark' switches to the Forge Engage dark variant.
 */
export interface ForgeRouteData {
  crumbs?: readonly SfCrumb[];
  sfShell?: 'none' | 'dark';
}

const crumb = (label: string): readonly SfCrumb[] => [{ label }];

const placeholder = () =>
  import('./pages/forge-placeholder.component').then((m) => m.ForgePlaceholderPageComponent);

export const appRoutes: Routes = [
  // The iPhone / iPad app signs in with a work email and an emailed code: there is no
  // tenant subdomain to scope a password sign-in to. On the web, field employees
  // without email sign in with a username and PIN.
  {
    path: 'login',
    component: environment.native ? EmailCodeSignInComponent : LoginComponent,
    data: { sfShell: 'none', pinSignIn: true },
  },
  { path: 'forgot-password', component: ForgotPasswordComponent, data: { sfShell: 'none' } },
  { path: 'reset-password', component: SetPasswordComponent, data: { sfShell: 'none' } },
  {
    path: 'accept-invite',
    component: SetPasswordComponent,
    data: { mode: 'invite', sfShell: 'none' },
  },
  { path: 'forbidden', component: ForbiddenComponent, data: { sfShell: 'none' } },
  {
    path: 'security',
    component: SecurityComponent,
    canActivate: [authGuard],
    data: { crumbs: crumb('Security') },
  },
  {
    path: '',
    pathMatch: 'full',
    canActivate: [authGuard, tenantGuard],
    data: { crumbs: crumb('Home') },
    loadComponent: () => import('./pages/dashboard.component').then((m) => m.DashboardComponent),
  },
  {
    path: 'courses',
    canActivate: [authGuard, tenantGuard],
    data: { crumbs: crumb('Courses') },
    loadComponent: () => import('./pages/courses.component').then((m) => m.CoursesComponent),
  },
  {
    path: 'courses/:id',
    canActivate: [authGuard, tenantGuard],
    data: { crumbs: [{ label: 'Courses', link: '/courses' }, { label: 'Course' }] },
    loadComponent: () =>
      import('./pages/course-detail.component').then((m) => m.CourseDetailComponent),
  },
  {
    path: 'courses/:courseId/lessons/:lessonId',
    canActivate: [authGuard, tenantGuard],
    canDeactivate: [(component: LessonComponent) => component.canLeave()],
    data: {
      crumbs: [{ label: 'Courses', link: '/courses' }, { label: 'Course' }, { label: 'Lesson' }],
    },
    loadComponent: () => import('./pages/lesson/lesson.component').then((m) => m.LessonComponent),
  },
  {
    path: 'engage',
    canActivate: [authGuard, tenantGuard],
    data: {
      crumbs: crumb('Engage'),
      sfShell: 'dark',
    },
    loadComponent: () => import('./pages/engage/engage.component').then((m) => m.EngageComponent),
  },
  {
    path: 'profile',
    canActivate: [authGuard, tenantGuard],
    data: { crumbs: crumb('Profile') },
    loadComponent: () => import('./pages/profile.component').then((m) => m.ProfileComponent),
  },
  {
    path: 'progress',
    canActivate: [authGuard, tenantGuard],
    data: { crumbs: crumb('Progress') },
    loadComponent: () => import('./pages/progress.component').then((m) => m.ProgressComponent),
  },
  {
    // Supervisors: their team's required training, printable (apps/workforce).
    path: 'my-team',
    canActivate: [authGuard, tenantGuard],
    data: { crumbs: crumb('My team') },
    loadComponent: () => import('./pages/my-team.component').then((m) => m.MyTeamComponent),
  },
  {
    // Link a VR headset: type the code the Meta Quest app shows (docs/quest-headset.md).
    path: 'headset',
    canActivate: [authGuard, tenantGuard],
    data: { crumbs: crumb('VR headset') },
    loadComponent: () =>
      import('./pages/headset/headset-link.component').then((m) => m.HeadsetLinkComponent),
  },
  {
    // The Forge Arcade: simulator cabinets, the daily challenge and cross-tenant boards.
    path: 'arcade',
    canActivate: [authGuard, tenantGuard],
    data: { crumbs: crumb('Arcade') },
    loadComponent: () => import('./pages/arcade/arcade.component').then((m) => m.ArcadeComponent),
  },
  {
    // Support tickets: open one, follow it, and read the how-to guide.
    path: 'support',
    canActivate: [authGuard, tenantGuard],
    data: { crumbs: crumb('Support') },
    loadComponent: () =>
      import('./pages/support/support.component').then((m) => m.SupportComponent),
  },
  {
    path: 'support/new',
    canActivate: [authGuard, tenantGuard],
    data: { crumbs: [{ label: 'Support', link: '/support' }, { label: 'New ticket' }] },
    loadComponent: () =>
      import('./pages/support/support-new.component').then((m) => m.SupportNewComponent),
  },
  {
    path: 'support/guide',
    canActivate: [authGuard, tenantGuard],
    data: {
      crumbs: [{ label: 'Support', link: '/support' }, { label: 'How it works' }],
      audience: 'learner',
    },
    loadComponent: () =>
      import('./pages/support/support-lib.pages').then((m) => m.SupportGuideComponent),
  },
  {
    // `number` is bound to the thread component's input (withComponentInputBinding).
    path: 'support/:number',
    canActivate: [authGuard, tenantGuard],
    data: { crumbs: [{ label: 'Support', link: '/support' }, { label: 'Ticket' }] },
    loadComponent: () =>
      import('./pages/support/support-lib.pages').then((m) => m.SupportThreadComponent),
  },
  {
    path: 'analytics',
    canActivate: [authGuard, tenantGuard],
    data: {
      crumbs: crumb('Analytics'),
      title: 'Analytics',
      description: 'Your mastery by topic and time on task.',
      phase: 'Planned',
      icon: 'analytics',
    },
    loadComponent: placeholder,
  },
  {
    path: 'history',
    canActivate: [authGuard, tenantGuard],
    data: {
      crumbs: crumb('History'),
      title: 'History',
      description: 'Everything you have completed, with certificates and transcripts.',
      phase: 'Planned',
      icon: 'history',
    },
    loadComponent: placeholder,
  },
  // The leaderboard is crews-only and lives on My Progress (SFG-SPC-FRG-011); the old
  // individual ranking is gone, so keep bookmarks and the bottom-nav link working.
  { path: 'leaderboard', redirectTo: 'progress', pathMatch: 'full' },
  {
    path: 'tutor',
    canActivate: [authGuard, tenantGuard],
    data: { crumbs: crumb('Ask Forge') },
    loadComponent: () => import('./pages/tutor.component').then((m) => m.TutorPageComponent),
  },
  {
    // A course opened from another LMS (SCORM or cmi5 export). The launch guard runs
    // first so cmi5 launch parameters survive the redirect to sign in.
    path: 'dispatch/:id',
    canActivate: [dispatchLaunchGuard, authGuard, tenantGuard],
    data: { sfShell: 'none' },
    loadComponent: () =>
      import('./pages/dispatch/dispatch.component').then((m) => m.DispatchComponent),
  },
  { path: '**', redirectTo: '' },
];
