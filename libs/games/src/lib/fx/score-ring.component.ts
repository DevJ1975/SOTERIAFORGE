import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  OnDestroy,
  OnInit,
  computed,
  inject,
  input,
  signal,
} from '@angular/core';
import { SfxService } from '@assurance/sfx';
import { FxBurstService } from './fx-burst.service';
import { countUp } from './motion';

/**
 * The results moment for a game or quiz: a ring that fills to the score while the
 * number counts up with a soft ticking, then lands with a sound and, if the learner
 * passed, confetti. Perfect scores get the gold ring and the bigger shower.
 *
 * It is the show, not the message: the host still prints and announces the score in
 * words, so the ring is hidden from screen readers.
 */
@Component({
  selector: 'forge-score-ring',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div
      class="ring"
      [class.ring--pass]="passed() && landed()"
      [class.ring--perfect]="perfect() && landed()"
      [class.ring--landed]="landed()"
      aria-hidden="true"
    >
      <svg viewBox="0 0 120 120" class="ring__svg">
        <defs>
          <linearGradient [attr.id]="gradId" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" class="ring__stop-a" />
            <stop offset="100%" class="ring__stop-b" />
          </linearGradient>
        </defs>
        <circle class="ring__track" cx="60" cy="60" r="52" />
        <circle
          class="ring__fill"
          cx="60"
          cy="60"
          r="52"
          [attr.stroke]="'url(#' + gradId + ')'"
          [attr.stroke-dasharray]="circumference"
          [attr.stroke-dashoffset]="offset()"
        />
      </svg>
      <div class="ring__label">
        <span class="ring__num">{{ shown() }}<small>%</small></span>
        <span class="ring__word">{{ word() }}</span>
      </div>
    </div>
  `,
  styles: [
    `
      :host {
        display: inline-block;
      }
      .ring {
        position: relative;
        width: 8.5rem;
        height: 8.5rem;
        --ring-a: #dc481b;
        --ring-b: #f5b82e;
      }
      .ring--pass {
        --ring-a: #1e9e6a;
        --ring-b: #5fd39b;
      }
      .ring--perfect {
        --ring-a: #f5b82e;
        --ring-b: #ffe08a;
      }
      .ring__svg {
        width: 100%;
        height: 100%;
        transform: rotate(-90deg);
        filter: drop-shadow(0 6px 14px rgb(27 30 35 / 0.18));
      }
      .ring__stop-a {
        stop-color: var(--ring-a);
      }
      .ring__stop-b {
        stop-color: var(--ring-b);
      }
      .ring__track {
        fill: var(--sf-surface, #fff);
        stroke: var(--sf-line, #e6e1d8);
        stroke-width: 10;
      }
      .ring__fill {
        fill: none;
        stroke-width: 10;
        stroke-linecap: round;
      }
      .ring__label {
        position: absolute;
        inset: 0;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        line-height: 1;
      }
      .ring__num {
        font-size: 2.25rem;
        font-weight: 800;
        letter-spacing: -0.02em;
        color: var(--sf-ink, #1b1e23);
        font-variant-numeric: tabular-nums;
      }
      .ring__num small {
        font-size: 0.5em;
        margin-left: 1px;
      }
      .ring__word {
        margin-top: 0.35rem;
        font-size: 0.75rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: var(--sf-ink-2, #4b5563);
      }
      .ring--landed {
        animation: ring-land 520ms cubic-bezier(0.2, 1.4, 0.4, 1);
      }
      .ring--perfect.ring--landed .ring__svg {
        filter: drop-shadow(0 0 18px rgb(245 184 46 / 0.65));
      }
      @keyframes ring-land {
        0% {
          transform: scale(1);
        }
        40% {
          transform: scale(1.09);
        }
        100% {
          transform: scale(1);
        }
      }
      @media (prefers-reduced-motion: reduce) {
        .ring--landed {
          animation: none;
        }
      }
    `,
  ],
})
export class ScoreRingComponent implements OnInit, OnDestroy {
  /** 0 to 100. */
  readonly score = input.required<number>();
  readonly passed = input(false);
  /** Whether to play sound and throw confetti when it lands (off for re-renders). */
  readonly celebrate = input(true);
  /** Wait this long before counting (lets a game finish revealing its cards first). */
  readonly delay = input(0);

  private readonly sfx = inject(SfxService);
  private readonly fx = inject(FxBurstService);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private stop: () => void = () => undefined;
  private wait: ReturnType<typeof setTimeout> | null = null;

  protected readonly gradId = `ring-${Math.random().toString(36).slice(2, 9)}`;
  protected readonly circumference = 2 * Math.PI * 52;
  protected readonly shown = signal(0);
  protected readonly landed = signal(false);
  protected readonly perfect = computed(() => this.score() >= 100);
  protected readonly offset = computed(
    () => this.circumference * (1 - Math.max(0, Math.min(100, this.shown())) / 100),
  );
  // The verdict only shows once the count lands, so it never reads "Passed" at 0%.
  protected readonly word = computed(() =>
    !this.landed() ? 'Score' : this.perfect() ? 'Perfect' : this.passed() ? 'Passed' : 'Keep going',
  );

  ngOnInit(): void {
    if (this.delay() > 0) this.wait = setTimeout(() => this.run(), this.delay());
    else this.run();
  }

  private run(): void {
    this.wait = null;
    const to = Math.round(this.score());
    // Longer counts for higher scores, but never long enough to be a wait.
    const ms = 500 + to * 9;
    if (this.celebrate() && to > 0) this.sfx.play('tally', { volume: 0.45 });
    this.stop = countUp(
      to,
      ms,
      (v) => this.shown.set(v),
      () => this.land(),
    );
  }

  ngOnDestroy(): void {
    if (this.wait) clearTimeout(this.wait);
    this.stop();
  }

  private land(): void {
    this.landed.set(true);
    if (!this.celebrate()) return;
    const el = this.host.nativeElement;
    if (this.perfect()) {
      this.sfx.play('perfect');
      this.sfx.play('shimmer', { volume: 0.5 });
      this.fx.burstFrom(el, 'perfect');
    } else if (this.passed()) {
      this.sfx.play('pass');
      this.fx.burstFrom(el, 'confetti');
    } else {
      this.sfx.play('fail', { volume: 0.7 });
    }
  }
}
