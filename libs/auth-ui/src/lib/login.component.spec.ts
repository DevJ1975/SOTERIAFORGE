import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, Router, provideRouter } from '@angular/router';
import { TranslocoTestingModule } from '@jsverse/transloco';
import { AuthService } from '@assurance/auth';
import { axe, toHaveNoViolations } from 'jest-axe';
import { LoginComponent } from './login.component';

expect.extend(toHaveNoViolations);

const en = {
  auth: {
    signIn: 'Sign in',
    email: 'Email',
    password: 'Password',
    forgotPassword: 'Forgot password?',
    signInWith: 'Sign in with',
    usernameAndPin: 'Username & PIN',
    username: 'Username',
    pin: 'PIN',
    forgotPin: 'Forgot your PIN? Ask your supervisor.',
    sso: { or: 'or', continueWith: 'Continue with {{name}}', signingIn: 'Signing you in…' },
    errors: {
      ssoNotAllowed: 'That account is not from your organization.',
      invalidCredentials: 'Invalid email or password.',
      invalidPin: 'Invalid username or PIN.',
      generic: 'Something went wrong.',
    },
  },
};

const transloco = () =>
  TranslocoTestingModule.forRoot({
    langs: { en },
    translocoConfig: { availableLangs: ['en'], defaultLang: 'en' },
    preloadLangs: true,
  });

describe('LoginComponent', () => {
  let fixture: ComponentFixture<LoginComponent>;
  const auth = {
    signInWithPassword: jest.fn(),
    verifyMfaCode: jest.fn(),
    ssoProviders: jest.fn(),
    ssoStartUrl: jest.fn(),
    finishSso: jest.fn(),
  };
  let returnUrl: string | null = null;

  beforeEach(async () => {
    auth.signInWithPassword.mockReset();
    auth.verifyMfaCode.mockReset();
    auth.ssoProviders.mockReset().mockResolvedValue({ providers: [], required: false });
    auth.ssoStartUrl.mockReset().mockReturnValue('https://api.test/api/auth/sso/p1/start');
    auth.finishSso.mockReset();
    returnUrl = null;
    await TestBed.configureTestingModule({
      imports: [LoginComponent, transloco()],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: auth },
        {
          provide: ActivatedRoute,
          useValue: { snapshot: { queryParamMap: { get: () => returnUrl } } },
        },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(LoginComponent);
    fixture.detectChanges();
  });

  it('has no accessibility violations', async () => {
    expect(await axe(fixture.nativeElement)).toHaveNoViolations();
  });

  it('associates both inputs with a label and exposes a single h1', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelectorAll('h1').length).toBe(1);
    expect(el.querySelector('label[for="login-email"]')).not.toBeNull();
    expect(el.querySelector('label[for="login-password"]')).not.toBeNull();
    expect(el.querySelector('[aria-live]')).not.toBeNull();
  });

  it('signs in and navigates to returnUrl (defaulting to /) on success', async () => {
    auth.signInWithPassword.mockResolvedValue(undefined);
    const nav = jest.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    const cmp = fixture.componentInstance as unknown as {
      email: string;
      password: string;
      submit: () => Promise<void>;
    };
    cmp.email = 'a@b.com';
    cmp.password = 'pw';
    await cmp.submit();
    expect(auth.signInWithPassword).toHaveBeenCalledWith('a@b.com', 'pw');
    expect(nav).toHaveBeenCalledWith('/');
  });

  it('honours the returnUrl query param', async () => {
    auth.signInWithPassword.mockResolvedValue(undefined);
    returnUrl = '/courses/42';
    const nav = jest.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    const cmp = fixture.componentInstance as unknown as {
      email: string;
      password: string;
      submit: () => Promise<void>;
    };
    cmp.email = 'a@b.com';
    cmp.password = 'pw';
    await cmp.submit();
    expect(nav).toHaveBeenCalledWith('/courses/42');
  });

  it('renders a mapped, translated error on failure', async () => {
    auth.signInWithPassword.mockRejectedValue({ code: 'auth/invalid-credential' });
    const cmp = fixture.componentInstance as unknown as {
      email: string;
      password: string;
      submit: () => Promise<void>;
    };
    cmp.email = 'a@b.com';
    cmp.password = 'pw';
    await cmp.submit();
    fixture.detectChanges();
    const err = (fixture.nativeElement as HTMLElement).querySelector('#login-error');
    expect(err?.textContent).toContain('Invalid email or password.');
  });

  it('asks for an authenticator code when the account has one', async () => {
    auth.signInWithPassword.mockResolvedValue('mfa-required');
    auth.verifyMfaCode.mockResolvedValue(undefined);
    const nav = jest.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    const cmp = fixture.componentInstance as unknown as {
      email: string;
      password: string;
      code: string;
      submit: () => Promise<void>;
      submitCode: () => Promise<void>;
    };
    cmp.email = 'a@b.com';
    cmp.password = 'pw';
    await cmp.submit();
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(nav).not.toHaveBeenCalled();
    expect(el.querySelector('label[for="login-code"]')).not.toBeNull();
    expect(el.querySelector('#login-password')).toBeNull();
    expect(await axe(el)).toHaveNoViolations();

    cmp.code = '123456';
    await cmp.submitCode();
    expect(auth.verifyMfaCode).toHaveBeenCalledWith('123456');
    expect(nav).toHaveBeenCalledWith('/');
  });
});

