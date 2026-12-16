import { inject } from '@angular/core';
import { type CanActivateFn, type Route, Router, type Routes } from '@angular/router';
import { AuthService, ForgeSession, TenantService, authGuard } from '@assurance/auth';
import type { SfNavItem } from '@assurance/ui';

/**
 * The Forge Engage trainer portal: trainer.<root domain>.
 *
 * Why it lives inside the learner app instead of a new Angular app: every Engage
 * screen a trainer uses (the classroom list, the host panel, Zoom, crew games, the
 * hazard board) is already here, because learners join the same live classes on the
 * same pages. A second app would copy all of that and drift. So the learner build is
 * served on one more host, and on that host it narrows itself to trainers:
 *
 *  - the company comes from a remembered pick, not the address (TenantService);
 *  - only Engage (plus profile and security) is reachable, and the rail shows only it;
 *  - only instructors and superadmins get past sign-in. The API enforces the same rule
 *    on every class it creates or runs, so this guard is the friendly half, not the lock.
 *
 * Learners never come here. They join live classes from their own company's portal
 * (<company>.<root>/engage), signed in the usual way.
 */

/** The rail on the trainer portal: live classes only. */
export const TRAINER_NAV: readonly SfNavItem[] = [
  { link: '/engage', label: 'Engage', icon: 'engage' },
];

/** Pages a trainer may open on the portal; anything else lands on Engage. */
const TRAINER_PAGES = ['/engage', '/profile', '/security'];

/** Who may run a live class (mirrors ENGAGE_HOSTS in backend/apps/accounts/permissions.py). */
export function mayRunClasses(role: string | null | undefined): boolean {
  return role === 'instructor' || role === 'superadmin';
}

/** On the portal, sign-in waits until the trainer has picked their company. */
export const trainerCompanyGuard: CanActivateFn = () => {
  const tenant = inject(TenantService);
  if (!tenant.isTrainerPortal || tenant.tenantId()) return true;
  return inject(Router).createUrlTree(['/trainer/company']);
};

/**
 * Runs before authGuard on every signed-in page. Off the portal it does nothing, so
 * the learner portal behaves exactly as before.
 */
export const trainerPortalGuard: CanActivateFn = async (_route, state) => {
  const tenant = inject(TenantService);
  if (!tenant.isTrainerPortal) return true;
  const router = inject(Router);
  if (!tenant.tenantId()) return router.createUrlTree(['/trainer/company']);

  // inject() only works before the first await, so take everything up front.
  const auth = inject(AuthService);
  const session = inject(ForgeSession);
  await auth.ready();
  if (!auth.isAuthenticated()) return true; // authGuard sends them to sign in

  const access = await session.settled();
  if (access.kind === 'member' && !mayRunClasses(access.me.member.role)) {
    return router.createUrlTree(['/trainer/not-a-trainer']);
  }
  const path = state.url.split(/[?#]/)[0] || '/';
  if (!TRAINER_PAGES.some((page) => path === page || path.startsWith(`${page}/`))) {
    return router.createUrlTree(['/engage']);
  }
  return true;
};

/** The portal's own pages: pick a company, and "this portal is for trainers". */
export const TRAINER_ROUTES: Routes = [
  {
    path: 'trainer/company',
    data: { sfShell: 'none' },
    loadComponent: () =>
      import('./trainer-company.component').then((m) => m.TrainerCompanyComponent),
  },
  {
    path: 'trainer/not-a-trainer',
    data: { sfShell: 'none' },
    loadComponent: () => import('./trainer-only.component').then((m) => m.TrainerOnlyComponent),
  },
];

/**
 * Adds the portal guards to the app's routes: the company pick before `/login`, and
 * `trainerPortalGuard` in front of every page that needs a signed-in member.
 */
export function withTrainerPortal(routes: Routes): Routes {
  const add = (route: Route): Route => {
    if (route.path === 'login') {
      return { ...route, canActivate: [trainerCompanyGuard, ...(route.canActivate ?? [])] };
    }
    if (route.canActivate?.includes(authGuard)) {
      return { ...route, canActivate: [trainerPortalGuard, ...route.canActivate] };
    }
    return route;
  };
  // Portal pages go first so the catch-all `**` at the end can't swallow them.
  return [...TRAINER_ROUTES, ...routes.map(add)];
}
