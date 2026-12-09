import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  NgZone,
  PLATFORM_ID,
  computed,
  inject,
  input,
  signal,
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';

/**
 * What Otis is doing. The tutor chat maps its state onto these:
 * listening = hearing a spoken question, scan = finding sources,
 * talking = writing or reading out an answer, happy = answered,
 * alert = not sure (abstained), warn = something went wrong.
 */
export type OtisMood = 'idle' | 'listening' | 'scan' | 'talking' | 'happy' | 'alert' | 'warn';

const INK = '#F4F5F7';
const COLORS: Record<OtisMood, string> = {
  idle: '#22C9E0',
  listening: '#22C9E0',
  scan: '#22C9E0',
  talking: '#22C9E0',
  happy: '#22C9E0',
  alert: '#F5B82E',
  warn: '#FF5A3C',
};

/**
 * OTIS (Operational Task Intelligence for Safety), the SoteriaOS robot, drawn as SVG and
 * animated with requestAnimationFrame: he bobs, blinks, his mouth bars move while he
 * talks, and his eyes follow his mood. Decorative only (aria-hidden); the chat announces
 * state in text. With reduced motion he holds still and only his mood changes.
 */
@Component({
  selector: 'assurance-otis',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  styles: [
    `
      :host {
        display: inline-block;
        line-height: 0;
      }
      svg {
        width: 100%;
        height: 100%;
        overflow: visible;
      }
      .otis__face {
        transition: fill 0.3s;
      }
    `,
  ],
  host: {
    '[style.width.px]': 'size()',
    '[style.height.px]': 'size()',
    'aria-hidden': 'true',
  },
  template: `
    <svg viewBox="0 0 200 200" xmlns="http://www.w3.org/2000/svg" focusable="false">
      <defs>
        <radialGradient [attr.id]="glowId" cx="50%" cy="50%" r="50%">
          <stop offset="0" [attr.stop-color]="color()" stop-opacity=".75" />
          <stop offset="1" [attr.stop-color]="color()" stop-opacity="0" />
        </radialGradient>
      </defs>
      <g [attr.transform]="'translate(0 ' + bob() + ') rotate(' + tilt() + ' 100 165)'">
        <circle cx="100" cy="14" r="26" [attr.fill]="'url(#' + glowId + ')'" />
        <path d="M100 34 V20" [attr.stroke]="ink" stroke-width="8" stroke-linecap="round" />
        <circle cx="100" cy="14" r="8" [attr.fill]="color()" />
        <rect
          x="36"
          y="38"
          width="128"
          height="112"
          rx="26"
          fill="#0E1117"
          [attr.stroke]="ink"
          stroke-width="9"
        />
        <rect x="18" y="80" width="14" height="32" rx="6" [attr.fill]="ink" />
        <rect x="168" y="80" width="14" height="32" rx="6" [attr.fill]="ink" />
        <rect x="54" y="66" width="92" height="42" rx="16" [attr.fill]="ink" />
        @switch (mood()) {
          @case ('happy') {
            <path
              d="M68 90 Q79 76 90 90 M110 90 Q121 76 132 90"
              fill="none"
              [attr.stroke]="color()"
              stroke-width="7"
              stroke-linecap="round"
            />
          }
          @case ('warn') {
            <path d="M66 80 L92 86 V96 H66 Z" [attr.fill]="color()" />
            <path d="M134 80 L108 86 V96 H134 Z" [attr.fill]="color()" />
          }
          @case ('scan') {
            <rect x="66" y="83" width="26" height="8" rx="4" [attr.fill]="color()" />
            <rect x="108" y="83" width="26" height="8" rx="4" [attr.fill]="color()" />
            <rect
              [attr.x]="scanX()"
              y="69"
              width="2.2"
              height="36"
              [attr.fill]="color()"
              opacity=".85"
            />
          }
          @default {
            @for (eye of eyes(); track $index) {
              <rect
                [attr.x]="eye.x"
                [attr.y]="eye.y"
                [attr.width]="eye.w"
                [attr.height]="eye.h"
                [attr.rx]="eye.r"
                [attr.fill]="color()"
              />
            }
          }
        }
        @for (bar of mouth(); track $index) {
          <rect
            [attr.x]="bar.x"
            [attr.y]="bar.y"
            width="16"
            [attr.height]="bar.h"
            rx="3.5"
            [attr.fill]="color()"
            [attr.opacity]="bar.o"
          />
        }
        <path
          d="M80 150 V166 M120 150 V166"
          [attr.stroke]="ink"
          stroke-width="8"
          stroke-linecap="round"
        />
      </g>
    </svg>
  `,
})
export class OtisComponent {
  readonly mood = input<OtisMood>('idle');
  /** Width and height in CSS pixels. */
  readonly size = input(96);

