import { InjectionToken } from '@angular/core';

/** Build-time settings for the public storefront. */
export interface StorefrontEnvironment {
  production: boolean;
  /** Platform apex used to build absolute canonical URLs, e.g. "soteriaforge.com". */
  rootDomain: string;
  /** Shown on the "Talk to us" page for people who'd rather email. */
  contactEmail: string;
  /** Forge API origin, no trailing slash. The "Talk to us" form posts leads here. */
  apiBaseUrl: string;
  /** Public Sentry DSN for page errors; unset keeps errors in the console. */
  sentryDsn?: string;
  /** Environment name sent with error reports, e.g. "production". */
  name?: string;
}

export const STOREFRONT_ENV = new InjectionToken<StorefrontEnvironment>('STOREFRONT_ENV');
