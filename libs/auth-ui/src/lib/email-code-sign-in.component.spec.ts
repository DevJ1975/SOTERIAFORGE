import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, Router, provideRouter } from '@angular/router';
import { TranslocoTestingModule } from '@jsverse/transloco';
import { AuthError, AuthService } from '@assurance/auth';
import { axe, toHaveNoViolations } from 'jest-axe';
import { EmailCodeSignInComponent } from './email-code-sign-in.component';

expect.extend(toHaveNoViolations);

const en = {
  auth: {
    email: 'Email',
    emailCode: {
      title: 'Sign in with your work email',
      hint: 'Type your work email.',
      send: 'Email me a code',
      codeTitle: 'Check your email',
      codeHint: 'We sent a code to {{email}}.',
      code: '6-digit code',
      verify: 'Sign in',
      resend: 'Send a new code',
      useAnotherEmail: 'Use a different email',
      invalidCode: "That code didn't work.",
      chooseTitle: 'Which company?',
      chooseHint: 'Pick one.',
    },
    errors: { generic: 'Something went wrong.' },
  },
};

type Cmp = {
  email: string;
  code: string;
  send: () => Promise<void>;
  verify: () => Promise<void>;
};

describe('EmailCodeSignInComponent', () => {
  let fixture: ComponentFixture<EmailCodeSignInComponent>;
  const auth = {
    startEmailCode: jest.fn(),
    verifyEmailCode: jest.fn(),
    chooseTenant: jest.fn(),
  };

  beforeEach(async () => {
    Object.values(auth).forEach((fn) => fn.mockReset());
    auth.startEmailCode.mockResolvedValue(undefined);
    await TestBed.configureTestingModule({
      imports: [
        EmailCodeSignInComponent,
        TranslocoTestingModule.forRoot({
          langs: { en },
          translocoConfig: { availableLangs: ['en'], defaultLang: 'en' },
          preloadLangs: true,
        }),
      ],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: auth },
        {
          provide: ActivatedRoute,
          useValue: { snapshot: { queryParamMap: { get: () => null } } },
        },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(EmailCodeSignInComponent);
    fixture.detectChanges();
  });

  const cmp = () => fixture.componentInstance as unknown as Cmp;
  const el = () => fixture.nativeElement as HTMLElement;

  async function toCodeStep(): Promise<void> {
    cmp().email = 'ada@acme.com';
    await cmp().send();
    fixture.detectChanges();
  }

  it('has no accessibility violations on either step', async () => {
    expect(await axe(el())).toHaveNoViolations();
    await toCodeStep();
    expect(await axe(el())).toHaveNoViolations();
  });

  it('asks only for an email first, with no password or Tenant ID', () => {
    expect(el().querySelector('label[for="code-email"]')).not.toBeNull();
    expect(el().querySelector('input[type="password"]')).toBeNull();
    expect(el().querySelectorAll('input').length).toBe(1);
  });

  it('sends a code, then signs in with it', async () => {
    auth.verifyEmailCode.mockResolvedValue({ status: 'signed-in' });
    const nav = jest.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    await toCodeStep();
    expect(auth.startEmailCode).toHaveBeenCalledWith('ada@acme.com');
    expect(el().textContent).toContain('We sent a code to ada@acme.com.');
    expect(el().querySelector('#code-digits')?.getAttribute('autocomplete')).toBe('one-time-code');

    cmp().code = '123456';
    await cmp().verify();
    expect(auth.verifyEmailCode).toHaveBeenCalledWith('ada@acme.com', '123456');
    expect(nav).toHaveBeenCalledWith('/');
  });

  it('shows a company picker when the email is in several', async () => {
    auth.verifyEmailCode.mockResolvedValue({
      status: 'choose',
      tenants: [
        { id: 'acme', name: 'Acme', branding: {} },
        { id: 'lakewood', name: 'Lakewood', branding: {} },
      ],
    });
    auth.chooseTenant.mockResolvedValue(undefined);
    const nav = jest.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    await toCodeStep();
    cmp().code = '123456';
    await cmp().verify();
    fixture.detectChanges();

    const choices = Array.from(el().querySelectorAll<HTMLButtonElement>('.auth-tenants__item'));
    expect(choices.map((b) => b.textContent?.trim())).toEqual(['Acme', 'Lakewood']);
    choices[1].click();
    await fixture.whenStable();
    expect(auth.chooseTenant).toHaveBeenCalledWith('lakewood');
    expect(nav).toHaveBeenCalledWith('/');
  });

  it('clears a wrong code and shows the error', async () => {
    auth.verifyEmailCode.mockRejectedValue(new AuthError('auth/invalid-email-code'));
    await toCodeStep();
    cmp().code = '000000';
    await cmp().verify();
    fixture.detectChanges();
    expect(el().querySelector('#code-error')?.textContent).toContain("That code didn't work.");
    expect(cmp().code).toBe('');
  });
});
