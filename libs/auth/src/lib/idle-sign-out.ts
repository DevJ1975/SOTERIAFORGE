import {
  type EnvironmentProviders,
  Injectable,
  NgZone,
  PLATFORM_ID,
  inject,
  makeEnvironmentProviders,
  provideEnvironmentInitializer,
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import { Router } from '@angular/router';
import { AuthService } from './auth.service';

/** Shared across tabs, so activity in one tab keeps the others signed in. */
const ACTIVITY_KEY = 'forge.lastActivity';
const ACTIVITY_EVENTS = ['pointerdown', 'keydown', 'wheel', 'touchstart'] as const;
const WRITE_EVERY_MS = 10_000;
const CHECK_EVERY_MS = 30_000;

/**
 * Signs an idle admin out (SOC 2 CC6.1 session control): after `timeoutMs` with no
 * pointer or keyboard activity in any tab, the session ends and the app returns to
 * `/login?reason=idle`. The API's shorter admin refresh lifetime backs this up.
 */
@Injectable({ providedIn: 'root' })
export class IdleSignOutService {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  private readonly zone = inject(NgZone);
  private readonly isBrowser = isPlatformBrowser(inject(PLATFORM_ID));
  private lastWrite = 0;
  private timeoutMs = 0;
  private timer: ReturnType<typeof setInterval> | null = null;

  start(timeoutMs: number): void {
    if (!this.isBrowser || this.timer) return;
    this.timeoutMs = timeoutMs;
    this.touch(true);
    this.zone.runOutsideAngular(() => {
      for (const name of ACTIVITY_EVENTS) {
        window.addEventListener(name, () => this.touch(), { passive: true, capture: true });
      }
      this.timer = setInterval(() => void this.check(), CHECK_EVERY_MS);
    });
  }

  /** Milliseconds since the last activity in any tab. */
  idleFor(now = Date.now()): number {
    const stored = Number(this.read() ?? this.lastWrite);
    return now - (Number.isFinite(stored) ? stored : this.lastWrite);
  }

  async check(now = Date.now()): Promise<boolean> {
    if (!this.auth.isAuthenticated() || this.idleFor(now) < this.timeoutMs) return false;
    await this.zone.run(async () => {
      await this.auth.signOutUser();
      await this.router.navigate(['/login'], { queryParams: { reason: 'idle' } });
    });
    return true;
  }

  private touch(force = false): void {
    const now = Date.now();
    if (!force && now - this.lastWrite < WRITE_EVERY_MS) return;
    this.lastWrite = now;
    try {
      localStorage.setItem(ACTIVITY_KEY, String(now));
    } catch {
      // Storage blocked: fall back to this tab's own activity.
    }
  }

  private read(): string | null {
    try {
      return localStorage.getItem(ACTIVITY_KEY);
    } catch {
      return null;
    }
  }
}

/** Sign idle members out after `minutes` without activity. For admin consoles. */
export function provideIdleSignOut(minutes = 30): EnvironmentProviders {
  return makeEnvironmentProviders([
    provideEnvironmentInitializer(() => inject(IdleSignOutService).start(minutes * 60_000)),
  ]);
}
