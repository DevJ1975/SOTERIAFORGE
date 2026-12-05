import { Injectable, InjectionToken } from '@angular/core';
import init, * as wasm from './wasm/forge_sync_wasm.js';

/**
 * The offline sync rules (rust/forge-sync), compiled to WebAssembly. The server runs the
 * same crate (`forge_sync`) in `POST /api/sync/batch`, so the app and the API agree on
 * what a valid item is, how the queue shrinks and how records combine.
 *
 * Regenerate after a change to the crate: `scripts/build-forge-sync-wasm.sh`.
 */
export interface ForgeSyncRules {
  compact(items: string): string;
  seal(key: Uint8Array, nonce: Uint8Array, uid: string, plaintext: string): string;
  open(key: Uint8Array, uid: string, envelope: string): string;
  retryDelayMs(attempt: number): number;
  protocolVersion(): number;
}

/** Where the learner build serves the .wasm file (apps/learner/public/assets). */
export const FORGE_SYNC_WASM_URL = 'assets/forge-sync/forge_sync_wasm_bg.wasm';

/** Loads the rules once; tests provide their own (see sync-queue.service.spec.ts). */
export const FORGE_SYNC_RULES = new InjectionToken<() => Promise<ForgeSyncRules>>(
  'FORGE_SYNC_RULES',
  {
    providedIn: 'root',
    factory: () => {
      let loading: Promise<ForgeSyncRules> | null = null;
      return () => (loading ??= init({ module_or_path: FORGE_SYNC_WASM_URL }).then(() => wasm));
    },
  },
);

/**
 * The 32-byte key that seals queued items on this device. In the iPhone / iPad app it
 * lives in the Keychain (`provideNativeApp`); in a browser in local storage.
 */
export interface SyncKeyStore {
  key(): Promise<Uint8Array>;
}

const WEB_KEY = 'forge.syncKey';

function toBase64(bytes: Uint8Array): string {
  return btoa(String.fromCharCode(...bytes));
}

function fromBase64(text: string): Uint8Array {
  return Uint8Array.from(atob(text), (c) => c.charCodeAt(0));
}

/** Reads a key saved as base64 by `save`, or makes and saves a new one. */
export async function keyFrom(
  load: () => Promise<string | null>,
  save: (value: string) => Promise<void>,
): Promise<Uint8Array> {
  const saved = await load();
  if (saved) {
    const bytes = fromBase64(saved);
    if (bytes.length === 32) return bytes;
  }
  const fresh = crypto.getRandomValues(new Uint8Array(32));
  await save(toBase64(fresh));
  return fresh;
}

@Injectable({ providedIn: 'root' })
export class WebSyncKeyStore implements SyncKeyStore {
  private cached: Promise<Uint8Array> | null = null;

  key(): Promise<Uint8Array> {
    return (this.cached ??= keyFrom(
      async () => localStorage.getItem(WEB_KEY),
      async (value) => localStorage.setItem(WEB_KEY, value),
    ));
  }
}

export const SYNC_KEY_STORE = new InjectionToken<SyncKeyStore>('SYNC_KEY_STORE', {
  providedIn: 'root',
  factory: () => new WebSyncKeyStore(),
});
