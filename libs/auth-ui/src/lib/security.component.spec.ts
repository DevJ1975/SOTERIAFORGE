import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ActivatedRoute, Router, provideRouter } from '@angular/router';
import { TranslocoTestingModule } from '@jsverse/transloco';
import { ASSURANCE_ENV, AuthError, AuthService, type ForgeMe } from '@assurance/auth';
import { axe, toHaveNoViolations } from 'jest-axe';
import { SecurityComponent } from './security.component';

expect.extend(toHaveNoViolations);

const transloco = () =>
  TranslocoTestingModule.forRoot({
    langs: { en: { auth: { security: 'Security', mfa: { start: 'Set up' } } } },
    translocoConfig: { availableLangs: ['en'], defaultLang: 'en' },
    preloadLangs: true,
  });

function me(mfa: ForgeMe['mfa']): ForgeMe {
  return {
    member: {
      id: 'm1',
      uid: 'm1',
      tenantId: 'acme',
      email: 'boss@example.com',
      displayName: '',
      role: 'tenant_admin',
      status: 'active',
    },
    tenant: null,
    canAuthor: true,
    mfa,
  };
}

describe('SecurityComponent', () => {
  let fixture: ComponentFixture<SecurityComponent>;
  let http: HttpTestingController;
  const meState = signal<ForgeMe | null>(null);
  const auth = {
    me: meState,
    reloadMe: jest.fn(),
    signOutEverywhere: jest.fn(),
    changePassword: jest.fn(),
  };
  let returnUrl: string | null = null;

  beforeEach(async () => {
    returnUrl = null;
    auth.reloadMe.mockReset().mockResolvedValue(undefined);
    meState.set(
      me({ enabled: false, required: true, enrolmentPending: true, recoveryCodesLeft: 0 }),
    );
    await TestBed.configureTestingModule({
      imports: [SecurityComponent, transloco()],
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: AuthService, useValue: auth },
        { provide: ASSURANCE_ENV, useValue: { apiBaseUrl: 'https://api.test' } },
        {
          provide: ActivatedRoute,
          useValue: { snapshot: { queryParamMap: { get: () => returnUrl } } },
        },
      ],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(SecurityComponent);
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  it('tells members whose role requires it to enrol, accessibly', async () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[role="status"]')).not.toBeNull();
    expect(el.querySelectorAll('h1').length).toBe(1);
    expect(await axe(el)).toHaveNoViolations();
  });

  it('enrols: setup, confirm, then shows recovery codes and returns', async () => {
    returnUrl = '/members';
    const nav = jest.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    const cmp = fixture.componentInstance as unknown as {
      code: string;
      start: () => Promise<void>;
      confirm: () => Promise<void>;
      finish: () => Promise<void>;
    };

    const started = cmp.start();
    http
      .expectOne('https://api.test/api/auth/mfa/setup')
      .flush({ secret: 'ABC', otpauthUri: 'otpauth://totp/x', qrSvg: '<svg></svg>' });
    await started;
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('img')?.getAttribute('src')).toContain('data:image/svg+xml;base64,');
    expect(el.textContent).toContain('ABC');

    cmp.code = '123456';
    const confirmed = cmp.confirm();
    const req = http.expectOne('https://api.test/api/auth/mfa/confirm');
    expect(req.request.body).toEqual({ code: '123456' });
    req.flush({ recoveryCodes: ['aaaa-bbbb', 'cccc-dddd'] });
    await confirmed;
    fixture.detectChanges();
    expect(el.querySelectorAll('li').length).toBe(2);
    expect(auth.reloadMe).toHaveBeenCalled();

    await cmp.finish();
    expect(nav).toHaveBeenCalledWith('/members');
  });

  it('shows the API message when a code is wrong', async () => {
    const cmp = fixture.componentInstance as unknown as {
      code: string;
      confirm: () => Promise<void>;
    };
    cmp.code = '000000';
    const confirmed = cmp.confirm();
    http
      .expectOne('https://api.test/api/auth/mfa/confirm')
      .flush({ code: ["That code didn't match."] }, { status: 400, statusText: 'Bad Request' });
    await confirmed;
    fixture.detectChanges();
    expect(
      (fixture.nativeElement as HTMLElement).querySelector('[role="alert"]')?.textContent,
    ).toContain("That code didn't match.");
  });

  it('changes the password and shows why one is refused', async () => {
    meState.set(
      me({ enabled: false, required: false, enrolmentPending: false, recoveryCodesLeft: 0 }),
    );
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('#pw-current')).not.toBeNull();
    const cmp = fixture.componentInstance as unknown as {
      pwCurrent: string;
      pwNew: string;
      changePassword: () => Promise<void>;
    };

    auth.changePassword.mockRejectedValueOnce(
      new AuthError('auth/weak-password', 'This password is too common.', 400),
    );
    cmp.pwCurrent = 'old';
    cmp.pwNew = 'password123';
    await cmp.changePassword();
    fixture.detectChanges();
    expect(el.querySelector('[role="alert"]')?.textContent).toContain('too common');

    auth.changePassword.mockResolvedValueOnce(undefined);
    cmp.pwNew = 'a brand new passphrase';
    await cmp.changePassword();
    expect(auth.changePassword).toHaveBeenLastCalledWith('old', 'a brand new passphrase');
    expect(cmp.pwCurrent).toBe('');
    expect(cmp.pwNew).toBe('');
  });
});
