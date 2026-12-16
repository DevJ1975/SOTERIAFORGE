import { DOCUMENT, isPlatformBrowser } from '@angular/common';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, PLATFORM_ID, computed, effect, inject, signal } from '@angular/core';
import { ASSURANCE_ENV, AuthService, forgeApiUrl } from '@assurance/auth';
import { LearningApi } from '@assurance/lms-core';
import { IndexedDbStore } from '@assurance/shared';
import { firstValueFrom } from 'rxjs';
import { FORGE_SYNC_RULES, type ForgeSyncRules, SYNC_KEY_STORE } from './forge-sync';

/** What the learner did offline. Payload shapes are checked by rust/forge-sync. */
export type SyncKind = 'completion' | 'progress' | 'bookmark';

export interface SyncItem {
  /** A fresh UUID: the server's idempotency key for this item. */
  id: string;
  kind: SyncKind;
  lessonId: string;
  /** When it happened on the device, in ms since the epoch. */
  recordedAt: number;
  payload: Record<string, unknown> | null;
}

export type SyncResult =
  | { id: string; status: 'accept'; flags?: string[] }
  | { id: string; status: 'duplicate' }
  | { id: string; status: 'reject'; code: string; message: string };

/** Its own database, per the one-database-per-feature rule in `IndexedDbStore`. */
export const SYNC_QUEUE_DB = 'assurance.sync-queue';
const STORE = 'items';
/** Same as `MAX_BATCH` in rust/forge-sync. */
const MAX_BATCH = 200;

/** A queued item as the app sees it after opening its envelope. */
interface Held {
  key: string;
  item: SyncItem;
}

/**
 * The device's offline queue: completions, progress and bookmarks recorded without a
 * connection, sent to `POST /api/sync/batch` when one is back.
 *
 * - Each item is sealed (AES-256-GCM, the learner's uid bound in) before it touches
 *   IndexedDB, with a key from the Keychain on iPhone / iPad.
 * - The rules (shrinking the queue, retry spacing, the envelope format) are the Rust
 *   crate `forge-sync` compiled to WebAssembly; the server checks items with the same
 *   crate, so both sides agree.
 * - Every item carries a UUID, so a resend after a dropped response is a no-op.
 * - Only the signed-in learner's items are opened and sent; another learner's sealed
 *   items on a shared device can't be read with their uid.
 *
 * Until the API has the `forge_sync` wheel, the endpoint answers 503. Completions then
 * go through the plain `POST /lessons/{id}/complete` (idempotent, so a later resend is a
 * no-op); progress and bookmarks stay queued until the release.
 */
@Injectable({ providedIn: 'root' })
export class SyncQueue {
  private readonly http = inject(HttpClient);
  private readonly learning = inject(LearningApi);
  private readonly auth = inject(AuthService);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;
  private readonly loadRules = inject(FORGE_SYNC_RULES);
  private readonly keys = inject(SYNC_KEY_STORE);
  private readonly db = new IndexedDbStore<string>(SYNC_QUEUE_DB, STORE);
  private readonly isBrowser = isPlatformBrowser(inject(PLATFORM_ID));

  /** Sealed envelopes by key, mirrored in memory for when IndexedDB is missing. */
  private readonly sealed = new Map<string, string>();
  private readonly held = signal<Held[]>([]);
  private readonly loaded: Promise<void>;
  private flushing: Promise<void> | null = null;
  private attempt = 0;
  private retryTimer: ReturnType<typeof setTimeout> | null = null;

  private readonly uid = computed(() => this.auth.principal()?.uid ?? '');

  /** The signed-in learner's queued items (opened). */
  readonly pending = computed(() => this.held().map((h) => h.item));
  readonly pendingCount = computed(() => this.held().length);

  constructor() {
    this.loaded = this.load();
    if (!this.isBrowser) return;
    inject(DOCUMENT).defaultView?.addEventListener('online', () => void this.flush());
    effect(() => {
      const uid = this.uid();
      void this.reopen(uid).then(() => (uid ? this.flush() : undefined));
    });
  }

  /** Records one item for the signed-in learner. Resolves to the item, or null when signed out. */
  async enqueue(
    kind: SyncKind,
    lessonId: string,
    payload: SyncItem['payload'] = null,
  ): Promise<SyncItem | null> {
    const uid = this.uid();
    if (!uid) return null;
    const item: SyncItem = {
      id: crypto.randomUUID(),
      kind,
      lessonId,
      recordedAt: Date.now(),
      payload,
    };
    const [rules, key] = await Promise.all([this.loadRules(), this.keys.key()]);
    const nonce = crypto.getRandomValues(new Uint8Array(12));
    const envelope = rules.seal(key, nonce, uid, JSON.stringify(item));
    const storeKey = `${uid}:${item.id}`;
    this.sealed.set(storeKey, envelope);
    if (this.uid() === uid) {
      this.held.update((all) => [
        ...all.filter((h) => h.key !== storeKey),
        { key: storeKey, item },
      ]);
    }
    try {
      await this.db.put(storeKey, envelope);
    } catch {
      // Quota or a locked-down browser: it stays queued in memory for this session.
    }
    return item;
  }

