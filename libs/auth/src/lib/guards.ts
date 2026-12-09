import { inject } from '@angular/core';
import { type CanActivateFn, Router, type UrlTree } from '@angular/router';
import type { CustomClaims, Role } from '@assurance/shared';
import { AuthService } from './auth.service';
import { canAccessTenant, hasRole, isSuperadmin } from './claims';
import { ForgeSession } from './forge-api';
import type { ForgeMe } from './forge-me';
import { TenantService } from './tenant.service';

/**
 * The role and tenant guards decide on, from Postgres via `/api/me`. A refusal
 * there, or no session, denies.
 *
 * Guards are UX; the API enforces access server-side.
 */
async function membership(
  auth: AuthService,
  session: ForgeSession,
): Promise<{ claims: CustomClaims | null; me: ForgeMe } | null> {
  const api = await session.settled();
  if (api.kind !== 'member' || api.me.member.status !== 'active') return null;
  return { claims: auth.claims(), me: api.me };
}

/** Requires an authenticated user; redirects to /login otherwise. */
export const authGuard: CanActivateFn = async (_route, state) => {
  const auth = inject(AuthService);
  const router = inject(Router);

  await auth.ready();
  if (auth.isAuthenticated()) return true;

  return router.createUrlTree(['/login'], { queryParams: { returnUrl: state.url } });
};

/**
 * Sends a member whose role requires two-step sign-in to `/security` until they
 * enrol (the API refuses them everything else meanwhile).
 */
function enrolFirst(me: ForgeMe, router: Router, url: string): UrlTree | null {
  if (!me.mfa?.enrolmentPending) return null;
  return router.createUrlTree(['/security'], { queryParams: { returnUrl: url } });
}

/** Requires one of the given roles. Usage: `roleGuard('tenant_admin', 'instructor')`. */
export function roleGuard(...roles: Role[]): CanActivateFn {
  return async (_route, state) => {
    const auth = inject(AuthService);
    const session = inject(ForgeSession);
    const router = inject(Router);

    const found = await membership(auth, session);
    const who = found?.claims ?? null;
    if (found && who && (isSuperadmin(who) || hasRole(who, ...roles))) {
      return enrolFirst(found.me, router, state.url) ?? true;
    }
    return router.createUrlTree(['/forbidden']);
  };
}

/** Platform-only guard for the superadmin console. */
export const superadminGuard: CanActivateFn = async (_route, state) => {
  const auth = inject(AuthService);
  const session = inject(ForgeSession);
  const router = inject(Router);
  const found = await membership(auth, session);
  if (!found || !isSuperadmin(found.claims)) return router.createUrlTree(['/forbidden']);
  return enrolFirst(found.me, router, state.url) ?? true;
};

/**
 * Ensures the user may act in the host-resolved tenant — the client-side half
 * of tenant isolation (the API enforces the authoritative half).
 */
export const tenantGuard: CanActivateFn = async (_route, state) => {
  const auth = inject(AuthService);
  const session = inject(ForgeSession);
  const tenant = inject(TenantService);
  const router = inject(Router);

  const found = await membership(auth, session);
  const who = found?.claims ?? null;
  const activeTenant = tenant.tenantId();
  if (found && who && activeTenant && canAccessTenant(who, activeTenant)) {
    return enrolFirst(found.me, router, state.url) ?? true;
  }
  return router.createUrlTree(['/forbidden']);
};
