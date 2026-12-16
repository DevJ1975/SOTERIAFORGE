import { TestBed } from '@angular/core/testing';
import { ASSURANCE_ENV } from './assurance-environment';
import { AuthError, AuthService } from './auth.service';
import { TenantService } from './tenant.service';
import {
  base64UrlToBytes,
  bytesToBase64Url,
  creationOptionsFromJson,
  credentialToJson,
  passkeyCancelled,
  requestOptionsFromJson,
} from './passkeys';

const bytes = (...values: number[]) => new Uint8Array(values).buffer;

describe('passkey helpers', () => {
  it('round-trips base64url without padding', () => {
    const data = bytes(0xfb, 0xff, 0x00, 0x10);
    const text = bytesToBase64Url(data);
    expect(text).toBe('-_8AEA');
    expect(new Uint8Array(base64UrlToBytes(text))).toEqual(new Uint8Array(data));
  });

  it('turns the API creation options into browser options', () => {
    const options = creationOptionsFromJson({
      challenge: 'AQID',
      rp: { id: 'soteriaforge.online', name: 'Soteria Forge' },
      user: { id: 'BAUG', name: 'pat@example.com', displayName: 'Pat' },
      pubKeyCredParams: [{ type: 'public-key', alg: -7 }],
      excludeCredentials: [{ type: 'public-key', id: 'BwgJ', transports: ['internal'] }],
    });
    expect(new Uint8Array(options.challenge as ArrayBuffer)).toEqual(new Uint8Array([1, 2, 3]));
    expect(new Uint8Array(options.user.id as ArrayBuffer)).toEqual(new Uint8Array([4, 5, 6]));
    expect(options.rp.id).toBe('soteriaforge.online');
    const excluded = options.excludeCredentials?.[0];
    expect(new Uint8Array(excluded?.id as ArrayBuffer)).toEqual(new Uint8Array([7, 8, 9]));
  });

  it('turns the API request options into browser options', () => {
    const options = requestOptionsFromJson({
      challenge: 'AQID',
      rpId: 'soteriaforge.online',
      userVerification: 'required',
    });
    expect(options.userVerification).toBe('required');
    expect(options.allowCredentials).toBeUndefined();
  });

  it('serialises a sign-in answer for the API', () => {
    const credential = {
      id: 'Cgs',
      rawId: bytes(10, 11),
      type: 'public-key',
      authenticatorAttachment: 'platform',
      response: {
        clientDataJSON: bytes(1),
        authenticatorData: bytes(2),
        signature: bytes(3),
        userHandle: bytes(4),
      },
      getClientExtensionResults: () => ({}),
    } as unknown as PublicKeyCredential;
    expect(credentialToJson(credential)).toEqual({
      id: 'Cgs',
      rawId: 'Cgs',
      type: 'public-key',
      authenticatorAttachment: 'platform',
      clientExtensionResults: {},
      response: {
        clientDataJSON: 'AQ',
        authenticatorData: 'Ag',
        signature: 'Aw',
        userHandle: 'BA',
      },
    });
  });

  it('knows a closed prompt', () => {
    expect(passkeyCancelled({ name: 'NotAllowedError' })).toBe(true);
    expect(passkeyCancelled(new Error('x'))).toBe(false);
  });
});

describe('AuthService passkeys', () => {
  let calls: { path: string; body: Record<string, unknown> }[];
  const replies: Record<string, { status?: number; body?: unknown }> = {};

  beforeEach(() => {
    calls = [];
    global.fetch = jest.fn(async (url: string, init?: RequestInit) => {
      const path = new URL(url).pathname;
      calls.push({ path, body: init?.body ? JSON.parse(String(init.body)) : {} });
      const { status = 200, body = {} } = replies[path] ?? { status: 404 };
      return { ok: status < 300, status, json: async () => body } as Response;
    }) as unknown as typeof fetch;
    Object.assign(window, { PublicKeyCredential: class PublicKeyCredential {} });
    Object.assign(navigator, {
      credentials: {
        get: jest.fn(async () => ({
          id: 'Cgs',
          rawId: bytes(10, 11),
          type: 'public-key',
          response: {
            clientDataJSON: bytes(1),
            authenticatorData: bytes(2),
            signature: bytes(3),
            userHandle: bytes(4),
          },
        })),
      },
    });
    replies['/api/auth/refresh'] = { status: 401 };
    replies['/api/auth/passkeys/sign-in/options'] = {
      body: { challengeId: 'c1', publicKey: { challenge: 'AQID', rpId: 'soteriaforge.online' } },
    };
    replies['/api/me'] = {
      body: {
        member: { id: 'm1', tenantId: 'acme', email: 'a@b.c', role: 'learner', status: 'active' },
        tenant: { id: 'acme', name: 'Acme', status: 'active', branding: {} },
      },
    };
  });

  function service(): AuthService {
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        { provide: ASSURANCE_ENV, useValue: { production: false, apiBaseUrl: 'https://api.test' } },
        { provide: TenantService, useValue: { tenantId: () => 'acme' } },
      ],
    });
    return TestBed.inject(AuthService);
  }

  it('signs in with the device passkey', async () => {
    replies['/api/auth/passkeys/sign-in'] = { body: { access: 'tok', expiresIn: 900 } };
    const auth = service();
    await auth.ready();
    await auth.signInWithPasskey();
    expect(auth.isAuthenticated()).toBe(true);
    const finish = calls.find((c) => c.path === '/api/auth/passkeys/sign-in');
    expect(finish?.body['challengeId']).toBe('c1');
    expect(finish?.body['tenant']).toBe('acme');
    expect((finish?.body['credential'] as { rawId: string }).rawId).toBe('Cgs');
  });

  it('reports a passkey from another organization', async () => {
    replies['/api/auth/passkeys/sign-in'] = {
      status: 403,
      body: { code: 'other_organization', detail: 'different organization' },
    };
    const auth = service();
    await auth.ready();
    await expect(auth.signInWithPasskey()).rejects.toMatchObject({
      code: 'auth/passkey-other-org',
    });
  });

  it('turns a closed prompt into passkey-cancelled', async () => {
    (navigator.credentials.get as jest.Mock).mockRejectedValue(
      Object.assign(new Error('closed'), { name: 'NotAllowedError' }),
    );
    const auth = service();
    await auth.ready();
    const err = await auth.signInWithPasskey().catch((e) => e);
    expect(err).toBeInstanceOf(AuthError);
    expect(err.code).toBe('auth/passkey-cancelled');
  });
});
