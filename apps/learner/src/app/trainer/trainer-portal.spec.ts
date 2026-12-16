import { TestBed } from '@angular/core/testing';
import { Router, type Routes, UrlTree, provideRouter } from '@angular/router';
import { AuthService, ForgeSession, TenantService, authGuard } from '@assurance/auth';
import { companySlug } from './trainer-company.component';
import {
  mayRunClasses,
  trainerCompanyGuard,
  trainerPortalGuard,
  withTrainerPortal,
} from './trainer-portal';

let portal: boolean;
let company: string | null;
let signedIn: boolean;
let role: string;

async function run(guard: typeof trainerPortalGuard, url = '/engage'): Promise<true | string> {
  TestBed.resetTestingModule();
  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      {
        provide: TenantService,
        useValue: { isTrainerPortal: portal, tenantId: () => company },
      },
      {
        provide: AuthService,
        useValue: { ready: async () => undefined, isAuthenticated: () => signedIn },
      },
      {
        provide: ForgeSession,
        useValue: { settled: async () => ({ kind: 'member', me: { member: { role } } }) },
      },
    ],
  });
  const router = TestBed.inject(Router);
  const result = await TestBed.runInInjectionContext(() => guard({} as never, { url } as never));
  return result instanceof UrlTree ? router.serializeUrl(result) : (result as true);
}

describe('trainer portal', () => {
  beforeEach(() => {
    portal = true;
    company = 'granite';
    signedIn = true;
    role = 'instructor';
  });

  it('does nothing on a company host', async () => {
    portal = false;
    role = 'learner';
    expect(await run(trainerPortalGuard, '/courses')).toBe(true);
    expect(await run(trainerCompanyGuard, '/login')).toBe(true);
  });

  it('asks for the company before anything else', async () => {
    company = null;
    expect(await run(trainerPortalGuard)).toBe('/trainer/company');
    expect(await run(trainerCompanyGuard, '/login')).toBe('/trainer/company');
  });

  it('lets an instructor into Engage', async () => {
    expect(await run(trainerPortalGuard, '/engage')).toBe(true);
  });

  it('lets a superadmin into Engage', async () => {
    role = 'superadmin';
    expect(await run(trainerPortalGuard, '/engage')).toBe(true);
  });

  it.each(['learner', 'tenant_admin', 'b2c_customer'])('turns away a %s', async (who) => {
    role = who;
    expect(await run(trainerPortalGuard)).toBe('/trainer/not-a-trainer');
  });

  it('keeps trainers on Engage, profile and security', async () => {
    expect(await run(trainerPortalGuard, '/courses')).toBe('/engage');
    expect(await run(trainerPortalGuard, '/')).toBe('/engage');
    expect(await run(trainerPortalGuard, '/profile')).toBe(true);
  });

  it('leaves signing in to authGuard', async () => {
    signedIn = false;
    expect(await run(trainerPortalGuard)).toBe(true);
  });

  it('puts the portal guard in front of every signed-in route', () => {
    const page = { path: 'courses', canActivate: [authGuard] };
    const open = { path: 'forgot-password' };
    const routes: Routes = withTrainerPortal([{ path: 'login' }, page, open]);
    expect(routes.find((r) => r.path === 'courses')?.canActivate?.[0]).toBe(trainerPortalGuard);
    expect(routes.find((r) => r.path === 'login')?.canActivate?.[0]).toBe(trainerCompanyGuard);
    expect(routes.find((r) => r.path === 'forgot-password')?.canActivate).toBeUndefined();
    expect(routes[0]?.path).toBe('trainer/company');
  });

  it('matches the API on who runs classes', () => {
    expect(mayRunClasses('instructor')).toBe(true);
    expect(mayRunClasses('superadmin')).toBe(true);
    expect(mayRunClasses('tenant_admin')).toBe(false);
    expect(mayRunClasses('learner')).toBe(false);
    expect(mayRunClasses(null)).toBe(false);
  });

  it('reads a company from what trainers type', () => {
    expect(companySlug('Granite', 'soteriaforge.online')).toBe('granite');
    expect(companySlug('https://granite.soteriaforge.online/login', 'soteriaforge.online')).toBe(
      'granite',
    );
    expect(companySlug('trainer.soteriaforge.online', 'soteriaforge.online')).toBeNull();
    expect(companySlug('not a company', 'soteriaforge.online')).toBeNull();
  });
});
