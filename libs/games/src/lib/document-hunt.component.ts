import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { SfxService } from '@assurance/sfx';
import {
  type DocumentSection,
  type GameResult,
  type ScenarioCardsConfig,
  validateCardGameConfig,
} from './card-game.model';

/**
 * `scenario_cards` with `mode: 'document'`: SDS Explorer. A whole safety data sheet is
 * on screen and a question sits above it ("Someone swallowed it. Where's first aid?").
 * The learner scrolls the real document and taps the section that answers it, which
 * is the skill the course teaches: go straight to the right section, fast.
 *
 * The first section tapped for each question is the answer that's graded (a wrong tap
 * says where to look, and the learner keeps going until they find it). A clock shows
 * how long the whole sheet took; it is for the learner, not the grade.
 *
 * Choices are the section ids, so the server grades it as ordinary scenario cards.
 */
@Component({
  selector: 'assurance-document-hunt',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (configError()) {
      <p class="dh__error" role="alert">{{ configError() }}</p>
    } @else {
      <section class="dh" [attr.aria-label]="config().title">
        <h2 class="dh__title">{{ config().title }}</h2>
        <p class="dh__status" role="status" aria-live="polite">{{ announce() }}</p>

        @if (!done()) {
          @if (question(); as q) {
            <div class="dh__ask">
              <p class="dh__count">
                Question {{ index() + 1 }} of {{ config().scenarios.length }}
                <span class="dh__clock" aria-hidden="true">⏱ {{ clockText() }}</span>
              </p>
              <p class="dh__prompt">{{ q.prompt }}</p>
              @if (hint()) {
                <p class="dh__hint" [class.dh__hint--right]="solved()">{{ hint() }}</p>
              }
              @if (solved()) {
                <button type="button" class="dh__action" (click)="next()">
                  {{ isLast() ? 'Finish' : 'Next question' }}
                </button>
              }
            </div>
          }
        } @else {
          <p class="dh__done">{{ doneMessage() }}</p>
        }

        <article class="dh__doc" [attr.aria-label]="doc().title">
          <header class="dh__doc-head">
            <strong>{{ doc().title }}</strong>
            @if (doc().subtitle) {
              <span>{{ doc().subtitle }}</span>
            }
          </header>
          @for (sec of doc().sections; track sec.id) {
            <section class="dh__sec" [class.dh__sec--found]="found() === sec.id">
              <button
                type="button"
                class="dh__sec-btn"
                [disabled]="done() || solved()"
                [attr.aria-label]="
                  'Section ' + sec.number + ', ' + sec.title + '. Choose this section.'
                "
                (click)="tap(sec)"
              >
                <span class="dh__sec-num">Section {{ sec.number }}</span>
                {{ sec.title }}
              </button>
              @for (line of sec.lines; track $index) {
                <p class="dh__line">{{ line }}</p>
              }
            </section>
          }
        </article>
      </section>
    }
  `,
  styles: [
    `
      .dh__title {
        margin: 0 0 0.25rem;
        font-size: 1.25rem;
      }
      .dh__status {
        position: absolute;
        width: 1px;
        height: 1px;
        overflow: hidden;
        clip: rect(0, 0, 0, 0);
      }
      /* The question stays in view while the learner scrolls the sheet below it. */
      .dh__ask {
        position: sticky;
        top: 0;
        z-index: 1;
        padding: 0.75rem 1rem;
        margin-bottom: 0.75rem;
        border-radius: var(--assurance-radius, 0.5rem);
        background: #0f172a;
        color: #fff;
      }
      .dh__count {
        display: flex;
        justify-content: space-between;
        margin: 0;
        font-size: 0.8125rem;
        opacity: 0.85;
      }
      .dh__clock {
        font-variant-numeric: tabular-nums;
      }
      .dh__prompt {
        margin: 0.25rem 0 0;
        font-size: 1.0625rem;
        font-weight: 600;
      }
      .dh__hint {
        margin: 0.5rem 0 0;
        color: #fecaca;
      }
      .dh__hint--right {
        color: #bbf7d0;
      }
      .dh__action {
        margin-top: 0.5rem;
        min-height: 2.75rem;
        padding: 0 1.25rem;
        border: 0;
        border-radius: var(--assurance-radius, 0.5rem);
        background: #fff;
        color: #0f172a;
        font: inherit;
        font-weight: 600;
        cursor: pointer;
      }
      .dh__doc {
        border: 1px solid var(--assurance-border, #d1d5db);
        border-radius: var(--assurance-radius, 0.5rem);
        background: #fff;
        font-family: Georgia, 'Times New Roman', serif;
      }
      .dh__doc-head {
        display: flex;
        flex-direction: column;
        padding: 0.75rem 1rem;
        border-bottom: 2px solid #111;
      }
      .dh__sec {
        padding: 0.5rem 1rem 0.75rem;
        border-bottom: 1px solid #e5e7eb;
      }
      .dh__sec--found {
        background: #ecfdf5;
      }
      .dh__sec-btn {
        display: block;
        width: 100%;
        min-height: 2.75rem;
        margin: 0 0 0.25rem;
        padding: 0.375rem 0.5rem;
        border: 1px solid transparent;
        border-radius: 4px;
        background: #f3f4f6;
        text-align: left;
        font: inherit;
        font-weight: 700;
        cursor: pointer;
      }
      .dh__sec-btn:hover:not(:disabled),
      .dh__sec-btn:focus-visible {
        border-color: var(--assurance-primary, #0b5fff);
      }
      .dh__sec-num {
        margin-right: 0.5rem;
        font-family: system-ui, sans-serif;
        font-size: 0.8125rem;
        text-transform: uppercase;
      }
      .dh__line {
        margin: 0.25rem 0;
        font-size: 0.875rem;
      }
      .dh__done {
        font-weight: 600;
      }
      .dh__error {
        color: #b00020;
      }
    `,
  ],
})
export class DocumentHuntComponent implements OnInit {
  readonly config = input.required<ScenarioCardsConfig>();
  readonly completed = output<GameResult>();

  private readonly sfx = inject(SfxService);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly configError = signal<string | null>(null);
  protected readonly announce = signal('');
  protected readonly index = signal(0);
  protected readonly hint = signal('');
  protected readonly solved = signal(false);
  /** The section that answered the current question, highlighted in the sheet. */
  protected readonly found = signal<string | null>(null);
  /** Question id -> first section tapped: what gets graded. */
  private readonly first = signal<Record<string, string>>({});
  protected readonly done = signal(false);
  protected readonly doneMessage = signal('');
  private readonly seconds = signal(0);
  private clock: ReturnType<typeof setInterval> | null = null;

  protected readonly doc = computed(
    () => this.config().document ?? { title: '', sections: [] as DocumentSection[] },
  );
  protected readonly question = computed(() => this.config().scenarios[this.index()] ?? null);
  protected readonly isLast = computed(() => this.index() === this.config().scenarios.length - 1);
  protected readonly clockText = computed(() => {
    const s = this.seconds();
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
  });

  ngOnInit(): void {
    const errors = validateCardGameConfig(this.config());
    if (errors.length) {
      this.configError.set(errors[0]);
      return;
    }
    this.sfx.preload(['correct', 'incorrect', 'lesson-complete']);
    this.clock = setInterval(() => this.seconds.update((s) => s + 1), 1000);
    this.destroyRef.onDestroy(() => this.stopClock());
  }

  private stopClock(): void {
    if (this.clock !== null) clearInterval(this.clock);
    this.clock = null;
  }

  protected tap(sec: DocumentSection): void {
    const q = this.question();
    if (!q || this.solved()) return;
    if (!(q.id in this.first())) this.first.set({ ...this.first(), [q.id]: sec.id });
    const choice = q.choices.find((c) => c.id === sec.id);
    if (choice?.isCorrect) {
      this.solved.set(true);
      this.found.set(sec.id);
      this.hint.set(choice.feedback || `Right: section ${sec.number}, ${sec.title}.`);
      this.sfx.play('correct');
    } else {
      this.hint.set(choice?.feedback || `Not section ${sec.number}. Keep looking.`);
      this.sfx.play('incorrect');
    }
    this.announce.set(this.hint());
  }

  protected next(): void {
    this.solved.set(false);
    this.found.set(null);
    this.hint.set('');
    if (!this.isLast()) {
      this.index.update((i) => i + 1);
      this.announce.set(`Question ${this.index() + 1}: ${this.question()?.prompt ?? ''}`);
      return;
    }
    this.stopClock();
    const scenarios = this.config().scenarios;
    const picks = this.first();
    const correct = scenarios.filter(
      (s) => s.choices.find((c) => c.id === picks[s.id])?.isCorrect,
    ).length;
    const score = Math.round((correct / scenarios.length) * 100);
    const message = `${correct} of ${scenarios.length} found on the first tap, in ${this.clockText()} — ${score}%.`;
    this.done.set(true);
    this.doneMessage.set(message);
    this.announce.set(message);
    this.sfx.play('lesson-complete');
    this.completed.emit({
      kind: 'scenario_cards',
      totalItems: scenarios.length,
      correctCount: correct,
      score,
      responses: { choices: { ...picks } },
    });
  }
}
