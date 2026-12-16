import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import { TranslocoModule, TranslocoService } from '@jsverse/transloco';
import {
  AuthService,
  authErrorMessageKey,
  passkeysSupported,
  platformPasskeyAvailable,
} from '@assurance/auth';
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
 * Routes that set `data: { superadminDoor: true }` (the superadmin console's private
 * `/door#<key>` page) read the key from the URL fragment, which browsers never send
 * to a server, ask the API whether it is right, and show "page not found" unless it
 * is. The key only shows the form: the password and authenticator code still apply.
 *
 * Browsers with passkey support also get "Sign in with a passkey" (Face ID, Touch ID,
 * Windows Hello, a phone). Not on the PIN tab (shared tablets) or the door page.
 *
 * People don't know a passkey has to be saved before it can be used: on a Mac with no
 * passkey, the button just opens Safari's "You don't have any passkeys" sheet. So two
 * things help them along:
 *  - closing that sheet explains the setup instead of saying "cancelled", and
 *  - after a password sign-in on a device with Touch ID / Face ID / Windows Hello, we
 *    ask once whether to turn it on (the `offer` step). Yes saves a passkey right there;
 *    "Not now" is remembered on this device so we don't nag.
 */

/** localStorage key that remembers the member already answered the passkey offer here. */
const OFFER_SEEN_KEY = 'forge.passkeyOffer.';

function offerSeen(memberId: string): boolean {
  try {
    return localStorage.getItem(OFFER_SEEN_KEY + memberId) !== null;
  } catch {
    // Private mode or storage blocked: treat as seen, so we never ask on every sign-in.
    return true;
  }
}

