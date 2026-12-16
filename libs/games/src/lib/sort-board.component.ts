import { NgTemplateOutlet } from '@angular/common';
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
import { type ActivityGrade, type ActivityGrader, localGrader } from './activity-grade';
import {
  type CardAsset,
  LABEL_ZONES,
  type GameResult,
  type SortBucketsConfig,
  validateCardGameConfig,
} from './card-game.model';

/**
 * Drag-and-drop renderer for `sort_buckets`: cards start in a tray and are dragged
 * into labelled buckets.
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
  imports: [NgTemplateOutlet],
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (configError()) {
      <p class="sb__error" role="alert">{{ configError() }}</p>
    } @else {
      <section class="sb" [attr.aria-label]="config().title">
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
                  [attr.aria-pressed]="picked() === card.id"
                  [attr.draggable]="!done()"
                  [disabled]="done()"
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
                    [class.sb__card--right]="done() && isRight(card.id)"
                    [class.sb__card--wrong]="done() && !isRight(card.id)"
                    [attr.aria-pressed]="picked() === card.id"
                    [attr.draggable]="!done()"
                    [disabled]="done()"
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
                      <span class="sb__mark">{{ isRight(card.id) ? '✓' : '✗' }}</span>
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
            [disabled]="!allPlaced() || grading()"
            (click)="check()"
          >
            {{ grading() ? 'Checking…' : 'Check answers' }}
          </button>
        } @else {
          <p class="sb__done">{{ doneMessage() }}</p>
        }
      </section>
    }
  `,
  styles: [
    `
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
        padding: 0 0.875rem;
        border: 1px solid var(--sf-line, #d9d3c7);
        border-radius: var(--sf-radius-sm, 8px);
        background: #fff;
        color: var(--sf-ink, #1b1e23);
        font-weight: 600;
        box-shadow: 0 2px 0 rgb(27 30 35 / 0.1);
        font: inherit;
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
      /* A picture-only card keeps its word for screen readers and read-aloud. */
      .sb__sr {
        position: absolute;
        width: 1px;
        height: 1px;
        overflow: hidden;
        clip-path: inset(50%);
        white-space: nowrap;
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
export class SortBoardComponent implements OnInit {
  readonly config = input.required<SortBucketsConfig>();
  /** Grades the placements; the default grades in the browser (previews). */
  readonly grader = input<ActivityGrader | null>(null);
  /** Card id -> picture URL, for cards whose `imageUrl` is an `asset:` ref the host resolved. */
  readonly cardImages = input<Readonly<Record<string, string>>>({});
  readonly completed = output<GameResult>();

  private readonly sfx = inject(SfxService);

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
    this.sfx.preload(['select', 'correct', 'incorrect', 'lesson-complete']);
    this.placement.set(new Map(cfg.cards.map((c) => [c.id, ''])));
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

  private move(cardId: string, bucketId: string): void {
    const cfg = this.config();
    const card = cfg.cards.find((c) => c.id === cardId);
    if (!card || this.done() || this.grading()) return;
    this.placement.set(new Map(this.placement()).set(card.id, bucketId));
    this.picked.set(null);
    const bucket = cfg.buckets.find((b) => b.id === bucketId);
    const left = cfg.cards.length - cfg.cards.filter((c) => !!this.placement().get(c.id)).length;
    this.announce.set(
      `${card.label} ${bucket ? 'placed in ' + bucket.label : 'returned to the tray'}. ` +
        (left > 0 ? `${left} left.` : 'All placed. Check your answers.'),
    );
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
    this.sfx.play(correct === total ? 'lesson-complete' : 'incorrect');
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
