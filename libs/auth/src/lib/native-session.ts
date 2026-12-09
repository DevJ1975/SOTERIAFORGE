import { InjectionToken } from '@angular/core';

/**
 * Where a web-view app shell keeps the refresh token (for example a Keychain plugin).
 * None ships today: the Capacitor shell was retired for the native Swift apps in
 * apple/, which keep their own tokens. Kept for any future embedded build. A web view can't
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

/** A company to pick when one work email belongs to members of several tenants. */
export interface TenantChoice {
  id: string;
  name: string;
  branding: Record<string, unknown>;
}
