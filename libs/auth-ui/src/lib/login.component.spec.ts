import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, Router, provideRouter } from '@angular/router';
import { TranslocoTestingModule } from '@jsverse/transloco';
import { AuthService, TenantService } from '@assurance/auth';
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
    errors: {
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
  const auth = { signInWithPassword: jest.fn(), verifyMfaCode: jest.fn() };
  let returnUrl: string | null = null;

  beforeEach(async () => {
    auth.signInWithPassword.mockReset();
    auth.verifyMfaCode.mockReset();
    returnUrl = null;
    await TestBed.configureTestingModule({
      imports: [LoginComponent, transloco()],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: auth },
        { provide: TenantService, useValue: { isTrainerPortal: false } },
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
  const auth = { signInWithPassword: jest.fn(), signInWithPin: jest.fn() };
  let query: Record<string, string> = {};

  const setup = async (pinSignIn: boolean, isTrainerPortal = false) => {
    await TestBed.configureTestingModule({
      imports: [LoginComponent, transloco()],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: auth },
        { provide: TenantService, useValue: { isTrainerPortal } },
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

  it('on the trainer portal: no PIN sign-in, and a way to change company', async () => {
    // Field learners use PINs and never run classes; trainers may train for several
    // companies, so the portal's sign-in links back to the company pick.
    const fixture = await setup(true, true);
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('.auth-mode')).toBeNull();
    expect(el.querySelector('a[href="/trainer/company"]')).not.toBeNull();
  });

  it('offers no company change off the trainer portal', async () => {
    const fixture = await setup(true);
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('a[href="/trainer/company"]')).toBeNull();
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

describe('LoginComponent on the private superadmin page', () => {
  const auth = {
    checkSuperadminDoor: jest.fn(),
    signInThroughDoor: jest.fn(),
    signInWithPassword: jest.fn(),
  };

  async function open(fragment: string | null) {
    Object.values(auth).forEach((fn) => fn.mockReset());
    TestBed.resetTestingModule();
    await TestBed.configureTestingModule({
      imports: [LoginComponent, transloco()],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: auth },
        { provide: TenantService, useValue: { isTrainerPortal: false } },
        {
          provide: ActivatedRoute,
          useValue: {
            snapshot: {
              data: { superadminDoor: true },
              fragment,
              queryParamMap: { get: () => null },
            },
          },
        },
      ],
    }).compileComponents();
    return TestBed.createComponent(LoginComponent);
  }

  it('shows no form without the key, and never asks the API', async () => {
    const fixture = await open(null);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(auth.checkSuperadminDoor).not.toHaveBeenCalled();
    expect(fixture.nativeElement.querySelector('form')).toBeNull();
  });

  it('shows no form when the API says the key is wrong', async () => {
    const fixture = await open('wrong');
    auth.checkSuperadminDoor.mockResolvedValue(false);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(auth.checkSuperadminDoor).toHaveBeenCalledWith('wrong');
    expect(fixture.nativeElement.querySelector('form')).toBeNull();
  });

  it('signs in through the door with the key once it is right', async () => {
    const fixture = await open('the-key');
    auth.checkSuperadminDoor.mockResolvedValue(true);
    auth.signInThroughDoor.mockResolvedValue('signed-in');
    jest.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('form')).not.toBeNull();
    const cmp = fixture.componentInstance as unknown as {
      email: string;
      password: string;
      submit: () => Promise<void>;
    };
    cmp.email = 'root@example.com';
    cmp.password = 'pw';
    await cmp.submit();
    expect(auth.signInThroughDoor).toHaveBeenCalledWith('the-key', 'root@example.com', 'pw');
    expect(auth.signInWithPassword).not.toHaveBeenCalled();
  });
});
