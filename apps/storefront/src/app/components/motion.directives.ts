import {
  DestroyRef,
  Directive,
  ElementRef,
  NgZone,
  PLATFORM_ID,
  afterNextRender,
  inject,
  input,
  numberAttribute,
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';

export function prefersReducedMotion(): boolean {
  return !!globalThis.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
}

/** Fades and lifts an element in the first time it scrolls into view. */
@Directive({ selector: '[sfReveal]', standalone: true, host: { class: 'reveal' } })
export class RevealDirective {
  /** Delay in ms, for staggering siblings. */
  readonly sfReveal = input(0, { transform: (v: unknown) => numberAttribute(v, 0) });

  constructor() {
    const el = inject(ElementRef<HTMLElement>).nativeElement as HTMLElement;
    if (!isPlatformBrowser(inject(PLATFORM_ID))) return;
    const destroy = inject(DestroyRef);
    afterNextRender(() => {
      const delay = Number(this.sfReveal()) || 0;
      if (delay) el.style.transitionDelay = `${delay}ms`;
      if (prefersReducedMotion() || typeof IntersectionObserver !== 'function') {
        el.classList.add('is-in');
        return;
      }
      const io = new IntersectionObserver(
        (entries) => {
          for (const e of entries) {
            if (e.isIntersecting) {
              el.classList.add('is-in');
              io.disconnect();
            }
          }
        },
        { rootMargin: '0px 0px -8% 0px', threshold: 0.12 },
      );
      io.observe(el);
      destroy.onDestroy(() => io.disconnect());
    });
  }
}

/**
 * Parallax: moves the element vertically at `speed` × its distance from the middle of
 * the viewport (positive = slower than the page, so it feels further away).
 */
@Directive({ selector: '[sfParallax]', standalone: true })
export class ParallaxDirective {
  readonly sfParallax = input(0.12, { transform: (v: unknown) => numberAttribute(v, 0.12) });

  constructor() {
    const el = inject(ElementRef<HTMLElement>).nativeElement as HTMLElement;
    if (!isPlatformBrowser(inject(PLATFORM_ID))) return;
    const zone = inject(NgZone);
    const destroy = inject(DestroyRef);
    afterNextRender(() => {
      if (prefersReducedMotion()) return;
      let frame = 0;
      const update = () => {
        frame = 0;
        const rect = el.parentElement?.getBoundingClientRect() ?? el.getBoundingClientRect();
        const mid = rect.top + rect.height / 2 - globalThis.innerHeight / 2;
        el.style.transform = `translate3d(0, ${(-mid * this.sfParallax()).toFixed(1)}px, 0)`;
      };
      const onScroll = () => {
        if (!frame) frame = requestAnimationFrame(update);
      };
      zone.runOutsideAngular(() => {
        globalThis.addEventListener('scroll', onScroll, { passive: true });
        globalThis.addEventListener('resize', onScroll, { passive: true });
        update();
      });
      destroy.onDestroy(() => {
        globalThis.removeEventListener('scroll', onScroll);
        globalThis.removeEventListener('resize', onScroll);
        cancelAnimationFrame(frame);
      });
    });
  }
}

/** Subtle 3D tilt toward the pointer, for product screenshots. */
@Directive({ selector: '[sfTilt]', standalone: true })
export class TiltDirective {
  constructor() {
    const el = inject(ElementRef<HTMLElement>).nativeElement as HTMLElement;
    if (!isPlatformBrowser(inject(PLATFORM_ID))) return;
    const zone = inject(NgZone);
    const destroy = inject(DestroyRef);
    afterNextRender(() => {
      if (prefersReducedMotion() || !globalThis.matchMedia?.('(hover: hover)').matches) return;
      const move = (e: PointerEvent) => {
        const r = el.getBoundingClientRect();
        const x = (e.clientX - r.left) / r.width - 0.5;
        const y = (e.clientY - r.top) / r.height - 0.5;
        el.style.transform = `perspective(1200px) rotateY(${(x * 6).toFixed(2)}deg) rotateX(${(-y * 6).toFixed(2)}deg)`;
      };
      const leave = () => (el.style.transform = '');
      zone.runOutsideAngular(() => {
        el.addEventListener('pointermove', move);
        el.addEventListener('pointerleave', leave);
      });
      destroy.onDestroy(() => {
        el.removeEventListener('pointermove', move);
        el.removeEventListener('pointerleave', leave);
      });
    });
  }
}
