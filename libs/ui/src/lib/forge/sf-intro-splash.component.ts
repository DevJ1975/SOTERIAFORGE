import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  PLATFORM_ID,
  afterNextRender,
  inject,
  input,
  signal,
  viewChild,
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';

/** How often the intro plays. */
export type SfIntroFrequency = 'session' | 'once';

/** Storage key; shared by every Forge app on the same origin. */
export const SF_INTRO_SEEN_KEY = 'forge.intro.seen';

/**
 * Decides whether the Trainovations intro should play right now.
 *
 * Never on the server (SSR), never for automated browsers or crawlers (keeps e2e
 * tests and SEO renders clean), never twice in one browser session, and with
 * `frequency: 'once'` only on the first visit ever. `?intro=1` forces it (for demos and
 * the splash's own e2e check); `?intro=0` turns it off.
 */
export function shouldPlayIntro(opts: {
  frequency: SfIntroFrequency;
  search: string;
  userAgent: string;
  webdriver: boolean;
  session: Pick<Storage, 'getItem'> | null;
  local: Pick<Storage, 'getItem'> | null;
}): boolean {
  const flag = new URLSearchParams(opts.search).get('intro');
  if (flag === '1') return true;
  if (flag === '0') return false;
  if (opts.webdriver) return false;
  if (/bot|crawl|spider|slurp|lighthouse|headless|preview/i.test(opts.userAgent)) return false;
  try {
    if (opts.session?.getItem(SF_INTRO_SEEN_KEY)) return false;
    if (opts.frequency === 'once' && opts.local?.getItem(SF_INTRO_SEEN_KEY)) return false;
  } catch {
    // Storage blocked (private mode, cookies off): play it, the cost is one replay.
  }
  return true;
}

/**
 * The Trainovations intro (the explainer video's 7 s logo animation) as a full-screen
 * splash over a Forge app.
 *
 * - Muted on start (browsers block autoplay with sound); a "Sound" button turns it on.
 * - Tap or click anywhere, the Skip button, or Escape ends it.
 * - prefers-reduced-motion: the finished logo as a still for 1.5 s, no animation.
 * - Autoplay refused or the video fails to load: the same still, then out.
 * - Renders nothing on the server, so SSR HTML (the public site's SEO) is unchanged.
 * - The video is only requested when the splash plays (no preload on repeat visits).
 *
 * Put it once in an app root: `<sf-intro-splash />` (or `frequency="once"` on the
 * public site, so returning visitors never see it again).
 */
@Component({
  selector: 'sf-intro-splash',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    '(document:keydown)': 'onKey($event)',
  },
  template: `
    @if (state() !== 'off') {
      <div
        class="sf-intro"
        [class.sf-intro--leaving]="state() === 'leaving'"
        role="presentation"
        (click)="finish()"
        (transitionend)="onFaded($event)"
      >
        <span class="sf-intro__sr">Trainovations presents Soteria Forge</span>
        @if (still()) {
          <img
            class="sf-intro__media"
            src="assets/forge/intro/trainovations-intro-poster.webp"
            alt=""
            width="1280"
            height="720"
          />
        } @else {
          <video
            #video
            class="sf-intro__media"
            [muted]="true"
            autoplay
            playsinline
            disablepictureinpicture
            disableremoteplayback
            preload="auto"
            poster="assets/forge/intro/trainovations-intro-poster.webp"
            aria-hidden="true"
            (ended)="finish()"
            (error)="toStill()"
          >
            <source src="assets/forge/intro/trainovations-intro.webm" type="video/webm" />
            <source src="assets/forge/intro/trainovations-intro.mp4" type="video/mp4" />
          </video>
        }
        <div class="sf-intro__controls">
          @if (!still()) {
            <button
              type="button"
              class="sf-intro__btn"
              [attr.aria-pressed]="!muted()"
              (click)="toggleSound($event)"
            >
              {{ muted() ? 'Sound on' : 'Sound off' }}
            </button>
          }
          <button type="button" class="sf-intro__btn" (click)="finish($event)">Skip intro</button>
        </div>
      </div>
    }
  `,
  styles: [
    `
      .sf-intro {
        position: fixed;
        inset: 0;
        z-index: 2147483000;
        display: grid;
        place-items: center;
        /* The video's edge color, so letterboxed screens (phones) read as one frame. */
        background: #111317;
        cursor: pointer;
        opacity: 1;
        transition: opacity 450ms ease;
      }
      .sf-intro--leaving {
        opacity: 0;
        pointer-events: none;
      }
      .sf-intro__media {
        width: 100%;
        height: 100%;
        max-width: min(100vw, 177.78vh);
        max-height: min(100vh, 56.25vw);
        object-fit: contain;
        /* Blend the video's edges into the backdrop on any screen shape (the logo sits
           in the middle third, so the fades never touch it). */
        -webkit-mask-image: linear-gradient(
            to bottom,
            transparent,
            #000 22%,
            #000 78%,
            transparent
          ),
          linear-gradient(to right, transparent, #000 3%, #000 97%, transparent);
        -webkit-mask-composite: source-in;
        mask-image: linear-gradient(to bottom, transparent, #000 22%, #000 78%, transparent),
          linear-gradient(to right, transparent, #000 3%, #000 97%, transparent);
        mask-composite: intersect;
      }
      .sf-intro__controls {
        position: absolute;
        right: max(16px, env(safe-area-inset-right));
        bottom: max(16px, env(safe-area-inset-bottom));
        display: flex;
        gap: 8px;
      }
      .sf-intro__btn {
        min-height: 44px;
        padding: 0 16px;
        border: 1px solid rgba(246, 243, 236, 0.35);
        border-radius: 999px;
        background: rgba(11, 12, 15, 0.55);
        color: #f6f3ec;
        font: 600 14px/1 var(--sf-font-sans, system-ui, sans-serif);
        cursor: pointer;
      }
      .sf-intro__btn:hover {
        border-color: #f69a3c;
      }
      .sf-intro__btn:focus-visible {
        outline: 2px solid #f69a3c;
        outline-offset: 2px;
      }
      .sf-intro__sr {
        position: absolute;
        width: 1px;
        height: 1px;
        overflow: hidden;
        clip: rect(0 0 0 0);
        white-space: nowrap;
      }
      @media (prefers-reduced-motion: reduce) {
        .sf-intro {
          transition: none;
        }
      }
    `,
  ],
})
export class SfIntroSplashComponent {
  /** 'session' (default): once per browser session. 'once': first visit only. */
  readonly frequency = input<SfIntroFrequency>('session');

