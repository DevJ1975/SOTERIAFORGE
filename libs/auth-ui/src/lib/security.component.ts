import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { ActivatedRoute, Router } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import { TranslocoModule, TranslocoService } from '@jsverse/transloco';
import {
  ASSURANCE_ENV,
  AuthError,
  AuthService,
  authErrorMessageKey,
  forgeApiUrl,
} from '@assurance/auth';

interface MfaSetup {
  secret: string;
  otpauthUri: string;
  qrSvg: string;
}

/**
 * Account security: two-step sign-in (authenticator app + recovery codes) and
 * ending other sessions. Roles that require two-step sign-in land here from the
 * route guards until they enrol (SOC 2 CC6.1); the API enforces the same rule.
 */
@Component({
  selector: 'assurance-security',
  standalone: true,
  imports: [FormsModule, ButtonModule, InputTextModule, TranslocoModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="security" aria-labelledby="security-title">
      <h1 id="security-title">{{ 'auth.security' | transloco }}</h1>

      @if (mfa()?.enrolmentPending) {
        <p class="security__notice" role="status">{{ 'auth.mfa.requiredNotice' | transloco }}</p>
      }

      <h2>{{ 'auth.mfa.codeTitle' | transloco }}</h2>

      @if (recoveryCodes(); as codes) {
        <h3>{{ 'auth.mfa.recoveryTitle' | transloco }}</h3>
        <p>{{ 'auth.mfa.recoveryHint' | transloco }}</p>
        <ul class="security__codes" aria-label="Recovery codes">
          @for (c of codes; track c) {
            <li>
              <code>{{ c }}</code>
            </li>
          }
        </ul>
        <div class="security__actions">
          <p-button
            [label]="(copied() ? 'auth.mfa.copied' : 'auth.mfa.copyCodes') | transloco"
            severity="secondary"
            (onClick)="copy(codes)"
          />
          <p-button [label]="'auth.mfa.done' | transloco" (onClick)="finish()" />
        </div>
      } @else if (setup(); as s) {
        <p>{{ 'auth.mfa.setupIntro' | transloco }}</p>
        <img class="security__qr" [src]="qrSrc()" alt="QR code for your authenticator app" />
        <p>
          {{ 'auth.mfa.manualKey' | transloco }} <code class="security__key">{{ s.secret }}</code>
        </p>
        <form class="security__form" (ngSubmit)="confirm()" novalidate>
          <label for="mfa-confirm-code">{{ 'auth.mfa.confirmHint' | transloco }}</label>
          <input
            pInputText
            id="mfa-confirm-code"
            name="code"
            inputmode="numeric"
            autocomplete="one-time-code"
            [(ngModel)]="code"
            [disabled]="busy()"
          />
          <p-button
            type="submit"
            [label]="'auth.mfa.turnOn' | transloco"
            [loading]="busy()"
            [disabled]="busy() || !code"
          />
        </form>
      } @else if (mfa()?.enabled) {
        <p>{{ 'auth.mfa.enabled' | transloco }}</p>
        <p>{{ 'auth.mfa.codesLeft' | transloco: { count: mfa()?.recoveryCodesLeft ?? 0 } }}</p>

        <form class="security__form" (ngSubmit)="newCodes()" novalidate>
          <label for="mfa-new-codes">{{ 'auth.mfa.newCodesHint' | transloco }}</label>
          <input
            pInputText
            id="mfa-new-codes"
            name="newCodesCode"
            inputmode="numeric"
            autocomplete="one-time-code"
            [(ngModel)]="newCodesCode"
            [disabled]="busy()"
          />
          <p-button
            type="submit"
            severity="secondary"
            [label]="'auth.mfa.newCodes' | transloco"
            [disabled]="busy() || !newCodesCode"
          />
        </form>

        @if (mfa()?.required) {
          <p class="security__muted">{{ 'auth.mfa.required' | transloco }}</p>
        } @else {
          <form class="security__form" (ngSubmit)="turnOff()" novalidate>
            <p>{{ 'auth.mfa.turnOffHint' | transloco }}</p>
            <label for="mfa-off-password">{{ 'auth.password' | transloco }}</label>
            <input
              pInputText
              id="mfa-off-password"
              name="offPassword"
              type="password"
              autocomplete="current-password"
              [(ngModel)]="offPassword"
              [disabled]="busy()"
            />
            <label for="mfa-off-code">{{ 'auth.mfa.code' | transloco }}</label>
            <input
              pInputText
              id="mfa-off-code"
              name="offCode"
              inputmode="numeric"
              autocomplete="one-time-code"
              [(ngModel)]="offCode"
              [disabled]="busy()"
            />
            <p-button
              type="submit"
              severity="danger"
              [label]="'auth.mfa.turnOff' | transloco"
              [disabled]="busy() || !offPassword || !offCode"
            />
          </form>
        }
      } @else {
        <p>{{ 'auth.mfa.disabled' | transloco }}</p>
        <p-button [label]="'auth.mfa.start' | transloco" [loading]="busy()" (onClick)="start()" />
      }

      <div aria-live="assertive" aria-atomic="true" class="security__messages">
        @if (error()) {
          <p class="security__error" role="alert">{{ error() }}</p>
        }
        @if (notice()) {
          <p role="status">{{ notice() }}</p>
        }
      </div>

      @if (!mfa()?.enrolmentPending) {
        <h2>{{ 'auth.changePassword.title' | transloco }}</h2>
        <form class="security__form" (ngSubmit)="changePassword()" novalidate>
          <label for="pw-current">{{ 'auth.changePassword.current' | transloco }}</label>
          <input
            pInputText
            id="pw-current"
            name="pwCurrent"
            type="password"
            autocomplete="current-password"
            [(ngModel)]="pwCurrent"
            [disabled]="busy()"
          />
          <label for="pw-new">{{ 'auth.changePassword.new' | transloco }}</label>
          <input
            pInputText
            id="pw-new"
            name="pwNew"
            type="password"
            autocomplete="new-password"
            minlength="8"
            [(ngModel)]="pwNew"
            [disabled]="busy()"
          />
          <p class="security__muted">{{ 'auth.changePassword.hint' | transloco }}</p>
          <p-button
            type="submit"
            [label]="'auth.changePassword.submit' | transloco"
            [disabled]="busy() || !pwCurrent || pwNew.length < 8"
          />
        </form>

        <h2>{{ 'auth.mfa.sessions' | transloco }}</h2>
        <p-button
          severity="secondary"
          [label]="'auth.mfa.signOutEverywhere' | transloco"
          [disabled]="busy()"
          (onClick)="signOutEverywhere()"
        />
      }
    </section>
  `,
  styles: [
    `
      /* Admin and platform consoles give routed pages no padding; the learner shell does.
         Keep these pages off the screen edge (iPhone Duo folded) without doubling up. */
      :host {
        display: block;
        max-width: 72rem;
        margin: 2rem auto;
        padding: 0 max(1rem, env(safe-area-inset-right, 0px)) 0
          max(1rem, env(safe-area-inset-left, 0px));
      }
      :host-context(.sf-shell__main) {
        max-width: none;
        margin: 0;
        padding: 0;
      }
      .security {
        max-width: 40rem;
        display: flex;
        flex-direction: column;
        gap: 0.75rem;
      }
      .security__notice {
        padding: 0.75rem 1rem;
        border-radius: 0.5rem;
        background: var(--sf-warning-soft, #fff4e5);
      }
      .security__qr {
        width: 12rem;
        height: 12rem;
        background: #fff;
      }
      .security__key {
        word-break: break-all;
      }
      .security__codes {
        display: grid;
        grid-template-columns: repeat(2, max-content);
        gap: 0.25rem 2rem;
        padding: 0;
        list-style: none;
        font-size: 1.05rem;
      }
      .security__form {
        display: flex;
        flex-direction: column;
        gap: 0.5rem;
        max-width: 22rem;
      }
      .security__actions {
        display: flex;
        gap: 0.5rem;
      }
      .security__muted {
        opacity: 0.75;
      }
      .security__error {
        color: var(--sf-danger, #b00020);
      }
    `,
  ],
})
export class SecurityComponent {
  private readonly http = inject(HttpClient);
  private readonly env = inject(ASSURANCE_ENV);
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly transloco = inject(TranslocoService);

  protected readonly mfa = computed(() => this.auth.me()?.mfa ?? null);
  protected readonly setup = signal<MfaSetup | null>(null);
  protected readonly recoveryCodes = signal<string[] | null>(null);
  protected readonly busy = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly notice = signal<string | null>(null);
  protected readonly copied = signal(false);
  protected readonly qrSrc = computed(() => {
    const svg = this.setup()?.qrSvg;
    return svg ? `data:image/svg+xml;base64,${btoa(svg)}` : '';
  });

  protected code = '';
  protected newCodesCode = '';
  protected offPassword = '';
  protected offCode = '';
  protected pwCurrent = '';
  protected pwNew = '';

  protected async start(): Promise<void> {
    await this.run(async () => {
      this.setup.set(await firstValueFrom(this.http.post<MfaSetup>(this.url('setup'), {})));
    });
  }

  protected async confirm(): Promise<void> {
    await this.run(async () => {
      const res = await firstValueFrom(
        this.http.post<{ recoveryCodes: string[] }>(this.url('confirm'), { code: this.code }),
      );
      this.setup.set(null);
      this.code = '';
      this.recoveryCodes.set(res.recoveryCodes);
      await this.auth.reloadMe();
    });
  }

  protected async newCodes(): Promise<void> {
    await this.run(async () => {
      const res = await firstValueFrom(
        this.http.post<{ recoveryCodes: string[] }>(this.url('recovery-codes'), {
          code: this.newCodesCode,
        }),
      );
      this.newCodesCode = '';
      this.recoveryCodes.set(res.recoveryCodes);
      await this.auth.reloadMe();
    });
  }

  protected async turnOff(): Promise<void> {
    await this.run(async () => {
      await firstValueFrom(
        this.http.post(this.url('disable'), { password: this.offPassword, code: this.offCode }),
      );
      this.offPassword = '';
      this.offCode = '';
      await this.auth.reloadMe();
    });
  }

  protected async signOutEverywhere(): Promise<void> {
    await this.run(async () => {
      await this.auth.signOutEverywhere();
      this.notice.set(this.transloco.translate('auth.mfa.signedOutEverywhere'));
    });
  }

  protected async changePassword(): Promise<void> {
    await this.run(async () => {
      await this.auth.changePassword(this.pwCurrent, this.pwNew);
      this.pwCurrent = '';
      this.pwNew = '';
      this.notice.set(this.transloco.translate('auth.changePassword.done'));
    });
  }

  protected async copy(codes: string[]): Promise<void> {
    try {
      await navigator.clipboard.writeText(codes.join('\n'));
      this.copied.set(true);
    } catch {
      // Clipboard blocked: the codes are on screen to copy by hand.
    }
  }

  protected async finish(): Promise<void> {
    this.recoveryCodes.set(null);
    this.copied.set(false);
    const returnUrl = this.route.snapshot.queryParamMap.get('returnUrl');
    if (returnUrl) await this.router.navigateByUrl(returnUrl);
  }

  private url(action: string): string {
    return forgeApiUrl(this.env.apiBaseUrl ?? '', `/api/auth/mfa/${action}`);
  }

  private async run(work: () => Promise<void>): Promise<void> {
    this.busy.set(true);
    this.error.set(null);
    this.notice.set(null);
    try {
      await work();
    } catch (err) {
      this.error.set(this.message(err));
    } finally {
      this.busy.set(false);
    }
  }

  private message(err: unknown): string {
    if (err instanceof AuthError && err.status === 400 && err.message !== err.code) {
      return err.message;
    }
    if (err instanceof HttpErrorResponse && err.status === 400) {
      const body = (err.error ?? {}) as Record<string, unknown>;
      const first = Object.values(body).flat()[0];
      if (typeof first === 'string') return first;
    }
    return this.transloco.translate(authErrorMessageKey(err));
  }
}
