import type { AssuranceEnvironment } from '@assurance/auth';

/**
 * The iPhone / iPad app (Capacitor, `nx run learner:build:native`). The app is served
 * from capacitor://localhost, so there is no tenant subdomain: the tenant comes from
 * who signs in (work email + emailed code) and is remembered on the device.
 */
export const environment: AssuranceEnvironment = {
  production: true,
  apiBaseUrl: 'https://api.soteriaforge.com',
  rootDomain: 'soteriaforge.com',
  name: 'ios',
  native: true,
};
