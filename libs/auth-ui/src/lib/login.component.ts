import { ChangeDetectionStrategy, Component, PLATFORM_ID, inject, signal } from '@angular/core';
import { DOCUMENT, isPlatformBrowser } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import { TranslocoModule, TranslocoService } from '@jsverse/transloco';
import { AuthService, type SsoOptions, authErrorMessageKey, ssoError } from '@assurance/auth';
import { AuthShellComponent } from './auth-shell.component';

/**
 * Accessible, tenant-scoped sign-in used by every app's `/login` route.
 *
 * Template-driven form (repo convention) + signals. On success it honours the
 * `returnUrl` query param attached by `authGuard`, defaulting to `/`. Sign-in
 * errors are mapped to friendly, translated messages via `authErrorMessageKey`.
 *
 * Routes that set `data: { pinSignIn: true }` (the learner portal) also offer
 * "Username & PIN" for field employees without email. `?mode=pin` opens that tab
 * directly, so a shared kiosk can bookmark it.
 *
 * Tenants with company sign-in (Microsoft Entra ID, Google Workspace, Okta, SAML) get
 * "Continue with ..." buttons above the email form. The provider sends the browser back
 * here with `?sso=<one-time code>`, which this page trades for a session.
 */
/** PIN sign-in has its own wording for these (a 429 there is the tenant-wide pause). */
const PIN_ERRORS: Record<string, string> = {
  'auth.errors.invalidCredentials': 'auth.errors.invalidPin',
  'auth.errors.tooManyRequests': 'auth.errors.pinPaused',
};

