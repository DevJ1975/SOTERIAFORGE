import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { ASSURANCE_ENV, type AssuranceEnvironment } from '@assurance/auth';
import { type InviteLink, type InviteList, InvitesService } from '../services/invites.service';
import { type TenantRow, TenantsService } from '../services/tenants.service';
import { InvitesComponent } from './invites.component';

const testEnv: AssuranceEnvironment = {
  production: false,
  rootDomain: 'localhost',
  apiBaseUrl: 'https://api.example.com',
};

const tenant = (id: string, plan: string): TenantRow => ({
  id,
  identityNumber: '482917',
  name: id === 'demo' ? 'Granite Peak Distribution' : 'Acme Corp',
  status: 'active',
  plan,
  customDomain: '',
  createdAt: '2026-01-01T00:00:00.000Z',
});

const list = (isDemo: boolean): InviteList => ({
  tenantId: isDemo ? 'demo' : 'acme',
  isDemo,
  roles: isDemo
    ? ['tenant_admin', 'instructor', 'learner', 'demo_tester']
    : ['tenant_admin', 'instructor', 'learner'],
  emailDelivers: false,
  lastResetAt: null,
  invites: [],
});

const created: InviteLink = {
  member: {
    id: 'm1',
    email: 'pat@example.com',
    displayName: 'Pat Doe',
    role: 'tenant_admin',
    status: 'invited',
    demoTester: true,
    accessExpiresAt: '2026-12-25T00:00:00Z',
    signInUrl: 'https://demo.admin.soteriaforge.online/login',
    invitedAt: '2026-12-11T00:00:00Z',
  },
  inviteLink: 'https://demo.soteriaforge.online/accept-invite?token=abc',
  signInUrl: 'https://demo.admin.soteriaforge.online/login',
  email: 'not_configured',
};

const invitesApi = {
  list: jest.fn(async (id: string) => list(id === 'demo')),
  invite: jest.fn(async () => created),
  newLink: jest.fn(async () => created),
  remove: jest.fn(async () => undefined),
  resetDemo: jest.fn(async () => ({
    resetAt: '2026-12-11T00:00:00Z',
    people: 18,
    passwordsRestored: 1,
    peopleRemoved: 2,
    peopleDeactivated: 0,
    hiddenCourses: 1,
    enrollmentsWithHistory: 31,
    cleared: 400,
  })),
};
const tenantsApi = { list: jest.fn(async () => [tenant('acme', 'pro'), tenant('demo', 'demo')]) };

interface Internals {
  email: string;
  role: string;
  accessDays: number;
  confirm: string;
  pickTenant(id: string): Promise<void>;
  send(): Promise<void>;
  reset(): Promise<void>;
}

describe('InvitesComponent', () => {
  async function create(query: Record<string, string> = {}) {
    jest.clearAllMocks();
    await TestBed.configureTestingModule({
      imports: [InvitesComponent],
      providers: [
        provideRouter([]),
        { provide: ASSURANCE_ENV, useValue: testEnv },
        { provide: InvitesService, useValue: invitesApi },
        { provide: TenantsService, useValue: tenantsApi },
        {
          provide: ActivatedRoute,
          useValue: { snapshot: { queryParamMap: convertToParamMap(query), fragment: null } },
        },
      ],
    }).compileComponents();
    const fixture = TestBed.createComponent(InvitesComponent);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    return fixture;
  }

  it('offers Demo tester and the reset only for a demo tenant', async () => {
    const fixture = await create();
    const el: HTMLElement = fixture.nativeElement;
    expect(invitesApi.list).toHaveBeenCalledWith('acme');
    expect(el.textContent).not.toContain('Demo tester');
    expect(el.querySelector('[data-testid="reset"]')).toBeNull();

    await (fixture.componentInstance as unknown as Internals).pickTenant('demo');
    fixture.detectChanges();
    expect(el.textContent).toContain('Demo tester');
    expect(el.querySelector('[data-testid="reset"]')).not.toBeNull();
  });

  it('invites a demo tester and shows the link to copy', async () => {
    const fixture = await create({ tenant: 'demo' });
    const c = fixture.componentInstance as unknown as Internals;
    c.email = 'pat@example.com';
    c.role = 'demo_tester';
    c.accessDays = 7;
    await c.send();
    fixture.detectChanges();
    expect(invitesApi.invite).toHaveBeenCalledWith('demo', {
      email: 'pat@example.com',
      displayName: undefined,
      role: 'demo_tester',
      sendEmail: true,
      accessDays: 7,
      emailLanguage: '',
    });
    const result = fixture.nativeElement.querySelector('[data-testid="result"]') as HTMLElement;
    expect(result.textContent).toContain('Email isn’t set up');
    expect((result.querySelector('[data-testid="fallback"]') as HTMLDetailsElement).open).toBe(
      true,
    );
    expect((result.querySelector('input') as HTMLInputElement).value).toBe(created.inviteLink);
    expect(result.querySelector('textarea')?.value).toContain('our demo company');
  });

  it('says the invite was emailed and folds the copy-and-paste link away', async () => {
    invitesApi.invite.mockImplementationOnce(async () => ({ ...created, email: 'sent' as const }));
    const fixture = await create({ tenant: 'demo' });
    const c = fixture.componentInstance as unknown as Internals;
    c.email = 'pat@example.com';
    await c.send();
    fixture.detectChanges();
    const result = fixture.nativeElement.querySelector('[data-testid="result"]') as HTMLElement;
    expect(result.textContent).toContain('Invite emailed to');
    expect(result.textContent).toContain('Nothing else to do');
    const fallback = result.querySelector('[data-testid="fallback"]') as HTMLDetailsElement;
    expect(fallback.open).toBe(false);
  });

  it('shows whether the invite email went out and resends it', async () => {
    const waiting = {
      ...created.member,
      demoTester: false,
      inviteEmail: { status: 'failed' as const, at: '2026-12-16T03:00:00Z', error: 'HTTP 422' },
    };
    invitesApi.list.mockImplementation(async () => ({ ...list(false), invites: [waiting] }));
    const fixture = await create();
    const el: HTMLElement = fixture.nativeElement;
    expect(el.querySelector('[data-testid="invite-email"]')?.textContent).toContain('email failed');
    (el.querySelector('[data-testid="resend"] button') as HTMLButtonElement).click();
    await fixture.whenStable();
    expect(invitesApi.newLink).toHaveBeenCalledWith('acme', 'm1', true);
    invitesApi.list.mockImplementation(async (id: string) => list(id === 'demo'));
  });

  it('resets the demo only with the typed confirmation', async () => {
    const fixture = await create({ tenant: 'demo' });
    const c = fixture.componentInstance as unknown as Internals;
    c.confirm = 'demo';
    await c.reset();
    fixture.detectChanges();
    expect(invitesApi.resetDemo).toHaveBeenCalledWith('demo', 'demo', true);
    expect(fixture.nativeElement.textContent).toContain('Demo reset. 18 demo people restored');
  });
});
