import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { ASSURANCE_ENV, type AssuranceEnvironment } from '@assurance/auth';
import { MembersComponent } from './members.component';

const testEnv: AssuranceEnvironment = {
  production: false,
  rootDomain: 'localhost',
  apiBaseUrl: 'http://api.test',
};

const alice = {
  id: 'm1',
  uid: 'm1',
  tenantId: 'acme',
  email: 'alice@example.com',
  displayName: 'Alice',
  role: 'learner',
  status: 'active',
};

interface Internals {
  inviteEmail: string;
  inviteRole: string | null;
  invite(): Promise<void>;
  changeRole(m: typeof alice, role: string): Promise<void>;
  deactivate(m: typeof alice): Promise<void>;
  reactivate(m: typeof alice): Promise<void>;
  exportData(m: typeof alice): Promise<void>;
  inviteLink(): string | null;
  inviteNote(): string | null;
  inviteEmailed(): boolean;
  resendInvite(m: unknown): Promise<void>;
  changeLanguage(m: typeof alice, language: string): Promise<void>;
  actionError(): string | null;
}

describe('MembersComponent', () => {
  let http: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [MembersComponent],
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: ASSURANCE_ENV, useValue: testEnv },
      ],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  async function load(members: unknown[] = []) {
    const fixture = TestBed.createComponent(MembersComponent);
    fixture.detectChanges();
    http.expectOne('http://api.test/api/members').flush(members);
    await fixture.whenStable();
    fixture.detectChanges();
    return { fixture, comp: fixture.componentInstance as unknown as Internals };
  }

  it('lists members from the API and renders the invite form', async () => {
    const { fixture } = await load([alice]);
    const text: string = fixture.nativeElement.textContent;
    expect(text).toContain('Members');
    expect(text).toContain('Invite Member');
    expect(text).toContain('alice@example.com');
  });

  it('invites a member and shows the returned invite link', async () => {
    const { comp } = await load();
    comp.inviteEmail = 'bob@example.com';
    comp.inviteRole = 'learner';
    const done = comp.invite();
    const req = http.expectOne('http://api.test/api/members/invite');
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({
      email: 'bob@example.com',
      role: 'learner',
      displayName: undefined,
      emailLanguage: '',
    });
    req.flush({
      member: alice,
      inviteLink: 'https://acme.test/accept-invite?token=t',
      email: 'sent',
    });
    await Promise.resolve();
    http.expectOne('http://api.test/api/members').flush([alice]);
    await done;
    expect(comp.inviteLink()).toBe('https://acme.test/accept-invite?token=t');
    expect(comp.inviteNote()).toContain('Invite emailed');
    expect(comp.inviteEmailed()).toBe(true);
  });

  it('shows the invite email status and resends the invite', async () => {
    const pat = {
      ...alice,
      id: 'm2',
      email: 'pat@example.com',
      status: 'invited',
      inviteEmail: { status: 'failed', at: '2026-12-16T03:00:00Z', error: 'HTTP 422' },
    };
    const { fixture, comp } = await load([pat]);
    const el: HTMLElement = fixture.nativeElement;
    expect(el.querySelector('[data-testid="invite-email"]')?.textContent).toContain(
      'Invite email failed',
    );
    const done = comp.resendInvite(pat);
    const req = http.expectOne('http://api.test/api/members/m2/invite/resend');
    expect(req.request.method).toBe('POST');
    req.flush({
      member: pat,
      inviteLink: 'https://acme.test/accept-invite?token=new',
      email: 'queued',
    });
    await Promise.resolve();
    http.expectOne('http://api.test/api/members').flush([pat]);
    await done;
    expect(comp.inviteLink()).toBe('https://acme.test/accept-invite?token=new');
    expect(comp.inviteNote()).toContain('queued');
  });

  it("sets a person's email language with PUT members/{id}/email-language", async () => {
    const { comp } = await load([alice]);
    const done = comp.changeLanguage(alice, 'es');
    const req = http.expectOne('http://api.test/api/members/m1/email-language');
    expect(req.request.method).toBe('PUT');
    expect(req.request.body).toEqual({ emailLanguage: 'es' });
    req.flush({ ...alice, emailLanguage: 'es' });
    await Promise.resolve();
    http.expectOne('http://api.test/api/members').flush([alice]);
    await done;
  });

  it('changes a role with PATCH members/{id}/role', async () => {
    const { comp } = await load([alice]);
    const done = comp.changeRole(alice, 'instructor');
    const req = http.expectOne('http://api.test/api/members/m1/role');
    expect(req.request.method).toBe('PATCH');
    expect(req.request.body).toEqual({ role: 'instructor' });
    req.flush({ ...alice, role: 'instructor' });
    await Promise.resolve();
    http.expectOne('http://api.test/api/members').flush([]);
    await done;
  });

  it('deactivates and reactivates through the status endpoint', async () => {
    const { comp } = await load([alice]);
    for (const [fn, status] of [
      [() => comp.deactivate(alice), 'deactivated'],
      [() => comp.reactivate(alice), 'active'],
    ] as const) {
      const done = fn();
      const req = http.expectOne('http://api.test/api/members/m1/status');
      expect(req.request.method).toBe('PATCH');
      expect(req.request.body).toEqual({ status });
      req.flush({ ...alice, status });
      await Promise.resolve();
      http.expectOne('http://api.test/api/members').flush([alice]);
      await done;
    }
  });

  it('exports a member as a JSON download', async () => {
    const create = jest.fn(() => 'blob:x');
    const revoke = jest.fn();
    Object.defineProperty(URL, 'createObjectURL', { value: create, configurable: true });
    Object.defineProperty(URL, 'revokeObjectURL', { value: revoke, configurable: true });
    const click = jest
      .spyOn(HTMLAnchorElement.prototype, 'click')
      .mockImplementation(() => undefined);
    const { comp } = await load([alice]);
    const done = comp.exportData(alice);
    http.expectOne('http://api.test/api/members/m1/export').flush({ member: alice });
    await done;
    expect(create).toHaveBeenCalled();
    expect(click).toHaveBeenCalled();
    click.mockRestore();
  });

  it('keeps the table and shows the API message when a role change is refused', async () => {
    const { fixture, comp } = await load([alice]);
    const done = comp.changeRole(alice, 'instructor');
    http
      .expectOne('http://api.test/api/members/m1/role')
      .flush(
        { detail: "You can't change your own role." },
        { status: 403, statusText: 'Forbidden' },
      );
    await Promise.resolve();
    http.expectOne('http://api.test/api/members').flush([alice]);
    await done;
    fixture.detectChanges();
    expect(comp.actionError()).toBe("You can't change your own role.");
    expect(fixture.nativeElement.textContent).toContain('alice@example.com');
  });

  describe('field workers (username + PIN)', () => {
    const worker = {
      ...alice,
      id: 'w1',
      uid: 'w1',
      email: '',
      username: 'jo.smith',
      hasPin: true,
      pinLocked: true,
      displayName: 'Jo Smith',
    };
    type PinInternals = Internals & {
      workerName: string;
      workerPin: string;
      addWorker(): Promise<void>;
      resetPin(m: typeof worker): Promise<void>;
      clearPin(m: typeof worker): Promise<void>;
      pinResult(): { pin: string; signInUrl: string } | null;
    };
    const result = { member: worker, pin: '482613', signInUrl: 'https://acme.test/login?mode=pin' };

    it('shows the username, a PIN-locked tag and the PIN actions', async () => {
      const { fixture } = await load([worker]);
      const text: string = fixture.nativeElement.textContent;
      expect(text).toContain('Add Field Worker');
      expect(text).toContain('jo.smith · PIN');
      expect(text).toContain('PIN locked');
      expect(text).toContain('Reset PIN');
      expect(text).not.toContain('Turn off PIN'); // PIN-only: turning it off would strand them
    });

    it('adds a worker and shows the PIN once, with where to sign in', async () => {
      const { fixture, comp } = await load();
      const c = comp as unknown as PinInternals;
      c.workerName = ' Jo Smith ';
      c.workerPin = '482613';
      const done = c.addWorker();
      const req = http.expectOne('http://api.test/api/members/pin');
      expect(req.request.method).toBe('POST');
      expect(req.request.body).toEqual({
        displayName: 'Jo Smith',
        username: undefined,
        pin: '482613',
        email: undefined,
      });
      req.flush(result);
      await Promise.resolve();
      http.expectOne('http://api.test/api/members').flush([worker]);
      await done;
      fixture.detectChanges();
      const text: string = fixture.nativeElement.textContent;
      expect(text).toContain('482613');
      expect(text).toContain('https://acme.test/login?mode=pin');
    });

    it('resets a PIN with POST members/{id}/pin and shows the new one', async () => {
      const { comp } = await load([worker]);
      const c = comp as unknown as PinInternals;
      const done = c.resetPin(worker);
      const req = http.expectOne('http://api.test/api/members/w1/pin');
      expect(req.request.method).toBe('POST');
      expect(req.request.body).toEqual({});
      req.flush({ ...result, member: { ...worker, pinLocked: false } });
      await Promise.resolve();
      await Promise.resolve();
      http.expectOne('http://api.test/api/members').flush([worker]);
      await done;
      expect(c.pinResult()?.pin).toBe('482613');
    });

    it('turns a PIN off with DELETE members/{id}/pin', async () => {
      const both = { ...worker, email: 'jo@example.com' };
      const { fixture, comp } = await load([both]);
      expect(fixture.nativeElement.textContent).toContain('Turn off PIN');
      const done = (comp as unknown as PinInternals).clearPin(both);
      const req = http.expectOne('http://api.test/api/members/w1/pin');
      expect(req.request.method).toBe('DELETE');
      req.flush({ ...both, hasPin: false });
      await Promise.resolve();
      http.expectOne('http://api.test/api/members').flush([]);
      await done;
    });
  });
});
