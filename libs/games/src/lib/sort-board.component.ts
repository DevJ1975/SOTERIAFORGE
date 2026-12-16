import { NgTemplateOutlet } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  OnDestroy,
  OnInit,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { SfxService } from '@assurance/sfx';
import { type ActivityGrade, type ActivityGrader, localGrader } from './activity-grade';
import {
  type CardAsset,
  LABEL_ZONES,
  type GameResult,
  type SortBucketsConfig,
  validateCardGameConfig,
} from './card-game.model';
import { startDragLift } from './fx/drag-lift';
import { FxBurstService } from './fx/fx-burst.service';
import { prefersReducedMotion } from './fx/motion';
import { ScoreRingComponent } from './fx/score-ring.component';

/** The tray's drop-zone id (bucket ids are the config's, the tray has none). */
const TRAY = '__tray';
/** Gap between cards turning green or red when the answers are revealed (the CSS
 * animation delays use the same 110ms). */
const REVEAL_MS = 110;

/**
 * Drag-and-drop renderer for `sort_buckets`: cards start in a tray and are dragged
 * into labelled buckets.
 *
 * It is built to feel like handling real cards: a card lifts and tilts in your hand
 * (mouse or finger, see `startDragLift`), boxes glow as it passes over, it lands with
 * a soft snap and a puff of sparks, and the check reveals each card in turn before
 * the score ring counts up. Landing effects are the same for every box, so nothing
 * hints at right or wrong before the learner checks.
 *
 * Dragging is never the only way: selecting a card (click, Enter or Space) and then
 * a bucket moves it too, which is how keyboard, switch and screen-reader users play.
 * Scoring matches `AccessibleCardGameComponent` (share of cards in a correct bucket).
 *
 * Grading is the `grader`'s job: the learner app passes one that sends the placements
 * to the server, which grades them with `forge_deck` (learners' copies carry no answer
 * key). Without one, the board grades in the browser, for the editor's preview.
 */