  /** Sends the learner's queue. Overlapping calls share one pass. */
  flush(): Promise<void> {
    this.flushing ??= this.send().finally(() => (this.flushing = null));
    return this.flushing;
  }

  private async send(): Promise<void> {
    await this.loaded;
    const uid = this.uid();
    if (!uid || !this.held().length) return;
    const rules = await this.loadRules();
    await this.shrink(rules);

    while (this.uid() === uid && this.held().length) {
      const batch = this.held().slice(0, MAX_BATCH);
      let results: SyncResult[];
      try {
        results = await this.post(batch.map((h) => h.item));
      } catch (e) {
        if (e instanceof HttpErrorResponse && e.status >= 400 && e.status < 500) {
          // The whole batch was refused (signed out, malformed): retrying won't help
          // until something changes, so wait for the next sign-in or online event.
          return;
        }
        if (e instanceof HttpErrorResponse && e.status === 503) {
          // No forge_sync on the server yet: completions can still get through.
          await this.completeOneByOne(uid, batch);
        }
        if (this.held().length) this.scheduleRetry(rules);
        return;
      }
      this.attempt = 0;
      const answered = new Set(results.map((r) => r.id));
      await this.drop(batch.filter((h) => answered.has(h.item.id)).map((h) => h.key));
      if (!batch.some((h) => answered.has(h.item.id))) return; // no progress: avoid a loop
    }
  }

  /**
   * The pre-`forge_sync` path for completions: "Mark as complete" one lesson at a time.
   * Sent or refused for good (4xx) drops the item; offline stops; 5xx keeps it.
   */
  private async completeOneByOne(uid: string, batch: Held[]): Promise<void> {
    for (const held of batch) {
      if (held.item.kind !== 'completion') continue;
      if (this.uid() !== uid) return;
      try {
        const score = held.item.payload?.['score'];
        await this.learning.complete(
          held.item.lessonId,
          typeof score === 'number' ? score : undefined,
        );
      } catch (e) {
        if (!(e instanceof HttpErrorResponse)) continue;
        if (e.status === 0) return;
        if (e.status >= 500) continue;
      }
      await this.drop([held.key]);
    }
  }

  private post(items: SyncItem[]): Promise<SyncResult[]> {
    if (!this.base) return Promise.reject(new HttpErrorResponse({ status: 0 }));
    return firstValueFrom(
      this.http.post<{ protocol: number; results: SyncResult[] }>(
        forgeApiUrl(this.base, '/api/sync/batch'),
        { items },
      ),
    ).then((r) => r.results);
  }

  /** Offline, 5xx or 503 (wheel missing): try again later, further apart each time. */
  private scheduleRetry(rules: ForgeSyncRules): void {
    if (!this.isBrowser || this.retryTimer) return;
    this.attempt += 1;
    this.retryTimer = setTimeout(() => {
      this.retryTimer = null;
      void this.flush();
    }, rules.retryDelayMs(this.attempt));
  }

  /** Keeps one completion, the furthest progress and the latest bookmark per lesson. */
  private async shrink(rules: ForgeSyncRules): Promise<void> {
    const held = this.held();
    const kept = new Set(
      (JSON.parse(rules.compact(JSON.stringify(held.map((h) => h.item)))) as SyncItem[]).map(
        (i) => i.id,
      ),
    );
    await this.drop(held.filter((h) => !kept.has(h.item.id)).map((h) => h.key));
  }

  private async drop(keys: string[]): Promise<void> {
    if (!keys.length) return;
    const gone = new Set(keys);
    this.held.update((all) => all.filter((h) => !gone.has(h.key)));
    for (const key of keys) {
      this.sealed.delete(key);
      try {
        await this.db.delete(key);
      } catch {
        // Worst case it is sent again later, which the server answers as a duplicate.
      }
    }
  }

  /** Opens the signed-in learner's envelopes; anyone else's stay sealed. */
  private async reopen(uid: string): Promise<void> {
    await this.loaded;
    if (!uid) {
      this.held.set([]);
      return;
    }
    const mine = [...this.sealed].filter(([key]) => key.startsWith(`${uid}:`));
    if (!mine.length) {
      this.held.set([]);
      return;
    }
    const [rules, key] = await Promise.all([this.loadRules(), this.keys.key()]);
    const opened: Held[] = [];
    const unreadable: string[] = [];
    for (const [storeKey, envelope] of mine) {
      try {
        opened.push({
          key: storeKey,
          item: JSON.parse(rules.open(key, uid, envelope)) as SyncItem,
        });
      } catch {
        unreadable.push(storeKey); // sealed with a key this device no longer has
      }
    }
    if (this.uid() !== uid) return;
    opened.sort((a, b) => a.item.recordedAt - b.item.recordedAt);
    this.held.set(opened);
    await this.drop(unreadable);
  }

  private async load(): Promise<void> {
    try {
      for (const [key, envelope] of await this.db.entries()) {
        if (!this.sealed.has(key)) this.sealed.set(key, envelope);
      }
    } catch {
      // Unreadable store: start empty rather than block the app.
    }
  }
}
