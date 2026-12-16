import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, Router, provideRouter } from '@angular/router';
import { TranslocoTestingModule } from '@jsverse/transloco';
import { AuthError, AuthService, TenantService } from '@assurance/auth';
import { axe, toHaveNoViolations } from 'jest-axe';
import { LoginComponent } from './login.component';

expect.extend(toHaveNoViolations);

const en = {
  auth: {
    signIn: 'Sign in',
    email: 'Email',
    password: 'Password',
    usernameAndPin: 'Username & PIN',
    signInWith: 'Sign in with',
    passkeys: {
      or: 'or',
      signIn: 'Sign in with fingerprint or face',
      signInHint: 'Uses a passkey.',
      cancelled: 'The check was cancelled.',
    },
  },
};

function setup(data: Record<string, unknown> = {}) {
  const auth = { signInWithPasskey: jest.fn(), signInWithPassword: jest.fn() };
  TestBed.configureTestingModule({
    imports: [
      LoginComponent,
      TranslocoTestingModule.forRoot({
        langs: { en },
        translocoConfig: { availableLangs: ['en'], defaultLang: 'en' },
        preloadLangs: true,
      }),
    ],
    providers: [
      provideRouter([]),
      { provide: AuthService, useValue: auth },
      { provide: TenantService, useValue: { isTrainerPortal: false } },
      {
        provide: ActivatedRoute,
        useValue: { snapshot: { data, fragment: '', queryParamMap: { get: () => null } } },
      },
    ],
  });
  const fixture = TestBed.createComponent(LoginComponent);
  fixture.detectChanges();
  return { fixture, auth, el: fixture.nativeElement as HTMLElement };
}

const passkeyButton = (el: HTMLElement) =>
  Array.from(el.querySelectorAll('button')).find((b) =>
    b.textContent?.includes('fingerprint or face'),
  );

describe('LoginComponent passkeys', () => {
  afterEach(() => {
    delete (window as { PublicKeyCredential?: unknown }).PublicKeyCredential;
  });

  it('hides the button when the browser has no passkeys', () => {
    const { el } = setup();
    expect(passkeyButton(el)).toBeUndefined();
  });

  describe('on a browser with passkeys', () => {
    beforeEach(() => {
      Object.assign(window, { PublicKeyCredential: class PublicKeyCredential {} });
      Object.assign(navigator, { credentials: {} });
    });

    it('offers fingerprint or face sign-in, accessibly', async () => {
      const { el } = setup();
      expect(passkeyButton(el)).toBeDefined();
      expect(await axe(el)).toHaveNoViolations();
    });

    it('signs in with a passkey and continues', async () => {
      const { el, auth, fixture } = setup();
      auth.signInWithPasskey.mockResolvedValue(undefined);
      const nav = jest.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
      passkeyButton(el)?.click();
      await fixture.whenStable();
      expect(auth.signInWithPasskey).toHaveBeenCalled();
      expect(nav).toHaveBeenCalledWith('/');
    });

    it('shows why when the prompt is closed', async () => {
      const { el, auth, fixture } = setup();
      auth.signInWithPasskey.mockRejectedValue(new AuthError('auth/passkey-cancelled'));
      passkeyButton(el)?.click();
      await fixture.whenStable();
      fixture.detectChanges();
      expect(el.querySelector('[role="alert"]')?.textContent).toContain('cancelled');
    });

    it('is not offered on the PIN tab (shared tablets)', () => {
      const { el, fixture } = setup({ pinSignIn: true });
      (fixture.componentInstance as unknown as { setMode: (m: string) => void }).setMode('pin');
      fixture.detectChanges();
      expect(passkeyButton(el)).toBeUndefined();
    });
  });
});