  protected readonly ink = INK;
  protected readonly glowId = `otis-glow-${Math.random().toString(36).slice(2, 9)}`;
  protected readonly color = computed(() => COLORS[this.mood()]);

  /** Seconds since Otis appeared; drives every animation. */
  private readonly t = signal(0);
  private readonly blink = signal(1);

  protected readonly bob = computed(() => Math.sin(this.t() * 1.85) * 4);
  protected readonly tilt = computed(() =>
    this.mood() === 'alert'
      ? -6
      : this.mood() === 'listening'
        ? 8
        : this.mood() === 'happy'
          ? Math.sin(this.t() * 6) * 3
          : 0,
  );
  protected readonly scanX = computed(() => 58 + 84 * ((this.t() / 1.1) % 1));

  protected readonly eyes = computed(() => {
    const alert = this.mood() === 'alert';
    const w = alert ? 30 : 26;
    const h = Math.max((alert ? 26 : 18) * this.blink(), 1.5);
    return [79, 121].map((cx) => ({ x: cx - w / 2, y: 87 - h / 2, w, h, r: Math.min(7, h / 2) }));
  });

  protected readonly mouth = computed(() => {
    const t = this.t();
    const mood = this.mood();
    let levels: number[];
    if (mood === 'talking') {
      levels = [
        0.35 + 0.65 * Math.abs(Math.sin(t * 11)),
        0.3 + 0.7 * Math.abs(Math.sin(t * 14 + 1)),
        0.35 + 0.65 * Math.abs(Math.sin(t * 9 + 2)),
      ];
    } else if (mood === 'listening') {
      levels = [0.05, 0.05, 0.05];
    } else if (mood === 'happy') {
      levels = [0.5, 0.7, 0.5].map((v) => v * Math.abs(Math.sin(t * 9)));
    } else {
      levels = [
        0.12 + 0.12 * Math.abs(Math.sin(t * 2.1)),
        0.1 + 0.14 * Math.abs(Math.sin(t * 2.9 + 1)),
        0.12 + 0.1 * Math.abs(Math.sin(t * 1.7 + 2)),
      ];
    }
    return levels.map((v, i) => {
      const h = 7 + 22 * v;
      return { x: 68 + 24 * i, y: 128 - h / 2, h, o: 0.55 + 0.45 * v };
    });
  });

  constructor() {
    if (!isPlatformBrowser(inject(PLATFORM_ID))) return;
    if (globalThis.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return;
    if (typeof requestAnimationFrame !== 'function') return;
    const start = performance.now();
    let nextBlink = 2;
    let frame = 0;
    const tick = (now: number) => {
      const t = (now - start) / 1000;
      this.t.set(t);
      if (t > nextBlink) {
        const phase = (t - nextBlink) / 0.22;
        this.blink.set(phase >= 1 ? 1 : 1 - Math.abs(Math.sin(Math.PI * phase)) * 0.92);
        if (phase >= 1) nextBlink = t + 2.5 + Math.random() * 3;
      }
      frame = requestAnimationFrame(tick);
    };
    // Outside the zone: an endless animation must not keep the app "unstable".
    inject(NgZone).runOutsideAngular(() => {
      frame = requestAnimationFrame(tick);
    });
    inject(DestroyRef).onDestroy(() => cancelAnimationFrame(frame));
  }
}
