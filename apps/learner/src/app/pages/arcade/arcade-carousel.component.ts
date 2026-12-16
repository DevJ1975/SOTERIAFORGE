import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  NgZone,
  OnInit,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { DOCUMENT } from '@angular/common';
import { RouterLink } from '@angular/router';
import type { ApiArcadeGame, ArcadeCategory } from '@assurance/lms-core';
import { SfIconComponent } from '@assurance/ui';

/** How long each cabinet stays up before the carousel moves on. */
export const SLIDE_MS = 6000;
/** The attract loop shows at most this many cabinets; the full list is below it. */
export const MAX_SLIDES = 8;

/** Key art per content pack (the part of the game key before the slash). */
const PACK_ART: Record<string, string> = {
  fire: 'fire',
  forklift: 'forklift',
};

/** Key art for a pack without its own, by arcade category. */
const CATEGORY_ART: Record<ArcadeCategory, string> = {
  construction: 'construction',
  'general-industry': 'general-industry',
  equipment: 'forklift',
  'cross-industry': 'general-industry',
};

const CATEGORY_LABEL: Record<ArcadeCategory, string> = {
  construction: 'Construction',
  'general-industry': 'General industry',
  equipment: 'Equipment',
  'cross-industry': 'Cross-industry',
};

/** The key art for a cabinet: its pack's, else its category's. */
export function artFor(game: Pick<ApiArcadeGame, 'key' | 'category'>): string {
  const pack = game.key.split('/')[0];
  const name = PACK_ART[pack] ?? CATEGORY_ART[game.category] ?? 'general-industry';
  return `assets/arcade/${name}.jpg`;
}

/**
 * Which cabinets the attract loop shows, in order: today's daily challenge, then ranked
 * cabinets you haven't played this season, then the rest of the ranked ones, then
 * practice rounds. At most `MAX_SLIDES`.
 */
export function attractOrder(games: readonly ApiArcadeGame[]): ApiArcadeGame[] {
  const rank = (g: ApiArcadeGame): number =>
    g.daily ? 0 : g.ranked && !g.best ? 1 : g.ranked ? 2 : 3;
  return [...games]
    .sort((a, b) => rank(a) - rank(b) || a.title.localeCompare(b.title))
    .slice(0, MAX_SLIDES);
}

/**
 * `<assurance-arcade-carousel>`: the arcade's attract mode. A banner that cycles through
 * the cabinets with key art, your best score, and a Play button.
 *
 * Accessibility (WAI-ARIA carousel pattern, WCAG 2.2.2):
 * - It moves on its own only while nobody is pointing at it, focused in it, or asked
 *   for less motion, and the page is visible. A Pause / Play button stops it for good.
 * - Previous / next buttons and one dot per cabinet; arrow keys work inside it.
 * - The current slide is announced only while it is paused (aria-live off when moving).
 * - Swipe left or right on touch screens.
 */
