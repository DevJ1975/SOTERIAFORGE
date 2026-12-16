import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  NgZone,
  PLATFORM_ID,
  afterNextRender,
  inject,
  signal,
  viewChild,
  viewChildren,
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import { RouterLink } from '@angular/router';
import { HERO_SLIDES, PROOF } from '../core/site-content';
import type { HeroScene } from './hero-scene';
import { prefersReducedMotion } from './motion.directives';
import { OtisDock } from './otis-dock.service';

const SLIDE_MS = 6500;

/**
 * Full-bleed hero: subdued, cross-fading video loops of the floor (posters first, so the
 * page paints instantly), a three.js layer of embers, aisle and shield on top, and the
 * pitch. Video and WebGL only start in the browser, and not at all with reduced motion.
 */
@Component({
  selector: 'sf-hero',
  standalone: true,
  imports: [RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="hero" #root aria-labelledby="hero-title">
      <div class="hero__media" aria-hidden="true">
        @for (slide of slides; track slide.video; let i = $index) {
          <div class="hero__slide" [class.is-active]="active() === i">
            <img [src]="slide.poster" alt="" [attr.fetchpriority]="i === 0 ? 'high' : null" />
            @if (motion()) {
              <video
                #vid
                muted
                playsinline
                loop
                preload="none"
                [attr.poster]="slide.poster"
                [src]="slide.video"
              ></video>
            }
          </div>
        }
        <canvas class="hero__scene" #scene></canvas>
        <div class="hero__shade"></div>
      </div>

      <div class="hero__content site-wrap">
        <p class="eyebrow eyebrow--light">Safety training LMS · Built for the floor</p>
        <h1 id="hero-title" class="hero__title">
          Safety training your crew will <span class="ember-text">actually finish.</span>
        </h1>
        <p class="hero__lede">
          The safety training LMS with OSHA-aligned courses, 3D simulators, live classes, crew games
          and audit-ready reports. One platform, on every screen from the training room TV to the
          phone in a vest pocket.
        </p>
        <div class="hero__ctas">
          <a class="site-btn site-btn--ember site-btn--lg" routerLink="/demo">Book a live demo</a>
          <a class="site-btn site-btn--glass site-btn--lg" routerLink="/" fragment="tour">
            <span aria-hidden="true">▶</span> Watch the 4-min tour
          </a>
        </div>
        <p class="hero__trust">
          Free 90-day trial after your demo · No credit card ·
          <button type="button" class="link-btn" (click)="dock.welcome()">
            <span aria-hidden="true">🔊</span> Hear Otis say hi
          </button>
        </p>
        <ul class="hero__proof" aria-label="Highlights">
          @for (p of proof; track p.value) {
            <li>
              <strong>{{ p.value }}</strong
              ><span>{{ p.label }}</span>
            </li>
          }
        </ul>
      </div>
      <a
        class="hero__scroll"
        routerLink="/"
        fragment="industries"
        aria-label="Scroll to learn more"
      >
        <span></span>
      </a>
    </section>
  `,
})
export class HeroComponent {
  protected readonly dock = inject(OtisDock);
  protected readonly slides = HERO_SLIDES;
  protected readonly proof = PROOF;
  protected readonly active = signal(0);
  /** Videos and WebGL only in a browser without reduced motion. */
  protected readonly motion = signal(false);

  private readonly root = viewChild.required<ElementRef<HTMLElement>>('root');
  private readonly canvas = viewChild.required<ElementRef<HTMLCanvasElement>>('scene');
  private readonly videos = viewChildren<ElementRef<HTMLVideoElement>>('vid');

  constructor() {
    if (!isPlatformBrowser(inject(PLATFORM_ID))) return;
    const zone = inject(NgZone);
    const destroy = inject(DestroyRef);
    let scene: HeroScene | null = null;
    let timer: ReturnType<typeof setInterval> | undefined;
    let stopped = false;
    const cleanups: (() => void)[] = [];

    afterNextRender(() => {
      if (prefersReducedMotion()) return;
      // Save-data and very slow connections keep the still photos.
      const conn = (navigator as { connection?: { saveData?: boolean; effectiveType?: string } })
        .connection;
      const lite = !!conn?.saveData || /2g/.test(conn?.effectiveType ?? '');
      if (!lite) this.motion.set(true);

      const play = (i: number) => {
        const vids = this.videos();
        vids.forEach((v, n) => {
          const el = v.nativeElement;
          if (n === i) {
            el.preload = 'auto';
            el.play().catch(() => undefined);
          } else if (!el.paused) {
            setTimeout(() => el.pause(), 1600);
          }
        });
      };
      queueMicrotask(() => play(0));
      timer = setInterval(() => {
        if (document.hidden) return;
        const next = (this.active() + 1) % this.slides.length;
        this.active.set(next);
        play(next);
      }, SLIDE_MS);

      // three.js is loaded on demand so it never weighs on the first paint.
      void import('./hero-scene').then(({ createHeroScene }) => {
        if (stopped) return;
        zone.runOutsideAngular(() => {
          scene = createHeroScene(this.canvas().nativeElement);
        });
      });

      const root = this.root().nativeElement;
      zone.runOutsideAngular(() => {
        const move = (e: PointerEvent) => {
          const r = root.getBoundingClientRect();
          scene?.setPointer(
            ((e.clientX - r.left) / r.width) * 2 - 1,
            -(((e.clientY - r.top) / r.height) * 2 - 1),
          );
        };
        let frame = 0;
        const scroll = () => {
          if (frame) return;
          frame = requestAnimationFrame(() => {
            frame = 0;
            const r = root.getBoundingClientRect();
            const progress = Math.min(1, Math.max(0, -r.top / r.height));
            root.style.setProperty('--hero-progress', progress.toFixed(3));
            scene?.setScroll(progress);
            scene?.setPaused(progress >= 1);
          });
        };
        root.addEventListener('pointermove', move, { passive: true });
        globalThis.addEventListener('scroll', scroll, { passive: true });
        const visibility = () => scene?.setPaused(document.hidden);
        document.addEventListener('visibilitychange', visibility);
        cleanups.push(() => {
          root.removeEventListener('pointermove', move);
          globalThis.removeEventListener('scroll', scroll);
          document.removeEventListener('visibilitychange', visibility);
          cancelAnimationFrame(frame);
        });
      });
    });

    destroy.onDestroy(() => {
      stopped = true;
      clearInterval(timer);
      cleanups.forEach((fn) => fn());
      scene?.dispose();
    });
  }
}
