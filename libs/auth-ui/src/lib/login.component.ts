import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import { TranslocoModule, TranslocoService } from '@jsverse/transloco';
import { AuthService, authErrorMessageKey } from '@assurance/auth';
import { AuthShellComponent } from './auth-shell.component';

/**
 * Accessible, tenant-scoped sign-in used by every app's `/login` route.
 *
 * Routes that set `data: { pinSignIn: true }` (the learner portal) also offer
 * "Username & PIN" for field employees without email. `?mode=pin` opens that tab
 * directly, so a shared kiosk can bookmark it.
 *
 * Template-driven form (repo convention) + signals. On success it honours the
 * `returnUrl` query param attached by `authGuard`, defaulting to `/`. Sign-in
 * errors are mapped to friendly, translated messages via `authErrorMessageKey`.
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
    <assurance-auth-shell [title]="'auth.signIn' | transloco">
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
        <p class="auth-form__hint">{{ 'auth.forgotPin' | transloco }}</p>
      } @else {
        <a class="auth-form__link" routerLink="/forgot-password">
          {{ 'auth.forgotPassword' | transloco }}
        </a>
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
        margin: 0.75rem 0 0;
        font-size: 0.875rem;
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

  /** Whether this app offers username + PIN sign-in (learner portal only). */
  protected readonly pinSignIn = this.route.snapshot.data?.['pinSignIn'] === true;

  protected readonly mode = signal<'email' | 'pin'>(
    this.pinSignIn && this.route.snapshot.queryParamMap.get('mode') === 'pin' ? 'pin' : 'email',
  );
  protected email = '';
  protected password = '';
  protected username = '';
  protected pin = '';
  protected readonly loading = signal(false);
  protected readonly error = signal<string | null>(null);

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
      } else {
        await this.auth.signInWithPassword(this.email, this.password);
      }
      const returnUrl = this.route.snapshot.queryParamMap.get('returnUrl') || '/';
      await this.router.navigateByUrl(returnUrl);
    } catch (err) {
      const key = authErrorMessageKey(err);
      this.error.set(this.transloco.translate(pinMode ? (PIN_ERRORS[key] ?? key) : key));
      if (pinMode) this.pin = '';
    } finally {
      this.loading.set(false);
    }
  }
}
