import {
  type ApplicationConfig,
  Injector,
  inject,
  isDevMode,
  provideZoneChangeDetection,
} from '@angular/core';
import { provideRouter, withComponentInputBinding } from '@angular/router';
import { provideAnimationsAsync } from '@angular/platform-browser/animations/async';
import { provideServiceWorker } from '@angular/service-worker';
import { providePrimeNG } from 'primeng/config';
import { definePreset } from '@primeng/themes';
import Aura from '@primeng/themes/aura';
import {
  ASSURANCE_ENV,
  SIGN_OUT_CLEANUP,
  forgeApiInterceptor,
  provideForgeApi,
} from '@assurance/auth';
import { AUTH_BRAND_LOGO } from '@assurance/auth-ui';
import {
  FORGE_PRIMENG_OPTIONS,
  FORGE_PRIMENG_TOKENS,
  provideForgeErrorLog,
  provideObservability,
  sentryTelemetrySink,
} from '@assurance/ui';
import { provideForgeTransloco } from '@assurance/ui';
import { provideHttpClient, withFetch, withInterceptors } from '@angular/common/http';
import { provideTenantTheme } from '@assurance/tenant';
import { environment } from '../environments/environment';
import { appRoutes } from './app.routes';
import { provideNativeApp } from './native/native-app';
import { OfflineSnapshots, offlineApiInterceptor } from './offline/offline-api.interceptor';
import { OfflineCourses } from './offline/offline-courses.service';

export const appConfig: ApplicationConfig = {
  providers: [
    provideZoneChangeDetection({ eventCoalescing: true }),
    provideRouter(appRoutes, withComponentInputBinding()),
    // Errors go to Sentry when the build sets FORGE_SENTRY_DSN; otherwise the console.
    provideObservability(
      sentryTelemetrySink(
        environment.sentryDsn
          ? { dsn: environment.sentryDsn, environment: environment.name, app: 'learner' }
          : null,
      ),
    ),
    // Crashes also go to Forge's own per-tenant error log (apps/errorlog).
    provideForgeErrorLog('learner', environment.apiBaseUrl),
    // Forge API (Django): the interceptor adds the access token + tenant. The offline one
    // goes first: saved course files and pages answer when the API can't be reached.
    provideHttpClient(withFetch(), withInterceptors([offlineApiInterceptor, forgeApiInterceptor])),
    // Sign-out on a shared device: drop this learner's saved pages (course files stay).
    {
      provide: SIGN_OUT_CLEANUP,
      useFactory: () => {
        const injector = inject(Injector);
        return [
          async () => {
            injector.get(OfflineCourses).forgetUser();
            await injector.get(OfflineSnapshots).clear();
          },
        ];
      },
    },
    provideForgeApi(),
    provideForgeTransloco(),
    provideAnimationsAsync(),
    // Soteria Forge: PrimeNG widgets read the --sf-* kit tokens (libs/ui/src/styles/forge).
    providePrimeNG({
      theme: { preset: definePreset(Aura, FORGE_PRIMENG_TOKENS), options: FORGE_PRIMENG_OPTIONS },
    }),
    { provide: ASSURANCE_ENV, useValue: environment },
    // Forge lockup (kit file, used as-is) above the sign-in card.
    {
      provide: AUTH_BRAND_LOGO,
      useValue: {
        src: 'assets/forge/logo/forge-lockup-horizontal-on-light.svg',
        alt: 'Soteria Forge',
      },
    },
    // The iPhone / iPad app ships its files inside the app; a service worker can't run
    // from capacitor://localhost, so only the web build registers one.
    provideServiceWorker('ngsw-worker.js', {
      enabled: !isDevMode() && !environment.native,
      registrationStrategy: 'registerWhenStable:30000',
    }),
    provideTenantTheme(),
    environment.native ? provideNativeApp() : [],
  ],
};