function markOfferSeen(memberId: string): void {
  try {
    localStorage.setItem(OFFER_SEEN_KEY + memberId, new Date().toISOString());
  } catch {
    // Nothing to do: worst case we ask again next time.
  }
}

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
    <assurance-auth-shell [title]="title() | transloco">
      @if (step() === 'offer') {
        <div class="auth-form auth-offer">
          <p class="auth-form__hint">{{ 'auth.passkeys.offerBody' | transloco }}</p>

          <div aria-live="assertive" aria-atomic="true" class="auth-form__error-region">
            @if (error()) {
              <p class="auth-form__error" role="alert">{{ error() }}</p>
            }
          </div>

          <p-button
            type="button"
            icon="pi pi-key"
            [label]="'auth.passkeys.offerYes' | transloco"
            [loading]="passkeyLoading()"
            [disabled]="passkeyLoading()"
            (onClick)="acceptOffer()"
          />
          <p-button
            type="button"
            severity="secondary"
            [label]="'auth.passkeys.offerNo' | transloco"
            [disabled]="passkeyLoading()"
            (onClick)="declineOffer()"
          />
          <p class="auth-form__hint auth-passkey__hint">
            {{ 'auth.passkeys.offerLater' | transloco }}
          </p>
        </div>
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
      } @else if (door && doorState() !== 'open') {
        <p class="auth-form__hint" role="status">
          {{
            (doorState() === 'checking' ? 'auth.door.checking' : 'auth.door.notFound') | transloco
          }}
        </p>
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

        @if (offerPasskey()) {
          <div class="auth-passkey">
            <span class="auth-passkey__or" aria-hidden="true">{{
              'auth.passkeys.or' | transloco
            }}</span>
            <p-button
              type="button"
              severity="secondary"
              icon="pi pi-key"
              styleClass="auth-passkey__button"
              [label]="'auth.passkeys.signIn' | transloco"
              [loading]="passkeyLoading()"
              [disabled]="loading() || passkeyLoading()"
              (onClick)="signInWithPasskey()"
            />
            <p class="auth-form__hint auth-passkey__hint">
              {{ 'auth.passkeys.signInHint' | transloco }}
            </p>
          </div>
        }

        @if (mode() === 'pin') {
          <p class="auth-form__hint auth-form__hint--below">{{ 'auth.forgotPin' | transloco }}</p>
        } @else if (door) {
          <p class="auth-form__hint auth-form__hint--below">
            {{ 'auth.door.audited' | transloco }}
          </p>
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
      .auth-offer {
        gap: 0.75rem;
      }
      :host ::ng-deep .auth-offer .p-button {
        width: 100%;
        min-height: 44px;
      }
      .auth-passkey {
        display: flex;
        flex-direction: column;
        gap: 0.5rem;
        margin-top: 0.75rem;
      }
      .auth-passkey__or {
        display: flex;
        align-items: center;
        gap: 0.75rem;
        font-size: 0.8125rem;
        opacity: 0.7;
      }
      .auth-passkey__or::before,
      .auth-passkey__or::after {
        content: '';
        flex: 1;
        border-top: 1px solid currentColor;
        opacity: 0.35;
      }
      :host ::ng-deep .auth-passkey__button {
        width: 100%;
        min-height: 44px;
      }
      .auth-passkey__hint {
        font-size: 0.8125rem;
        opacity: 0.8;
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
export class LoginComponent implements OnInit {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly transloco = inject(TranslocoService);

  /** Whether this app offers username + PIN sign-in (learner portal only). */
  protected readonly pinSignIn = this.route.snapshot.data?.['pinSignIn'] === true;

  protected readonly mode = signal<'email' | 'pin'>(
    this.pinSignIn && this.route.snapshot.queryParamMap.get('mode') === 'pin' ? 'pin' : 'email',
  );

  /** The private superadmin page (`/door#<key>`). */
  protected readonly door = this.route.snapshot.data?.['superadminDoor'] === true;
  private readonly doorKey = this.door ? (this.route.snapshot.fragment ?? '').trim() : '';
  protected readonly doorState = signal<'checking' | 'open' | 'closed'>(
    this.door ? 'checking' : 'open',
  );

  protected email = '';
  protected password = '';
  protected username = '';
  protected pin = '';
  protected code = '';
  /** Arrived here after the idle sign-out (`provideIdleSignOut`). */
  protected readonly idle = this.route.snapshot.queryParamMap?.get('reason') === 'idle';
  /**
   * `password` first; `code` when the account has an authenticator app; `offer` after
   * signing in, when we ask once about fingerprint or face sign-in.
   */
  protected readonly step = signal<'password' | 'code' | 'offer'>('password');
  protected readonly title = computed(() =>
    this.step() === 'code'
      ? 'auth.mfa.codeTitle'
      : this.step() === 'offer'
        ? 'auth.passkeys.offerTitle'
        : 'auth.signIn',
  );
  /**
   * The password just typed, kept in memory only until the passkey offer is answered,
   * because saving a passkey asks for it again (so a borrowed session can't add one).
   * Asking the person to retype it seconds after signing in would be silly. Cleared on
   * every exit from this page.
   */
  private heldPassword = '';
  protected readonly loading = signal(false);
  protected readonly passkeyLoading = signal(false);
  protected readonly error = signal<string | null>(null);
  /**
   * "Sign in with a passkey" (Face ID / Touch ID): email sign-in on a browser that
   * supports passkeys. Never on the PIN tab (shared tablets) or the private door page.
   */
  private readonly passkeysOk = passkeysSupported();
  protected readonly offerPasskey = computed(
    () => this.passkeysOk && !this.door && this.mode() === 'email',
  );

  async ngOnInit(): Promise<void> {
    if (!this.door) return;
    if (!this.doorKey) {
      this.doorState.set('closed');
      return;
    }
    try {
      this.doorState.set((await this.auth.checkSuperadminDoor(this.doorKey)) ? 'open' : 'closed');
    } catch {
      this.doorState.set('closed');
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
      const result = this.door
        ? await this.auth.signInThroughDoor(this.doorKey, this.email, this.password)
        : await this.auth.signInWithPassword(this.email, this.password);
      this.heldPassword = this.password;
      if (result === 'mfa-required') {
        this.password = '';
        this.step.set('code');
        return;
      }
      await this.offerPasskeyOrContinue();
    } catch (err) {
      const key = authErrorMessageKey(err);
      this.error.set(this.transloco.translate(pinMode ? (PIN_ERRORS[key] ?? key) : key));
      if (pinMode) this.pin = '';
    } finally {
      this.loading.set(false);
    }
  }

  protected async signInWithPasskey(): Promise<void> {
    this.passkeyLoading.set(true);
    this.error.set(null);
    try {
      await this.auth.signInWithPasskey();
      await this.continue();
    } catch (err) {
      const key = authErrorMessageKey(err);
      // Browsers report "no passkey saved here" and "you pressed Cancel" the same way,
      // on purpose (so sites can't probe for passkeys). Say both, plus how to set one up.
      this.error.set(
        this.transloco.translate(key === 'auth.passkeys.cancelled' ? 'auth.passkeys.noneYet' : key),
      );
    } finally {
      this.passkeyLoading.set(false);
    }
  }

  protected async submitCode(): Promise<void> {
    if (!this.code) return;
    this.loading.set(true);
    this.error.set(null);
    try {
      await this.auth.verifyMfaCode(this.code);
      await this.offerPasskeyOrContinue();
    } catch (err) {
      this.code = '';
      this.error.set(this.transloco.translate(authErrorMessageKey(err)));
    } finally {
      this.loading.set(false);
    }
  }

  /** "Turn it on": save a passkey for this device, then carry on into the app. */
  protected async acceptOffer(): Promise<void> {
    this.passkeyLoading.set(true);
    this.error.set(null);
    try {
      await this.auth.addPasskey(this.heldPassword);
      this.finishOffer();
      await this.continue();
    } catch (err) {
      const key = authErrorMessageKey(err);
      if (key === 'auth.passkeys.exists') {
        // A synced passkey (say, from their iPhone) already covers this device. Done.
        this.finishOffer();
        await this.continue();
        return;
      }
      this.error.set(
        this.transloco.translate(
          key === 'auth.passkeys.cancelled' ? 'auth.passkeys.offerCancelled' : key,
        ),
      );
    } finally {
      this.passkeyLoading.set(false);
    }
  }

  /** "Not now": remember the answer on this device and carry on. */
  protected async declineOffer(): Promise<void> {
    this.finishOffer();
    await this.continue();
  }

  private finishOffer(): void {
    const id = this.auth.me()?.member.id;
    if (id) markOfferSeen(id);
    this.heldPassword = '';
  }

  /**
   * After a password sign-in, ask once about fingerprint or face sign-in when it would
   * work here; otherwise go straight into the app. Any hiccup (old API, network) just
   * skips the question: it must never stand between someone and their training.
   */
  private async offerPasskeyOrContinue(): Promise<void> {
    if (await this.shouldOfferPasskey()) {
      this.error.set(null);
      this.step.set('offer');
      return;
    }
    this.heldPassword = '';
    await this.continue();
  }

  private async shouldOfferPasskey(): Promise<boolean> {
    // Same places the sign-in button shows: email sign-in, not the door page.
    if (!this.offerPasskey() || !this.heldPassword) return false;
    const id = this.auth.me()?.member.id;
    if (!id || offerSeen(id)) return false;
    // Only when the device has its own reader (Touch ID, Face ID, Windows Hello,
    // Android fingerprint). Shared PCs without one never see the question.
    if (!(await platformPasskeyAvailable())) return false;
    try {
      const list = await this.auth.listPasskeys();
      return list.canAdd;
    } catch {
      return false;
    }
  }

  protected restart(): void {
    this.code = '';
    this.heldPassword = '';
    this.error.set(null);
    this.step.set('password');
  }

  private async continue(): Promise<void> {
    const returnUrl = this.route.snapshot.queryParamMap.get('returnUrl') || '/';
    await this.router.navigateByUrl(returnUrl);
  }
}
