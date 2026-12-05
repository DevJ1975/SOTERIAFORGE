import type { CapacitorConfig } from '@capacitor/cli';

/**
 * Soteria Forge for iPhone and iPad: the learner app (`nx run learner:build:native`)
 * packaged with Capacitor. Build and open in Xcode:
 *
 *   npx nx run learner:cap-sync     # native build + copy into ios/
 *   cd apps/learner && npx cap open ios
 *
 * See docs/mobile-app.md.
 */
const config: CapacitorConfig = {
  appId: 'com.soteriaforge.learner',
  appName: 'Soteria Forge',
  webDir: '../../dist/apps/learner-native/browser',
  ios: {
    // Lessons scroll inside the app's own layout; no rubber-band bounce on the page.
    scrollEnabled: true,
    contentInset: 'never',
    limitsNavigationsToAppBoundDomains: false,
  },
};

export default config;