@Component({
  selector: 'assurance-sort-board',
  imports: [NgTemplateOutlet, ScoreRingComponent],
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (configError()) {
      <p class="sb__error" role="alert">{{ configError() }}</p>
    } @else {
      <section class="sb" [class.sb--dragging]="dragging()" [attr.aria-label]="config().title">
        <h2 class="sb__title">{{ config().title }}</h2>
        <p class="sb__help">
          Drag each card into a box. Or select a card, then select the box it belongs in.
        </p>
        <p class="sb__status" role="status" aria-live="polite">{{ announce() }}</p>
        @if (!done()) {
          <div class="sb__progress">
            <span>{{ placedCount() }} of {{ config().cards.length }} placed</span>
            <span class="sb__ticks" aria-hidden="true">
              @for (card of config().cards; track card.id; let i = $index) {
                <i [class.is-on]="i < placedCount()"></i>
              }
            </span>
          </div>
        }

        <div
          class="sb__tray"
          data-drop-zone="__tray"
          [class.sb__zone--over]="over() === ''"
          (dragover)="allow($event, '')"
          (dragleave)="over.set(null)"
          (drop)="drop($event, '')"
        >
          <button
            type="button"
            class="sb__zone-btn"
            [disabled]="!picked() || done()"
            (click)="place('')"
          >
            Cards to sort
          </button>
          <ul class="sb__cards" role="list">
            @for (card of cardsIn(''); track card.id) {
              <li>
                <button
                  type="button"
                  class="sb__card"
                  [class.sb__card--picked]="picked() === card.id"
                  [class.sb__card--land]="landed() === card.id"
                  [attr.aria-pressed]="picked() === card.id"
                  [disabled]="done()"
                  (pointerdown)="lift($event, card)"
                  (dragstart)="drag($event, card)"
                  (click)="pick(card)"
                >
                  @if (imageFor(card); as src) {
                    <img
                      class="sb__img"
                      [class.sb__img--contain]="card.imageFit === 'contain'"
                      [src]="src"
                      alt=""
                    />
                  }
                  <span [class.sb__sr]="card.pictureOnly && !!imageFor(card)">{{
                    card.label
                  }}</span>
                </button>
              </li>
            } @empty {
              <li class="sb__empty">All cards are placed.</li>
            }
          </ul>
        </div>

        <!-- Label Bench draws the parts of one label inside a border, and the leftovers
             tray sits below it, outside the label. -->
        <div class="sb__buckets" [class.sb__buckets--label]="isLabel()">
          @for (bucket of mainBuckets(); track bucket.id) {
            <ng-container *ngTemplateOutlet="bucketBox; context: { $implicit: bucket }" />
          }
        </div>
        @if (trayBuckets().length) {
          <div class="sb__leftovers">
            @for (bucket of trayBuckets(); track bucket.id) {
              <ng-container *ngTemplateOutlet="bucketBox; context: { $implicit: bucket }" />
            }
          </div>
        }

        <ng-template #bucketBox let-bucket>
          <div
            class="sb__bucket"
            [attr.data-drop-zone]="bucket.id"
            [attr.data-zone]="isLabel() ? bucket.zone : null"
            [class.sb__zone--over]="over() === bucket.id"
            (dragover)="allow($event, bucket.id)"
            (dragleave)="over.set(null)"
            (drop)="drop($event, bucket.id)"
          >
            <button
              type="button"
              class="sb__zone-btn"
              [disabled]="!picked() || done()"
              [attr.aria-label]="bucketLabel(bucket.label)"
              (click)="place(bucket.id)"
            >
              @if (bucketImage(bucket); as src) {
                <!-- The box's own picture (the bin, the cabinet) so it reads without
                     words; the label under it stays as the name. -->
                <img class="sb__bucket-img" [src]="src" alt="" />
              }
              {{ bucket.label }}
            </button>
            <ul class="sb__cards" role="list">
              @for (card of cardsIn(bucket.id); track card.id) {
                <li>
                  <button
                    type="button"
                    class="sb__card"
                    [class.sb__card--picked]="picked() === card.id"
                    [class.sb__card--land]="landed() === card.id"
                    [class.sb__card--right]="done() && isRight(card.id)"
                    [class.sb__card--wrong]="done() && !isRight(card.id)"
                    [style.--i]="revealOrder(card.id)"
                    [attr.aria-pressed]="picked() === card.id"
                    [disabled]="done()"
                    (pointerdown)="lift($event, card)"
                    (dragstart)="drag($event, card)"
                    (click)="pick(card)"
                  >
                    @if (imageFor(card); as src) {
                      <img
                        class="sb__img"
                        [class.sb__img--contain]="card.imageFit === 'contain'"
                        [src]="src"
                        alt=""
                      />
                    }
                    <span [class.sb__sr]="card.pictureOnly && !!imageFor(card)">{{
                      card.label
                    }}</span>
                    @if (done()) {
                      <span class="sb__mark" aria-hidden="true">{{
                        isRight(card.id) ? '✓' : '✗'
                      }}</span>
                      <span class="sb__sr">{{ isRight(card.id) ? '(right)' : '(wrong)' }}</span>
                    }
                  </button>
                </li>
              }
            </ul>
          </div>
        </ng-template>

        @if (!done()) {
          @if (gradeError()) {
            <p class="sb__error" role="alert">{{ gradeError() }}</p>
          }
          <button
            type="button"
            class="sb__action"
            [class.sb__action--ready]="allPlaced() && !grading()"
            [disabled]="!allPlaced() || grading()"
            (click)="check()"
          >
            {{ grading() ? 'Checking…' : 'Check answers' }}
          </button>
        } @else {
          <div class="sb__result">
            <forge-score-ring
              [score]="resultScore()"
              [passed]="resultPassed()"
              [delay]="ringDelay()"
            />
            <p class="sb__done">{{ doneMessage() }}</p>
          </div>
        }
      </section>
    }
  `,
  styles: [
    `
      /* ---- Premium look: a warm workbench, cards with weight, glowing boxes ---- */
      .sb {
        position: relative;
        padding: 1.25rem;
        border-radius: 18px;
        background: radial-gradient(120% 80% at 0% 0%, rgb(245 184 46 / 0.08), transparent 60%),
          linear-gradient(180deg, #fbfaf7 0%, #f3efe7 100%);
        box-shadow:
          inset 0 1px 0 rgb(255 255 255 / 0.9),
          0 1px 2px rgb(27 30 35 / 0.06),
          0 12px 32px rgb(27 30 35 / 0.06);
      }
      .sb__sr {
        position: absolute;
        width: 1px;
        height: 1px;
        overflow: hidden;
        clip-path: inset(50%);
        white-space: nowrap;
      }
      .sb__card {
        position: relative;
        touch-action: none;
        user-select: none;
        -webkit-user-select: none;
        -webkit-touch-callout: none;
        transition:
          transform 180ms cubic-bezier(0.2, 0.8, 0.2, 1),
          box-shadow 180ms ease,
          opacity 160ms ease;
      }
      .sb__card:not(:disabled):hover {
        transform: translateY(-2px);
        box-shadow:
          0 1px 0 rgb(255 255 255 / 0.9) inset,
          0 6px 14px rgb(27 30 35 / 0.12),
          0 2px 4px rgb(27 30 35 / 0.08);
      }
      .sb__card:not(:disabled):active {
        transform: translateY(0) scale(0.98);
      }
      .sb__card:focus-visible {
        outline: 3px solid rgb(220 72 27 / 0.55);
        outline-offset: 2px;
      }
      /* The placeholder left behind while its copy is in the air. */
      .sb__card.fx-lifted {
        opacity: 0.32;
        transform: scale(0.96);
        box-shadow: none;
        border-style: dashed;
      }
      /* Just landed: a little drop-and-settle, like a card set down on the bench. */
      .sb__card--land {
        animation: sb-land 420ms cubic-bezier(0.2, 1.3, 0.4, 1);
      }
      @keyframes sb-land {
        0% {
          transform: translateY(-10px) scale(1.1);
          box-shadow: 0 16px 30px rgb(27 30 35 / 0.22);
        }
        55% {
          transform: translateY(1px) scale(0.97);
        }
        100% {
          transform: none;
        }
      }
      .sb__card--picked {
        animation: sb-pulse 1.4s ease-in-out infinite;
      }
      @keyframes sb-pulse {
        0%,
        100% {
          box-shadow: 0 0 0 0 rgb(245 184 46 / 0.55);
        }
        50% {
          box-shadow: 0 0 0 6px rgb(245 184 46 / 0);
        }
      }
      .sb__tray,
      .sb__bucket {
        transition:
          transform 160ms cubic-bezier(0.2, 0.8, 0.2, 1),
          border-color 160ms ease,
          background-color 160ms ease,
          box-shadow 160ms ease;
      }
      .sb__bucket {
        background: rgb(255 255 255 / 0.6);
      }
      /* While a card is in the air every box breathes, so the learner sees where it can go. */
      .sb--dragging .sb__bucket,
      .sb--dragging .sb__tray {
        border-color: rgb(245 184 46 / 0.7);
        animation: sb-breathe 1.6s ease-in-out infinite;
      }
      @keyframes sb-breathe {
        0%,
        100% {
          box-shadow: 0 0 0 0 rgb(245 184 46 / 0);
        }
        50% {
          box-shadow: 0 0 0 4px rgb(245 184 46 / 0.18);
        }
      }
      .sb .sb__zone--over {
        transform: scale(1.015);
        border-style: solid;
        border-color: var(--sf-amber, #f5b82e);
        background: #fff8e6;
        box-shadow:
          0 0 0 4px rgb(245 184 46 / 0.25),
          0 12px 26px rgb(245 184 46 / 0.22);
        animation: none;
      }
      /* The reveal: one card at a time (--i is its turn), green with a pop or red with
         a shake. Cards wait looking neutral until their turn comes. */
      .sb .sb__card--right {
        animation: sb-right 460ms cubic-bezier(0.2, 1.4, 0.4, 1) both;
        animation-delay: calc(var(--i, 0) * 110ms);
      }
      .sb .sb__card--wrong {
        animation: sb-wrong 460ms ease both;
        animation-delay: calc(var(--i, 0) * 110ms);
      }
      @keyframes sb-right {
        0% {
          transform: scale(1);
          background: #fff;
          border-color: var(--sf-line, #d9d3c7);
        }
        45% {
          transform: scale(1.08);
          box-shadow: 0 0 0 6px rgb(30 158 106 / 0.18);
        }
        100% {
          transform: scale(1);
          background: var(--sf-success-soft, #e6f6ef);
          border-color: var(--sf-success, #1e9e6a);
          box-shadow: 0 0 0 2px rgb(30 158 106 / 0.18);
        }
      }
      @keyframes sb-wrong {
        0% {
          transform: none;
          background: #fff;
          border-color: var(--sf-line, #d9d3c7);
        }
        20% {
          transform: translateX(-5px);
        }
        40% {
          transform: translateX(5px);
        }
        60% {
          transform: translateX(-3px);
        }
        80% {
          transform: translateX(2px);
        }
        100% {
          transform: none;
          background: #fef2f2;
          border-color: #dc2626;
        }
      }
      .sb__card--right .sb__mark,
      .sb__card--wrong .sb__mark {
        display: inline-grid;
        place-items: center;
        width: 1.35rem;
        height: 1.35rem;
        border-radius: 50%;
        color: #fff;
        font-size: 0.8rem;
        vertical-align: middle;
        animation: sb-mark 320ms cubic-bezier(0.2, 1.6, 0.4, 1) both;
        animation-delay: calc(var(--i, 0) * 110ms + 120ms);
      }
      .sb__card--right .sb__mark {
        background: var(--sf-success, #1e9e6a);
      }
      .sb__card--wrong .sb__mark {
        background: #dc2626;
      }
      @keyframes sb-mark {
        from {
          transform: scale(0);
        }
        to {
          transform: scale(1);
        }
      }
      .sb__ticks i {
        transition:
          background-color 220ms ease,
          transform 220ms cubic-bezier(0.2, 1.4, 0.4, 1);
      }
      .sb__ticks i.is-on {
        transform: scaleY(1.35);
        background: linear-gradient(90deg, var(--sf-ember, #dc481b), var(--sf-amber, #f5b82e));
      }
      .sb__action {
        position: relative;
        overflow: hidden;
        background: linear-gradient(180deg, #e8562a, var(--sf-ember, #dc481b));
        box-shadow:
          0 1px 0 rgb(255 255 255 / 0.25) inset,
          0 6px 16px rgb(220 72 27 / 0.3);
        transition:
          transform 140ms ease,
          box-shadow 140ms ease;
      }
      .sb__action:not(:disabled):hover {
        transform: translateY(-1px);
        box-shadow:
          0 1px 0 rgb(255 255 255 / 0.25) inset,
          0 10px 22px rgb(220 72 27 / 0.36);
      }
      /* Every card placed: one shine sweeps across the button to say "your move". */
      .sb__action--ready::after {
        content: '';
        position: absolute;
        inset: 0;
        background: linear-gradient(
          100deg,
          transparent 30%,
          rgb(255 255 255 / 0.45) 50%,
          transparent 70%
        );
        transform: translateX(-120%);
        animation: sb-shine 900ms 150ms ease forwards;
      }
      @keyframes sb-shine {
        to {
          transform: translateX(120%);
        }
      }
      .sb__result {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 1rem 1.5rem;
        margin-top: 1.25rem;
        padding: 1rem 1.25rem;
        border-radius: 16px;
        background: var(--sf-surface, #fff);
        box-shadow: 0 8px 24px rgb(27 30 35 / 0.08);
        animation: sb-rise 420ms cubic-bezier(0.2, 0.8, 0.2, 1) both;
      }
      .sb__result .sb__done {
        flex: 1 1 14rem;
        margin: 0;
      }
      @keyframes sb-rise {
        from {
          opacity: 0;
          transform: translateY(12px);
        }
      }
      @media (prefers-reduced-motion: reduce) {
        .sb *,
        .sb {
          animation: none !important;
          transition: none !important;
        }
        .sb .sb__card--right {
          background: var(--sf-success-soft, #e6f6ef);
          border-color: var(--sf-success, #1e9e6a);
        }
        .sb .sb__card--wrong {
          background: #fef2f2;
          border-color: #dc2626;
        }
      }

      /* A picture card: the photo on top, its label underneath (the label is the
         accessible name, so the picture itself is decorative). */
      .sb__img {
        display: block;
        width: 100%;
        max-width: 11rem;
        aspect-ratio: 4 / 3;
        object-fit: cover;
        border-radius: 6px;
        margin: 0 auto 0.375rem;
        pointer-events: none;
      }
      /* Symbols (a pictogram diamond) are shown whole rather than cropped like photos. */
      .sb__img--contain {
        aspect-ratio: 1;
        max-width: 6rem;
        object-fit: contain;
        background: #fff;
      }
      /* Label Bench: the boxes become the parts of one shipping label, top to bottom,
         with a tray below it for the cards that don't belong on a label. */
      .sb__buckets.sb__buckets--label {
        display: flex;
        flex-direction: column;
        gap: 0;
        border: 3px solid #111;
        border-radius: 4px;
        background: #fff;
        padding: 0;
      }
      .sb__buckets--label .sb__bucket {
        min-height: 4.5rem;
        border: 0;
        border-bottom: 1px dashed #9ca3af;
        border-radius: 0;
        background: #fff;
      }
      .sb__buckets--label .sb__bucket[data-zone='signal'] .sb__zone-btn {
        font-weight: 800;
        text-transform: uppercase;
        letter-spacing: 0.04em;
      }
      .sb__buckets--label .sb__bucket[data-zone='pictograms'] .sb__cards {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem;
      }
      .sb__leftovers {
        margin-top: 1rem;
      }
      .sb__leftovers .sb__bucket {
        border: 2px dashed #9ca3af;
        border-radius: 6px;
        background: #f3f4f6;
      }
      .sb__title {
        margin: 0 0 0.25rem;
        font-size: 1.125rem;
      }
      .sb__help {
        margin: 0 0 0.25rem;
        font-size: 0.875rem;
      }
      /* Spoken to screen readers only; the board itself shows where each card is. */
      .sb__status {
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
      .sb__progress {
        display: flex;
        align-items: center;
        gap: 0.75rem;
        margin: 0.5rem 0 0.75rem;
        font-size: 0.875rem;
        font-weight: 600;
        color: var(--sf-ink-2, #4b5563);
      }
      .sb__ticks {
        display: flex;
        gap: 4px;
        flex: 0 1 12rem;
      }
      .sb__ticks i {
        flex: 1;
        height: 6px;
        border-radius: 3px;
        background: var(--sf-line, #e6e1d8);
      }
      .sb__ticks i.is-on {
        background: var(--sf-ember, #dc481b);
      }
      .sb__tray,
      .sb__bucket {
        border: 2px dashed var(--sf-line, #cfc8ba);
        border-radius: var(--sf-radius-md, 12px);
        padding: 0.75rem;
        min-height: 5.5rem;
      }
      .sb__zone--over {
        border-color: var(--sf-amber, #f5b82e);
        background: #fff8e6;
      }
      .sb__buckets {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(12rem, 1fr));
        gap: 0.75rem;
        margin-top: 0.75rem;
      }
      .sb__error {
        margin: 0 0 0.5rem;
        color: #b00020;
        font-weight: 600;
      }
      .sb__zone-btn {
        display: block;
        width: 100%;
        min-height: 2.5rem;
        margin: 0 0 0.5rem;
        padding: 0.25rem 0.5rem;
        border: 0;
        border-radius: var(--sf-radius-sm, 8px);
        background: var(--sf-muted-bg, #f1eee7);
        color: var(--sf-ink, #1b1e23);
        font: inherit;
        font-weight: 700;
        text-align: left;
      }
      /* A card is selected: the boxes it can go in light up. */
      .sb__zone-btn:not(:disabled) {
        background: var(--sf-charcoal, #1b1e23);
        color: var(--sf-amber, #f5b82e);
        cursor: pointer;
      }
      .sb__zone-btn:disabled {
        opacity: 1;
      }
      .sb__cards {
        list-style: none;
        margin: 0;
        padding: 0;
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem;
      }
      .sb__card {
        min-height: 2.75rem;
        padding: 0.5rem 0.875rem;
        border: 1px solid rgb(27 30 35 / 0.12);
        border-radius: 10px;
        background: linear-gradient(180deg, #ffffff 0%, #faf7f1 100%);
        color: var(--sf-ink, #1b1e23);
        font: inherit;
        font-weight: 600;
        box-shadow:
          0 1px 0 rgb(255 255 255 / 0.9) inset,
          0 2px 4px rgb(27 30 35 / 0.08),
          0 6px 14px rgb(27 30 35 / 0.05);
        cursor: grab;
      }
      .sb__card--picked {
        outline: 3px solid var(--sf-amber, #f5b82e);
        outline-offset: 1px;
      }
      .sb__card--right {
        background: var(--sf-success-soft, #e6f6ef);
        border-color: var(--sf-success, #1e9e6a);
      }
      .sb__card--wrong {
        background: #fef2f2;
        border-color: #dc2626;
      }
      .sb__card:disabled {
        cursor: default;
        opacity: 1;
      }
      .sb__mark {
        margin-left: 0.375rem;
        font-weight: 700;
      }
      .sb__empty {
        font-size: 0.875rem;
        color: var(--assurance-color-text-muted, #6b7280);
      }
      .sb__action {
        margin-top: 1rem;
        min-height: 2.75rem;
        padding: 0 1.25rem;
        border: 0;
        border-radius: var(--sf-radius-md, 12px);
        background: var(--sf-ember, #dc481b);
        color: #fff;
        font: inherit;
        font-weight: 600;
        cursor: pointer;
      }
      .sb__action:disabled {
        opacity: 0.5;
        cursor: not-allowed;
      }
      .sb__bucket-img {
        display: block;
        width: 100%;
        max-width: 9rem;
        aspect-ratio: 4 / 3;
        object-fit: contain;
        margin: 0 auto 0.375rem;
        pointer-events: none;
      }
      .sb__done {
        margin-top: 1rem;
        font-weight: 600;
      }
      .sb__error {
        color: #b00020;
      }
    `,
  ],
})
export class SortBoardComponent implements OnInit, OnDestroy {
  readonly config = input.required<SortBucketsConfig>();
  /** Grades the placements; the default grades in the browser (previews). */
  readonly grader = input<ActivityGrader | null>(null);
  /** Card id -> picture URL, for cards whose `imageUrl` is an `asset:` ref the host resolved. */
  readonly cardImages = input<Readonly<Record<string, string>>>({});
  readonly completed = output<GameResult>();

  private readonly sfx = inject(SfxService);
  private readonly fx = inject(FxBurstService);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private timers: ReturnType<typeof setTimeout>[] = [];

  protected readonly configError = signal<string | null>(null);
  protected readonly announce = signal('');
  /** cardId -> bucketId; '' is the tray. */
  protected readonly placement = signal<ReadonlyMap<string, string>>(new Map());
  protected readonly picked = signal<string | null>(null);
  /** The zone a card is being dragged over ('' is the tray). */
  protected readonly over = signal<string | null>(null);
  protected readonly done = signal(false);
  protected readonly doneMessage = signal('');
  protected readonly grading = signal(false);
  protected readonly gradeError = signal<string | null>(null);
  /** The grade of the finished run: which cards were right. */
  private readonly grade = signal<ActivityGrade | null>(null);
  /** The card in the air, while one is being dragged. */
  protected readonly dragging = signal<string | null>(null);
  /** The card that just landed, for its settle animation. */
  protected readonly landed = signal<string | null>(null);
  protected readonly resultScore = computed(() => this.grade()?.score ?? 0);
  protected readonly resultPassed = computed(() => !!this.grade()?.passed);
  /** The score ring waits for the card-by-card reveal to finish. */
  protected readonly ringDelay = computed(() =>
    prefersReducedMotion() ? 0 : this.config().cards.length * REVEAL_MS + 250,
  );

  protected readonly placedCount = computed(() => {
    const p = this.placement();
    return this.config().cards.filter((c) => !!p.get(c.id)).length;
  });

  protected readonly allPlaced = computed(() => {
    const p = this.placement();
    return this.config().cards.every((c) => !!p.get(c.id));
  });

  ngOnInit(): void {
    const cfg = this.config();
    const errors = validateCardGameConfig(cfg, { requireAnswerKey: false });
    if (errors.length > 0) {
      this.configError.set(errors[0]);
      return;
    }
    this.sfx.preload([
      'select',
      'pickup',
      'hover',
      'snap',
      'drop',
      'whoosh',
      'unlock',
      'correct',
      'incorrect',
      'tally',
      'pass',
      'perfect',
      'fail',
    ]);
    this.placement.set(new Map(cfg.cards.map((c) => [c.id, ''])));
  }

  ngOnDestroy(): void {
    this.timers.forEach(clearTimeout);
  }

  protected cardsIn(bucketId: string): CardAsset[] {
    const p = this.placement();
    return this.config().cards.filter((c) => (p.get(c.id) ?? '') === bucketId);
  }

  /** Label Bench: the buckets drawn as one shipping label (`layout: 'label'`). */
  protected readonly isLabel = computed(() => this.config().layout === 'label');

  /** The boxes drawn in the main area: every bucket, or a label's parts in label order. */
  protected readonly mainBuckets = computed(() => {
    const buckets = this.config().buckets;
    if (!this.isLabel()) return buckets;
    return buckets
      .filter((b) => b.zone !== 'off')
      .sort((a, b) => this.zoneOrder(a.zone) - this.zoneOrder(b.zone));
  });

  /** Label Bench's tray for the cards that don't belong on the label. */
  protected readonly trayBuckets = computed(() =>
    this.isLabel() ? this.config().buckets.filter((b) => b.zone === 'off') : [],
  );

  /** A label zone's place, top to bottom; the leftovers tray comes last. */
  protected zoneOrder(zone: string | undefined): number {
    const i = (LABEL_ZONES as readonly string[]).indexOf(zone ?? '');
    return i < 0 ? LABEL_ZONES.length : i;
  }

  /** The card's picture: a resolved asset, or an image URL the config carries directly. */
  protected imageFor(card: { id: string; imageUrl?: string }): string | null {
    const resolved = this.cardImages()[card.id];
    if (resolved) return resolved;
    const url = card.imageUrl ?? '';
    return /^(https:\/\/|data:image\/)/.test(url) ? url : null;
  }

  /** A box's picture: resolved by the host under `bucket:<id>`, or an https URL. */
  protected bucketImage(bucket: { id: string; imageUrl?: string }): string | null {
    const resolved = this.cardImages()[`bucket:${bucket.id}`];
    if (resolved) return resolved;
    const url = bucket.imageUrl ?? '';
    return /^(https:\/\/|data:image\/)/.test(url) ? url : null;
  }

  protected bucketLabel(label: string): string {
    const card = this.config().cards.find((c) => c.id === this.picked());
    return card ? `Put ${card.label} in ${label}` : label;
  }

  protected isRight(cardId: string): boolean {
    return !!this.grade()?.items.find((i) => i.id === cardId)?.correct;
  }

  protected pick(card: CardAsset): void {
    if (this.done()) return;
    const same = this.picked() === card.id;
    this.picked.set(same ? null : card.id);
    this.sfx.play('select');
    this.announce.set(same ? '' : `${card.label} selected. Now select a box.`);
  }

  /** Moves the selected card into a bucket ('' returns it to the tray). */
  protected place(bucketId: string): void {
    const cardId = this.picked();
    if (cardId) this.move(cardId, bucketId);
  }

  /**
   * A press on a card: becomes a drag if the pointer moves, else stays a click (the
   * select-then-place way of playing). See `startDragLift`.
   */
  protected lift(event: PointerEvent, card: CardAsset): void {
    if (this.done() || this.grading()) return;
    const el = event.currentTarget as HTMLElement;
    startDragLift(event, el, {
      onLift: () => {
        this.dragging.set(card.id);
        this.picked.set(null);
        this.sfx.play('pickup', { vary: 0.05, pan: this.sfx.panFor(event.clientX) });
      },
      onOver: (zone) => {
        this.over.set(zone === null ? null : zone === TRAY ? '' : zone);
        if (zone !== null) this.sfx.play('hover', { volume: 0.35, vary: 0.08 });
      },
      onDrop: (zone, at) => {
        this.dragging.set(null);
        if (zone === null) return false;
        this.move(card.id, zone === TRAY ? '' : zone, at);
        return true;
      },
      onCancel: () => {
        this.dragging.set(null);
        this.over.set(null);
        this.sfx.play('whoosh', { volume: 0.45 });
      },
    });
  }

  protected drag(event: DragEvent, card: CardAsset): void {
    event.dataTransfer?.setData('text/plain', card.id);
    if (event.dataTransfer) event.dataTransfer.effectAllowed = 'move';
  }

  protected allow(event: DragEvent, bucketId: string): void {
    if (this.done()) return;
    event.preventDefault();
    this.over.set(bucketId);
  }

  protected drop(event: DragEvent, bucketId: string): void {
    event.preventDefault();
    this.over.set(null);
    const cardId = event.dataTransfer?.getData('text/plain');
    if (cardId) this.move(cardId, bucketId);
  }

  private move(cardId: string, bucketId: string, at?: { x: number; y: number }): void {
    const cfg = this.config();
    const card = cfg.cards.find((c) => c.id === cardId);
    if (!card || this.done() || this.grading()) return;
    const wasAllPlaced = this.allPlaced();
    this.placement.set(new Map(this.placement()).set(card.id, bucketId));
    this.picked.set(null);
    this.land(card.id, bucketId, at);
    if (!wasAllPlaced && this.allPlaced()) {
      // Last card down: the Check button wakes up with a soft latch.
      this.later(() => this.sfx.play('unlock', { volume: 0.5 }), 180);
    }
    const bucket = cfg.buckets.find((b) => b.id === bucketId);
    const left = cfg.cards.length - cfg.cards.filter((c) => !!this.placement().get(c.id)).length;
    this.announce.set(
      `${card.label} ${bucket ? 'placed in ' + bucket.label : 'returned to the tray'}. ` +
        (left > 0 ? `${left} left.` : 'All placed. Check your answers.'),
    );
  }

  /**
   * The landing: the card settles in its new box with a snap and a puff of sparks.
   * Exactly the same for every box, so it never gives away the answer.
   */
  private land(cardId: string, bucketId: string, at?: { x: number; y: number }): void {
    const point = at ?? this.zoneCentre(bucketId);
    const pan = point ? this.sfx.panFor(point.x) : 0;
    if (bucketId === '') {
      this.sfx.play('whoosh', { volume: 0.5, pan });
    } else {
      this.sfx.play('drop', { volume: 0.7, vary: 0.04, pan });
      this.sfx.play('snap', { volume: 0.55, vary: 0.05, pan });
      if (point) this.fx.burst(point.x, point.y, 'spark');
    }
    this.landed.set(cardId);
    this.later(() => {
      if (this.landed() === cardId) this.landed.set(null);
    }, 450);
  }

  private zoneCentre(bucketId: string): { x: number; y: number } | null {
    const id = bucketId === '' ? TRAY : bucketId;
    const zone = Array.from(
      this.host.nativeElement.querySelectorAll<HTMLElement>('[data-drop-zone]'),
    ).find((z) => z.getAttribute('data-drop-zone') === id);
    if (!zone) return null;
    const r = zone.getBoundingClientRect();
    return { x: r.left + r.width / 2, y: r.top + r.height / 2 };
  }

  /** The cards in the order they sit on screen: the reveal walks them in this order. */
  private readonly onScreen = computed(() => {
    const p = this.placement();
    const boxes = [...this.mainBuckets(), ...this.trayBuckets()];
    return boxes.flatMap((b) => this.config().cards.filter((c) => p.get(c.id) === b.id));
  });

  /** A card's turn in the reveal (drives its CSS animation delay). */
  protected revealOrder(cardId: string): number {
    if (prefersReducedMotion()) return 0;
    return Math.max(
      0,
      this.onScreen().findIndex((c) => c.id === cardId),
    );
  }

  /**
   * The reveal's sound track, in step with the CSS: a chime that climbs with each
   * right card in a row, a soft low note for each wrong one.
   */
  private revealSounds(grade: ActivityGrade): void {
    if (prefersReducedMotion()) return;
    let run = 0;
    this.onScreen().forEach((card, i) => {
      const right = !!grade.items.find((it) => it.id === card.id)?.correct;
      run = right ? run + 1 : 0;
      const inARow = run;
      this.later(() => {
        if (right) this.sfx.playStreak(inARow, { volume: 0.5 });
        else this.sfx.play('incorrect', { volume: 0.4 });
      }, i * REVEAL_MS);
    });
  }

  private later(fn: () => void, ms: number): void {
    this.timers.push(setTimeout(fn, ms));
  }

  protected async check(): Promise<void> {
    if (this.done() || this.grading() || !this.allPlaced()) return;
    const cfg = this.config();
    const placements = Object.fromEntries(
      cfg.cards.map((c) => [c.id, this.placement().get(c.id) ?? '']),
    );
    const responses = { placements };
    this.grading.set(true);
    this.gradeError.set(null);
    // Handled at once with `.then`: zone.js reports a rejection that a plain `await`
    // only picks up a tick later.
    const grade = await (this.grader() ?? localGrader(cfg))(responses).then(
      (g) => g,
      () => null,
    );
    this.grading.set(false);
    if (!grade) {
      this.gradeError.set('Could not check your answers. Please try again.');
      return;
    }
    const { correctCount: correct, totalItems: total } = grade;
    const score = grade.score ?? 0;
    const message =
      `You placed ${correct} of ${total} correctly: ${score}%.` +
      (grade.passed ? '' : ` You need ${grade.passMark}% to complete this lesson.`);
    this.grade.set(grade);
    this.done.set(true);
    this.doneMessage.set(message);
    this.announce.set(message);
    // The score ring plays the result sound and confetti when it lands.
    this.sfx.play('submit', { volume: 0.6 });
    this.revealSounds(grade);
    this.completed.emit({
      kind: 'sort_buckets',
      totalItems: total,
      correctCount: correct,
      score,
      responses,
      grade,
    });
  }
}