@Component({
  selector: 'assurance-login',
  standalone: true,
  imports: [
    FormsModule,
    RouterLink,
    ButtonModule,
    InputTextModule,
    TranslocoModule,
    AuthShellComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <assurance-auth-shell
      [title]="(step() === 'code' ? 'auth.mfa.codeTitle' : 'auth.signIn') | transloco"
    >
      @if (step() === 'sso') {
        <p class="auth-form__hint" role="status" aria-live="polite">
          {{ 'auth.sso.signingIn' | transloco }}
        </p>
      } @else if (step() === 'code') {
        <form class="auth-form" (ngSubmit)="submitCode()" novalidate>
          <p class="auth-form__hint">{{ 'auth.mfa.codeHint' | transloco }}</p>
          <div class="auth-form__field">
            <label for="login-code">{{ 'auth.mfa.code' | transloco }}</label>
            <input
              pInputText
              id="login-code"
              name="code"
              type="text"
              inputmode="numeric"
              autocomplete="one-time-code"
              required
              aria-required="true"
              [attr.aria-invalid]="error() ? true : null"
              [attr.aria-describedby]="error() ? 'login-error' : null"
              [(ngModel)]="code"
              [disabled]="loading()"
            />
          </div>
          <div aria-live="assertive" aria-atomic="true" class="auth-form__error-region">
            @if (error()) {
              <p id="login-error" class="auth-form__error" role="alert">{{ error() }}</p>
            }
          </div>
          <p-button
            type="submit"
            [label]="'auth.mfa.verify' | transloco"
            [loading]="loading()"
            [disabled]="loading() || !code"
          />
        </form>
        <button type="button" class="auth-form__link auth-form__link--button" (click)="restart()">
          {{ 'auth.backToSignIn' | transloco }}
        </button>
      } @else {
        @if (idle) {
          <p class="auth-form__hint" role="status">{{ 'auth.idleSignedOut' | transloco }}</p>
        }
        @if (pinSignIn) {
          <div class="auth-mode" role="group" [attr.aria-label]="'auth.signInWith' | transloco">
            <button
              type="button"
              class="auth-mode__option"
              [class.auth-mode__option--active]="mode() === 'email'"
              [attr.aria-pressed]="mode() === 'email'"
              (click)="setMode('email')"
            >
              {{ 'auth.email' | transloco }}
            </button>
            <button
              type="button"
              class="auth-mode__option"
              [class.auth-mode__option--active]="mode() === 'pin'"
              [attr.aria-pressed]="mode() === 'pin'"
              (click)="setMode('pin')"
            >
              {{ 'auth.usernameAndPin' | transloco }}
            </button>
          </div>
        }

        @if (mode() === 'email' && sso().providers.length) {
          <div class="auth-sso" role="group" [attr.aria-label]="'auth.signInWith' | transloco">
            @for (provider of sso().providers; track provider.id) {
              <a
                class="auth-sso__button"
                [attr.data-preset]="provider.preset"
                [href]="ssoUrl(provider.id)"
                (click)="leavingForSso()"
              >
                {{ 'auth.sso.continueWith' | transloco: { name: provider.name } }}
              </a>
            }
          </div>
          @if (sso().required) {
            <p class="auth-form__hint">{{ 'auth.sso.required' | transloco }}</p>
          }
          <p class="auth-sso__or" aria-hidden="true">
            <span>{{ 'auth.sso.or' | transloco }}</span>
          </p>
        }

        <form class="auth-form" (ngSubmit)="submit()" novalidate>
          @if (mode() === 'pin') {
            <div class="auth-form__field">
              <label for="login-username">{{ 'auth.username' | transloco }}</label>
              <input
                pInputText
                id="login-username"
                name="username"
                type="text"
                autocomplete="username"
                autocapitalize="none"
                spellcheck="false"
                required
                aria-required="true"
                [attr.aria-invalid]="error() ? true : null"
                [attr.aria-describedby]="error() ? 'login-error' : null"
                [(ngModel)]="username"
                [disabled]="loading()"
              />
            </div>

            <div class="auth-form__field">
              <label for="login-pin">{{ 'auth.pin' | transloco }}</label>
              <input
                pInputText
                id="login-pin"
                name="pin"
                type="password"
                inputmode="numeric"
                pattern="[0-9]*"
                maxlength="8"
                autocomplete="current-password"
                required
                aria-required="true"
                [attr.aria-invalid]="error() ? true : null"
                [attr.aria-describedby]="error() ? 'login-error' : null"
                [(ngModel)]="pin"
                [disabled]="loading()"
              />
            </div>
          } @else {
            <div class="auth-form__field">
              <label for="login-email">{{ 'auth.email' | transloco }}</label>
              <input
                pInputText
                id="login-email"
                name="email"
                type="email"
                autocomplete="email"
                required
                aria-required="true"
                [attr.aria-invalid]="error() ? true : null"
                [attr.aria-describedby]="error() ? 'login-error' : null"
                [(ngModel)]="email"
                [disabled]="loading()"
              />
            </div>

            <div class="auth-form__field">
              <label for="login-password">{{ 'auth.password' | transloco }}</label>
              <input
                pInputText
                id="login-password"
                name="password"
                type="password"
                autocomplete="current-password"
                required
                aria-required="true"
                [attr.aria-invalid]="error() ? true : null"
                [attr.aria-describedby]="error() ? 'login-error' : null"
                [(ngModel)]="password"
                [disabled]="loading()"
              />
            </div>
          }

          <div aria-live="assertive" aria-atomic="true" class="auth-form__error-region">
            @if (error()) {
              <p id="login-error" class="auth-form__error" role="alert">{{ error() }}</p>
            }
          </div>

          <p-button
            type="submit"
            [label]="'auth.signIn' | transloco"
            [loading]="loading()"
            [disabled]="loading() || !canSubmit()"
          />
        </form>

        @if (mode() === 'pin') {
          <p class="auth-form__hint auth-form__hint--below">{{ 'auth.forgotPin' | transloco }}</p>
        } @else {
          <a class="auth-form__link" routerLink="/forgot-password">
            {{ 'auth.forgotPassword' | transloco }}
          </a>
        }
      }
    </assurance-auth-shell>
  `,
  styles: [
    `
      .auth-form {
        display: flex;
        flex-direction: column;
        gap: 0.75rem;
      }
      .auth-form__field {
        display: flex;
        flex-direction: column;
        gap: 0.25rem;
      }
      .auth-form__field label {
        font-size: 0.875rem;
        font-weight: 500;
      }
      .auth-form__field input {
        width: 100%;
      }
      .auth-form__error-region {
        min-height: 1.25rem;
      }
      .auth-form__error {
        margin: 0;
        color: var(--sf-danger, #b00020);
        font-size: 0.875rem;
      }
      .auth-sso {
        display: flex;
        flex-direction: column;
        gap: 0.5rem;
        margin-bottom: 0.25rem;
      }
      .auth-sso__button {
        display: flex;
        align-items: center;
        justify-content: center;
        min-height: 44px;
        padding: 0 1rem;
        border: 1px solid var(--sf-border, rgba(0, 0, 0, 0.2));
        border-radius: 0.5rem;
        background: var(--sf-surface, #fff);
        color: inherit;
        font-weight: 600;
        font-size: 0.9375rem;
        text-decoration: none;
      }
      .auth-sso__button:hover,
      .auth-sso__button:focus-visible {
        border-color: var(--sf-ember, #e8590c);
      }
      .auth-sso__or {
        display: flex;
        align-items: center;
        gap: 0.75rem;
        margin: 0.5rem 0;
        font-size: 0.8125rem;
        color: var(--sf-text-muted, #666);
      }
      .auth-sso__or::before,
      .auth-sso__or::after {
        content: '';
        flex: 1;
        border-top: 1px solid var(--sf-border, rgba(0, 0, 0, 0.15));
      }
      .auth-mode {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 0.25rem;
        margin-bottom: 0.5rem;
        padding: 0.25rem;
        border-radius: 0.5rem;
        background: var(--sf-surface-sunken, rgba(0, 0, 0, 0.05));
      }
      .auth-mode__option {
        min-height: 44px;
        border: 0;
        border-radius: 0.375rem;
        background: transparent;
        color: inherit;
        font: inherit;
        font-size: 0.875rem;
        font-weight: 500;
        cursor: pointer;
      }
      .auth-mode__option--active {
        background: var(--sf-surface, #fff);
        box-shadow: 0 1px 2px rgba(0, 0, 0, 0.12);
      }
      .auth-form__hint {
        margin: 0;
        font-size: 0.875rem;
      }
      .auth-form__hint--below {
        margin-top: 0.75rem;
      }
      .auth-form__link--button {
        background: none;
        border: 0;
        padding: 0;
        cursor: pointer;
        text-decoration: underline;
      }
      .auth-form__link {
        display: inline-flex;
        align-items: center;
        min-height: 44px;
        color: var(--sf-ember-on-soft, inherit);
        font-weight: var(--sf-weight-semibold, 600);
        font-size: 0.875rem;
      }
    `,
  ],
})
export class LoginComponent {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly transloco = inject(TranslocoService);
  private readonly document = inject(DOCUMENT);
  private readonly isBrowser = isPlatformBrowser(inject(PLATFORM_ID));

  /** Whether this app offers username + PIN sign-in (learner portal only). */
  protected readonly pinSignIn = this.route.snapshot.data?.['pinSignIn'] === true;

  protected readonly mode = signal<'email' | 'pin'>(
    this.pinSignIn && this.route.snapshot.queryParamMap.get('mode') === 'pin' ? 'pin' : 'email',
  );

  protected email = '';
  protected password = '';
  protected username = '';
  protected pin = '';
  protected code = '';
  /** Arrived here after the idle sign-out (`provideIdleSignOut`). */
  protected readonly idle = this.route.snapshot.queryParamMap?.get('reason') === 'idle';
  /** `password` first; `code` when the account has an authenticator app; `sso` while a
   * company sign-in finishes. */
  protected readonly step = signal<'password' | 'code' | 'sso'>('password');
  protected readonly loading = signal(false);
  protected readonly error = signal<string | null>(null);
  /** Company sign-in buttons for this tenant. */
  protected readonly sso = signal<SsoOptions>({ providers: [], required: false });

  constructor() {
    if (!this.isBrowser) return;
    const query = this.route.snapshot.queryParamMap;
    const code = query?.get('sso');
    const failed = query?.get('sso_error');
    if (code) {
      void this.finishSso(code);
    } else if (failed) {
      this.error.set(this.transloco.translate(authErrorMessageKey(ssoError(failed))));
    }
    void this.auth.ssoProviders().then((options) => this.sso.set(options));
  }

  protected ssoUrl(providerId: string): string {
    const origin = this.document.location?.origin ?? '';
    return this.auth.ssoStartUrl(
      providerId,
      origin,
      this.route.snapshot.queryParamMap?.get('returnUrl'),
    );
  }

  protected leavingForSso(): void {
    this.error.set(null);
  }

  private async finishSso(code: string): Promise<void> {
    this.step.set('sso');
    try {
      const result = await this.auth.finishSso(code);
      if (result === 'mfa-required') {
        this.step.set('code');
        return;
      }
      await this.continue();
    } catch (err) {
      this.step.set('password');
      this.error.set(this.transloco.translate(authErrorMessageKey(err)));
    }
  }

  protected setMode(mode: 'email' | 'pin'): void {
    this.mode.set(mode);
    this.error.set(null);
  }

  protected canSubmit(): boolean {
    return this.mode() === 'pin'
      ? !!this.username.trim() && !!this.pin
      : !!this.email && !!this.password;
  }

  protected async submit(): Promise<void> {
    if (!this.canSubmit()) return;
    const pinMode = this.mode() === 'pin';
    this.loading.set(true);
    this.error.set(null);
    try {
      if (pinMode) {
        await this.auth.signInWithPin(this.username, this.pin);
        await this.continue();
        return;
      }
      const result = await this.auth.signInWithPassword(this.email, this.password);
      if (result === 'mfa-required') {
        this.password = '';
        this.step.set('code');
        return;
      }
      await this.continue();
    } catch (err) {
      const key = authErrorMessageKey(err);
      this.error.set(this.transloco.translate(pinMode ? (PIN_ERRORS[key] ?? key) : key));
      if (pinMode) this.pin = '';
    } finally {
      this.loading.set(false);
    }
  }

  protected async submitCode(): Promise<void> {
    if (!this.code) return;
    this.loading.set(true);
    this.error.set(null);
    try {
      await this.auth.verifyMfaCode(this.code);
      await this.continue();
    } catch (err) {
      this.code = '';
      this.error.set(this.transloco.translate(authErrorMessageKey(err)));
    } finally {
      this.loading.set(false);
    }
  }

  protected restart(): void {
    this.code = '';
    this.error.set(null);
    this.step.set('password');
  }

  private async continue(): Promise<void> {
    const returnUrl = this.route.snapshot.queryParamMap.get('returnUrl') || '/';
    await this.router.navigateByUrl(returnUrl);
  }
}
