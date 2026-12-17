// Theme tokens and utilities
export * from './lib/theme.tokens';

// Theme service
export * from './lib/theme.service';

// Observability (ErrorHandler + pluggable telemetry sink)
export * from './lib/observability';
export * from './lib/error-log-reporter';
export * from './lib/sentry-sink';

// i18n (Transloco)
export * from './lib/i18n';

// Connectivity (online/offline signal — MO-04)
export * from './lib/connectivity.service';

// Soteria Forge design kit (tokens/CSS in libs/ui/src/styles/forge, assets in libs/ui/src/assets/forge)
export * from './lib/forge/sf-icon.component';
export * from './lib/forge/sf-app-shell.component';
export * from './lib/forge/sf-avatar-fx.service';
export * from './lib/forge/sf-progress-ring.component';
export * from './lib/forge/sf-badge.component';
export * from './lib/forge/sf-course-changelog.component';
export * from './lib/forge/sf-streak-strip.component';
export * from './lib/forge/forge-preset';
export * from './lib/forge/sf-intro-splash.component';
export * from './lib/forge/sf-first-run-tour.component';
export * from './lib/forge/sf-section-nav.component';

// Components
export * from './lib/components/assurance-button/assurance-button.component';
export * from './lib/components/assurance-card/assurance-card.component';
export * from './lib/components/page-shell/page-shell.component';
export * from './lib/components/language-switcher/language-switcher.component';
export * from './lib/components/offline-banner/offline-banner.component';
export * from './lib/components/bottom-nav/bottom-nav.component';
