import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  PLATFORM_ID,
  computed,
  effect,
  inject,
  input,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';

export type SfTourLang = 'en' | 'es';

/** One stop on the tour. `target` is a CSS selector to spotlight; leave it out for a plain card. */
export interface SfTourStep {
  readonly target?: string;
  readonly en: { readonly title: string; readonly body: string };
  readonly es: { readonly title: string; readonly body: string };
}

/** Storage key for "this person has seen this tour" (per tour and per signed-in user). */
export function sfTourSeenKey(tourId: string, userKey: string): string {
  return `forge.tour.${tourId}.${userKey}`;
}

/**
 * The public help center for a Forge root domain: `https://www.<root>/support/help`.
 * Local dev hosts point at production's help center.
 */
export function sfHelpCenterUrl(rootDomain: string | null | undefined): string {
  let root = (rootDomain ?? '')
    .trim()
    .replace(/^https?:\/\//, '')
    .replace(/^www\./, '');
  if (!root || root === 'localhost' || root.endsWith('.localhost')) root = 'soteriaforge.online';
  return `https://www.${root}/support/help`;
}

/** Storage key for the language the person last picked in a tour. */
export const SF_TOUR_LANG_KEY = 'forge.tour.lang';

/**
 * Whether the first-login tour should start on its own.
 *
 * Never on the server, never for automated browsers or crawlers (keeps e2e runs clean),
 * and never twice for the same person on the same device. `?tour=1` forces it (the Help
 * links and demos use it); `?tour=0` turns it off.
 */
export function shouldStartTour(opts: {
  seenKey: string;
  search: string;
  userAgent: string;
  webdriver: boolean;
  local: Pick<Storage, 'getItem'> | null;
}): boolean {
  const flag = new URLSearchParams(opts.search).get('tour');
  if (flag === '1') return true;
  if (flag === '0') return false;
  if (opts.webdriver) return false;
  if (/bot|crawl|spider|slurp|lighthouse|headless/i.test(opts.userAgent)) return false;
  try {
    return !opts.local?.getItem(opts.seenKey);
  } catch {
    // Storage blocked: don't nag on every page load.
    return false;
  }
}

/** The tour's starting language: last pick, else Spanish for Spanish-language devices. */
export function initialTourLang(
  local: Pick<Storage, 'getItem'> | null,
  languages: readonly string[],
): SfTourLang {
  try {
    const saved = local?.getItem(SF_TOUR_LANG_KEY);
    if (saved === 'en' || saved === 'es') return saved;
  } catch {
    // ignore
  }
  return languages[0]?.toLowerCase().startsWith('es') ? 'es' : 'en';
}

interface Spot {
  top: number;
  left: number;
  width: number;
  height: number;
}

const UI = {
  en: {
    of: 'of',
    back: 'Back',
    next: 'Next',
    done: 'Got it',
    skip: 'Skip tour',
    help: 'Help center',
    label: 'Getting started tour',
  },
  es: {
    of: 'de',
    back: 'Atrás',
    next: 'Siguiente',
    done: 'Entendido',
    skip: 'Saltar recorrido',
    help: 'Centro de ayuda',
    label: 'Recorrido de inicio',
  },
} as const;

/**
 * A short, skippable first-login walkthrough over a Forge app.
 *
 * - Starts once per person per device (`userKey`, e.g. the member uid, so a shared iPad
 *   shows it to each worker the first time *they* sign in). Replay with `start()` or by
 *   opening any page with `?tour=1`.
 * - Each step can spotlight an element by CSS selector. A selector that matches nothing
 *   visible (hidden on this screen size, page not loaded) just shows the card, so steps
 *   never break on a folded phone.
 * - The card sits at the bottom of the screen, or the top when the spotlight is in the
 *   lower half, and scrolls inside itself when the screen is short (iPhone Duo folded and
 *   sideways is 466 pt tall). Respects safe areas and prefers-reduced-motion.
 * - English and Spanish, with a toggle in the card. Escape skips; Tab stays in the card.
 * - Waits for the Trainovations intro splash to finish before it opens.
 */
@Component({
  selector: 'sf-first-run-tour',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    '(document:keydown)': 'onKey($event)',
    '(window:resize)': 'measure()',
  },
  template: `
    @if (open()) {
      <div class="sf-tour" [attr.lang]="lang()">
        @if (spot(); as s) {
          <div
            class="sf-tour__spot"
            aria-hidden="true"
            [style.top.px]="s.top"
            [style.left.px]="s.left"
            [style.width.px]="s.width"
            [style.height.px]="s.height"
          ></div>
        } @else {
          <div class="sf-tour__dim" aria-hidden="true"></div>
        }
        <div
          #card
          class="sf-tour__card"
          [class.sf-tour__card--top]="cardOnTop()"
          role="dialog"
          aria-modal="true"
          [attr.aria-label]="ui().label"
          aria-describedby="sf-tour-body"
        >
          <div class="sf-tour__bar">
            <span class="sf-tour__count">{{ index() + 1 }} {{ ui().of }} {{ steps().length }}</span>
            <div class="sf-tour__lang" role="group" aria-label="Language / Idioma">
              <button
                type="button"
                lang="en"
                [attr.aria-pressed]="lang() === 'en'"
                (click)="setLang('en')"
              >
                EN
              </button>
              <button
                type="button"
                lang="es"
                [attr.aria-pressed]="lang() === 'es'"
                (click)="setLang('es')"
              >
                ES
              </button>
            </div>
          </div>
          <h2 #heading class="sf-tour__title" tabindex="-1">{{ step()[lang()].title }}</h2>
          <p id="sf-tour-body" class="sf-tour__body">{{ step()[lang()].body }}</p>
          <div class="sf-tour__dots" aria-hidden="true">
            @for (s of steps(); track $index) {
              <span [class.on]="$index === index()"></span>
            }
          </div>
          <div class="sf-tour__actions">
            <button type="button" class="sf-tour__link" (click)="finish()">{{ ui().skip }}</button>
            @if (helpHref() && last()) {
              <a class="sf-tour__link" [href]="helpLink()" target="_blank" rel="noopener">{{
                ui().help
              }}</a>
            }
            <span class="sf-tour__spacer"></span>
            @if (index() > 0) {
              <button type="button" class="sf-tour__btn sf-tour__btn--ghost" (click)="go(-1)">
                {{ ui().back }}
              </button>
            }
            <button type="button" class="sf-tour__btn" (click)="last() ? finish() : go(1)">
              {{ last() ? ui().done : ui().next }}
            </button>
          </div>
        </div>
      </div>
    }
  `,
  styles: [
    `
      .sf-tour {
        position: fixed;
        inset: 0;
        z-index: 2147482000; /* under the intro splash, over everything else */
        font-family: var(--sf-font-body, system-ui, sans-serif);
      }
      .sf-tour__dim {
        position: absolute;
        inset: 0;
        background: rgba(16, 19, 24, 0.55);
      }
      .sf-tour__spot {
        position: absolute;
        border-radius: 14px;
        box-shadow:
          0 0 0 3px var(--sf-flame, #f69a3c),
          0 0 0 200vmax rgba(16, 19, 24, 0.55);
        pointer-events: none;
        transition: all 0.25s ease;
      }
      .sf-tour__card {
        position: absolute;
        left: 50%;
        bottom: max(1rem, env(safe-area-inset-bottom, 0px));
        transform: translateX(-50%);
        width: min(
          28rem,
          calc(100vw - 2rem - env(safe-area-inset-left, 0px) - env(safe-area-inset-right, 0px))
        );
        max-height: calc(
          100dvh - 2rem - env(safe-area-inset-top, 0px) - env(safe-area-inset-bottom, 0px)
        );
        overflow-y: auto;
        overscroll-behavior: contain;
        box-sizing: border-box;
        padding: 1.1rem 1.2rem 1rem;
        border-radius: 18px;
        background: var(--sf-surface, #fff);
        color: var(--sf-ink, #1d2129);
        box-shadow: 0 24px 60px -12px rgba(0, 0, 0, 0.45);
      }
      .sf-tour__card--top {
        bottom: auto;
        top: max(1rem, env(safe-area-inset-top, 0px));
      }
      .sf-tour__bar {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 0.75rem;
      }
      .sf-tour__count {
        color: var(--sf-ember, #dc481b);
        font-size: 0.78rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
      }
      .sf-tour__lang {
        display: inline-flex;
        border: 1px solid var(--sf-line, #e6e1d8);
        border-radius: 999px;
        padding: 2px;
      }
      .sf-tour__lang button {
        min-width: 44px;
        min-height: 36px;
        border: 0;
        border-radius: 999px;
        background: transparent;
        color: inherit;
        font: inherit;
        font-size: 0.8rem;
        font-weight: 700;
        cursor: pointer;
      }
      .sf-tour__lang button[aria-pressed='true'] {
        background: var(--sf-charcoal, #23272f);
        color: #fff;
      }
      .sf-tour__title {
        margin: 0.6rem 0 0.35rem;
        font-size: 1.2rem;
        line-height: 1.25;
        outline: none;
      }
      .sf-tour__body {
        margin: 0;
        line-height: 1.5;
        color: var(--sf-ink-2, #4a505c);
      }
      .sf-tour__dots {
        display: flex;
        gap: 6px;
        margin: 0.9rem 0 0.2rem;
      }
      .sf-tour__dots span {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: var(--sf-line, #e6e1d8);
      }
      .sf-tour__dots span.on {
        width: 22px;
        border-radius: 4px;
        background: var(--sf-ember, #dc481b);
      }
      .sf-tour__actions {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 0.5rem;
        margin-top: 0.6rem;
      }
      .sf-tour__spacer {
        flex: 1 1 auto;
      }
      .sf-tour__btn,
      .sf-tour__link {
        min-height: 44px;
        font: inherit;
        font-weight: 700;
        cursor: pointer;
      }
      .sf-tour__btn {
        padding: 0 1.1rem;
        border: 1px solid transparent;
        border-radius: 999px;
        background: var(--sf-ember, #dc481b);
        color: #fff;
      }
      .sf-tour__btn--ghost {
        background: transparent;
        color: inherit;
        border-color: var(--sf-line, #e6e1d8);
      }
      .sf-tour__link {
        display: inline-flex;
        align-items: center;
        padding: 0 0.25rem;
        border: 0;
        background: none;
        color: var(--sf-ink-2, #4a505c);
        text-decoration: underline;
        font-size: 0.9rem;
      }
      .sf-tour button:focus-visible,
      .sf-tour a:focus-visible {
        outline: 3px solid var(--sf-flame, #f69a3c);
        outline-offset: 2px;
      }
      /* Short screens (folded + sideways): tighter card. */
      @media (max-height: 32rem) {
        .sf-tour__card {
          padding: 0.75rem 1rem;
        }
        .sf-tour__title {
          margin-top: 0.35rem;
          font-size: 1.05rem;
        }
        .sf-tour__dots {
          display: none;
        }
      }
      @media (prefers-reduced-motion: reduce) {
        .sf-tour__spot {
          transition: none;
        }
      }
    `,
  ],
})
export class SfFirstRunTourComponent {
  /** The stops, in order. */
  readonly steps = input.required<readonly SfTourStep[]>();
  /** Which tour (e.g. `learner`, `admin`); part of the "seen" key. */
  readonly tourId = input.required<string>();
  /** The signed-in person (member uid). `null` while signed out: the tour waits. */
  readonly userKey = input<string | null>(null);
  /** Extra gate from the app, e.g. "only on the dashboard". */
  readonly enabled = input(true);
  /** Help center URL; adds a link on the last step (its `/es` page in Spanish). */
  readonly helpHref = input<string | null>(null);

