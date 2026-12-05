import { type EnvironmentProviders, makeEnvironmentProviders } from '@angular/core';
import { Capacitor } from '@capacitor/core';
import { SecureStoragePlugin } from 'capacitor-secure-storage-plugin';
import { NATIVE_TOKEN_VAULT, type TokenVault } from '@assurance/auth';

const REFRESH_KEY = 'forge.refresh';

/**
 * The refresh token in the iOS Keychain (Android Keystore later). Only this app can
 * read it, and it survives app updates but not a device wipe.
 */
export const keychainTokenVault: TokenVault = {
  async get() {
    try {
      const { value } = await SecureStoragePlugin.get({ key: REFRESH_KEY });
      return value || null;
    } catch {
      return null; // nothing stored yet
    }
  },
  async set(refresh: string) {
    await SecureStoragePlugin.set({ key: REFRESH_KEY, value: refresh });
  },
  async clear() {
    try {
      await SecureStoragePlugin.remove({ key: REFRESH_KEY });
    } catch {
      // Already gone.
    }
  },
};

/**
 * In-memory stand-in when the native build runs in a desktop browser (`nx serve
 * learner -c native`), so the sign-in flow can be tried without a phone. A reload
 * signs out, which is fine for development.
 */
export function memoryTokenVault(): TokenVault {
  let token: string | null = null;
  return {
    get: async () => token,
    set: async (refresh) => {
      token = refresh;
    },
    clear: async () => {
      token = null;
    },
  };
}

/** Providers for the iPhone / iPad build (see `environment.native.ts`). */
export function provideNativeApp(): EnvironmentProviders {
  return makeEnvironmentProviders([
    {
      provide: NATIVE_TOKEN_VAULT,
      useFactory: () => (Capacitor.isNativePlatform() ? keychainTokenVault : memoryTokenVault()),
    },
  ]);
}
