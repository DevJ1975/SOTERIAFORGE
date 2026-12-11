import { IndexedDbStore, isIndexedDbAvailable } from '@assurance/shared';

/**
 * Where downloaded course files (videos, pictures, narration) live on the device.
 *
 * Cache Storage first: it writes large files straight to disk and works in Safari, the
 * home-screen web app and the iPhone / iPad app. Where it is missing (some embedded web
 * views), the files go to IndexedDB as blobs instead. Either way the player gets an
 * object URL (`blob:`), so no service worker is needed: the iPhone / iPad app can't run
 * one from `capacitor://localhost`.
 */
export interface MediaStore {
  put(key: string, blob: Blob): Promise<void>;
  get(key: string): Promise<Blob | null>;
  delete(key: string): Promise<void>;
}

/** Cache Storage bucket for course files. Not deleted on sign-out: see OfflineCourses. */
export const MEDIA_CACHE_NAME = 'forge-course-media-v1';
const MEDIA_DB = 'forge.offline-media-blobs';

/** A request URL for a file in the cache. Never fetched: `.invalid` can't resolve. */
export function mediaKey(tenantId: string, assetId: string): string {
  return `https://forge-offline.invalid/media/${encodeURIComponent(tenantId)}/${encodeURIComponent(assetId)}`;
}

class CacheMediaStore implements MediaStore {
  private cache(): Promise<Cache> {
    return caches.open(MEDIA_CACHE_NAME);
  }

  async put(key: string, blob: Blob): Promise<void> {
    const headers = new Headers({ 'Content-Length': String(blob.size) });
    if (blob.type) headers.set('Content-Type', blob.type);
    await (await this.cache()).put(key, new Response(blob, { headers }));
  }

  async get(key: string): Promise<Blob | null> {
    const hit = await (await this.cache()).match(key);
    if (!hit) return null;
    const blob = await hit.blob();
    // Some engines drop the type from a cached body; the player needs it for video.
    const type = hit.headers.get('Content-Type') ?? '';
    return type && blob.type !== type ? new Blob([blob], { type }) : blob;
  }

  async delete(key: string): Promise<void> {
    await (await this.cache()).delete(key);
  }
}

class IdbMediaStore implements MediaStore {
  private readonly store = new IndexedDbStore<Blob>(MEDIA_DB, 'files');

  put(key: string, blob: Blob): Promise<void> {
    return this.store.put(key, blob);
  }

  async get(key: string): Promise<Blob | null> {
    return (await this.store.get(key)) ?? null;
  }

  delete(key: string): Promise<void> {
    return this.store.delete(key);
  }
}

/** Nothing can be kept (server-side rendering or a locked-down browser). */
class NoMediaStore implements MediaStore {
  async put(): Promise<void> {
    throw new Error('This device cannot keep files for offline use.');
  }
  async get(): Promise<Blob | null> {
    return null;
  }
  async delete(): Promise<void> {
    // Nothing kept.
  }
}

/** The best store this browser offers. */
export async function openMediaStore(): Promise<MediaStore> {
  try {
    if (typeof caches !== 'undefined') {
      await caches.open(MEDIA_CACHE_NAME);
      return new CacheMediaStore();
    }
  } catch {
    // Cache Storage present but refused (private mode, embedded view): try IndexedDB.
  }
  return isIndexedDbAvailable() ? new IdbMediaStore() : new NoMediaStore();
}