  private readonly browser = isPlatformBrowser(inject(PLATFORM_ID));
  private readonly host = inject(ElementRef<HTMLElement>);
  private readonly card = viewChild<ElementRef<HTMLElement>>('card');
  private readonly heading = viewChild<ElementRef<HTMLElement>>('heading');

  protected readonly open = signal(false);
  protected readonly index = signal(0);
  protected readonly lang = signal<SfTourLang>('en');
  protected readonly spot = signal<Spot | null>(null);

  protected readonly ui = computed(() => UI[this.lang()]);
  protected readonly step = computed(() => this.steps()[this.index()] ?? this.steps()[0]);
  protected readonly last = computed(() => this.index() >= this.steps().length - 1);
  protected readonly cardOnTop = computed(() => {
    const s = this.spot();
    if (!s || !this.browser) return false;
    return s.top + s.height / 2 > window.innerHeight / 2;
  });
  protected readonly helpLink = computed(() => {
    const href = this.helpHref();
    if (!href || this.lang() === 'en') return href;
    return `${href.replace(/\/+$/, '')}/es`;
  });

  private startTimer: ReturnType<typeof setTimeout> | null = null;
  private lastFocus: HTMLElement | null = null;
  private autoChecked = '';

  constructor() {
    if (this.browser) {
      this.lang.set(initialTourLang(this.storage(), navigator.languages ?? [navigator.language]));
    }

    // Auto-start once per person, when the app says the moment is right.
    effect(() => {
      const user = this.userKey();
      const enabled = this.enabled();
      const id = this.tourId();
      if (!this.browser || !user || !enabled || !this.steps().length) return;
      const key = sfTourSeenKey(id, user);
      if (this.autoChecked === key) return;
      this.autoChecked = key;
      untracked(() => {
        if (
          shouldStartTour({
            seenKey: key,
            search: location.search,
            userAgent: navigator.userAgent,
            webdriver: navigator.webdriver === true,
            local: this.storage(),
          })
        ) {
          this.startWhenClear(0);
        }
      });
    });

    // Signed out (or someone else signed in): close and let the next person get theirs.
    effect(() => {
      if (!this.userKey()) {
        untracked(() => this.close());
        this.autoChecked = '';
      }
    });

    // Re-measure the spotlight whenever the step changes.
    effect(() => {
      this.index();
      if (this.open()) untracked(() => this.measure(true));
    });

    inject(DestroyRef).onDestroy(() => {
      if (this.startTimer) clearTimeout(this.startTimer);
    });
  }

