import { Injectable, InjectionToken, PLATFORM_ID, computed, inject, signal } from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import type { CustomClaims, Principal } from '@assurance/shared';
import { ASSURANCE_ENV } from './assurance-environment';
import { type ForgeMe, forgeApiUrl } from './forge-me';
import { KNOWN_DEVICE_KEY, NATIVE_TOKEN_VAULT, type TenantChoice } from './native-session';
import {
  type Passkey,
  type PasskeyList,
  creationOptionsFromJson,
  credentialToJson,
  passkeyCancelled,
  passkeysSupported,
  requestOptionsFromJson,
} from './passkeys';
import { TenantService } from './tenant.service';

/**
 * App-owned offline IndexedDB databases (none are uid-scoped). On a shared
 * device these would otherwise let the next user read the previous user's queued
 * statements / attempts / completions / downloads, so they are deleted on
 * sign-out. Kept in sync with each offline feature's `DB_NAME`.
 */
const OFFLINE_IDB_DATABASES = [
  'assurance.xapi-queue',
  'assurance.quiz-outbox',
  'assurance.quiz-drafts',
  'assurance.completion-outbox',
  'assurance.sync-queue',
  'assurance.downloads',
  // Learner pages kept for offline courses (apps/learner offline-api.interceptor).
  'assurance.offline-courses',
] as const;

/** Cache Storage bucket used for downloaded offline content (see `download.service`). */
const OFFLINE_CACHE_NAME = 'assurance-offline-v1';

/**
 * Extra clean-up to run on sign-out (multi-provider). The data layer registers one
 * to wipe its own on-device cache; kept as a token so auth never imports it.
 */
export const SIGN_OUT_CLEANUP = new InjectionToken<(() => Promise<void>)[]>('SIGN_OUT_CLEANUP');

/** Refresh the access token this long before it expires. */
const EXPIRY_MARGIN_MS = 30_000;

/**
 * A sign-in failure. `code` reuses the `auth/...` vocabulary that
 * `authErrorMessageKey` maps to translated messages.
 */
export class AuthError extends Error {
  constructor(
    readonly code: string,
    message = code,
    readonly status = 0,
  ) {
    super(message);
    this.name = 'AuthError';
  }
}

interface TokenResponse {
  access: string;
  expiresIn: number;
  /** Only for `client: "mobile"` (the app keeps it in the Keychain). */
  refresh?: string;
  /** Only for `client: "mobile"`: the known-device token to send with later sign-ins. */
  device?: string;
}

/** What `/api/auth/email/verify` answers when the email is in several tenants. */
interface TenantChoiceResponse {
  chooseTenant: true;
  ticket: string;
  tenants: TenantChoice[];
}

/** `verifyEmailCode` either finishes or needs the person to pick a company. */
export type EmailCodeResult =
  | { status: 'signed-in' }
  | { status: 'choose'; tenants: TenantChoice[] };

/** What `/api/auth/login` answers for a member with an authenticator app. */
interface MfaChallengeResponse {
  mfaRequired: true;
  challenge: string;
}

/** The API's passkey options: a one-time challenge id and the WebAuthn options JSON. */
interface PasskeyOptions {
  challengeId: string;
  publicKey: Record<string, unknown>;
}

/** `signInWithPassword` either finishes or needs a code (`verifyMfaCode`). */
export type SignInResult = 'signed-in' | 'mfa-required';

/** Pause before retrying a refresh another tab beat us to (API answers 409). */
const REFRESH_RETRY_MS = 250;

/**
 * Sign-in against the Forge API (Django): email + password, a short-lived access
 * token held in memory, and a refresh token the API keeps in an HttpOnly cookie
 * (so page scripts never see it). Role and tenant come from `GET /api/me`.
 *
 * Auth calls use `fetch` directly rather than HttpClient, so they don't loop
 * through `forgeApiInterceptor` (which asks this service for the token).
 */
