import { ChangeDetectionStrategy, Component, computed, input, output, signal } from '@angular/core';
import { type QuestionBlock, type SlideAnswer, gradeLocally } from '@assurance/lms-core';

/** Grades an answer. The learner app asks the server; without one the preview grades here. */
export type SlideGrader = (blockId: string, choiceIds: string[]) => Promise<SlideAnswer>;

/**
 * A question written on a slide. The learner picks an answer and presses "Check"; a
 * right first answer earns the question's XP. A wrong one can be tried again (for no
 * XP) until it is right, then the right answers and the explanation show.
 *
 * In the editor (`editable`) it shows what the author wrote, with the right answers
 * ticked, and does nothing when clicked.
 */
@Component({
  selector: 'assurance-slide-question',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @let q = question();
    <fieldset class="q" [disabled]="editable() || solved() || busy()">
      <legend class="q__prompt">
        <span [class.q__empty]="!q.prompt">{{
          q.prompt || (editable() ? 'Type your question' : '')
        }}</span>
        @if (q.xp > 0) {
          <span class="q__xp" aria-label="Worth {{ q.xp }} XP">+{{ q.xp }} XP</span>
        }
      </legend>
      <p class="q__hint">{{ q.multiple ? 'Choose all that apply.' : 'Choose one answer.' }}</p>
      <div class="q__choices">
        @for (c of q.choices; track c.id) {
          <label
            class="q__choice"
            [class.q__choice--picked]="picked().has(c.id)"
            [class.q__choice--right]="isRight(c.id)"
          >
            <input
              [type]="q.multiple ? 'checkbox' : 'radio'"
              [name]="'q-' + q.id"
              [checked]="picked().has(c.id) || (editable() && isRight(c.id))"
              (change)="toggle(c.id)"
            />
            <span [class.q__empty]="!c.text">{{ c.text || (editable() ? 'Answer' : '') }}</span>
            @if (isRight(c.id)) {
              <span class="q__tick" aria-label="Right answer">✓</span>
            }
          </label>
        }
      </div>
      @if (!editable() && !solved()) {
        <button
          type="button"
          class="q__check"
          [disabled]="picked().size === 0 || busy()"
          (click)="check()"
        >
          {{ busy() ? 'Checking…' : 'Check my answer' }}
        </button>
      }
    </fieldset>
    <div class="q__feedback" aria-live="polite">
      @if (error()) {
        <p class="q__msg q__msg--wrong">{{ error() }}</p>
      } @else if (solved()) {
        <p class="q__msg q__msg--right">
          ✅ {{ firstTry() ? 'Right first time!' : 'That’s it!' }}
          @if (xpEarned() > 0) {
            <strong class="q__earned">+{{ xpEarned() }} XP</strong>
          }
        </p>
        @if (explain()) {
          <p class="q__explain">{{ explain() }}</p>
        }
      } @else if (tried()) {
        <p class="q__msg q__msg--wrong">Not quite. Have another look and try again.</p>
      }
    </div>
  `,
  styles: [
    `
      :host {
        display: block;
      }
      .q {
        border: 0;
        margin: 0;
        padding: 0;
        display: flex;
        flex-direction: column;
        gap: 1cqw;
        min-width: 0;
      }
      .q__prompt {
        display: flex;
        gap: 0.6em;
        align-items: baseline;
        font-weight: 700;
        padding: 0;
        font-size: 1.15em;
      }
      .q__xp {
        font-size: 0.7em;
        font-weight: 700;
        background: #fde68a;
        color: #78350f;
        border-radius: 999px;
        padding: 0.15em 0.6em;
        white-space: nowrap;
      }
      .q__hint {
        margin: 0;
        opacity: 0.75;
        font-size: 0.85em;
      }
      .q__choices {
        display: grid;
        gap: 0.8cqw;
      }
      .q__choice {
        display: flex;
        align-items: center;
        gap: 0.7em;
        padding: 0.6em 0.9em;
        border: 2px solid rgb(100 116 139 / 0.45);
        border-radius: 10px;
        background: rgb(255 255 255 / 0.92);
        color: #111827;
        cursor: pointer;
      }
      .q__choice input {
        width: 1.2em;
        height: 1.2em;
        accent-color: #2563eb;
      }
      .q__choice--picked {
        border-color: #2563eb;
      }
      .q__choice--right {
        border-color: #16a34a;
        background: #dcfce7;
      }
      .q__tick {
        margin-left: auto;
        color: #15803d;
        font-weight: 800;
      }
      .q__check {
        align-self: flex-start;
        border: 0;
        border-radius: 999px;
        padding: 0.55em 1.4em;
        background: #2563eb;
        color: #fff;
        font: inherit;
        font-weight: 700;
        cursor: pointer;
      }
      .q__check:disabled {
        opacity: 0.5;
        cursor: default;
      }
      .q__feedback:empty {
        display: none;
      }
      .q__msg {
        margin: 0.6cqw 0 0;
        font-weight: 700;
        padding: 0.5em 0.8em;
        border-radius: 8px;
        color: #111827;
      }
      .q__msg--right {
        background: #dcfce7;
      }
      .q__msg--wrong {
        background: #fee2e2;
      }
      .q__earned {
        margin-left: 0.5em;
        color: #92400e;
      }
      .q__explain {
        margin: 0.6cqw 0 0;
        padding: 0.5em 0.8em;
        border-left: 4px solid #16a34a;
        background: rgb(255 255 255 / 0.92);
        color: #111827;
        border-radius: 6px;
      }
      .q__empty {
        opacity: 0.45;
        font-style: italic;
      }
    `,
  ],
})
export class SlideQuestionComponent {
  readonly question = input.required<QuestionBlock>();
  readonly editable = input(false);
  /** What the learner already did on this question (from an earlier visit). */
  readonly state = input<SlideAnswer | null>(null);
  readonly grader = input<SlideGrader | null>(null);
  readonly answered = output<SlideAnswer>();

  protected readonly picked = signal<ReadonlySet<string>>(new Set());
  protected readonly busy = signal(false);
  protected readonly error = signal<string | null>(null);
  private readonly latest = signal<SlideAnswer | null>(null);

  private readonly current = computed(() => this.latest() ?? this.state());
  protected readonly solved = computed(() => this.current()?.solved ?? false);
  protected readonly tried = computed(() => (this.current()?.attempts ?? 0) > 0);
  protected readonly firstTry = computed(() => this.current()?.firstCorrect ?? false);
  protected readonly xpEarned = computed(() => this.current()?.xpAwarded ?? 0);
  protected readonly explain = computed(() => this.current()?.explain ?? '');
  private readonly rightIds = computed(
    () =>
      new Set(
        this.editable()
          ? (this.question().correct ?? [])
          : (this.current()?.correctChoiceIds ?? []),
      ),
  );

  protected isRight(choiceId: string): boolean {
    return (this.editable() || this.solved()) && this.rightIds().has(choiceId);
  }

  protected toggle(choiceId: string): void {
    if (this.editable() || this.solved()) return;
    this.error.set(null);
    const next = new Set(this.question().multiple ? this.picked() : []);
    if (this.question().multiple && next.has(choiceId)) next.delete(choiceId);
    else next.add(choiceId);
    this.picked.set(next);
  }

  protected async check(): Promise<void> {
    const q = this.question();
    const chosen = q.choices.map((c) => c.id).filter((id) => this.picked().has(id));
    if (!chosen.length || this.busy()) return;
    this.busy.set(true);
    this.error.set(null);
    try {
      const grader = this.grader();
      const result = grader ? await grader(q.id, chosen) : this.gradeHere(q, chosen);
      this.latest.set(result);
      if (!result.solved) this.picked.set(new Set());
      this.answered.emit(result);
    } catch {
      this.error.set('We couldn’t check your answer. Check your connection and try again.');
    } finally {
      this.busy.set(false);
    }
  }

  /** The editor's preview: graded in the browser, nothing saved, no XP paid. */
  private gradeHere(q: QuestionBlock, chosen: string[]): SlideAnswer {
    const before = this.current();
    const correct = gradeLocally(q, chosen);
    const firstCorrect = before ? before.firstCorrect : correct;
    return {
      blockId: q.id,
      correct,
      firstCorrect,
      solved: correct || (before?.solved ?? false),
      attempts: (before?.attempts ?? 0) + 1,
      xpAwarded: before ? before.xpAwarded : correct ? q.xp : 0,
      correctChoiceIds: correct ? (q.correct ?? []) : [],
      explain: q.explain ?? '',
      award: null,
    };
  }
}
