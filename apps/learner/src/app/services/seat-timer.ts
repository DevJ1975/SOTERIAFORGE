import { DestroyRef } from '@angular/core';
import { LearningApi } from '@assurance/lms-core';

/** How often visible time is reported. The server caps each report by its own clock. */
export const SEAT_BEAT_MS = 30_000;

/**
 * Seat time for one open lesson: counts the seconds the page is visible and sends them
 * every 30 seconds (and when the page is hidden or the lesson changes). Hidden tabs and
 * offline time don't count. Failed reports are dropped, never retried, so a flaky
 * connection can only under-count.
 */
export class SeatTimer {
  private lessonId: string | null = null;
  private visibleSince: number | null = null;
  private pendingMs = 0;
  private timer: ReturnType<typeof setInterval> | null = null;
  private readonly onVisibility = () => this.visibilityChanged();

  constructor(
    private readonly api: LearningApi,
    destroyRef: DestroyRef,
    private readonly now: () => number = () => Date.now(),
  ) {
    if (typeof document === 'undefined') return; // server-side render: nothing to time
    document.addEventListener('visibilitychange', this.onVisibility);
    this.timer = setInterval(() => this.flush(), SEAT_BEAT_MS);
    destroyRef.onDestroy(() => {
      this.stop();
      document.removeEventListener('visibilitychange', this.onVisibility);
      if (this.timer !== null) clearInterval(this.timer);
    });
  }

  /** Start timing `lessonId` (reporting whatever the previous lesson had built up). */
  start(lessonId: string): void {
    this.stop();
    this.pendingMs = 0; // a fraction of a second from the last lesson isn't this one's
    this.lessonId = lessonId;
    this.visibleSince = this.isVisible() ? this.now() : null;
  }

  /** Stop timing and report what's left. */
  stop(): void {
    this.flush();
    this.lessonId = null;
    this.visibleSince = null;
  }

  /** Send the visible seconds since the last report. */
  flush(): void {
    if (this.lessonId === null) return;
    if (this.visibleSince !== null) {
      const t = this.now();
      this.pendingMs += t - this.visibleSince;
      this.visibleSince = t;
    }
    const seconds = Math.floor(this.pendingMs / 1000);
    if (seconds < 1) return;
    this.pendingMs -= seconds * 1000;
    if (typeof navigator !== 'undefined' && navigator.onLine === false) return;
    void this.api.seatTime(this.lessonId, Math.min(seconds, 600)).catch(() => undefined);
  }

  private isVisible(): boolean {
    return typeof document === 'undefined' || document.visibilityState === 'visible';
  }

  private visibilityChanged(): void {
    if (this.lessonId === null) return;
    if (this.isVisible()) {
      this.visibleSince = this.now();
    } else {
      this.flush();
      this.visibleSince = null;
    }
  }
}
