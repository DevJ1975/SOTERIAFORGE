import { TestBed } from '@angular/core/testing';
import { ASSURANCE_ENV, type AssuranceEnvironment } from './assurance-environment';
import { AuthService } from './auth.service';
import type { ForgeMe } from './forge-me';
import {
  DEVICE_TENANT_KEY,
  KNOWN_DEVICE_KEY,
  NATIVE_TOKEN_VAULT,
  type TokenVault,
} from './native-session';
import { TenantService } from './tenant.service';

/** The iPhone / iPad app: Keychain refresh token, tenant found from the work email. */
const env: AssuranceEnvironment = {
  production: false,
  rootDomain: 'soteriaforge.com',
  apiBaseUrl: 'https://api.test',
  native: true,
};

const ME: ForgeMe = {
  member: {
    id: 'm1',
    uid: 'm1',
    tenantId: 'acme',
    email: 'ada@acme.com',
    displayName: 'Ada',
    role: 'learner',
    status: 'active',
  },
  tenant: { id: 'acme', name: 'Acme', status: 'active', branding: {} },
  canAuthor: false,
};

type Reply = { status?: number; body?: unknown };
let calls: { path: string; body: Record<string, unknown>; headers: Record<string, string> }[];
let replies: Record<string, Reply | Reply[]>;
let stored: string | null;

const vault: TokenVault = {
  get: async () => stored,
  set: async (refresh) => {
    stored = refresh;
  },
  clear: async () => {
    stored = null;
  },
};

beforeEach(() => {
  calls = [];
  replies = {};
  stored = null;
  localStorage.clear();
  global.fetch = jest.fn(async (url: string, init?: RequestInit) => {
    const path = new URL(url).pathname;
    calls.push({
      path,
      body: init?.body ? JSON.parse(init.body as string) : {},
      headers: (init?.headers ?? {}) as Record<string, string>,
    });
    const r = replies[path];
    const { status = 200, body = {} } = Array.isArray(r)
      ? (r.shift() ?? { status: 500 })
      : (r ?? { status: 404 });
    return { ok: status >= 200 && status < 300, status, json: async () => body } as Response;
  }) as unknown as typeof fetch;
});

function setup(): { auth: AuthService; tenant: TenantService } {
  TestBed.resetTestingModule();
  TestBed.configureTestingModule({
    providers: [
      { provide: ASSURANCE_ENV, useValue: env },
      { provide: NATIVE_TOKEN_VAULT, useValue: vault },
    ],
  });
  return { auth: TestBed.inject(AuthService), tenant: TestBed.inject(TenantService) };
}

