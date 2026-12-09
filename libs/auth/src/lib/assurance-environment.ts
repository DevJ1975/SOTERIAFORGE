import { InjectionToken } from '@angular/core';

/** Platform settings injected per app/environment. */
export interface AssuranceEnvironment {
  production: boolean;
  /** Platform apex used for subdomain tenant resolution, e.g. "soteriaforge.com". */
  rootDomain: string;
  /** Forge API (Django on Railway), e.g. "https://api.soteriaforge.com". */
  apiBaseUrl: string;
  /** Map of host -> tenantId for custom domains (Phase 1+). */
  customDomains?: Record<string, string>;
  /** Public Sentry DSN for browser errors; unset keeps errors in the console. */
  sentryDsn?: string;
  /** Deployment name reported with errors, e.g. "staging" or "production". */
  name?: string;
  /**
   * True in a web-view app build (none ships now; see native-session.ts). There is no tenant subdomain
   * there: the tenant comes from the signed-in member and is kept on the device
   * (`TenantService.setDeviceTenant`), and the refresh token lives in the Keychain
   * (`NATIVE_TOKEN_VAULT`) instead of a cookie.
   */
  native?: boolean;
}

export const ASSURANCE_ENV = new InjectionToken<AssuranceEnvironment>('ASSURANCE_ENV');
