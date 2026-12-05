import { type EnvironmentProviders, makeEnvironmentProviders } from '@angular/core';
import { Capacitor } from '@capacitor/core';
import { SecureStoragePlugin } from 'capacitor-secure-storage-plugin';
import { NATIVE_TOKEN_VAULT, type TokenVault } from '@assurance/auth';
import { SYNC_KEY_STORE, type SyncKeyStore, WebSyncKeyStore, keyFrom } from '../sync/forge-sync';

const REFRESH_KEY = 'forge.refresh';
const SYNC_KEY = 'forge.syncKey';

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

/** The offline queue's sealing key, kept in the Keychain next to the refresh token. */
export function keychainSyncKeyStore(): SyncKeyStore {
  let cached: Promise<Uint8Array> | null = null;
  return {
    key: () =>
      (cached ??= keyFrom(
        async () => {
          try {
            return (await SecureStoragePlugin.get({ key: SYNC_KEY })).value || null;
          } catch {
            return null; // first run
          }
        },
        async (value) => {
          await SecureStoragePlugin.set({ key: SYNC_KEY, value });
        },
      )),
  };
}

/** Providers for the iPhone / iPad build (see `environment.native.ts`). */
export function provideNativeApp(): EnvironmentProviders {
  return makeEnvironmentProviders([
    {
      provide: NATIVE_TOKEN_VAULT,
      useFactory: () => (Capacitor.isNativePlatform() ? keychainTokenVault : memoryTokenVault()),
    },
    {
      provide: SYNC_KEY_STORE,
      useFactory: () =>
        Capacitor.isNativePlatform() ? keychainSyncKeyStore() : new WebSyncKeyStore(),
    },
  ]);
}
