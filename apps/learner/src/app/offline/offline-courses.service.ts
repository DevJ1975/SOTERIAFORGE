import {
  DestroyRef,
  Injectable,
  InjectionToken,
  PLATFORM_ID,
  type Signal,
  computed,
  inject,
  signal,
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import { HttpErrorResponse, HttpEventType } from '@angular/common/http';
import { AuthService, TenantService } from '@assurance/auth';
import {
  BuilderApi,
  LearningApi,
  type ApiCourseOffline,
  type ApiOfflineAsset,
} from '@assurance/lms-core';
import { IndexedDbStore } from '@assurance/shared';
import { type MediaStore, mediaKey, openMediaStore } from './media-store';

/**
 * Keeps courses playable with no connection (shop floors, shared iPads).
 *
 * When a learner opens a course, or it is assigned to them, the app asks the API which
 * of its files are stored on Forge (`GET /api/courses/{id}/offline`), saves the course's
 * pages (outline, lessons, slide decks) and downloads the files it doesn't have yet:
 * uploaded videos, slide clips, pictures and narration. The player then reads them from
 * the device (see `offlineApiInterceptor`), online or not. Vimeo, YouTube, SCORM and the
 * simulator stream from elsewhere and are only marked as needing a connection.
 *
 * Files are course content, not personal data, so they stay on the device when someone
 * signs out: on a shared iPad the next worker on the same company doesn't download them
 * again. Files of another company are removed as soon as someone of a different company
 * uses the device. Saved pages carry a learner's progress, so they are kept per learner
 * and wiped on sign-out (`OfflineSnapshots`).
 *
 * Space: the app keeps at most half of what the browser allows (and no more than 4 GB),
 * drops the courses used longest ago to make room, and forgets a course nobody opened
 * or was assigned for {@link STALE_DAYS} days. Files a course no longer uses are deleted
 * the next time it is saved.
 */

/** One file kept on the device. Keyed by asset id. */
export interface OfflineFile {
  tenantId: string;
  assetId: string;
  /** Size the API reported; a different size later means the file was re-processed. */
  size: number;
  bytes: number;
  contentType: string;
  courseIds: string[];
  savedAt: string;
}

/** One saved course. Keyed by `${tenantId}:${courseId}`. */
export interface OfflineCourse {
  tenantId: string;
  courseId: string;
  title: string;
  assetIds: string[];
  totalBytes: number;
  offlineReady: boolean;
  complete: boolean;
  savedAt: string;
  lastUsedAt: string;
}

export type OfflinePhase =
  | 'idle'
  | 'checking'
  | 'downloading'
  | 'saved'
  | 'waiting'
  | 'no-space'
  | 'error';

export interface OfflineCourseState {
  phase: OfflinePhase;
  doneFiles: number;
  totalFiles: number;
  doneBytes: number;
  totalBytes: number;
  report: ApiCourseOffline | null;
  message: string | null;
}

/** Opens where files are kept (tests provide an in-memory one). */
export const OPEN_MEDIA_STORE = new InjectionToken<() => Promise<MediaStore>>('OPEN_MEDIA_STORE', {
  providedIn: 'root',
  factory: () => openMediaStore,
});

const MEDIA_DB = 'forge.offline-media';
const STORES = ['files', 'courses'] as const;
const GIB = 1024 ** 3;
const MAX_BUDGET = 4 * GIB;
const FALLBACK_BUDGET = 1 * GIB;
/** Room left for everything else the browser keeps. */
const HEADROOM = 50 * 1024 ** 2;
export const STALE_DAYS = 30;
const DAY_MS = 86_400_000;
const PAGE_BATCH = 4;

const IDLE: OfflineCourseState = {
  phase: 'idle',
  doneFiles: 0,
  totalFiles: 0,
  doneBytes: 0,
  totalBytes: 0,
  report: null,
  message: null,
};

function assetIdOf(ref: string): string {
  return ref.startsWith('asset:') ? ref.slice('asset:'.length) : ref;
}

function isOfflineError(error: unknown): boolean {
  if (typeof navigator !== 'undefined' && navigator.onLine === false) return true;
  return error instanceof HttpErrorResponse && (error.status === 0 || error.status === 504);
}

@Injectable({ providedIn: 'root' })
export class OfflineCourses {
  private readonly isBrowser = isPlatformBrowser(inject(PLATFORM_ID));
  private readonly api = inject(LearningApi);
  private readonly builder = inject(BuilderApi);
  private readonly auth = inject(AuthService);
  private readonly tenants = inject(TenantService);

  private readonly files = new IndexedDbStore<OfflineFile>(MEDIA_DB, 'files', 1, STORES);
  private readonly courses = new IndexedDbStore<OfflineCourse>(MEDIA_DB, 'courses', 1, STORES);
  private readonly openStore = inject(OPEN_MEDIA_STORE);
  private mediaStore: Promise<MediaStore> | null = null;

  private readonly _states = signal<Record<string, OfflineCourseState>>({});
  /** Per course: what is saved, what is downloading, and the API's offline report. */
  readonly states: Signal<Record<string, OfflineCourseState>> = this._states.asReadonly();
  /** Courses saved on this device for the current company. */
  private readonly _saved = signal<Record<string, OfflineCourse>>({});
  readonly saved: Signal<Record<string, OfflineCourse>> = this._saved.asReadonly();
  readonly savedBytes = computed(() =>
    Object.values(this._saved()).reduce((sum, c) => sum + c.totalBytes, 0),
  );

  private readonly queue: string[] = [];
  private running = false;
  private draining: Promise<void> | null = null;
  private persisted = false;
  /** Object URLs handed to players, by asset id; reused, revoked on sign-out. */
  private readonly urls = new Map<string, string>();

  constructor() {
    if (!this.isBrowser || typeof window === 'undefined') return;
    const resume = () => this.resumeWaiting();
    window.addEventListener('online', resume);
    inject(DestroyRef).onDestroy(() => window.removeEventListener('online', resume));
  }

  /** The company the signed-in learner is using, or null. */
  tenantId(): string | null {
    return this.tenants.tenantId() ?? this.auth.claims()?.tenantId ?? null;
  }

  state(courseId: string): OfflineCourseState {
    return this._states()[courseId] ?? IDLE;
  }

  /** Reads what is saved for this company into {@link saved} (call once signed in). */
  async load(): Promise<void> {
    const tenantId = this.tenantId();
    if (!this.isBrowser || !tenantId) return;
    const all = await this.courses.getAll().catch(() => [] as OfflineCourse[]);
    const mine = all.filter((c) => c.tenantId === tenantId);
    this._saved.set(Object.fromEntries(mine.map((c) => [c.courseId, c])));
    for (const c of mine) {
      if (!this._states()[c.courseId]) {
        this.setState(c.courseId, {
          ...IDLE,
          phase: c.complete ? 'saved' : 'waiting',
          totalBytes: c.totalBytes,
          doneBytes: c.complete ? c.totalBytes : 0,
          totalFiles: c.assetIds.length,
          doneFiles: c.complete ? c.assetIds.length : 0,
        });
      }
    }
  }

  /**
   * Saves a course for offline use (queued; one course downloads at a time). Safe to
   * call often: files already on the device are not downloaded again.
   */
  prepare(courseId: string): void {
    if (!this.isBrowser || !this.tenantId()) return;
    if (!this.queue.includes(courseId)) this.queue.push(courseId);
    void this.drain();
  }

  /**
   * Saves every course assigned to the learner that isn't finished yet, and forgets
   * courses unused for {@link STALE_DAYS} days. Skipped when the browser asks to save
   * data (Low Data Mode) or there's no connection.
   */
  async autoSave(): Promise<void> {
    if (!this.isBrowser || !this.tenantId() || !this.online()) return;
    await this.load();
    await this.sweep();
    if (this.saveData()) return;
    try {
      const enrollments = await this.api.myEnrollments();
      for (const e of enrollments) {
        if (!e.completedAt && e.assigned) this.prepare(e.courseId);
      }
    } catch {
      // Offline or the API is down: try again next time the app opens.
    }
  }

  /** Removes a course's files and pages from this device. */
  async remove(courseId: string): Promise<void> {
    const tenantId = this.tenantId();
    if (!tenantId) return;
    await this.forgetCourse(tenantId, courseId);
    this.setState(courseId, { ...IDLE, report: this.state(courseId).report });
  }

  /**
   * An object URL for a saved file of the current company, or null. The interceptor
   * answers `GET /api/assets/{id}/url` with it, so every player uses the local copy.
   */
  async objectUrl(assetId: string): Promise<string | null> {
    const tenantId = this.tenantId();
    if (!this.isBrowser || !tenantId || typeof URL.createObjectURL !== 'function') return null;
    const known = this.urls.get(assetId);
    if (known) return known;
    const file = await this.files.get(assetId).catch(() => undefined);
    if (!file || file.tenantId !== tenantId) return null;
    const blob = await (await this.media()).get(mediaKey(tenantId, assetId)).catch(() => null);
    if (!blob) return null;
    const url = URL.createObjectURL(blob);
    this.urls.set(assetId, url);
    return url;
  }

  /** Sign-out: let go of the object URLs (the files stay; see the class comment). */
  forgetUser(): void {
    for (const url of this.urls.values()) URL.revokeObjectURL(url);
    this.urls.clear();
    this._states.set({});
    this._saved.set({});
    this.queue.length = 0;
  }

  // --- internals ---------------------------------------------------------------------

  /** Resolves once every queued course has been saved (or given up on). */
  settled(): Promise<void> {
    return this.draining ?? Promise.resolve();
  }

  private drain(): Promise<void> {
    if (this.running) return this.draining ?? Promise.resolve();
    this.running = true;
    this.draining = this.work();
    return this.draining;
  }

  private async work(): Promise<void> {
    try {
      while (this.queue.length) {
        const courseId = this.queue.shift()!;
        await this.save(courseId).catch((error: unknown) => {
          this.patch(courseId, {
            phase: isOfflineError(error) ? 'waiting' : 'error',
            message: isOfflineError(error)
              ? null
              : 'Could not save this course for offline use. Try again later.',
          });
        });
      }
    } finally {
      this.running = false;
      this.draining = null;
    }
  }

  private async save(courseId: string): Promise<void> {
    const tenantId = this.tenantId();
    if (!tenantId) return;
    const previous = this.state(courseId);
    this.patch(courseId, {
      phase: previous.phase === 'saved' ? 'saved' : 'checking',
      message: null,
    });
    const report = await this.api.courseOffline(courseId);
    if (tenantId !== this.tenantId()) return;
    this.patch(courseId, { report });
    await this.dropOtherTenants(tenantId);
    void this.requestPersistence();

    // The pages: outline, lessons and slide decks, read once so they are kept for
    // this learner (offlineApiInterceptor). Lessons that can't open offline are skipped.
    const pages: Array<() => Promise<unknown>> = [() => this.api.course(courseId)];
    for (const lesson of report.lessons) {
      if (lesson.availability === 'none') continue;
      pages.push(() => this.api.lesson(lesson.lessonId));
      if (lesson.contentType === 'slides') {
        pages.push(() => this.builder.published(lesson.lessonId));
        pages.push(() => this.builder.answers(lesson.lessonId).catch(() => null));
      }
    }
    for (let i = 0; i < pages.length; i += PAGE_BATCH) {
      await Promise.all(pages.slice(i, i + PAGE_BATCH).map((read) => read()));
    }

    const wanted = report.assets;
    const kept = await this.keptFiles(tenantId, wanted);
    const missing = wanted.filter((a) => !kept.has(assetIdOf(a.ref)));
    const totalBytes = wanted.reduce((sum, a) => sum + a.size, 0);
    const doneAtStart = wanted.length - missing.length;
    const bytesAtStart = totalBytes - missing.reduce((sum, a) => sum + a.size, 0);
    this.patch(courseId, {
      phase: missing.length ? 'downloading' : 'saved',
      totalFiles: wanted.length,
      doneFiles: doneAtStart,
      totalBytes,
      doneBytes: bytesAtStart,
    });

    const record: OfflineCourse = {
      tenantId,
      courseId,
      title: report.title,
      assetIds: wanted.map((a) => assetIdOf(a.ref)),
      totalBytes,
      offlineReady: report.offlineReady,
      complete: missing.length === 0,
      savedAt: new Date().toISOString(),
      lastUsedAt: new Date().toISOString(),
    };
    const before = await this.courses.get(`${tenantId}:${courseId}`).catch(() => undefined);
    await this.writeCourse(record);
    // Files this course used before but no longer does (replaced or removed by staff).
    if (before) {
      const now = new Set(record.assetIds);
      await this.release(
        tenantId,
        courseId,
        before.assetIds.filter((id) => !now.has(id)),
      );
    }

    if (missing.length) {
      const need = missing.reduce((sum, a) => sum + a.size, 0);
      if (!(await this.makeRoom(tenantId, courseId, need))) {
        this.patch(courseId, {
          phase: 'no-space',
          message:
            'Not enough space on this device to save this course for offline use. ' +
            'Remove other offline courses or free up space, then try again.',
        });
        return;
      }
      let doneFiles = doneAtStart;
      let doneBytes = bytesAtStart;
      let failed = 0;
      for (const asset of missing) {
        try {
          await this.download(tenantId, courseId, asset, (loaded) =>
            this.patch(courseId, { doneBytes: doneBytes + Math.min(loaded, asset.size) }),
          );
          doneFiles += 1;
          doneBytes += asset.size;
          this.patch(courseId, { doneFiles, doneBytes });
        } catch (error) {
          if (isOfflineError(error)) throw error;
          failed += 1;
        }
        if (tenantId !== this.tenantId()) return;
      }
      record.complete = failed === 0;
      await this.writeCourse(record);
      if (failed) {
        this.patch(courseId, {
          phase: 'error',
          message: `${failed} ${failed === 1 ? 'file' : 'files'} could not be saved. They will be tried again next time.`,
        });
        return;
      }
    }
    this.patch(courseId, { phase: 'saved', doneFiles: wanted.length, doneBytes: totalBytes });
  }

  /** Asset ids already on the device for this company, at the size the API reports. */
  private async keptFiles(tenantId: string, wanted: ApiOfflineAsset[]): Promise<Set<string>> {
    const kept = new Set<string>();
    for (const asset of wanted) {
      const id = assetIdOf(asset.ref);
      const file = await this.files.get(id).catch(() => undefined);
      if (file && file.tenantId === tenantId && file.size === asset.size) kept.add(id);
    }
    return kept;
  }

  private download(
    tenantId: string,
    courseId: string,
    asset: ApiOfflineAsset,
    progress: (loaded: number) => void,
  ): Promise<void> {
    const assetId = assetIdOf(asset.ref);
    return new Promise<void>((resolve, reject) => {
      this.api.assetFile(assetId).subscribe({
        next: (event) => {
          if (event.type === HttpEventType.DownloadProgress) progress(event.loaded);
          if (event.type !== HttpEventType.Response) return;
          const body = event.body;
          if (!body) return reject(new Error('Empty file'));
          const blob = body.type ? body : new Blob([body], { type: asset.contentType });
          void this.store(tenantId, courseId, asset, blob).then(resolve, reject);
        },
        error: reject,
      });
    });
  }

  private async store(
    tenantId: string,
    courseId: string,
    asset: ApiOfflineAsset,
    blob: Blob,
  ): Promise<void> {
    const assetId = assetIdOf(asset.ref);
    await (await this.media()).put(mediaKey(tenantId, assetId), blob);
    const old = await this.files.get(assetId).catch(() => undefined);
    const courseIds = new Set(old?.tenantId === tenantId ? old.courseIds : []);
    courseIds.add(courseId);
    await this.files.put(assetId, {
      tenantId,
      assetId,
      size: asset.size,
      bytes: blob.size,
      contentType: asset.contentType,
      courseIds: [...courseIds],
      savedAt: new Date().toISOString(),
    });
    // A player holding the old copy keeps it; the next lesson gets the new one.
    const stale = this.urls.get(assetId);
    if (stale) {
      URL.revokeObjectURL(stale);
      this.urls.delete(assetId);
    }
  }

  /** Frees room for `need` bytes, dropping the courses used longest ago. */
  private async makeRoom(tenantId: string, courseId: string, need: number): Promise<boolean> {
    for (;;) {
      const files = await this.files.getAll().catch(() => [] as OfflineFile[]);
      const used = files.reduce((sum, f) => sum + Math.max(f.size, f.bytes), 0);
      const { budget, free } = await this.space();
      if (used + need <= budget && need + HEADROOM <= free) return true;
      const courses = (await this.courses.getAll().catch(() => [] as OfflineCourse[]))
        .filter((c) => !(c.tenantId === tenantId && c.courseId === courseId))
        .sort((a, b) => a.lastUsedAt.localeCompare(b.lastUsedAt));
      const oldest = courses[0];
      if (!oldest) return false;
      await this.forgetCourse(oldest.tenantId, oldest.courseId);
      if (oldest.tenantId === tenantId) {
        this.setState(oldest.courseId, { ...IDLE });
      }
    }
  }

  /** What the app may keep, and what the browser has left. */
  private async space(): Promise<{ budget: number; free: number }> {
    try {
      const estimate = await navigator.storage?.estimate?.();
      if (estimate && typeof estimate.quota === 'number') {
        const quota = estimate.quota;
        return {
          budget: Math.min(quota / 2, MAX_BUDGET),
          free: quota - (estimate.usage ?? 0),
        };
      }
    } catch {
      // Not supported: fall back below.
    }
    return { budget: FALLBACK_BUDGET, free: Number.POSITIVE_INFINITY };
  }

  /** Forgets courses nobody opened or was assigned for STALE_DAYS days. */
  private async sweep(): Promise<void> {
    const cutoff = new Date(Date.now() - STALE_DAYS * DAY_MS).toISOString();
    const courses = await this.courses.getAll().catch(() => [] as OfflineCourse[]);
    for (const c of courses) {
      if (c.lastUsedAt < cutoff) await this.forgetCourse(c.tenantId, c.courseId);
    }
  }

  /** Another company signed in on this device: its files are not for this one. */
  private async dropOtherTenants(tenantId: string): Promise<void> {
    const courses = await this.courses.getAll().catch(() => [] as OfflineCourse[]);
    for (const c of courses) {
      if (c.tenantId !== tenantId) await this.forgetCourse(c.tenantId, c.courseId);
    }
    const files = await this.files.getAll().catch(() => [] as OfflineFile[]);
    for (const f of files) {
      if (f.tenantId !== tenantId) await this.deleteFile(f);
    }
  }

  private async forgetCourse(tenantId: string, courseId: string): Promise<void> {
    const key = `${tenantId}:${courseId}`;
    const record = await this.courses.get(key).catch(() => undefined);
    await this.courses.delete(key).catch(() => undefined);
    if (record) await this.release(tenantId, courseId, record.assetIds);
    if (tenantId === this.tenantId()) {
      this._saved.update((all) => {
        const next = { ...all };
        delete next[courseId];
        return next;
      });
    }
  }

  /** The course no longer needs these files; delete the ones no other course uses. */
  private async release(tenantId: string, courseId: string, assetIds: string[]): Promise<void> {
    for (const id of assetIds) {
      const file = await this.files.get(id).catch(() => undefined);
      if (!file) continue;
      const left = file.courseIds.filter((c) => c !== courseId);
      if (left.length && file.tenantId === tenantId) {
        await this.files.put(id, { ...file, courseIds: left });
      } else {
        await this.deleteFile(file);
      }
    }
  }

  private async deleteFile(file: OfflineFile): Promise<void> {
    await (await this.media()).delete(mediaKey(file.tenantId, file.assetId)).catch(() => undefined);
    await this.files.delete(file.assetId).catch(() => undefined);
    const url = this.urls.get(file.assetId);
    if (url) {
      URL.revokeObjectURL(url);
      this.urls.delete(file.assetId);
    }
  }

  private async writeCourse(record: OfflineCourse): Promise<void> {
    await this.courses.put(`${record.tenantId}:${record.courseId}`, record);
    if (record.tenantId === this.tenantId()) {
      this._saved.update((all) => ({ ...all, [record.courseId]: record }));
    }
  }

  private resumeWaiting(): void {
    for (const [courseId, s] of Object.entries(this._states())) {
      if (s.phase === 'waiting') this.prepare(courseId);
    }
  }

  /** Asks the browser not to clear saved courses when the device runs low on space. */
  private async requestPersistence(): Promise<void> {
    if (this.persisted) return;
    this.persisted = true;
    try {
      await navigator.storage?.persist?.();
    } catch {
      // Not supported: the browser may clear files under pressure; they re-download.
    }
  }

  private media(): Promise<MediaStore> {
    return (this.mediaStore ??= this.openStore());
  }

  private online(): boolean {
    return typeof navigator === 'undefined' || navigator.onLine !== false;
  }

  private saveData(): boolean {
    const connection = (navigator as Navigator & { connection?: { saveData?: boolean } })
      .connection;
    return !!connection?.saveData;
  }

  private patch(courseId: string, change: Partial<OfflineCourseState>): void {
    this.setState(courseId, { ...this.state(courseId), ...change });
  }

  private setState(courseId: string, state: OfflineCourseState): void {
    this._states.update((all) => ({ ...all, [courseId]: state }));
  }
}