  /** Open the tour from the first step (Replay tour). */
  start(): void {
    if (!this.browser || !this.steps().length) return;
    this.lastFocus = document.activeElement as HTMLElement | null;
    this.index.set(0);
    this.open.set(true);
    this.measure(true);
    this.focusHeading();
  }

  protected go(delta: number): void {
    const next = Math.min(Math.max(this.index() + delta, 0), this.steps().length - 1);
    this.index.set(next);
    this.focusHeading();
  }

  protected setLang(lang: SfTourLang): void {
    this.lang.set(lang);
    try {
      this.storage()?.setItem(SF_TOUR_LANG_KEY, lang);
    } catch {
      // ignore
    }
  }

  /** Done or skipped: remember it for this person and close. */
  protected finish(): void {
    const user = this.userKey();
    if (user) {
      try {
        this.storage()?.setItem(sfTourSeenKey(this.tourId(), user), new Date().toISOString());
      } catch {
        // ignore
      }
    }
    this.close();
  }

  protected onKey(event: KeyboardEvent): void {
    if (!this.open()) return;
    if (event.key === 'Escape') {
      event.preventDefault();
      this.finish();
      return;
    }
    if (event.key === 'Tab') this.trapTab(event);
  }

  /** Position the spotlight on the current step's target, if it is on screen. */
  measure(scroll = false): void {
    if (!this.browser || !this.open()) return;
    const selector = this.step()?.target;
    const el = selector ? this.findVisible(selector) : null;
    if (!el) {
      this.spot.set(null);
      return;
    }
    if (scroll) {
      const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
      el.scrollIntoView({
        block: 'nearest',
        inline: 'nearest',
        behavior: reduce ? 'auto' : 'smooth',
      });
    }
    const pad = 6;
    const at = this.index();
    const read = () => {
      if (!this.open() || this.index() !== at) return; // moved on since: stale read
      const r = el.getBoundingClientRect();
      this.spot.set({
        top: r.top - pad,
        left: r.left - pad,
        width: r.width + pad * 2,
        height: r.height + pad * 2,
      });
    };
    read();
    // Smooth scrolling moves the element after this frame; read again once it settles.
    if (scroll) setTimeout(read, 350);
  }