  protected readonly state = signal<'off' | 'playing' | 'leaving'>('off');
  /** Showing the finished logo as a still (reduced motion or no playable video). */
  protected readonly still = signal(false);
  protected readonly muted = signal(true);

  private readonly video = viewChild<ElementRef<HTMLVideoElement>>('video');
  private readonly timers: ReturnType<typeof setTimeout>[] = [];
  private reducedMotion = false;

  constructor() {
    const browser = isPlatformBrowser(inject(PLATFORM_ID));
    inject(DestroyRef).onDestroy(() => this.timers.forEach(clearTimeout));
    if (!browser) return;

    afterNextRender(() => {
      const nav = typeof navigator === 'undefined' ? null : navigator;
      if (
        !shouldPlayIntro({
          frequency: this.frequency(),
          search: location.search,
          userAgent: nav?.userAgent ?? '',
          webdriver: !!nav?.webdriver,
          session: safeStorage(() => sessionStorage),
          local: safeStorage(() => localStorage),
        })
      ) {
        return;
      }
      this.markSeen();
      this.reducedMotion = !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
      this.still.set(this.reducedMotion);
      this.state.set('playing');
      if (this.reducedMotion) {
        this.later(() => this.finish(), 1500);
        return;
      }
      // Hard stop: the intro is 7 s; never hold the app longer than 10 s.
      this.later(() => this.finish(), 10_000);
      // Autoplay can be refused (Low Power Mode, data saver): fall back to the still.
      this.later(() => {
        const v = this.video()?.nativeElement;
        if (v && this.state() === 'playing' && (v.paused || v.currentTime === 0)) {
          // The muted attribute alone does not count for autoplay in Chrome: set the property.
          v.muted = this.muted();
          void v.play()?.catch(() => this.toStill());
        }
      }, 50);
      this.later(() => {
        const v = this.video()?.nativeElement;
        if (this.state() === 'playing' && !this.still() && (!v || v.currentTime === 0)) {
          this.toStill();
        }
      }, 2500);
    });
  }

  protected toggleSound(event: Event): void {
    event.stopPropagation();
    const v = this.video()?.nativeElement;
    if (!v) return;
    v.muted = !v.muted;
    this.muted.set(v.muted);
    if (v.paused) void v.play()?.catch(() => undefined);
  }

  /** The still for 1.5 s, then out. */
  protected toStill(): void {
    if (this.state() !== 'playing' || this.still()) return;
    this.still.set(true);
    this.later(() => this.finish(), 1500);
  }

  protected finish(event?: Event): void {
    event?.stopPropagation();
    if (this.state() !== 'playing') return;
    this.video()?.nativeElement.pause();
    if (this.reducedMotion) {
      this.state.set('off');
      return;
    }
    this.state.set('leaving');
    // transitionend normally removes it; this catches a missed event.
    this.later(() => this.state.set('off'), 600);
  }

  protected onFaded(event: TransitionEvent): void {
    if (event.propertyName === 'opacity' && this.state() === 'leaving') this.state.set('off');
  }

  protected onKey(event: KeyboardEvent): void {
    if (this.state() !== 'playing') return;
    // Escape only: Enter/Space belong to the focused button (Sound or Skip).
    if (event.key === 'Escape') this.finish();
  }

  private markSeen(): void {
    try {
      sessionStorage.setItem(SF_INTRO_SEEN_KEY, '1');
      if (this.frequency() === 'once') localStorage.setItem(SF_INTRO_SEEN_KEY, '1');
    } catch {
      // Storage blocked: nothing to remember.
    }
  }

  private later(fn: () => void, ms: number): void {
    this.timers.push(setTimeout(fn, ms));
  }
}

function safeStorage(get: () => Storage): Storage | null {
  try {
    return get();
  } catch {
    return null;
  }
}
