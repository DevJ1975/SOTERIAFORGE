import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { NgTemplateOutlet } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import { TranslocoModule, TranslocoService } from '@jsverse/transloco';
import { AuthService, type TenantChoice, authErrorMessageKey } from '@assurance/auth';
import { AuthShellComponent } from './auth-shell.component';

type Step = 'email' | 'code' | 'choose';

/**
 * Sign-in for the iPhone / iPad app on a personal phone: a work email, then the
 * 6-digit code we email. No Tenant ID and no password: the API finds the company from
 * the email (`/api/auth/email/*`). When an email belongs to several companies the
 * person picks one.
 */
@Component({
  selector: 'assurance-email-code-sign-in',
  standalone: true,
  imports: [
    NgTemplateOutlet,
    FormsModule,
    ButtonModule,
    InputTextModule,
    TranslocoModule,
    AuthShellComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <assurance-auth-shell [title]="titleKey() | transloco">
      @switch (step()) {
        @case ('email') {
          <form class="auth-form" (ngSubmit)="send()" novalidate>
            <p class="auth-form__hint">{{ 'auth.emailCode.hint' | transloco }}</p>
            <div class="auth-form__field">
              <label for="code-email">{{ 'auth.email' | transloco }}</label>
              <input
                pInputText
                id="code-email"
                name="email"
                type="email"
                inputmode="email"
                autocomplete="email"
                autocapitalize="off"
                required
                aria-required="true"
                [attr.aria-invalid]="error() ? true : null"
                [attr.aria-describedby]="error() ? 'code-error' : null"
                [(ngModel)]="email"
                [disabled]="loading()"
              />
            </div>
            <ng-container *ngTemplateOutlet="errorRegion" />
            <p-button
              type="submit"
              [label]="'auth.emailCode.send' | transloco"
              [loading]="loading()"
              [disabled]="loading() || !email"
            />
          </form>
        }
        @case ('code') {
          <form class="auth-form" (ngSubmit)="verify()" novalidate>
            <p class="auth-form__hint">
              {{ 'auth.emailCode.codeHint' | transloco: { email: email } }}
            </p>
            <div class="auth-form__field">
              <label for="code-digits">{{ 'auth.emailCode.code' | transloco }}</label>
              <input
                pInputText
                id="code-digits"
                name="code"
                type="text"
                inputmode="numeric"
                autocomplete="one-time-code"
                maxlength="6"
                required
                aria-required="true"
                [attr.aria-invalid]="error() ? true : null"
                [attr.aria-describedby]="error() ? 'code-error' : null"
                [(ngModel)]="code"
                [disabled]="loading()"
              />
            </div>
            <ng-container *ngTemplateOutlet="errorRegion" />
            @if (notice()) {
              <p class="auth-form__hint" role="status">{{ notice() }}</p>
            }
            <p-button
              type="submit"
              [label]="'auth.emailCode.verify' | transloco"
              [loading]="loading()"
              [disabled]="loading() || code.length < 6"
            />
          </form>
          <div class="auth-form__links">
            <button type="button" class="auth-form__link" (click)="resend()" [disabled]="loading()">
              {{ 'auth.emailCode.resend' | transloco }}
            </button>
            <button type="button" class="auth-form__link" (click)="restart()">
              {{ 'auth.emailCode.useAnotherEmail' | transloco }}
            </button>
          </div>
        }
        @case ('choose') {
          <p class="auth-form__hint">{{ 'auth.emailCode.chooseHint' | transloco }}</p>
          <ul class="auth-tenants" role="list">
            @for (t of tenants(); track t.id) {
              <li>
                <button
                  type="button"
                  class="auth-tenants__item"
                  [disabled]="loading()"
                  (click)="choose(t)"
                >
                  {{ t.name }}
                </button>
              </li>
            }
          </ul>
          <ng-container *ngTemplateOutlet="errorRegion" />
        }
      }
      <ng-template #errorRegion>
        <div aria-live="assertive" aria-atomic="true" class="auth-form__error-region">
          @if (error()) {
            <p id="code-error" class="auth-form__error" role="alert">{{ error() }}</p>
          }
        </div>
      </ng-template>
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
      #code-digits {
        font-size: 1.5rem;
        letter-spacing: 0.4em;
        text-align: center;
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
      .auth-form__links {
        display: flex;
        justify-content: space-between;
        gap: 1rem;
      }
      .auth-form__link {
        min-height: 44px;
        background: none;
        border: 0;
        padding: 0;
        cursor: pointer;
        color: var(--sf-ember-on-soft, inherit);
        font-weight: var(--sf-weight-semibold, 600);
        font-size: 0.875rem;
      }
      .auth-tenants {
        list-style: none;
        margin: 0;
        padding: 0;
        display: flex;
        flex-direction: column;
        gap: 0.5rem;
      }
      .auth-tenants__item {
        width: 100%;
        min-height: 48px;
        text-align: left;
        padding: 0.75rem 1rem;
        border: 1px solid var(--sf-border, #d0d0d0);
        border-radius: 0.5rem;
        background: var(--sf-surface, #fff);
        font: inherit;
        cursor: pointer;
      }
    `,
  ],
})
export class EmailCodeSignInComponent {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly transloco = inject(TranslocoService);

  protected email = '';
  protected code = '';
  protected readonly step = signal<Step>('email');
  protected readonly tenants = signal<TenantChoice[]>([]);
  protected readonly loading = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly notice = signal<string | null>(null);

  protected titleKey(): string {
    const step = this.step();
    if (step === 'code') return 'auth.emailCode.codeTitle';
    if (step === 'choose') return 'auth.emailCode.chooseTitle';
    return 'auth.emailCode.title';
  }

  protected async send(): Promise<void> {
    if (!this.email) return;
    await this.run(async () => {
      await this.auth.startEmailCode(this.email);
      this.step.set('code');
    });
  }

  protected async resend(): Promise<void> {
    await this.run(async () => {
      await this.auth.startEmailCode(this.email);
      this.code = '';
      this.notice.set(this.transloco.translate('auth.emailCode.resent'));
    });
  }

  protected async verify(): Promise<void> {
    if (this.code.length < 6) return;
    await this.run(async () => {
      const result = await this.auth.verifyEmailCode(this.email, this.code);
      if (result.status === 'choose') {
        this.tenants.set(result.tenants);
        this.step.set('choose');
        return;
      }
      await this.continue();
    }, true);
  }

  protected async choose(tenant: TenantChoice): Promise<void> {
    await this.run(async () => {
      await this.auth.chooseTenant(tenant.id);
      await this.continue();
    });
  }

  protected restart(): void {
    this.code = '';
    this.error.set(null);
    this.notice.set(null);
    this.tenants.set([]);
    this.step.set('email');
  }

  private async run(work: () => Promise<void>, clearCodeOnError = false): Promise<void> {
    this.loading.set(true);
    this.error.set(null);
    this.notice.set(null);
    try {
      await work();
    } catch (err) {
      if (clearCodeOnError) this.code = '';
      this.error.set(this.transloco.translate(authErrorMessageKey(err)));
    } finally {
      this.loading.set(false);
    }
  }

  private async continue(): Promise<void> {
    const returnUrl = this.route.snapshot.queryParamMap.get('returnUrl') || '/';
    await this.router.navigateByUrl(returnUrl);
  }
}