  private findVisible(selector: string): HTMLElement | null {
    let nodes: NodeListOf<HTMLElement>;
    try {
      nodes = document.querySelectorAll<HTMLElement>(selector);
    } catch {
      return null;
    }
    for (const el of Array.from(nodes)) {
      if (this.host.nativeElement.contains(el)) continue;
      const r = el.getBoundingClientRect();
      if (r.width < 4 || r.height < 4) continue;
      const style = getComputedStyle(el);
      if (style.visibility === 'hidden' || style.display === 'none') continue;
      // Too big to be a useful spotlight (most of the screen): show the plain card.
      if (r.width * r.height > window.innerWidth * window.innerHeight * 0.7) continue;
      return el;
    }
    return null;
  }

  /** Wait for the intro splash (and the page) before opening; give up after ~20 s. */
  private startWhenClear(tries: number): void {
    this.startTimer = setTimeout(
      () => {
        this.startTimer = null;
        if (!this.userKey() || !this.enabled() || this.open()) return;
        if (document.querySelector('.sf-intro') && tries < 40) {
          this.startWhenClear(tries + 1);
          return;
        }
        this.start();
      },
      tries === 0 ? 900 : 500,
    );
  }

  private close(): void {
    if (!this.open()) return;
    this.open.set(false);
    this.spot.set(null);
    const back = this.lastFocus;
    this.lastFocus = null;
    if (back?.isConnected) setTimeout(() => back.focus(), 0);
  }

  private focusHeading(): void {
    setTimeout(() => this.heading()?.nativeElement.focus(), 0);
  }

  private trapTab(event: KeyboardEvent): void {
    const card = this.card()?.nativeElement;
    if (!card) return;
    const items = Array.from(
      card.querySelectorAll<HTMLElement>('button, a[href], [tabindex]:not([tabindex="-1"])'),
    );
    if (!items.length) return;
    const first = items[0];
    const lastItem = items[items.length - 1];
    const active = document.activeElement as HTMLElement | null;
    if (!active || !card.contains(active)) {
      event.preventDefault();
      first.focus();
    } else if (event.shiftKey && (active === first || active === this.heading()?.nativeElement)) {
      event.preventDefault();
      lastItem.focus();
    } else if (!event.shiftKey && active === lastItem) {
      event.preventDefault();
      first.focus();
    }
  }

  private storage(): Storage | null {
    try {
      return typeof localStorage === 'undefined' ? null : localStorage;
    } catch {
      return null;
    }
  }
}