describe('LoginComponent with PIN sign-in', () => {
  const auth = {
    signInWithPassword: jest.fn(),
    signInWithPin: jest.fn(),
    ssoProviders: jest.fn().mockResolvedValue({ providers: [], required: false }),
  };
  let query: Record<string, string> = {};

  const setup = async (pinSignIn: boolean) => {
    await TestBed.configureTestingModule({
      imports: [LoginComponent, transloco()],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: auth },
        {
          provide: ActivatedRoute,
          useValue: {
            snapshot: {
              data: { pinSignIn },
              queryParamMap: { get: (k: string) => query[k] ?? null },
            },
          },
        },
      ],
    }).compileComponents();
    const fixture = TestBed.createComponent(LoginComponent);
    fixture.detectChanges();
    return fixture;
  };

  type Cmp = {
    username: string;
    pin: string;
    setMode: (m: 'email' | 'pin') => void;
    submit: () => Promise<void>;
  };

  beforeEach(() => {
    auth.signInWithPassword.mockReset();
    auth.signInWithPin.mockReset();
    query = {};
  });

  it('hides the PIN option on apps that do not offer it', async () => {
    const fixture = await setup(false);
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('.auth-mode')).toBeNull();
    expect(el.querySelector('#login-username')).toBeNull();
  });

  it('switches to username and PIN, with labelled fields and no violations', async () => {
    const fixture = await setup(true);
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('#login-username')).toBeNull();
    (fixture.componentInstance as unknown as Cmp).setMode('pin');
    fixture.detectChanges();
    expect(el.querySelector('label[for="login-username"]')).not.toBeNull();
    expect(el.querySelector('label[for="login-pin"]')).not.toBeNull();
    expect(el.querySelector('#login-pin')?.getAttribute('inputmode')).toBe('numeric');
    expect(el.querySelector('a[href="/forgot-password"]')).toBeNull();
    expect(await axe(el)).toHaveNoViolations();
  });

  it('opens the PIN tab from ?mode=pin and signs in with it', async () => {
    query = { mode: 'pin' };
    const fixture = await setup(true);
    auth.signInWithPin.mockResolvedValue(undefined);
    const nav = jest.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    const cmp = fixture.componentInstance as unknown as Cmp;
    cmp.username = 'e1042';
    cmp.pin = '4826';
    await cmp.submit();
    expect(auth.signInWithPin).toHaveBeenCalledWith('e1042', '4826');
    expect(auth.signInWithPassword).not.toHaveBeenCalled();
    expect(nav).toHaveBeenCalledWith('/');
  });

  it('shows a PIN-specific error and clears the PIN on failure', async () => {
    query = { mode: 'pin' };
    const fixture = await setup(true);
    auth.signInWithPin.mockRejectedValue({ code: 'auth/invalid-credential' });
    const cmp = fixture.componentInstance as unknown as Cmp;
    cmp.username = 'e1042';
    cmp.pin = '0000';
    await cmp.submit();
    fixture.detectChanges();
    const err = (fixture.nativeElement as HTMLElement).querySelector('#login-error');
    expect(err?.textContent).toContain('Invalid username or PIN.');
    expect(cmp.pin).toBe('');
  });
});

describe('LoginComponent with company sign-in', () => {
  const auth = {
    signInWithPassword: jest.fn(),
    verifyMfaCode: jest.fn(),
    ssoProviders: jest.fn(),
    ssoStartUrl: jest.fn(),
    finishSso: jest.fn(),
  };
  let query: Record<string, string> = {};

  const setup = async () => {
    await TestBed.configureTestingModule({
      imports: [LoginComponent, transloco()],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: auth },
        {
          provide: ActivatedRoute,
          useValue: { snapshot: { queryParamMap: { get: (k: string) => query[k] ?? null } } },
        },
      ],
    }).compileComponents();
    const fixture = TestBed.createComponent(LoginComponent);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    return fixture;
  };

  beforeEach(() => {
    for (const fn of Object.values(auth)) fn.mockReset();
    auth.ssoProviders.mockResolvedValue({
      providers: [{ id: 'p1', name: 'Acme Microsoft', preset: 'microsoft' }],
      required: false,
    });
    auth.ssoStartUrl.mockReturnValue('https://api.test/api/auth/sso/p1/start?origin=x');
    query = {};
  });

  it('shows a labelled button per provider that starts the company sign-in', async () => {
    query = { returnUrl: '/courses' };
    const fixture = await setup();
    const link = (fixture.nativeElement as HTMLElement).querySelector(
      'a.auth-sso__button',
    ) as HTMLAnchorElement;
    expect(link.textContent?.trim()).toBe('Continue with Acme Microsoft');
    expect(link.getAttribute('href')).toBe('https://api.test/api/auth/sso/p1/start?origin=x');
    expect(auth.ssoStartUrl).toHaveBeenCalledWith('p1', expect.any(String), '/courses');
    expect(await axe(fixture.nativeElement)).toHaveNoViolations();
  });

  it('finishes the sign-in from ?sso= and goes to returnUrl', async () => {
    query = { sso: 'one-time', returnUrl: '/courses' };
    auth.finishSso.mockResolvedValue('signed-in');
    const nav = jest.spyOn(Router.prototype, 'navigateByUrl').mockResolvedValue(true);
    await setup();
    expect(auth.finishSso).toHaveBeenCalledWith('one-time');
    expect(nav).toHaveBeenCalledWith('/courses');
    nav.mockRestore();
  });

  it('explains a refused company sign-in from ?sso_error=', async () => {
    query = { sso_error: 'not_allowed' };
    const fixture = await setup();
    expect(
      (fixture.nativeElement as HTMLElement).querySelector('[role="alert"]')?.textContent,
    ).toContain('not from your organization');
  });
});
