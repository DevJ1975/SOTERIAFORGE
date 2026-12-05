import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { SfxService } from '@assurance/sfx';
import {
  type GameResult,
  type InspectHotspotsConfig,
  type InspectSpot,
  validateCardGameConfig,
} from './card-game.model';

type Verdict = 'ok' | 'defect';

/**
 * Point-and-click inspection: numbered spots on a picture. The learner opens each
 * spot, reads what they find, and marks it OK or Defect. When every spot is judged
 * they decide whether the equipment goes to work or comes out of service.
 *
 * The spots are real buttons, in reading order, so the activity works with a
 * keyboard and a screen reader; the same list is repeated under the picture for
 * anyone who can't use the picture at all.
 *
 * Score: the share of judgements (spots plus the final decision) that were right.
 * Putting equipment with a defect to work scores 0, whatever else was right.
 */
@Component({
  selector: 'assurance-hotspot-inspection',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (configError()) {
      <p class="hsi__error" role="alert">{{ configError() }}</p>
    } @else {
      <section class="hsi" [attr.aria-label]="config().title">
        <h2 class="hsi__title">{{ config().title }}</h2>
        <p class="hsi__status" role="status" aria-live="polite">{{ announce() }}</p>
        @if (!done()) {
          <div class="hsi__progress">
            <span>Checked {{ judgedCount() }} of {{ config().spots.length }}</span>
            <span class="hsi__ticks" aria-hidden="true">
              @for (spot of config().spots; track spot.id) {
                <i
                  [class.is-ok]="verdicts()[spot.id] === 'ok'"
                  [class.is-defect]="verdicts()[spot.id] === 'defect'"
                ></i>
              }
            </span>
          </div>
        }

        <div class="hsi__layout">
          <div class="hsi__stage">
            <img class="hsi__img" [src]="imageSrc()" [alt]="config().imageAlt" />
            @for (spot of config().spots; track spot.id; let i = $index) {
              <button
                type="button"
                class="hsi__spot"
                [class.hsi__spot--open]="openId() === spot.id"
                [class.hsi__spot--ok]="verdicts()[spot.id] === 'ok'"
                [class.hsi__spot--defect]="verdicts()[spot.id] === 'defect'"
                [style.left.%]="spot.x"
                [style.top.%]="spot.y"
                [attr.aria-label]="spotLabel(spot, i)"
                [attr.aria-expanded]="openId() === spot.id"
                (click)="open(spot)"
              >
                {{ i + 1 }}
              </button>
            }
          </div>

          <div class="hsi__panel">
            @if (openSpot(); as spot) {
              <h3 class="hsi__spot-title">{{ spot.label }}</h3>
              <p class="hsi__finding">{{ spot.finding }}</p>
              @if (!done()) {
                <div class="hsi__verdicts" role="group" [attr.aria-label]="'Judge ' + spot.label">
                  <button
                    type="button"
                    class="hsi__btn hsi__btn--ok"
                    [attr.aria-pressed]="verdicts()[spot.id] === 'ok'"
                    (click)="judge(spot, 'ok')"
                  >
                    ✓ OK
                  </button>
                  <button
                    type="button"
                    class="hsi__btn hsi__btn--defect"
                    [attr.aria-pressed]="verdicts()[spot.id] === 'defect'"
                    (click)="judge(spot, 'defect')"
                  >
                    ⚠ Defect
                  </button>
                </div>
              } @else {
                <p class="hsi__answer">
                  {{ spot.defect ? 'This was a defect.' : 'This was OK.' }}
                  {{ wasRight(spot) ? 'You got it.' : 'You marked it the other way.' }}
                </p>
              }
            } @else {
              <p class="hsi__hint">Select a numbered spot on the picture to inspect it.</p>
            }

            <ol class="hsi__list">
              @for (spot of config().spots; track spot.id) {
                <li>
                  <button type="button" class="hsi__row" (click)="open(spot)">
                    <span>{{ spot.label }}</span>
                    <span class="hsi__mark">{{ rowMark(spot) }}</span>
                  </button>
                </li>
              }
            </ol>
          </div>
        </div>

        @if (!done()) {
          <div class="hsi__decide">
            <button
              type="button"
              class="hsi__btn hsi__btn--remove"
              [disabled]="!allJudged()"
              (click)="decide('remove')"
            >
              {{ config().removeLabel || 'Tag out and report' }}
            </button>
            <button
              type="button"
              class="hsi__btn hsi__btn--proceed"
              [disabled]="!allJudged()"
              (click)="decide('proceed')"
            >
              {{ config().proceedLabel || 'Begin shift' }}
            </button>
          </div>
        } @else {
          <p class="hsi__done">{{ doneMessage() }}</p>
        }
      </section>
    }
  `,
  styles: [
    `
      .hsi__title {
        margin: 0 0 0.5rem;
        font-size: 1.125rem;
      }
      /* Spoken to screen readers only: the panel beside the picture shows the same words. */
      .hsi__status {
        position: absolute;
        width: 1px;
        height: 1px;
        margin: -1px;
        padding: 0;
        overflow: hidden;
        clip: rect(0, 0, 0, 0);
        white-space: nowrap;
        border: 0;
      }
      .hsi__layout {
        display: grid;
        grid-template-columns: minmax(0, 3fr) minmax(14rem, 2fr);
        gap: 1rem;
      }
      @media (max-width: 720px) {
        .hsi__layout {
          grid-template-columns: 1fr;
        }
      }
      .hsi__stage {
        position: relative;
        align-self: start;
        border-radius: var(--sf-radius-md, 12px);
        overflow: hidden;
        background: #e5e7eb;
      }
      .hsi__img {
        display: block;
        width: 100%;
        height: auto;
      }
      .hsi__spot {
        position: absolute;
        transform: translate(-50%, -50%);
        width: 2.75rem;
        height: 2.75rem;
        border-radius: 50%;
        border: 3px solid #fff;
        background: var(--sf-charcoal, #1b1e23);
        color: #fff;
        font: inherit;
        font-weight: 700;
        cursor: pointer;
        box-shadow: 0 1px 6px rgba(0, 0, 0, 0.45);
      }
      .hsi__spot--ok {
        background: var(--sf-success, #1e9e6a);
      }
      .hsi__spot--defect {
        background: var(--sf-ember-dark, #ae3a14);
      }
      .hsi__spot--open {
        background: var(--sf-amber, #f5b82e);
        color: var(--sf-charcoal, #1b1e23);
        box-shadow:
          0 0 0 5px rgb(245 184 46 / 0.4),
          0 1px 6px rgba(0, 0, 0, 0.45);
      }
      .hsi__spot:focus-visible {
        outline: 3px solid #fff;
        outline-offset: 2px;
      }
      .hsi__panel {
        display: flex;
        flex-direction: column;
        gap: 0.5rem;
      }
      .hsi__spot-title {
        margin: 0;
        font-size: 1rem;
      }
      .hsi__finding,
      .hsi__hint,
      .hsi__answer {
        margin: 0;
      }
      .hsi__verdicts,
      .hsi__decide {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem;
      }
      .hsi__btn {
        min-height: 2.75rem;
        padding: 0 1.25rem;
        border: 2px solid transparent;
        border-radius: var(--sf-radius-md, 12px);
        color: #fff;
        font: inherit;
        font-weight: 600;
        cursor: pointer;
      }
      .hsi__btn:disabled {
        opacity: 0.5;
        cursor: not-allowed;
      }
      .hsi__btn[aria-pressed='true'] {
        border-color: #111827;
      }
      .hsi__btn--ok,
      .hsi__btn--proceed {
        background: var(--sf-success-ink, #0f5e3c);
      }
      .hsi__btn--defect,
      .hsi__btn--remove {
        background: var(--sf-ember-dark, #ae3a14);
      }
      .hsi__list {
        margin: 0.5rem 0 0;
        padding: 0;
        list-style: none;
        counter-reset: spot;
        display: flex;
        flex-direction: column;
        gap: 0.25rem;
      }
      .hsi__row {
        width: 100%;
        min-height: 2.5rem;
        display: flex;
        justify-content: space-between;
        gap: 0.75rem;
        padding: 0.25rem 0.5rem;
        border: 1px solid var(--sf-line, #e6e1d8);
        border-radius: var(--sf-radius-sm, 8px);
        background: #fff;
        color: inherit;
        font: inherit;
        text-align: left;
        cursor: pointer;
        counter-increment: spot;
      }
      .hsi__row > span:first-child::before {
        content: counter(spot) '. ';
        font-weight: 700;
      }
      .hsi__mark {
        white-space: nowrap;
        font-weight: 600;
      }
      .hsi__progress {
        display: flex;
        align-items: center;
        gap: 0.75rem;
        margin: 0 0 0.75rem;
        font-size: 0.875rem;
        font-weight: 600;
        color: var(--sf-ink-2, #4b5563);
      }
      .hsi__ticks {
        display: flex;
        gap: 4px;
        flex: 0 1 12rem;
      }
      .hsi__ticks i {
        flex: 1;
        height: 6px;
        border-radius: 3px;
        background: var(--sf-line, #e6e1d8);
      }
      .hsi__ticks i.is-ok {
        background: var(--sf-success, #1e9e6a);
      }
      .hsi__ticks i.is-defect {
        background: var(--sf-ember, #dc481b);
      }
      .hsi__decide {
        margin-top: 1rem;
      }
      .hsi__done {
        margin-top: 1rem;
        font-weight: 600;
      }
      .hsi__error {
        color: #b00020;
      }
    `,
  ],
})
export class HotspotInspectionComponent implements OnInit {
  readonly config = input.required<InspectHotspotsConfig>();
  /** The picture's URL when `config.imageUrl` is an `asset:` ref the host resolved. */
  readonly imageUrl = input<string | null>(null);
  readonly completed = output<GameResult>();

  private readonly sfx = inject(SfxService);

  protected readonly configError = signal<string | null>(null);
  protected readonly announce = signal('');
  protected readonly openId = signal<string | null>(null);
  protected readonly verdicts = signal<Record<string, Verdict>>({});
  protected readonly done = signal(false);
  protected readonly doneMessage = signal('');

  protected readonly imageSrc = computed(() => this.imageUrl() ?? this.config().imageUrl);
  protected readonly openSpot = computed(
    () => this.config().spots.find((s) => s.id === this.openId()) ?? null,
  );
  protected readonly judgedCount = computed(() => Object.keys(this.verdicts()).length);
  protected readonly allJudged = computed(() => this.judgedCount() === this.config().spots.length);

  ngOnInit(): void {
    const errors = validateCardGameConfig(this.config());
    if (errors.length > 0) {
      this.configError.set(errors[0]);
      return;
    }
    this.sfx.preload(['select', 'correct', 'incorrect', 'lesson-complete']);
  }

  protected spotLabel(spot: InspectSpot, index: number): string {
    const verdict = this.verdicts()[spot.id];
    const state = verdict === 'ok' ? ', marked OK' : verdict === 'defect' ? ', marked defect' : '';
    return `${index + 1}. ${spot.label}${state}`;
  }

  protected rowMark(spot: InspectSpot): string {
    const verdict = this.verdicts()[spot.id];
    if (!verdict) return 'Not checked';
    if (this.done()) return this.wasRight(spot) ? '✓ Right' : '✗ Wrong';
    return verdict === 'ok' ? '✓ OK' : '⚠ Defect';
  }

  protected wasRight(spot: InspectSpot): boolean {
    return (this.verdicts()[spot.id] === 'defect') === spot.defect;
  }

  protected open(spot: InspectSpot): void {
    this.openId.set(spot.id);
    this.sfx.play('select');
    this.announce.set(`${spot.label}: ${spot.finding}`);
  }

  protected judge(spot: InspectSpot, verdict: Verdict): void {
    if (this.done()) return;
    this.verdicts.set({ ...this.verdicts(), [spot.id]: verdict });
    const left = this.config().spots.length - this.judgedCount();
    this.announce.set(
      `${spot.label} marked ${verdict === 'ok' ? 'OK' : 'as a defect'}. ` +
        (left > 0 ? `${left} left to check.` : 'Everything is checked. Make your decision.'),
    );
  }

  protected decide(decision: 'remove' | 'proceed'): void {
    if (this.done() || !this.allJudged()) return;
    const spots = this.config().spots;
    const hasDefect = spots.some((s) => s.defect);
    const rightDecision = (decision === 'remove') === hasDefect;
    const rightSpots = spots.filter((s) => this.wasRight(s)).length;
    const total = spots.length + 1;
    const correct = rightSpots + (rightDecision ? 1 : 0);
    const unsafe = decision === 'proceed' && hasDefect;
    const score = unsafe ? 0 : Math.round((correct / total) * 100);

    const message = unsafe
      ? 'That truck had a defect and it went to work anyway. Any defect means tag it out and report it.'
      : !rightDecision
        ? `Nothing was wrong with it. Take equipment out of service only when you find a defect. You judged ${rightSpots} of ${spots.length} items correctly.`
        : `Right call. You judged ${rightSpots} of ${spots.length} items correctly: ${score}%.`;

    this.done.set(true);
    this.doneMessage.set(message);
    this.announce.set(message);
    this.sfx.play(unsafe || !rightDecision ? 'incorrect' : 'lesson-complete');
    this.completed.emit({
      kind: 'inspect_hotspots',
      totalItems: total,
      correctCount: correct,
      score,
    });
  }
}