describe('AuthService in the iPhone / iPad app', () => {
  it('signs in with an emailed code, keeps the refresh token and remembers the tenant', async () => {
    replies = {
      '/api/auth/email/start': { status: 202 },
      '/api/auth/email/verify': { body: { access: 'tok-1', expiresIn: 900, refresh: 'r-1' } },
      '/api/me': { body: ME },
    };
    const { auth, tenant } = setup();
    await auth.ready();
    expect(tenant.tenantId()).toBeNull();

    await auth.startEmailCode(' ada@acme.com ');
    const result = await auth.verifyEmailCode('ada@acme.com', '123456');

    expect(result).toEqual({ status: 'signed-in' });
    expect(stored).toBe('r-1');
    expect(tenant.tenantId()).toBe('acme');
    expect(localStorage.getItem(DEVICE_TENANT_KEY)).toBe('acme');
    const verify = calls.find((c) => c.path === '/api/auth/email/verify')!;
    expect(verify.body).toEqual({ client: 'mobile', email: 'ada@acme.com', code: '123456' });
    expect(verify.headers['X-Forge-Client']).toBe('mobile');
    expect(calls.find((c) => c.path === '/api/auth/email/start')!.body['email']).toBe(
      'ada@acme.com',
    );
  });

  it('asks which company when the email is in several, then finishes there', async () => {
    replies = {
      '/api/auth/email/verify': {
        body: {
          chooseTenant: true,
          ticket: 't-1',
          tenants: [
            { id: 'acme', name: 'Acme', branding: {} },
            { id: 'lakewood', name: 'Lakewood', branding: {} },
          ],
        },
      },
      '/api/auth/email/choose': { body: { access: 'tok-1', expiresIn: 900, refresh: 'r-1' } },
      '/api/me': { body: ME },
    };
    const { auth } = setup();
    await auth.ready();

    const result = await auth.verifyEmailCode('ada@acme.com', '123456');
    expect(result.status).toBe('choose');
    expect(auth.isAuthenticated()).toBe(false);

    await auth.chooseTenant('acme');
    expect(calls.find((c) => c.path === '/api/auth/email/choose')!.body).toEqual({
      client: 'mobile',
      ticket: 't-1',
      tenant: 'acme',
    });
    expect(auth.isAuthenticated()).toBe(true);
  });

  it('maps a wrong code to its own message', async () => {
    replies = { '/api/auth/email/verify': { status: 401, body: { detail: 'nope' } } };
    const { auth } = setup();
    await auth.ready();
    await expect(auth.verifyEmailCode('ada@acme.com', '000000')).rejects.toMatchObject({
      code: 'auth/invalid-email-code',
    });
  });

  it('restores the session from the Keychain on launch', async () => {
    stored = 'r-saved';
    localStorage.setItem(DEVICE_TENANT_KEY, 'acme');
    replies = {
      '/api/auth/refresh': { body: { access: 'tok-2', expiresIn: 900, refresh: 'r-next' } },
      '/api/me': { body: ME },
    };
    const { auth, tenant } = setup();
    await auth.ready();

    expect(tenant.tenantId()).toBe('acme');
    expect(auth.isAuthenticated()).toBe(true);
    expect(calls[0].body).toEqual({ client: 'mobile', refresh: 'r-saved' });
    expect(stored).toBe('r-next');
  });

  it('keeps the saved token when offline at launch', async () => {
    stored = 'r-saved';
    global.fetch = jest.fn(async () => {
      throw new TypeError('offline');
    }) as unknown as typeof fetch;
    const { auth } = setup();
    await auth.ready();
    expect(stored).toBe('r-saved');
  });

  it('forgets the token and the tenant when the server ends the session', async () => {
    stored = 'r-revoked';
    localStorage.setItem(DEVICE_TENANT_KEY, 'acme');
    replies = { '/api/auth/refresh': { status: 401 } };
    const { auth, tenant } = setup();
    await auth.ready();
    expect(stored).toBeNull();
    expect(tenant.tenantId()).toBeNull();
    expect(auth.isAuthenticated()).toBe(false);
  });

  it('sends the refresh token to log out, then forgets it', async () => {
    stored = 'r-saved';
    replies = {
      '/api/auth/refresh': { body: { access: 'tok-2', expiresIn: 900, refresh: 'r-next' } },
      '/api/me': { body: ME },
      '/api/auth/logout': { status: 204 },
    };
    const { auth, tenant } = setup();
    await auth.ready();
    await auth.signOutUser();
    expect(calls.find((c) => c.path === '/api/auth/logout')!.body).toEqual({
      client: 'mobile',
      refresh: 'r-next',
    });
    expect(stored).toBeNull();
    expect(tenant.tenantId()).toBeNull();
  });

  it('keeps the known-device token across sign-outs and sends it with PIN sign-ins', async () => {
    localStorage.setItem(DEVICE_TENANT_KEY, 'acme');
    replies = {
      '/api/auth/refresh': { status: 401 },
      '/api/auth/pin': [
        { body: { access: 'tok-1', expiresIn: 900, refresh: 'r-1', device: 'dev-1' } },
        { body: { access: 'tok-2', expiresIn: 900, refresh: 'r-2', device: 'dev-2' } },
      ],
      '/api/me': { body: ME },
      '/api/auth/logout': { status: 204 },
    };
    const { auth, tenant } = setup();
    await auth.ready();
    tenant.setDeviceTenant('acme');

    await auth.signInWithPin('ada', '482913');
    expect(calls.find((c) => c.path === '/api/auth/pin')!.body['device']).toBeUndefined();
    expect(localStorage.getItem(KNOWN_DEVICE_KEY)).toBe('dev-1');

    // The next worker on the shared iPad: the device token still vouches for it.
    await auth.signOutUser();
    expect(localStorage.getItem(KNOWN_DEVICE_KEY)).toBe('dev-1');
    tenant.setDeviceTenant('acme');
    await auth.signInWithPin('sam', '193746');
    const second = calls.filter((c) => c.path === '/api/auth/pin')[1];
    expect(second.body).toEqual({
      client: 'mobile',
      username: 'sam',
      pin: '193746',
      tenant: 'acme',
      device: 'dev-1',
    });
    expect(localStorage.getItem(KNOWN_DEVICE_KEY)).toBe('dev-2');
  });

  it('sends the known-device token with the authenticator code', async () => {
    localStorage.setItem(KNOWN_DEVICE_KEY, 'dev-1');
    replies = {
      '/api/auth/refresh': { status: 401 },
      '/api/auth/login': { body: { mfaRequired: true, challenge: 'c-1' } },
      '/api/auth/mfa/verify': {
        body: { access: 'tok-1', expiresIn: 900, refresh: 'r-1', device: 'dev-2' },
      },
      '/api/me': { body: ME },
    };
    const { auth } = setup();
    await auth.ready();
    expect(await auth.signInWithPassword('ada@acme.com', 'pw')).toBe('mfa-required');
    expect(calls.find((c) => c.path === '/api/auth/login')!.body['device']).toBe('dev-1');
    await auth.verifyMfaCode('123456');
    expect(calls.find((c) => c.path === '/api/auth/mfa/verify')!.body['device']).toBe('dev-1');
    expect(localStorage.getItem(KNOWN_DEVICE_KEY)).toBe('dev-2');
  });

  it('lets the person pick again after a company that is not theirs', async () => {
    replies = {
      '/api/auth/refresh': { status: 401 },
      '/api/auth/email/verify': {
        body: {
          chooseTenant: true,
          ticket: 't-1',
          tenants: [{ id: 'acme', name: 'Acme', branding: {} }],
        },
      },
      '/api/auth/email/choose': [
        { status: 400, body: { detail: "That company isn't one of yours." } },
        { body: { access: 'tok-1', expiresIn: 900, refresh: 'r-1' } },
      ],
      '/api/me': { body: ME },
    };
    const { auth } = setup();
    await auth.ready();
    await auth.verifyEmailCode('ada@acme.com', '123456');
    await expect(auth.chooseTenant('nope')).rejects.toMatchObject({ status: 400 });
    await auth.chooseTenant('acme');
    expect(calls.filter((c) => c.path === '/api/auth/email/choose')[1].body['ticket']).toBe('t-1');
    expect(auth.isAuthenticated()).toBe(true);
  });

  it('changes the password and keeps the new refresh token in the Keychain', async () => {
    replies = {
      '/api/auth/email/verify': { body: { access: 'tok-1', expiresIn: 900, refresh: 'r-1' } },
      '/api/me': { body: ME },
      '/api/auth/password': { body: { access: 'tok-2', expiresIn: 900, refresh: 'r-2' } },
    };
    const { auth } = setup();
    await auth.ready();
    await auth.verifyEmailCode('ada@acme.com', '123456');

    await auth.changePassword('old secret', 'a new passphrase');

    const change = calls.find((c) => c.path === '/api/auth/password')!;
    expect(change.body).toEqual({
      current: 'old secret',
      password: 'a new passphrase',
      client: 'mobile',
    });
    expect(change.headers['Authorization']).toBe('Bearer tok-1');
    expect(stored).toBe('r-2');
  });

  it("passes on the API's reason when a new password is refused", async () => {
    replies = {
      '/api/auth/email/verify': { body: { access: 'tok-1', expiresIn: 900, refresh: 'r-1' } },
      '/api/me': { body: ME },
      '/api/auth/password': { status: 400, body: { password: ['This password is too common.'] } },
    };
    const { auth } = setup();
    await auth.ready();
    await auth.verifyEmailCode('ada@acme.com', '123456');
    await expect(auth.changePassword('old', 'password123')).rejects.toMatchObject({
      status: 400,
      message: 'This password is too common.',
    });
    expect(stored).toBe('r-1');
  });
});
