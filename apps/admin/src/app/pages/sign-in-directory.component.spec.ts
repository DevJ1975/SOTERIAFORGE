import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ASSURANCE_ENV, type AssuranceEnvironment } from '@assurance/auth';
import { SignInDirectoryComponent } from './sign-in-directory.component';

const testEnv: AssuranceEnvironment = {
  production: false,
  rootDomain: 'localhost',
  apiBaseUrl: 'http://api.test',
};
const API = 'http://api.test/api/identity';

const settings = {
  ssoRequired: false,
  defaultRole: 'learner',
  scimSendInvites: false,
  oidcRedirectUri: 'http://api.test/api/auth/sso/oidc/callback',
  samlAcsUrl: 'http://api.test/api/auth/sso/saml/acs',
  scimBaseUrl: 'http://api.test/api/scim/v2',
};

interface Internals {
  tab: { set(t: string): void };
  add(preset: string): void;
  setDirectoryId(id: string): void;
  setDomains(value: string): void;
  saveProvider(): Promise<void>;
  createToken(): Promise<void>;
  tokenLabel: string;
  newToken(): string | null;
  providers(): { name: string }[];
  draft(): { issuer: string; emailDomains: string[]; clientId: string; clientSecret?: string };
}

async function setup() {
  TestBed.configureTestingModule({
    imports: [SignInDirectoryComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: ASSURANCE_ENV, useValue: testEnv },
    ],
  });
  const fixture = TestBed.createComponent(SignInDirectoryComponent);
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();
  http.expectOne(`${API}/settings`).flush(settings);
  http.expectOne(`${API}/providers`).flush([]);
  http.expectOne(`${API}/scim-tokens`).flush([]);
  await fixture.whenStable();
  fixture.detectChanges();
  return { fixture, http, cmp: fixture.componentInstance as unknown as Internals };
}

describe('SignInDirectoryComponent', () => {
  it('shows the redirect URI to register and offers each provider', async () => {
    const { fixture } = await setup();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('http://api.test/api/auth/sso/oidc/callback');
    expect(text).toContain('Add Microsoft Entra ID');
    expect(text).toContain('Add Google Workspace');
  });

  it('builds the Entra issuer from the directory ID and saves the provider', async () => {
    const { cmp, http } = await setup();
    cmp.add('microsoft');
    cmp.setDirectoryId('11111111-2222-3333-4444-555555555555');
    cmp.setDomains('acme.com, acme.co.uk');
    cmp.draft().clientId = 'client-1';
    cmp.draft().clientSecret = 'secret';
    const saving = cmp.saveProvider();
    const req = http.expectOne(`${API}/providers`);
    expect(req.request.method).toBe('POST');
    expect(req.request.body.issuer).toBe(
      'https://login.microsoftonline.com/11111111-2222-3333-4444-555555555555/v2.0',
    );
    expect(req.request.body.emailDomains).toEqual(['acme.com', 'acme.co.uk']);
    req.flush({ ...req.request.body, id: 'p1', hasClientSecret: true, linkedMembers: 0 });
    await saving;
    expect(cmp.providers().map((p) => p.name)).toEqual(['Microsoft Entra ID']);
  });

  it('shows a new SCIM token once', async () => {
    const { cmp, http } = await setup();
    cmp.tokenLabel = 'Entra';
    const creating = cmp.createToken();
    const req = http.expectOne(`${API}/scim-tokens`);
    expect(req.request.body).toEqual({ label: 'Entra' });
    req.flush({
      id: 't1',
      label: 'Entra',
      prefix: 'sfscim_abcd',
      createdAt: '2026-12-10T00:00:00Z',
      lastUsedAt: null,
      token: 'sfscim_secret',
    });
    await creating;
    expect(cmp.newToken()).toBe('sfscim_secret');
  });
});