@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly env = inject(ASSURANCE_ENV);
  private readonly tenant = inject(TenantService);
  private readonly isBrowser = isPlatformBrowser(inject(PLATFORM_ID));
  private readonly cleanups = inject(SIGN_OUT_CLEANUP, { optional: true }) ?? [];
  /** Set in the iPhone / iPad app: refresh tokens go to the Keychain, not a cookie. */
  private readonly vault = inject(NATIVE_TOKEN_VAULT, { optional: true });
  private readonly clientKind: 'web' | 'mobile' = this.vault ? 'mobile' : 'web';

  private access: { token: string; expiresAt: number } | null = null;
  /** Pending second sign-in step, from a correct password. */
  private mfaChallenge: string | null = null;
  /** Pending company pick after a right emailed code (`chooseTenant`). */
  private tenantTicket: string | null = null;
  private refreshing: Promise<string | null> | null = null;
  /** Set after a refresh fails, so signed-out pages don't retry on every API call. */
  private signedOut = false;

  private readonly meState = signal<ForgeMe | null>(null);
  /** HTTP status of the last `/api/me` load: 401/403 mean the API refused. */
  private readonly meStatusState = signal<number | null>(null);

  /** The membership `/api/me` returned, or null when signed out. */
  readonly me = this.meState.asReadonly();
  readonly meStatus = this.meStatusState.asReadonly();

  /** Role and tenant from Postgres, shaped like the claims the guards check. */
  readonly claims = computed<CustomClaims | null>(() => {
    const me = this.meState();
    if (!me) return null;
    return {
      role: me.member.role,
      tenantId: me.tenant?.id ?? me.member.tenantId ?? undefined,
      entitlements: [],
    };
  });

  readonly isAuthenticated = computed(() => !!this.meState());

  /** Stable id of the signed-in member (null when signed out). */
  readonly uid = computed(() => this.meState()?.member.uid ?? null);

  readonly principal = computed<Principal | null>(() => {
    const me = this.meState();
    const claims = this.claims();
    if (!me || !claims) return null;
    return {
      uid: me.member.uid,
      email: me.member.email,
      displayName: me.member.displayName || undefined,
      claims,
    };
  });

  /** Resolves once the session from a previous visit has been restored (or not). */
  private readonly restored: Promise<void> = this.isBrowser ? this.restore() : Promise.resolve();

  /** Waits for the initial session restore. */
  ready(): Promise<void> {
    return this.restored;
  }

  async signInWithPassword(email: string, password: string): Promise<SignInResult> {
    return this.signIn('/api/auth/login', { email, password });
  }

  /**
   * Whether `key` opens the private superadmin sign-in page (`/door#<key>`).
   * False for a wrong key or when the page is turned off; throws when rate limited.
   */
  async checkSuperadminDoor(key: string): Promise<boolean> {
    const res = await this.call('/api/auth/door/check', { key });
    if (res.status === 204) return true;
    if (res.status === 404) return false;
    throw await this.failure(res, 'auth/unavailable');
  }

  /**
   * Sign in a platform superadmin through the private page. Same answers as
   * `signInWithPassword`, including the authenticator step.
   */
  async signInThroughDoor(key: string, email: string, password: string): Promise<SignInResult> {
    return this.signIn('/api/auth/door/login', { key, email, password });
  }

  /**
   * Learner sign-in for field employees without email: the username and 4-digit PIN
   * a tenant admin handed out. Scoped to the host-resolved tenant, like email sign-in.
   */
  async signInWithPin(username: string, pin: string): Promise<void> {
    await this.signIn('/api/auth/pin', { username: username.trim(), pin });
  }

  private async signIn(path: string, credentials: Record<string, string>): Promise<SignInResult> {
    const res = await this.call(path, {
      ...credentials,
      tenant: this.tenant.tenantId() ?? '',
      ...this.knownDevice(),
    });
    if (!res.ok) throw await this.failure(res, 'auth/invalid-credential');
    const body = (await res.json()) as TokenResponse | MfaChallengeResponse;
    if ('mfaRequired' in body && body.mfaRequired) {
      this.mfaChallenge = body.challenge;
      return 'mfa-required';
    }
    await this.finishSignIn(body as TokenResponse);
    return 'signed-in';
  }

  /**
   * Sign in with a passkey: Face ID, Touch ID, Windows Hello or a phone. The browser
   * shows its own prompt and lists the passkeys saved for Forge on this device; the
   * face or finger check is the second factor, so there is never a code step.
   * Throws `auth/passkey-cancelled` when the prompt is closed.
   */
  async signInWithPasskey(): Promise<void> {
    const tenant = this.tenant.tenantId() ?? '';
    const start = await this.call('/api/auth/passkeys/sign-in/options', { tenant });
    if (!start.ok) throw await this.failure(start, 'auth/passkey-failed');
    const { challengeId, publicKey } = (await start.json()) as PasskeyOptions;
    const credential = await this.askDevice(() =>
      navigator.credentials.get({ publicKey: requestOptionsFromJson(publicKey) }),
    );
    const res = await this.call('/api/auth/passkeys/sign-in', {
      challengeId,
      credential: credentialToJson(credential),
      tenant,
      ...this.knownDevice(),
    });
    if (res.status === 403) {
      const body = (await res.json().catch(() => ({}))) as { code?: string; detail?: string };
      throw new AuthError(
        body.code === 'other_organization' ? 'auth/passkey-other-org' : 'auth/passkey-failed',
        body.detail ?? 'auth/passkey-failed',
        403,
      );
    }
    if (!res.ok) {
      const err = await this.failure(res, 'auth/passkey-failed');
      throw err.status === 401 ? new AuthError('auth/passkey-failed', err.message, 401) : err;
    }
    await this.finishSignIn((await res.json()) as TokenResponse);
  }

  /** This member's passkeys, and whether they can add one. */
  async listPasskeys(): Promise<PasskeyList> {
    const res = await this.authed('GET', '/api/auth/passkeys');
    if (!res.ok) throw await this.failure(res, 'auth/internal-error');
    return (await res.json()) as PasskeyList;
  }

  /**
   * Save a passkey for this device (the browser asks for Face ID / Touch ID). Accounts
   * with a password confirm it first, so a borrowed session alone can't add one.
   */
  async addPasskey(password: string, name = ''): Promise<Passkey> {
    const start = await this.authed('POST', '/api/auth/passkeys/register/options', { password });
    if (!start.ok) throw await this.fieldFailure(start);
    const { challengeId, publicKey } = (await start.json()) as PasskeyOptions;
    const credential = await this.askDevice(() =>
      navigator.credentials.create({ publicKey: creationOptionsFromJson(publicKey) }),
    );
    const res = await this.authed('POST', '/api/auth/passkeys/register', {
      challengeId,
      credential: credentialToJson(credential),
      name,
    });
    if (!res.ok) throw await this.fieldFailure(res);
    return (await res.json()) as Passkey;
  }

  async renamePasskey(id: string, name: string): Promise<Passkey> {
    const res = await this.authed('PATCH', `/api/auth/passkeys/${encodeURIComponent(id)}`, {
      name,
    });
    if (!res.ok) throw await this.fieldFailure(res);
    return (await res.json()) as Passkey;
  }

  async removePasskey(id: string): Promise<void> {
    const res = await this.authed('DELETE', `/api/auth/passkeys/${encodeURIComponent(id)}`);
    if (!res.ok) throw await this.failure(res, 'auth/internal-error');
  }

  /** Runs the browser's passkey prompt; a closed prompt becomes `auth/passkey-cancelled`. */
  private async askDevice(prompt: () => Promise<Credential | null>): Promise<PublicKeyCredential> {
    if (!passkeysSupported()) throw new AuthError('auth/passkey-unsupported');
    let credential: Credential | null;
    try {
      credential = await prompt();
    } catch (err) {
      if (passkeyCancelled(err)) throw new AuthError('auth/passkey-cancelled');
      if ((err as { name?: string })?.name === 'InvalidStateError') {
        throw new AuthError('auth/passkey-exists', 'This device already has your passkey.', 400);
      }
      throw new AuthError('auth/passkey-failed', String((err as Error)?.message ?? err));
    }
    if (!credential) throw new AuthError('auth/passkey-cancelled');
    return credential as PublicKeyCredential;
  }

  /** A signed-in JSON call to the API (tenant header included). */
  private async authed(method: string, path: string, body?: object): Promise<Response> {
    const token = await this.getAccessToken();
    if (!token || !this.env.apiBaseUrl) throw new AuthError('auth/invalid-credential');
    const headers: Record<string, string> = {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
      'X-Forge-Client': this.clientKind,
    };
    const tenantId = this.tenant.tenantId();
    if (tenantId) headers['X-Forge-Tenant'] = tenantId;
    try {
      return await fetch(forgeApiUrl(this.env.apiBaseUrl, path), {
        method,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
      });
    } catch {
      throw new AuthError('auth/network-request-failed', 'Network error.');
    }
  }

  /** A 400's first reason as the message (`{"password": [...]}` or `{"detail": ...}`). */
  private async fieldFailure(res: Response): Promise<AuthError> {
    if (res.status !== 400 && res.status !== 403) return this.failure(res, 'auth/internal-error');
    const body = (await res.json().catch(() => ({}))) as Record<string, unknown>;
    const first = Object.values(body).flat()[0];
    const code = 'password' in body ? 'auth/wrong-password-confirm' : 'auth/passkey-failed';
    return new AuthError(code, typeof first === 'string' ? first : code, res.status);
  }

  /** Second sign-in step: a code from the authenticator app, or a recovery code. */
  async verifyMfaCode(code: string): Promise<void> {
    if (!this.mfaChallenge) throw new AuthError('auth/invalid-credential', 'Sign in again.');
    const res = await this.call('/api/auth/mfa/verify', {
      challenge: this.mfaChallenge,
      code: code.trim(),
      ...this.knownDevice(),
    });
    if (!res.ok) {
      const err = await this.failure(res, 'auth/invalid-credential');
      throw err.status === 401 ? new AuthError('auth/invalid-mfa-code', err.message, 401) : err;
    }
    this.mfaChallenge = null;
    await this.finishSignIn((await res.json()) as TokenResponse);
  }

  /**
   * App sign-in, step 1: email a 6-digit code to a work email. The API answers the
   * same whether or not the email has an account, so this only fails on errors.
   */
  async startEmailCode(email: string): Promise<void> {
    const res = await this.call('/api/auth/email/start', { email: email.trim() });
    if (!res.ok) throw await this.failure(res, 'auth/internal-error');
  }

  /**
   * App sign-in, step 2: check the emailed code. Finds the tenant from the email; when
   * the email belongs to several companies the caller shows a picker and calls
   * `chooseTenant`.
   */
  async verifyEmailCode(email: string, code: string): Promise<EmailCodeResult> {
    const res = await this.call('/api/auth/email/verify', {
      email: email.trim(),
      code: code.trim(),
    });
    if (!res.ok) {
      const err = await this.failure(res, 'auth/invalid-credential');
      throw err.status === 401 ? new AuthError('auth/invalid-email-code', err.message, 401) : err;
    }
    const body = (await res.json()) as TokenResponse | TenantChoiceResponse;
    if ('chooseTenant' in body && body.chooseTenant) {
      this.tenantTicket = body.ticket;
      return { status: 'choose', tenants: body.tenants };
    }
    await this.finishSignIn(body as TokenResponse);
    return { status: 'signed-in' };
  }

  /** App sign-in, step 3 (only for an email in several tenants): the company picked. */
  async chooseTenant(tenantId: string): Promise<void> {
    if (!this.tenantTicket) throw new AuthError('auth/invalid-credential', 'Sign in again.');
    const res = await this.call('/api/auth/email/choose', {
      ticket: this.tenantTicket,
      tenant: tenantId,
    });
    // A company that isn't theirs (400) leaves the ticket usable for another pick.
    if (res.status !== 400) this.tenantTicket = null;
    if (!res.ok) throw await this.failure(res, 'auth/invalid-credential');
    await this.finishSignIn((await res.json()) as TokenResponse);
  }

  /** Reloads `/api/me` (after enrolling, so guards see the new MFA state). */
  async reloadMe(): Promise<void> {
    await this.loadMe();
  }

  /** Ends every other session of this member; this one continues on a fresh pair. */
  async signOutEverywhere(): Promise<void> {
    const token = await this.getAccessToken();
    if (!token || !this.env.apiBaseUrl) throw new AuthError('auth/invalid-credential');
    const headers: Record<string, string> = {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
      'X-Forge-Client': this.clientKind,
    };
    const tenantId = this.tenant.tenantId();
    if (tenantId) headers['X-Forge-Tenant'] = tenantId;
    const res = await fetch(forgeApiUrl(this.env.apiBaseUrl, '/api/auth/sessions/revoke'), {
      method: 'POST',
      credentials: 'include',
      headers,
      body: JSON.stringify(this.vault ? { client: 'mobile' } : {}),
    });
    if (!res.ok) throw await this.failure(res, 'auth/internal-error');
    await this.persist((await res.json()) as TokenResponse);
  }

  /**
   * Changes this member's password. Every other session ends; this one continues on
   * the fresh pair the API returns (in the body for the app, which can't read cookies).
   * A rejected password throws an AuthError whose message is the API's reason.
   */
  async changePassword(current: string, password: string): Promise<void> {
    const token = await this.getAccessToken();
    if (!token || !this.env.apiBaseUrl) throw new AuthError('auth/invalid-credential');
    const headers: Record<string, string> = {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
      'X-Forge-Client': this.clientKind,
    };
    const tenantId = this.tenant.tenantId();
    if (tenantId) headers['X-Forge-Tenant'] = tenantId;
    const res = await fetch(forgeApiUrl(this.env.apiBaseUrl, '/api/auth/password'), {
      method: 'POST',
      credentials: 'include',
      headers,
      body: JSON.stringify({ current, password, ...(this.vault ? { client: 'mobile' } : {}) }),
    });
    if (res.status === 400) {
      const body = (await res.json().catch(() => ({}))) as Record<string, unknown>;
      const first = Object.values(body).flat()[0];
      throw new AuthError(
        'auth/weak-password',
        typeof first === 'string' ? first : 'auth/weak-password',
        400,
      );
    }
    if (!res.ok) throw await this.failure(res, 'auth/internal-error');
    await this.persist((await res.json()) as TokenResponse);
  }

  private async finishSignIn(body: TokenResponse): Promise<void> {
    await this.persist(body);
    await this.loadMe();
    const me = this.meState();
    if (!me) throw new AuthError('auth/user-disabled', 'Not allowed in', 403);
    // In the app the tenant comes from who signed in, not from a subdomain.
    if (this.env.native) this.tenant.setDeviceTenant(me.tenant?.id ?? me.member.tenantId ?? null);
  }

  /** Self-service sign-up isn't offered; members are invited. */
  async signUp(_email: string, _password: string, _displayName?: string): Promise<void> {
    throw new AuthError('auth/operation-not-allowed', 'Sign-up is not available.');
  }

  /** Emails a reset link. The API answers the same whether or not the account exists. */
  async sendPasswordResetEmail(email: string): Promise<void> {
    const res = await this.call('/api/auth/password-reset', {
      email,
      tenant: this.tenant.tenantId() ?? '',
    });
    if (!res.ok) throw await this.failure(res, 'auth/internal-error');
  }

  /** Sets a password from an emailed reset or invite link. */
  async confirmPasswordReset(token: string, password: string): Promise<void> {
    const res = await this.call('/api/auth/password-reset/confirm', { token, password });
    if (res.ok) return;
    const body = (await res.json().catch(() => ({}))) as Record<string, unknown> | unknown[];
    // Password problems arrive as {"password": [...]}; older APIs sent a bare list.
    const reasons = Array.isArray(body) ? body : body['password'];
    if (res.status === 400 && reasons) {
      throw new AuthError(
        'auth/weak-password',
        ([] as string[]).concat(reasons as string[]).join(' '),
        400,
      );
    }
    if (Array.isArray(body)) throw await this.failure(res, 'auth/internal-error');
    if (res.status === 400 && body['token']) {
      throw new AuthError('auth/invalid-action-code', 'This link is invalid or has expired.', 400);
    }
    throw await this.failure(res, 'auth/internal-error');
  }

  async signOutUser(): Promise<void> {
    try {
      if (this.isBrowser && this.env.apiBaseUrl) {
        const refresh = this.vault ? await this.vault.get() : null;
        await this.call('/api/auth/logout', refresh ? { refresh } : {});
      }
    } catch {
      // Offline: the local session still ends below.
    }
    this.clearSession();
    await this.forgetDevice();
    // Shared-device hygiene: purge this user's local offline data so the next
    // user cannot read it. Best-effort and never throws (FIX-10).
    await this.clearLocalOfflineData();
  }

  /**
   * A current access token for the Forge API, refreshing it if it's about to
   * expire. Null when signed out.
   */
  async getAccessToken(): Promise<string | null> {
    if (this.access && this.access.expiresAt - Date.now() > EXPIRY_MARGIN_MS) {
      return this.access.token;
    }
    if (this.signedOut || !this.isBrowser || !this.env.apiBaseUrl) return null;
    return this.refreshAccess();
  }

  /** Forces a new access token (after the API rejected one). Null when signed out. */
  async renewAccessToken(): Promise<string | null> {
    this.access = null;
    return this.signedOut ? null : this.refreshAccess();
  }

  /** The current role/tenant, after the initial restore; `force` reloads `/api/me`. */
  async refreshClaims(force = false): Promise<CustomClaims | null> {
    await this.restored;
    if (force && this.access) await this.loadMe();
    return this.claims();
  }

  /**
   * Best-effort deletion of all app-owned offline local data on sign-out: the
   * offline IndexedDB databases, the offline Cache Storage bucket, and anything
   * registered under `SIGN_OUT_CLEANUP` (e.g. a feature-owned cache). None of
   * these are uid-scoped, so on a shared device they would leak the prior
   * user's data. Browser-guarded and fully swallowed: this MUST NOT break
   * sign-out if any step fails or is unsupported.
   */
  async clearLocalOfflineData(): Promise<void> {
    if (typeof window === 'undefined') return;

    for (const cleanup of this.cleanups) {
      try {
        await cleanup();
      } catch {
        // Already terminated / unsupported / open elsewhere — ignore.
      }
    }

    if (typeof indexedDB !== 'undefined') {
      await Promise.all(
        OFFLINE_IDB_DATABASES.map(
          (name) =>
            new Promise<void>((resolve) => {
              try {
                const req = indexedDB.deleteDatabase(name);
                // Resolve on every terminal outcome (incl. `blocked`) — never reject.
                req.onsuccess = () => resolve();
                req.onerror = () => resolve();
                req.onblocked = () => resolve();
              } catch {
                resolve();
              }
            }),
        ),
      );
    }

    if (typeof caches !== 'undefined') {
      try {
        await caches.delete(OFFLINE_CACHE_NAME);
      } catch {
        // Cache Storage unsupported / blocked — ignore.
      }
    }
  }

  // --- internals ---------------------------------------------------------------
  private async restore(): Promise<void> {
    if (!this.env.apiBaseUrl) return;
    if (await this.refreshAccess()) await this.loadMe();
  }

  private refreshAccess(): Promise<string | null> {
    // One refresh at a time: concurrent callers share it (the API rotates the
    // cookie on every use, so parallel refreshes would trip reuse detection).
    this.refreshing ??= (async () => {
      try {
        if (this.vault) return await this.refreshFromVault();
        let res = await this.call('/api/auth/refresh', {});
        if (res.status === 409) {
          // Another tab rotated the cookie a moment ago; the browser now holds the
          // replacement, so try once more with it instead of signing out.
          await new Promise((resolve) => setTimeout(resolve, REFRESH_RETRY_MS));
          res = await this.call('/api/auth/refresh', {});
        }
        if (!res.ok) {
          this.clearSession();
          return null;
        }
        return this.store((await res.json()) as TokenResponse);
      } catch {
        return null; // offline: keep whatever session state we have
      } finally {
        this.refreshing = null;
      }
    })();
    return this.refreshing;
  }

  /** App: trade the Keychain's refresh token for a new pair (one app, no tab races). */
  private async refreshFromVault(): Promise<string | null> {
    const refresh = await this.vault!.get();
    if (!refresh) {
      this.clearSession();
      return null;
    }
    const res = await this.call('/api/auth/refresh', { refresh });
    if (res.status === 401) {
      // Revoked, expired or the account was disabled: forget it for good.
      this.clearSession();
      await this.forgetDevice();
      return null;
    }
    if (!res.ok) return null; // server trouble: keep the saved token for next time
    return this.persist((await res.json()) as TokenResponse);
  }

  /** Stores a token pair; in the app the refresh token goes to the Keychain. */
  private async persist(body: TokenResponse): Promise<string> {
    if (this.vault && body.refresh) await this.vault.set(body.refresh);
    if (this.vault && body.device) this.deviceStorage()?.setItem(KNOWN_DEVICE_KEY, body.device);
    return this.store(body);
  }

  /** App: the known-device token for a sign-in body (browsers send the cookie). */
  private knownDevice(): { device?: string } {
    if (!this.vault) return {};
    const device = this.deviceStorage()?.getItem(KNOWN_DEVICE_KEY);
    return device ? { device } : {};
  }

  private deviceStorage(): Storage | null {
    try {
      return typeof localStorage === 'undefined' ? null : localStorage;
    } catch {
      return null; // storage blocked: sign-in still works, without the device's history
    }
  }

  /** App: drop the saved refresh token and the remembered tenant. */
  private async forgetDevice(): Promise<void> {
    if (!this.vault) return;
    try {
      await this.vault.clear();
    } catch {
      // Keychain unavailable: the server already ended the session.
    }
    this.tenant.setDeviceTenant(null);
  }

  private async loadMe(): Promise<void> {
    const token = this.access?.token;
    if (!token || !this.env.apiBaseUrl) return;
    const headers: Record<string, string> = { Authorization: `Bearer ${token}` };
    const tenantId = this.tenant.tenantId();
    if (tenantId) headers['X-Forge-Tenant'] = tenantId;
    try {
      const res = await fetch(forgeApiUrl(this.env.apiBaseUrl, '/api/me'), { headers });
      this.meStatusState.set(res.status);
      this.meState.set(res.ok ? ((await res.json()) as ForgeMe) : null);
    } catch {
      this.meStatusState.set(0); // network error: API unavailable
    }
  }

  private store(body: TokenResponse): string {
    this.access = { token: body.access, expiresAt: Date.now() + body.expiresIn * 1000 };
    this.signedOut = false;
    return body.access;
  }

  private clearSession(): void {
    this.access = null;
    this.mfaChallenge = null;
    this.tenantTicket = null;
    this.signedOut = true;
    this.meState.set(null);
    this.meStatusState.set(null);
  }

  /** POST JSON to an auth endpoint, sending and receiving the refresh cookie. */
  private async call(path: string, body: object): Promise<Response> {
    if (!this.env.apiBaseUrl) throw new AuthError('auth/unavailable', 'No API configured.');
    try {
      return await fetch(forgeApiUrl(this.env.apiBaseUrl, path), {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json', 'X-Forge-Client': this.clientKind },
        body: JSON.stringify(this.vault ? { client: 'mobile', ...body } : body),
      });
    } catch {
      throw new AuthError('auth/network-request-failed', 'Network error.');
    }
  }

  private async failure(res: Response, fallback: string): Promise<AuthError> {
    if (res.status === 429)
      return new AuthError('auth/too-many-requests', 'Too many attempts.', 429);
    const body = (await res.json().catch(() => ({}))) as { detail?: string };
    const code = res.status === 401 ? 'auth/invalid-credential' : fallback;
    return new AuthError(code, body.detail ?? code, res.status);
  }
}