@Component({
  selector: 'assurance-arcade-carousel',
  standalone: true,
  imports: [RouterLink, SfIconComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (slides().length) {
      <section
        class="car"
        aria-roledescription="carousel"
        aria-label="Featured cabinets"
        (mouseenter)="hover.set(true)"
        (mouseleave)="hover.set(false)"
        (focusin)="focus.set(true)"
        (focusout)="focus.set(false)"
        (keydown)="onKey($event)"
        (pointerdown)="swipeStart($event)"
        (pointerup)="swipeEnd($event)"
      >
        <div class="car__viewport" [attr.aria-live]="moving() ? 'off' : 'polite'">
          @for (g of slides(); track g.key; let i = $index) {
            <article
              class="car__slide"
              [class.is-on]="i === at()"
              [attr.aria-hidden]="i === at() ? null : 'true'"
              [attr.inert]="i === at() ? null : ''"
              aria-roledescription="slide"
              [attr.aria-label]="i + 1 + ' of ' + slides().length + ': ' + g.title"
            >
              <img class="car__art" [src]="art(g)" alt="" loading="lazy" decoding="async" />
              <div class="car__shade"></div>
              <div class="car__copy">
                <p class="car__eyebrow">
                  @if (g.daily) {
                    <span class="car__flag">Daily challenge</span>
                  }
                  {{ category(g.category) }} ·
                  {{ g.kind === 'quiz' ? 'Lightning round' : 'Simulator' }}
                </p>
                <h2 class="car__title">{{ g.title }}</h2>
                <p class="car__hi">
                  @if (g.best; as b) {
                    <span class="car__label">Your best</span>
                    <span class="car__score">{{ pad(b.score) }}</span>
                    @if (b.clean) {
                      <span class="car__tag">Clean run</span>
                    }
                  } @else if (g.ranked) {
                    <span class="car__label">Not played this season</span>
                    <span class="car__score car__score--none">---</span>
                  } @else {
                    <span class="car__label">Practice: not ranked</span>
                  }
                </p>
                <div class="car__actions">
                  @if (g.lessonId && g.courseId && g.enrolled) {
                    <a
                      class="car__start"
                      [routerLink]="['/courses', g.courseId, 'lessons', g.lessonId]"
                      [queryParams]="g.daily ? { challenge: 'daily' } : null"
                    >
                      {{ g.daily ? 'Press start' : 'Play' }}
                      <sf-icon name="play" size="sm" />
                    </a>
                  } @else if (g.courseId) {
                    <a class="car__link" [routerLink]="['/courses', g.courseId]">Open the course</a>
                  } @else {
                    <span class="car__label">Not in your courses yet</span>
                  }
                  @if (g.ranked) {
                    <button type="button" class="car__link" (click)="board.emit(g)">
                      High scores
                    </button>
                  }
                </div>
              </div>
            </article>
          }
        </div>

        @if (slides().length > 1) {
          <div class="car__controls">
            <button
              type="button"
              class="car__btn"
              (click)="toggle()"
              [attr.aria-label]="paused() ? 'Play the carousel' : 'Pause the carousel'"
            >
              @if (paused()) {
                <sf-icon name="play" size="sm" />
              } @else {
                <span class="car__pause" aria-hidden="true"></span>
              }
            </button>
            <button type="button" class="car__btn" (click)="go(-1)" aria-label="Previous cabinet">
              <span class="car__chev car__chev--back" aria-hidden="true"></span>
            </button>
            <div class="car__dots" role="group" aria-label="Choose a cabinet">
              @for (g of slides(); track g.key; let i = $index) {
                <button
                  type="button"
                  class="car__dot"
                  [attr.aria-current]="i === at() ? 'true' : null"
                  [attr.aria-label]="'Show ' + g.title"
                  (click)="show(i)"
                ></button>
              }
            </div>
            <button type="button" class="car__btn" (click)="go(1)" aria-label="Next cabinet">
              <span class="car__chev" aria-hidden="true"></span>
            </button>
          </div>
        }
      </section>
    }
  `,
  styles: [
    `
      :host {
        display: block;
      }
      .car {
        position: relative;
        border-radius: 14px;
        overflow: hidden;
        border: 1px solid var(--arc-line, #263056);
        background: #070a14;
        box-shadow:
          0 0 0 1px rgb(51 242 217 / 10%),
          0 12px 40px rgb(0 0 0 / 45%);
        touch-action: pan-y;
      }
      .car__viewport {
        position: relative;
        aspect-ratio: 16 / 7;
        min-height: 300px;
      }
      .car__slide {
        position: absolute;
        inset: 0;
        opacity: 0;
        visibility: hidden;
      }
      .car__slide.is-on {
        opacity: 1;
        visibility: visible;
      }
      .car__art {
        position: absolute;
        inset: 0;
        width: 100%;
        height: 100%;
        object-fit: cover;
        object-position: 70% center;
      }
      .car__shade {
        position: absolute;
        inset: 0;
        background: linear-gradient(
            90deg,
            rgb(7 10 20 / 92%) 0%,
            rgb(7 10 20 / 70%) 40%,
            transparent 75%
          ),
          linear-gradient(0deg, rgb(7 10 20 / 70%) 0%, transparent 45%),
          repeating-linear-gradient(0deg, rgb(255 255 255 / 3%) 0 1px, transparent 1px 3px);
      }
      .car__copy {
        position: absolute;
        left: 0;
        bottom: 0;
        top: 0;
        width: min(560px, 100%);
        padding: 28px 28px 72px;
        display: flex;
        flex-direction: column;
        justify-content: flex-end;
        gap: 10px;
        color: var(--arc-paper, #eef2ff);
      }
      .car__eyebrow {
        margin: 0;
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        align-items: center;
        font:
          700 0.75rem/1.2 ui-monospace,
          Menlo,
          monospace;
        letter-spacing: 0.14em;
        text-transform: uppercase;
        color: var(--arc-pink, #ff6bd6);
      }
      .car__flag {
        background: var(--arc-amber, #ffc233);
        color: #0a0d18;
        border-radius: 4px;
        padding: 3px 6px;
      }
      .car__title {
        margin: 0;
        font:
          900 clamp(1.4rem, 3.4vw, 2.4rem) / 1.08 ui-monospace,
          'SF Mono',
          Menlo,
          monospace;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        text-shadow: 0 2px 12px rgb(0 0 0 / 70%);
        text-wrap: balance;
      }
      .car__hi {
        margin: 0;
        display: flex;
        flex-wrap: wrap;
        gap: 10px;
        align-items: baseline;
      }
      .car__label {
        color: var(--arc-dim, #a7b4d9);
      }
      .car__score {
        font:
          900 2rem/1 ui-monospace,
          Menlo,
          monospace;
        color: var(--arc-amber, #ffc233);
        font-variant-numeric: tabular-nums;
        text-shadow: 0 0 14px rgb(255 194 51 / 45%);
      }
      .car__score--none {
        color: #4a5584;
        text-shadow: none;
      }
      .car__tag {
        font:
          700 0.7rem/1 ui-monospace,
          Menlo,
          monospace;
        text-transform: uppercase;
        border-radius: 4px;
        padding: 3px 6px;
        background: rgb(51 242 217 / 15%);
        color: var(--arc-neon, #33f2d9);
      }
      .car__actions {
        display: flex;
        flex-wrap: wrap;
        gap: 16px;
        align-items: center;
      }
      .car__start {
        display: inline-flex;
        gap: 8px;
        align-items: center;
        min-height: 44px;
        background: var(--arc-neon, #33f2d9);
        color: #0a0d18;
        border-radius: 8px;
        padding: 0 18px;
        font:
          800 0.9rem/1 ui-monospace,
          Menlo,
          monospace;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        text-decoration: none;
        box-shadow: 0 0 18px rgb(51 242 217 / 40%);
      }
      .car__link {
        background: none;
        border: 0;
        padding: 0;
        min-height: 44px;
        color: var(--arc-neon, #33f2d9);
        font: inherit;
        text-decoration: underline;
        cursor: pointer;
      }
      .car__controls {
        position: absolute;
        right: 12px;
        left: 12px;
        bottom: 12px;
        display: flex;
        gap: 6px;
        align-items: center;
        justify-content: flex-end;
      }
      .car__btn {
        width: 44px;
        height: 44px;
        flex: none;
        display: grid;
        place-items: center;
        border-radius: 50%;
        border: 1px solid var(--arc-line, #263056);
        background: rgb(10 13 24 / 75%);
        color: var(--arc-paper, #eef2ff);
        cursor: pointer;
      }
      .car__pause {
        width: 10px;
        height: 12px;
        border-left: 3px solid currentColor;
        border-right: 3px solid currentColor;
      }
      .car__chev {
        width: 9px;
        height: 9px;
        border-top: 2px solid currentColor;
        border-right: 2px solid currentColor;
        transform: translateX(-2px) rotate(45deg);
      }
      .car__chev--back {
        transform: translateX(2px) rotate(-135deg);
      }
      .car__dots {
        display: flex;
        align-items: center;
      }
      .car__dot {
        width: 28px;
        height: 44px;
        border: 0;
        background: none;
        padding: 0;
        cursor: pointer;
        display: grid;
        place-items: center;
      }
      .car__dot::before {
        content: '';
        width: 9px;
        height: 9px;
        border-radius: 50%;
        background: #4a5584;
      }
      .car__dot[aria-current='true']::before {
        width: 20px;
        border-radius: 5px;
        background: var(--arc-neon, #33f2d9);
        box-shadow: 0 0 10px rgb(51 242 217 / 60%);
      }
      .car a:focus-visible,
      .car button:focus-visible {
        outline: 3px solid var(--arc-amber, #ffc233);
        outline-offset: 2px;
      }
      /* Folded phones (iPhone Duo folded, ~390 px): art on top, copy under it. */
      @media (max-width: 560px) {
        .car__viewport {
          aspect-ratio: auto;
          min-height: 0;
          display: grid;
        }
        .car__slide {
          position: relative;
          grid-area: 1 / 1;
          display: grid;
          grid-template-rows: 180px auto;
        }
        .car__art {
          position: relative;
          grid-row: 1;
          height: 180px;
        }
        .car__shade {
          inset: 0 0 auto;
          height: 180px;
          background: linear-gradient(0deg, #070a14 0%, transparent 60%);
        }
        .car__copy {
          position: relative;
          grid-row: 2;
          width: 100%;
          padding: 4px 16px 68px;
        }
        .car__controls {
          justify-content: center;
        }
      }
      @media (prefers-reduced-motion: no-preference) {
        .car__slide {
          transition:
            opacity 600ms ease,
            visibility 600ms;
        }
        .car__slide.is-on .car__art {
          animation: car-drift 7s ease-out both;
        }
      }
      @keyframes car-drift {
        from {
          transform: scale(1.06);
        }
        to {
          transform: scale(1);
        }
      }
    `,
  ],
})
export class ArcadeCarouselComponent implements OnInit {
  private readonly zone = inject(NgZone);
  private readonly doc = inject(DOCUMENT);
  private readonly destroyRef = inject(DestroyRef);

  /** Every cabinet; the carousel picks and orders its own `attractOrder`. */
  readonly games = input.required<readonly ApiArcadeGame[]>();
  /** "High scores" on a slide: the page opens that cabinet's board. */
  readonly board = output<ApiArcadeGame>();

  protected readonly slides = computed(() => attractOrder(this.games()));
  protected readonly index = signal(0);
  /** The slide on show, kept in range if the cabinet list shrinks. */
  protected readonly at = computed(() => this.index() % Math.max(1, this.slides().length));
  /** Pressed Pause (or asked the OS for less motion). Only the Play button clears it. */
  protected readonly paused = signal(false);
  protected readonly hover = signal(false);
  protected readonly focus = signal(false);
  private readonly hidden = signal(false);
  /** True while it is advancing on its own. */
  protected readonly moving = computed(
    () =>
      !this.paused() &&
      !this.hover() &&
      !this.focus() &&
      !this.hidden() &&
      this.slides().length > 1,
  );
  private swipeX: number | null = null;

  ngOnInit(): void {
    const win = this.doc.defaultView;
    if (win?.matchMedia?.('(prefers-reduced-motion: reduce)').matches) this.paused.set(true);
    const onVisibility = (): void => this.hidden.set(this.doc.visibilityState === 'hidden');
    this.doc.addEventListener('visibilitychange', onVisibility);
    // The timer runs outside Angular's zone so the page still settles (tests, e2e);
    // the signal update schedules the redraw.
    const timer = this.zone.runOutsideAngular(() =>
      setInterval(() => {
        if (this.moving()) this.step(1);
      }, SLIDE_MS),
    );
    this.destroyRef.onDestroy(() => {
      clearInterval(timer);
      this.doc.removeEventListener('visibilitychange', onVisibility);
    });
  }

  protected art(game: ApiArcadeGame): string {
    return artFor(game);
  }

  protected category(c: ArcadeCategory): string {
    return CATEGORY_LABEL[c] ?? c;
  }

  protected pad(score: number): string {
    return String(score).padStart(3, '0');
  }

  protected toggle(): void {
    this.paused.update((p) => !p);
  }

  /** Prev / next from a button: a person chose, so the loop stops. */
  protected go(delta: number): void {
    this.paused.set(true);
    this.step(delta);
  }

  protected show(i: number): void {
    this.paused.set(true);
    this.index.set(i);
  }

  protected onKey(event: KeyboardEvent): void {
    if (event.key === 'ArrowRight') this.go(1);
    else if (event.key === 'ArrowLeft') this.go(-1);
    else return;
    event.preventDefault();
  }

  protected swipeStart(event: PointerEvent): void {
    this.swipeX = event.pointerType === 'mouse' ? null : event.clientX;
  }

  protected swipeEnd(event: PointerEvent): void {
    if (this.swipeX === null) return;
    const dx = event.clientX - this.swipeX;
    this.swipeX = null;
    if (Math.abs(dx) > 40) this.go(dx < 0 ? 1 : -1);
  }

  private step(delta: number): void {
    const n = this.slides().length;
    if (n) this.index.set((this.at() + delta + n) % n);
  }
}
