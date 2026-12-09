import { InjectionToken } from '@angular/core';

/**
 * Where the iPhone / iPad app keeps the refresh token: the iOS Keychain, through a
 * Capacitor plugin the app provides (apps/learner/src/app/native). A web view can't
 * use the API's HttpOnly cookie across origins, so in the app the API returns the
 * refresh token in the body (`client: "mobile"`) and `AuthService` hands it here.
 *
 * Not provided in the browser builds, which keep using the cookie.
 */
export interface TokenVault {
  get(): Promise<string | null>;
  set(refresh: string): Promise<void>;
  clear(): Promise<void>;
}

export const NATIVE_TOKEN_VAULT = new InjectionToken<TokenVault>('NATIVE_TOKEN_VAULT');

/** Device storage key for the tenant the app is signed in to (not a secret). */
export const DEVICE_TENANT_KEY = 'forge.deviceTenant';

/**
 * Device storage key for the API's known-device token (not a credential: it only says
 * which members signed in on this phone or iPad before). Browsers keep it in an
 * HttpOnly cookie; the app sends it in the body. It outlives sign-out on purpose, so a
 * stranger's wrong PINs can't lock the crew out of their own shared iPad.
 */
export const KNOWN_DEVICE_KEY = 'forge.knownDevice';

/** A company to pick when one work email belongs to members of several tenants. */
export interface TenantChoice {
  id: string;
  name: string;
  branding: Record<string, unknown>;
}
