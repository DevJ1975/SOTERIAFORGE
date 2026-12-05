import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  HostListener,
  computed,
  effect,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';
import type { Deck, SlideAnswer, Transition } from '@assurance/lms-core';
import type { SlideGrader } from './slide-question.component';
import { SlideViewComponent } from './slide-view.component';

/** The CSS class that animates a slide in. Reduced motion is handled in the styles. */
export function transitionClass(transition: Transition | undefined, forward: boolean): string {
  const t = transition ?? 'none';
  if (t === 'none') return '';
  return `deck__in--${t}${t === 'slide' && !forward ? '-back' : ''}`;
}

/**
 * Plays a deck one slide at a time: Back / Next, arrow keys, transitions, progress.
 *
 * A slide with questions holds Next until each is answered right; the XP the learner
 * earned so far shows beside the slide count.
 *

 * A slide with a recorded narration clip gets an audio player. The clip starts by
 * itself when the learner moves to the slide (browsers allow that after a click or
 * key press; on the first slide the learner presses play). "Show narration text"
 * shows the script, which is the clip's caption.
 */
@Component({
  selector: 'assurance-slide-deck-player',
  standalone: true,
  imports: [SlideViewComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (current(); as slide) {
      <div class="deck">
        <div class="deck__stage">
          @for (s of [slide]; track s.id) {
            <assurance-slide-view
              [class]="animClass()"
              [slide]="s"
              [pictures]="pictures()"
              [clip]="clips().get(s.id) ?? null"
              [questionLabel]="questionLabel()"
              [gameLabel]="gameLabel()"
              [answers]="answerMap()"
              [grader]="grader()"
              (answered)="onAnswered($event)"
            />
          }
        </div>
        @if (audioSrc(); as src) {
          <div class="deck__narration">
            <audio
              #narrationAudio
              class="deck__audio"
              controls
              preload="auto"
              [src]="src"
              aria-label="Narration for this slide"
            ></audio>
            @if (script()) {
              <button
                type="button"
                class="deck__btn deck__btn--small"
                [attr.aria-expanded]="showScript()"
                (click)="showScript.set(!showScript())"
              >
                {{ showScript() ? 'Hide narration text' : 'Show narration text' }}
              </button>
            }
          </div>
          @if (showScript() && script()) {
            <p class="deck__script">{{ script() }}</p>
          }
        }
        <div class="deck__controls">
          <button type="button" class="deck__btn" (click)="go(-1)" [disabled]="index() === 0">
            ← Back
          </button>
          <span class="deck__count" aria-live="polite">
            Slide {{ index() + 1 }} of {{ slides().length }}
            @if (xpEarned() > 0) {
              <span class="deck__xp">⭐ {{ xpEarned() }} XP</span>
            }
          </span>
          @if (index() < slides().length - 1) {
            <button
              type="button"
              class="deck__btn deck__btn--primary"
              (click)="go(1)"
              [disabled]="waiting()"
              [attr.aria-describedby]="waiting() ? 'deck-wait' : null"
            >
              Next →
            </button>
          } @else {
            <button
              type="button"
              class="deck__btn deck__btn--primary"
              (click)="finished.emit()"
              [disabled]="waiting()"
              [attr.aria-describedby]="waiting() ? 'deck-wait' : null"
            >
              {{ finishLabel() }}
            </button>
          }
        </div>
        @if (waiting()) {
          <p id="deck-wait" class="deck__wait">Answer the question to carry on.</p>
        }
        <div
          class="deck__progress"
          role="progressbar"
          [attr.aria-valuenow]="index() + 1"
          [attr.aria-valuemax]="slides().length"
          aria-label="Progress"
        >
          <span [style.width.%]="((index() + 1) / slides().length) * 100"></span>
        </div>
      </div>
    } @else {
      <p>This lesson has no slides yet.</p>
    }
  `,
  styles: [
    `
      .deck {
        display: flex;
        flex-direction: column;
        gap: 12px;
      }
      .deck__stage {
        overflow: hidden;
        border-radius: 12px;
        box-shadow: 0 4px 24px rgb(0 0 0 / 0.12);
      }
      .deck__controls {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
      }
      .deck__btn {
        font: inherit;
        font-size: 1.05rem;
        padding: 10px 22px;
        border-radius: 999px;
        border: 1px solid #cbd5e1;
        background: #fff;
        cursor: pointer;
        min-height: 44px;
      }
      .deck__btn:disabled {
        opacity: 0.4;
        cursor: default;
      }
      .deck__btn--primary {
        background: #2563eb;
        border-color: #2563eb;
        color: #fff;
        font-weight: 600;
      }
      .deck__xp {
        margin-left: 10px;
        font-weight: 700;
        color: #92400e;
        background: #fef3c7;
        border-radius: 999px;
        padding: 2px 10px;
      }
      .deck__wait {
        margin: 0;
        text-align: right;
        color: #475569;
        font-size: 0.9rem;
      }
      .deck__btn--small {
        font-size: 0.9rem;
        padding: 6px 14px;
      }
      .deck__narration {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 12px;
      }
      .deck__audio {
        flex: 1 1 16rem;
        min-width: 0;
        height: 44px;
      }
      .deck__script {
        margin: 0;
        padding: 10px 14px;
        border-left: 4px solid #2563eb;
        background: #f1f5f9;
        color: #0f172a;
        border-radius: 6px;
      }
      .deck__count {
        color: #475569;
      }
      .deck__progress {
        height: 6px;
        background: #e2e8f0;
        border-radius: 3px;
        overflow: hidden;
      }
      .deck__progress span {
        display: block;
        height: 100%;
        background: #2563eb;
        transition: width 0.3s;
      }
      .deck__in--fade {
        animation: deck-fade 0.45s ease both;
      }
      .deck__in--slide {
        animation: deck-slide 0.45s ease both;
      }
      .deck__in--slide-back {
        animation: deck-slide-back 0.45s ease both;
      }
      .deck__in--zoom {
        animation: deck-zoom 0.45s ease both;
      }
      .deck__in--wipe {
        animation: deck-wipe 0.55s ease both;
      }
      @keyframes deck-fade {
        from {
          opacity: 0;
        }
      }
      @keyframes deck-slide {
        from {
          transform: translateX(100%);
        }
      }
      @keyframes deck-slide-back {
        from {
          transform: translateX(-100%);
        }
      }
      @keyframes deck-zoom {
        from {
          transform: scale(0.85);
          opacity: 0;
        }
      }
      @keyframes deck-wipe {
        from {
          clip-path: inset(0 100% 0 0);
        }
        to {
          clip-path: inset(0 0 0 0);
        }
      }
      @media (prefers-reduced-motion: reduce) {
        [class*='deck__in--'] {
          animation: deck-fade 0.2s ease both;
        }
      }
    `,
  ],
})
export class SlideDeckPlayerComponent {
  readonly deck = input.required<Deck>();
  readonly pictures = input<ReadonlyMap<string, string>>(new Map());
  /** Slide id to the URL of the video uploaded for it. */
  readonly clips = input<ReadonlyMap<string, string>>(new Map());
  /** Slide id to the URL of its recorded narration clip. */
  readonly narration = input<ReadonlyMap<string, string>>(new Map());
  readonly startAt = input(0);
  readonly finishLabel = input('Finish');
  readonly questionLabel = input<(id: string) => string>(() => 'Question');
  readonly gameLabel = input<(id: string) => string>(() => 'Game');
  /** The learner's answers from an earlier visit. */
  readonly answers = input<readonly SlideAnswer[]>([]);
  /** Grades answers (the server, for learners). None: the preview grades in the browser. */
  readonly grader = input<SlideGrader | null>(null);
  readonly finished = output<void>();

  private readonly given = signal<ReadonlyMap<string, SlideAnswer>>(new Map());
  protected readonly answerMap = computed(() => {
    const all = new Map(this.answers().map((a) => [a.blockId, a]));
    for (const [id, a] of this.given()) all.set(id, a);
    return all as ReadonlyMap<string, SlideAnswer>;
  });
  protected readonly xpEarned = computed(() =>
    [...this.answerMap().values()].reduce((sum, a) => sum + a.xpAwarded, 0),
  );
  /** The current slide has a question not yet answered right. */
  protected readonly waiting = computed(() => {
    const slide = this.current();
    const answers = this.answerMap();
    return !!slide?.blocks.some((b) => b.type === 'question' && !answers.get(b.id)?.solved);
  });

  protected readonly slides = computed(() => this.deck().slides.filter((s) => !s.hidden));
  private readonly position = signal<number | null>(null);
  private readonly forward = signal(true);
  protected readonly index = computed(() =>
    Math.min(this.position() ?? this.startAt(), Math.max(0, this.slides().length - 1)),
  );
  protected readonly current = computed(() => this.slides()[this.index()] ?? null);
  protected readonly animClass = computed(() =>
    transitionClass(this.current()?.transition, this.forward()),
  );

  protected onAnswered(answer: SlideAnswer): void {
    this.given.update((m) => new Map(m).set(answer.blockId, answer));
  }

  protected readonly audioSrc = computed(() => {
    const slide = this.current();
    return slide ? (this.narration().get(slide.id) ?? null) : null;
  });
  protected readonly script = computed(() => this.current()?.narration?.script ?? '');
  protected readonly showScript = signal(false);
  private readonly audio = viewChild<ElementRef<HTMLAudioElement>>('narrationAudio');

  constructor() {
    // Start the clip when the learner moves to a slide. Not on the slide the deck opens
    // on: nothing has been pressed yet, so the browser would refuse to play it.
    effect(() => {
      const el = this.audio()?.nativeElement;
      if (!el || !this.audioSrc() || this.position() === null) return;
      try {
        void el.play()?.catch(() => undefined);
      } catch {
        // Autoplay refused or not supported: the learner presses play.
      }
    });
  }

  go(by: -1 | 1): void {
    if (by > 0 && this.waiting()) return;
    const next = this.index() + by;
    if (next < 0 || next >= this.slides().length) return;
    this.forward.set(by > 0);
    this.position.set(next);
  }

  @HostListener('keydown', ['$event'])
  protected onKey(event: KeyboardEvent): void {
    if ((event.target as HTMLElement)?.closest('input, textarea, iframe')) return;
    if (event.key === 'ArrowRight') this.go(1);
    if (event.key === 'ArrowLeft') this.go(-1);
  }
}
