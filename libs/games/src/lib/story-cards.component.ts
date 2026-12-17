import {
  ChangeDetectionStrategy,
  Component,
  OnDestroy,
  OnInit,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { ReadAloudButtonComponent, SfxService } from '@assurance/sfx';
import {
  type GameResult,
  type ScenarioCard,
  type ScenarioCardsConfig,
  validateCardGameConfig,
} from './card-game.model';

type Choice = ScenarioCard['choices'][number];

/**
 * `scenario_cards` with `mode: 'story'`: a short branching story told one beat at a
 * time (Marco's Shift in the HazCom course).
 *
 * Each beat shows its picture and the situation. The learner chooses; the choice's
 * outcome plays out ("The brush flicks back..."), then Coach Ray's coaching line. A
 * wrong choice rewinds to the same beat so the learner sees the consequence and then
 * does it right; a right choice moves the story on.
 *
 * Only the first choice at each beat counts, the way a real shift gives you one go.
 * The server grades those first choices exactly as it grades any scenario cards
 * (forge_deck `grade_activity`), so this needs nothing new on the server.
 */
@Component({
  selector: 'assurance-story-cards',
  standalone: true,
  imports: [ReadAloudButtonComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (configError()) {
      <p class="st__error" role="alert">{{ configError() }}</p>
    } @else {
      <section class="st" [attr.aria-label]="config().title">
        <h2 class="st__title">{{ config().title }}</h2>
        <p class="st__status" role="status" aria-live="polite">{{ announce() }}</p>

        @if (!done()) {
          @if (beat(); as b) {
            <p class="st__step">Beat {{ index() + 1 }} of {{ config().scenarios.length }}</p>
            @if (picture(b); as src) {
              <img class="st__img" [src]="src" [alt]="b.imageAlt || ''" />
            }
            <p class="st__prompt" tabindex="-1">{{ b.prompt }}</p>
            @if (nowVoice(b)) {
              <!-- Coach Ray's recording reads this beat (or, once a choice is made,
                   what happened and his coaching); the device voice would talk over
                   him, so his button replaces Listen here. -->
              <button type="button" class="st__hear" (click)="hearNow(b)">Hear Coach Ray</button>
            } @else {
              <!-- Each beat can be heard: the situation, then the choices, or what
                   happened and Coach Ray's coaching once a choice is made. -->
              <assurance-read-aloud [text]="beatSpeech(b)" what="this part of the story" />
            }

            @if (picked(); as choice) {
              <div
                class="st__result"
                [class.st__result--right]="choice.isCorrect"
                [class.st__result--wrong]="!choice.isCorrect"
              >
                @if (choice.outcome) {
                  <p class="st__outcome">{{ choice.outcome }}</p>
                }
                @if (choice.feedback) {
                  <p class="st__coach"><strong>Coach Ray:</strong> {{ choice.feedback }}</p>
                }
                @if (choice.isCorrect && b.practice) {
                  <p class="st__practice"><strong>Now do it yourself:</strong> {{ b.practice }}</p>
                }
                <button
                  type="button"
                  class="st__action"
                  (click)="choice.isCorrect ? next() : rewind()"
                >
                  {{ choice.isCorrect ? (isLast() ? 'Finish' : 'Next') : 'Rewind and try again' }}
                </button>
              </div>
            } @else {
              <ul class="st__choices" role="list">
                @for (c of b.choices; track c.id) {
                  <li>
                    <button type="button" class="st__choice" (click)="choose(b, c)">
                      {{ c.text }}
                    </button>
                  </li>
                }
              </ul>
            }
          }
        } @else {
          <p class="st__done">{{ doneMessage() }}</p>
        }
      </section>
    }
  `,
  styles: [
    `
      .st__title {
        margin: 0 0 0.25rem;
        font-size: 1.25rem;
      }
      .st__status {
        position: absolute;
        width: 1px;
        height: 1px;
        overflow: hidden;
        clip: rect(0, 0, 0, 0);
      }
      .st__step {
        margin: 0 0 0.5rem;
        font-size: 0.8125rem;
        color: var(--assurance-color-text-muted, #6b7280);
      }
      .st__img {
        display: block;
        width: 100%;
        max-width: 48rem;
        aspect-ratio: 16 / 9;
        object-fit: cover;
        border-radius: var(--assurance-radius, 0.5rem);
        margin-bottom: 0.75rem;
      }
      .st__prompt {
        font-size: 1.0625rem;
        margin: 0 0 0.75rem;
      }
      .st__choices {
        list-style: none;
        margin: 0;
        padding: 0;
        display: flex;
        flex-direction: column;
        gap: 0.5rem;
      }
      .st__choice {
        width: 100%;
        min-height: 2.75rem;
        padding: 0.625rem 0.875rem;
        border: 1px solid var(--assurance-border, #d1d5db);
        border-radius: var(--assurance-radius, 0.5rem);
        background: #fff;
        text-align: left;
        font: inherit;
        cursor: pointer;
      }
      .st__choice:hover,
      .st__choice:focus-visible {
        border-color: var(--assurance-primary, #0b5fff);
      }
      .st__result {
        padding: 0.75rem 1rem;
        border-radius: var(--assurance-radius, 0.5rem);
        border-left: 4px solid;
      }
      .st__result--right {
        background: #ecfdf5;
        border-color: #10b981;
      }
      .st__result--wrong {
        background: #fef2f2;
        border-color: #dc2626;
      }
      .st__outcome {
        margin: 0 0 0.5rem;
        font-weight: 600;
      }
      .st__coach {
        margin: 0 0 0.75rem;
      }
      .st__action {
        min-height: 2.75rem;
        padding: 0 1.25rem;
        border: 0;
        border-radius: var(--assurance-radius, 0.5rem);
        background: var(--assurance-primary, #0b5fff);
        color: #fff;
        font: inherit;
        cursor: pointer;
      }
      .st__hear {
        margin: 0 0 0.75rem;
        min-height: 2.25rem;
        padding: 0 0.875rem;
        border: 1px solid var(--assurance-border, #d1d5db);
        border-radius: var(--assurance-radius, 0.5rem);
        background: #fff;
        font: inherit;
        cursor: pointer;
      }
      .st__practice {
        margin: 0 0 0.75rem;
      }
      .st__done {
        font-weight: 600;
      }
      .st__error {
        color: #b00020;
      }
    `,
  ],
})
export class StoryCardsComponent implements OnInit, OnDestroy {
  readonly config = input.required<ScenarioCardsConfig>();
  /**
   * Resolved beat media from the host (it resolves `asset:` refs): pictures by scenario
   * id, and Ray's narration under `audio:<scenario id>`.
   */
  readonly images = input<Readonly<Record<string, string>>>({});

  /** What Listen reads at a beat: before choosing, the situation and the choices;
   * after, what happened and the coaching. */
  protected beatSpeech(b: ScenarioCard): string {
    const choice = this.picked();
    if (choice) return [choice.outcome, choice.feedback].filter(Boolean).join(' ');
    return [b.prompt, ...b.choices.map((c, i) => `${i + 1}: ${c.text}.`)].join(' ');
  }
  readonly completed = output<GameResult>();

  private readonly sfx = inject(SfxService);

  protected readonly configError = signal<string | null>(null);
  protected readonly announce = signal('');
  protected readonly index = signal(0);
  /** The choice on screen at the current beat (null while the learner decides). */
  protected readonly picked = signal<Choice | null>(null);
  /** Scenario id -> the learner's first choice there: what gets graded. */
  private readonly first = signal<Record<string, string>>({});
  protected readonly done = signal(false);
  protected readonly doneMessage = signal('');

  protected readonly beat = computed(() => this.config().scenarios[this.index()] ?? null);
  protected readonly isLast = computed(() => this.index() === this.config().scenarios.length - 1);

  /** The narration playing now, so a new beat (or leaving) stops the last one. */
  private player: HTMLAudioElement | null = null;

  constructor() {
    // Ray reads each beat as it comes up. Browsers may block that before the learner
    // has touched the page; the "Hear Coach Ray" button always works.
    effect(() => {
      const b = this.beat();
      if (b && !this.done() && this.voice(b)) this.hear(b);
    });
  }

  ngOnDestroy(): void {
    this.player?.pause();
  }

  ngOnInit(): void {
    const errors = validateCardGameConfig(this.config());
    if (errors.length) this.configError.set(errors[0]);
    this.sfx.preload(['correct', 'incorrect', 'lesson-complete']);
  }

  protected picture(beat: ScenarioCard): string | null {
    const resolved = this.images()[beat.id];
    if (resolved) return resolved;
    const url = beat.imageUrl ?? '';
    return /^(https:\/\/|data:image\/)/.test(url) ? url : null;
  }

  protected voice(beat: ScenarioCard): string | null {
    const resolved = this.images()[`audio:${beat.id}`];
    if (resolved) return resolved;
    const url = beat.audioUrl ?? '';
    return /^https:\/\//.test(url) ? url : null;
  }

  /** Ray's clip for a choice's outcome and coaching, if the course recorded one. */
  protected choiceVoice(beat: ScenarioCard, choice: Choice): string | null {
    const resolved = this.images()[`audio:${beat.id}:${choice.id}`];
    if (resolved) return resolved;
    const url = choice.audioUrl ?? '';
    return /^https:\/\//.test(url) ? url : null;
  }

  /** The clip that matches what is on screen: the choice's once picked, else the beat's. */
  protected nowVoice(beat: ScenarioCard): string | null {
    const choice = this.picked();
    return choice ? this.choiceVoice(beat, choice) : this.voice(beat);
  }

  protected hear(beat: ScenarioCard): void {
    this.play(this.voice(beat));
  }

  protected hearNow(beat: ScenarioCard): void {
    this.play(this.nowVoice(beat));
  }

  private play(src: string | null): void {
    if (!src || typeof Audio === 'undefined') return;
    this.player?.pause();
    this.player = new Audio(src);
    this.player.play().catch(() => undefined);
  }

  protected choose(beat: ScenarioCard, choice: Choice): void {
    if (!(beat.id in this.first())) this.first.set({ ...this.first(), [beat.id]: choice.id });
    this.picked.set(choice);
    this.sfx.play(choice.isCorrect ? 'correct' : 'incorrect');
    this.announce.set([choice.outcome, choice.feedback].filter(Boolean).join(' '));
    // Ray reads the outcome and his coaching right after the pick (the beat's clip, if
    // still playing, stops). Without a clip the Listen button uses the device voice.
    const clip = this.choiceVoice(beat, choice);
    if (clip) this.play(clip);
    else this.player?.pause();
  }

  /** A wrong call: back to the same moment to make it right. */
  protected rewind(): void {
    this.picked.set(null);
    this.announce.set('Rewound. Try that moment again.');
  }

  protected next(): void {
    this.picked.set(null);
    this.player?.pause();
    if (!this.isLast()) {
      this.index.update((i) => i + 1);
      this.announce.set(`Beat ${this.index() + 1}.`);
      return;
    }
    const scenarios = this.config().scenarios;
    const choices = this.first();
    const correct = scenarios.filter(
      (s) => s.choices.find((c) => c.id === choices[s.id])?.isCorrect,
    ).length;
    const score = Math.round((correct / scenarios.length) * 100);
    const message = `Shift over. You made ${correct} of ${scenarios.length} calls right the first time — ${score}%.`;
    this.done.set(true);
    this.doneMessage.set(message);
    this.announce.set(message);
    this.sfx.play('lesson-complete');
    this.completed.emit({
      kind: 'scenario_cards',
      totalItems: scenarios.length,
      correctCount: correct,
      score,
      responses: { choices: { ...choices } },
    });
  }
}
