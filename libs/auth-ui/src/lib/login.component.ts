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
 * Template-driven form (repo convention) + signals. On success it honours the
 * `returnUrl` query param attached by `authGuard`, defaulting to `/`. Sign-in
 * errors are mapped to friendly, translated messages via `authErrorMessageKey`.
 */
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
      @if (step() === 'code') {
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
        <form class="auth-form" (ngSubmit)="submit()" novalidate>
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

          <div aria-live="assertive" aria-atomic="true" class="auth-form__error-region">
            @if (error()) {
              <p id="login-error" class="auth-form__error" role="alert">{{ error() }}</p>
            }
          </div>

          <p-button
            type="submit"
            [label]="'auth.signIn' | transloco"
            [loading]="loading()"
            [disabled]="loading() || !email || !password"
          />
        </form>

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
      .auth-form__hint {
        margin: 0;
        font-size: 0.875rem;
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

  protected email = '';
  protected password = '';
  protected code = '';
  /** Arrived here after the idle sign-out (`provideIdleSignOut`). */
  protected readonly idle = this.route.snapshot.queryParamMap?.get('reason') === 'idle';
  /** `password` first; `code` when the account has an authenticator app. */
  protected readonly step = signal<'password' | 'code'>('password');
  protected readonly loading = signal(false);
  protected readonly error = signal<string | null>(null);

  protected async submit(): Promise<void> {
    if (!this.email || !this.password) return;
    this.loading.set(true);
    this.error.set(null);
    try {
      const result = await this.auth.signInWithPassword(this.email, this.password);
      if (result === 'mfa-required') {
        this.password = '';
        this.step.set('code');
        return;
      }
      await this.continue();
    } catch (err) {
      this.error.set(this.transloco.translate(authErrorMessageKey(err)));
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
