import { type ApplicationConfig, provideZoneChangeDetection } from '@angular/core';
import { provideRouter, withComponentInputBinding } from '@angular/router';
import { provideAnimationsAsync } from '@angular/platform-browser/animations/async';
import { providePrimeNG } from 'primeng/config';
import { definePreset } from '@primeng/themes';
import Aura from '@primeng/themes/aura';
import {
  ASSURANCE_ENV,
  forgeApiInterceptor,
  provideForgeApi,
  provideIdleSignOut,
} from '@assurance/auth';
import {
  FORGE_PRIMENG_OPTIONS,
  FORGE_PRIMENG_TOKENS,
  provideForgeTransloco,
  provideForgeErrorLog,
  provideObservability,
  sentryTelemetrySink,
} from '@assurance/ui';
import { provideHttpClient, withFetch, withInterceptors } from '@angular/common/http';
import { environment } from '../environments/environment';
import { appRoutes } from './app.routes';

export const appConfig: ApplicationConfig = {
  providers: [
    provideZoneChangeDetection({ eventCoalescing: true }),
    provideRouter(appRoutes, withComponentInputBinding()),
    // Errors go to Sentry when the build sets FORGE_SENTRY_DSN; otherwise the console.
    provideObservability(
      sentryTelemetrySink(
        environment.sentryDsn
          ? { dsn: environment.sentryDsn, environment: environment.name, app: 'superadmin' }
          : null,
      ),
    ),
    // Crashes also go to Forge's own per-tenant error log (apps/errorlog).
    provideForgeErrorLog('superadmin', environment.apiBaseUrl),
    // Forge API (Django): the interceptor adds the access token + tenant.
    provideHttpClient(withFetch(), withInterceptors([forgeApiInterceptor])),
    provideForgeApi(),
    // Admin consoles end idle sessions after 30 minutes (SOC 2 CC6.1).
    provideIdleSignOut(30),
    provideForgeTransloco(),
    provideAnimationsAsync(),
    // Soteria Forge: PrimeNG widgets read the --sf-* kit tokens (libs/ui/src/styles/forge).
    providePrimeNG({
      theme: { preset: definePreset(Aura, FORGE_PRIMENG_TOKENS), options: FORGE_PRIMENG_OPTIONS },
    }),
    { provide: ASSURANCE_ENV, useValue: environment },
  ],
};
