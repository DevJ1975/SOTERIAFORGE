import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, Router, provideRouter } from '@angular/router';
import { TranslocoTestingModule } from '@jsverse/transloco';
import { AuthError, AuthService } from '@assurance/auth';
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
      noneYet: 'No fingerprint or face sign-in is saved here yet.',
      offerTitle: 'Sign in with your fingerprint or face next time?',
      offerBody: 'Turn it on.',
      offerYes: 'Turn it on',
      offerNo: 'Not now',
      offerLater: 'Change it under Security.',
      offerCancelled: 'Not turned on.',
      exists: 'Already there.',
    },
  },
};

function setup(data: Record<string, unknown> = {}) {
  const auth = {
    signInWithPasskey: jest.fn(),
    signInWithPassword: jest.fn(),
    verifyMfaCode: jest.fn(),
    listPasskeys: jest.fn(),
    addPasskey: jest.fn(),
    me: () => ({ member: { id: 'm1' } }),
  };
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

const button = (el: HTMLElement, text: string) =>
  Array.from(el.querySelectorAll('button')).find((b) => b.textContent?.includes(text));

/** Fill in email + password and press Sign in. */
async function signInWithPassword(fixture: ComponentFixture<LoginComponent>, el: HTMLElement) {
  const component = fixture.componentInstance as unknown as Record<string, unknown>;
  component['email'] = 'jay@example.com';
  component['password'] = 'correct horse';
  fixture.detectChanges();
  el.querySelector('form')?.dispatchEvent(new Event('submit'));
  await fixture.whenStable();
  // Several awaits chain inside submit(); let them all settle, then re-render.
  for (let i = 0; i < 5; i++) await Promise.resolve();
  await fixture.whenStable();
  fixture.detectChanges();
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

    it('explains how to set it up when the prompt is closed (no passkey saved yet)', async () => {
      const { el, auth, fixture } = setup();
      // A thrown error (not mockRejectedValue): zone.js can flag a pre-rejected promise
      // as unhandled before the component's await reaches it.
      auth.signInWithPasskey.mockImplementation(async () => {
        throw new AuthError('auth/passkey-cancelled');
      });
      passkeyButton(el)?.click();
      await fixture.whenStable();
      fixture.detectChanges();
      expect(el.querySelector('[role="alert"]')?.textContent).toContain('saved here yet');
    });

    it('is not offered on the PIN tab (shared tablets)', () => {
      const { el, fixture } = setup({ pinSignIn: true });
      (fixture.componentInstance as unknown as { setMode: (m: string) => void }).setMode('pin');
      fixture.detectChanges();
      expect(passkeyButton(el)).toBeUndefined();
    });

    describe('after a password sign-in', () => {
      let available: jest.Mock;
      let nav: jest.SpyInstance;

      beforeEach(() => {
        localStorage.clear();
        available = jest.fn().mockResolvedValue(true);
        Object.assign(window, {
          PublicKeyCredential: Object.assign(class PublicKeyCredential {}, {
            isUserVerifyingPlatformAuthenticatorAvailable: available,
          }),
        });
      });

      function start() {
        const ctx = setup();
        ctx.auth.signInWithPassword.mockResolvedValue('signed-in');
        ctx.auth.listPasskeys.mockResolvedValue({
          passkeys: [],
          canAdd: true,
          reason: '',
          needsPassword: true,
        });
        nav = jest.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
        return ctx;
      }

      it('asks once to turn on fingerprint or face sign-in, accessibly', async () => {
        const { el, fixture } = start();
        await signInWithPassword(fixture, el);
        expect(el.textContent).toContain('next time?');
        expect(nav).not.toHaveBeenCalled();
        expect(await axe(el)).toHaveNoViolations();
      });

      it('"Turn it on" saves a passkey with the password just typed, then continues', async () => {
        const { el, auth, fixture } = start();
        auth.addPasskey.mockResolvedValue({ id: 'p1' });
        await signInWithPassword(fixture, el);
        button(el, 'Turn it on')?.click();
        await fixture.whenStable();
        expect(auth.addPasskey).toHaveBeenCalledWith('correct horse');
        expect(nav).toHaveBeenCalledWith('/');
        expect(localStorage.getItem('forge.passkeyOffer.m1')).not.toBeNull();
      });

      it('treats "already has one" (a synced passkey) as done', async () => {
        const { el, auth, fixture } = start();
        auth.addPasskey.mockRejectedValue(new AuthError('auth/passkey-exists'));
        await signInWithPassword(fixture, el);
        button(el, 'Turn it on')?.click();
        await fixture.whenStable();
        expect(nav).toHaveBeenCalledWith('/');
      });

      it('stays put and explains when the Touch ID sheet is closed', async () => {
        const { el, auth, fixture } = start();
        auth.addPasskey.mockRejectedValue(new AuthError('auth/passkey-cancelled'));
        await signInWithPassword(fixture, el);
        button(el, 'Turn it on')?.click();
        await fixture.whenStable();
        fixture.detectChanges();
        expect(el.querySelector('[role="alert"]')?.textContent).toContain('Not turned on');
        expect(nav).not.toHaveBeenCalled();
      });

      it('"Not now" continues and is remembered on this device', async () => {
        const { el, fixture } = start();
        await signInWithPassword(fixture, el);
        button(el, 'Not now')?.click();
        await fixture.whenStable();
        expect(nav).toHaveBeenCalledWith('/');
        expect(localStorage.getItem('forge.passkeyOffer.m1')).not.toBeNull();
      });

      it('does not ask again once answered here', async () => {
        localStorage.setItem('forge.passkeyOffer.m1', 'x');
        const { el, auth, fixture } = start();
        await signInWithPassword(fixture, el);
        expect(auth.listPasskeys).not.toHaveBeenCalled();
        expect(nav).toHaveBeenCalledWith('/');
      });

      it('does not ask on a device without Touch ID, Face ID or Windows Hello', async () => {
        available.mockResolvedValue(false);
        const { el, fixture } = start();
        await signInWithPassword(fixture, el);
        expect(nav).toHaveBeenCalledWith('/');
      });

      it('does not ask accounts that cannot add one (PIN-only, demo)', async () => {
        const { el, auth, fixture } = start();
        auth.listPasskeys.mockResolvedValue({
          passkeys: [],
          canAdd: false,
          reason: 'demo',
          needsPassword: false,
        });
        await signInWithPassword(fixture, el);
        expect(nav).toHaveBeenCalledWith('/');
      });
    });
  });
});
