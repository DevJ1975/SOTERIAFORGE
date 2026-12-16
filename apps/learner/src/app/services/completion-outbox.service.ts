import { DOCUMENT, isPlatformBrowser } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { Injectable, PLATFORM_ID, computed, effect, inject, signal } from '@angular/core';
import { AuthService } from '@assurance/auth';
import { type ApiCompletion, LearningApi } from '@assurance/lms-core';
import { IndexedDbStore } from '@assurance/shared';
import { SyncQueue } from '../sync/sync-queue.service';

/** A "Mark as complete" that could not reach the API, kept until it can. */
export interface QueuedCompletion {
  lessonId: string;
  /** The learner who pressed the button; only their session ever sends it. */
  uid: string;
  queuedAt: string;
}

/** Its own database, per the one-database-per-feature rule in `IndexedDbStore`. */
const DB_NAME = 'assurance.completion-outbox';
const STORE_NAME = 'completions';

const keyOf = (uid: string, lessonId: string) => `${uid}:${lessonId}`;

/** No HTTP response at all: the device is offline or the API is unreachable. */
function unreachable(e: unknown): boolean {
  return e instanceof HttpErrorResponse && e.status === 0;
}

/** The server gave a definite answer (403, 404, 409...): resending won't change it. */
function rejected(e: unknown): boolean {
  return e instanceof HttpErrorResponse && e.status >= 400 && e.status < 500;
}

/**
 * "Mark as complete" (`POST /lessons/{id}/complete`) that survives being offline.
 *
 * When the API can't be reached, the completion goes into the device's offline sync
 * queue (`SyncQueue`, rust/forge-sync: sealed at rest, sent in batches to
 * `/api/sync/batch`, which also falls back to this endpoint while the server lacks the
 * `forge_sync` wheel). If that queue can't take it (WebAssembly or WebCrypto blocked),
 * it is kept in this service's own IndexedDB outbox instead, as before; entries left
 * there by older builds are still sent from here. Completing a lesson is idempotent on
 * the server, so a resend can never award XP twice.
 *
 * Each entry carries the learner's uid and is only sent from that learner's session:
 * on a shared device another learner's sign-in never completes lessons for them.
 *
 * Quiz submissions are not queued: the server grades them, so the learner needs the
 * answer while they are on the page.
 */
@Injectable({ providedIn: 'root' })
export class CompletionOutbox {
  private readonly api = inject(LearningApi);
  private readonly auth = inject(AuthService);
  private readonly sync = inject(SyncQueue);
  private readonly db = new IndexedDbStore<QueuedCompletion>(DB_NAME, STORE_NAME);

  private readonly items = signal<QueuedCompletion[]>([]);
  private flushing: Promise<void> | null = null;
  private readonly loaded: Promise<void>;

  private readonly uid = computed(() => this.auth.principal()?.uid ?? '');

  /** The signed-in learner's completions in the legacy outbox. */
  readonly pending = computed(() => this.items().filter((i) => i.uid === this.uid()));
  /** Lessons waiting to be sent, from either queue. */
  private readonly queuedLessons = computed(
    () =>
      new Set([
        ...this.pending().map((i) => i.lessonId),
        ...this.sync
          .pending()
          .filter((i) => i.kind === 'completion')
          .map((i) => i.lessonId),
      ]),
  );
  readonly pendingCount = computed(() => this.queuedLessons().size);

  constructor() {
    this.loaded = this.load();
    if (!isPlatformBrowser(inject(PLATFORM_ID))) return;
    inject(DOCUMENT).defaultView?.addEventListener('online', () => void this.flush());
    // App start and every sign-in: send what this learner left queued.
    effect(() => {
      if (this.uid()) void this.flush();
    });
  }

  /** Whether the signed-in learner has this lesson waiting to be sent. */
  isQueued(lessonId: string): boolean {
    return this.queuedLessons().has(lessonId);
  }

  /**
   * Completes the lesson, or queues it when the API can't be reached. Resolves to
   * `'queued'` in that case; any other failure rejects as before.
   */
  async complete(lessonId: string): Promise<ApiCompletion | 'queued'> {
    try {
      return await this.api.complete(lessonId);
    } catch (e) {
      const uid = this.uid();
      if (!unreachable(e) || !uid) throw e;
      if (this.isQueued(lessonId)) return 'queued';
      try {
        if (await this.sync.enqueue('completion', lessonId)) return 'queued';
      } catch {
        // The sync queue can't seal here (no WebAssembly / WebCrypto): use the outbox.
      }
      await this.enqueue({ lessonId, uid, queuedAt: new Date().toISOString() });
      return 'queued';
    }
  }

  /** Sends the signed-in learner's queue. Overlapping calls share one pass. */
  flush(): Promise<void> {
    this.flushing ??= this.send().finally(() => (this.flushing = null));
    return this.flushing;
  }

  private async send(): Promise<void> {
    await this.loaded;
    for (const item of this.pending()) {
      if (item.uid !== this.uid()) return; // signed out or switched learner mid-pass
      try {
        await this.api.complete(item.lessonId);
      } catch (e) {
        if (unreachable(e)) return; // still offline: the next `online` event retries
        if (!rejected(e)) continue; // 5xx: keep it for the next pass
      }
      await this.remove(item);
    }
  }

  private async enqueue(item: QueuedCompletion): Promise<void> {
    const key = keyOf(item.uid, item.lessonId);
    this.items.update((all) => [...all.filter((i) => keyOf(i.uid, i.lessonId) !== key), item]);
    try {
      await this.db.put(key, item);
    } catch {
      // Quota or a locked-down browser: it stays queued in memory for this session.
    }
  }

  private async remove(item: QueuedCompletion): Promise<void> {
    const key = keyOf(item.uid, item.lessonId);
    this.items.update((all) => all.filter((i) => keyOf(i.uid, i.lessonId) !== key));
    try {
      await this.db.delete(key);
    } catch {
      // Worst case it is sent again later, which the server treats as a no-op.
    }
  }

  private async load(): Promise<void> {
    try {
      const stored = await this.db.getAll();
      const known = new Set(this.items().map((i) => keyOf(i.uid, i.lessonId)));
      const fresh = stored.filter((i) => !known.has(keyOf(i.uid, i.lessonId)));
      if (fresh.length) this.items.update((all) => [...fresh, ...all]);
    } catch {
      // Unreadable store: start empty rather than block the app.
    }
  }
}
