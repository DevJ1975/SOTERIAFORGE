import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  HostListener,
  computed,
  afterRenderEffect,
  input,
  output,
  signal,
  untracked,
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
 * A slide with a recorded narration clip gets a narration bar: play and pause, a
 * position slider and the script as its caption. The clip starts by itself when the
 * learner moves to the slide (browsers allow that after a click or key press; on the
 * first slide the learner presses play). Captions are on by default; "CC" hides them.
 *
 * With `holdForNarration` (learners, not the author preview) a narrated slide also holds
 * Next until Coach Ray has finished it: the learner can pause, replay and drag back, but
 * not drag past what they have heard. A clip that fails to load never traps them.
 */
@Component({
  selector: 'assurance-slide-deck-player',
  standalone: true,
  imports: [SlideViewComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (current(); as slide) {
      <!-- data-report-*: the slide on screen, for the Report a problem button (numbers
           count visible slides from 1, the same as "Slide 3 of 9" below). -->
      <div
        class="deck"
        data-report-ctx
        [attr.data-report-slide]="index() + 1"
        [attr.data-report-slide-count]="slides().length"
        [attr.data-report-slide-id]="slide.id"
      >
        <div class="deck__stage">
          @for (s of [slide]; track s.id) {
            <assurance-slide-view
              [class]="animClass()"
              [slide]="s"
              [pictures]="pictures()"
              [clip]="clips().get(s.id) ?? null"
              [reflow]="true"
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
              preload="auto"
              [src]="src"
              (play)="playing.set(true)"
              (pause)="playing.set(false)"
              (ended)="onEnded()"
              (error)="markHeard()"
              (timeupdate)="onTime($event)"
              (loadedmetadata)="onTime($event)"
            ></audio>
            <button
              type="button"
              class="deck__play"
              [class.deck__play--on]="playing()"
              [attr.aria-label]="playing() ? 'Pause narration' : 'Play narration'"
              (click)="togglePlay()"
            >
              <span aria-hidden="true"></span>
            </button>
            <div class="deck__voice">
              <div class="deck__voice-head">
                <span class="deck__eyebrow">Narration</span>
                <span class="deck__time">{{ clock(time()) }} / {{ clock(duration()) }}</span>
              </div>
              <input
                type="range"
                class="deck__seek"
                min="0"
                step="0.1"
                [max]="duration() || 0"
                [value]="time()"
                aria-label="Narration position"
                (input)="seek($event)"
              />
              @if (showScript() && script()) {
                <p class="deck__script">
                  <span>{{ spoken() }}</span
                  ><span class="deck__script-rest">{{ unspoken() }}</span>
                </p>
              }
            </div>
            @if (script()) {
              <button
                type="button"
                class="deck__cc"
                [class.deck__cc--on]="showScript()"
                [attr.aria-pressed]="showScript()"
                aria-label="Captions"
                (click)="showScript.set(!showScript())"
              >
                CC
              </button>
            }
          </div>
        }
        <div class="deck__controls">
          <button
            type="button"
            class="deck__btn"
            (click)="go(-1)"
            [disabled]="index() === 0"
            aria-label="Back"
          >
            ← <span class="deck__btn-word">Back</span>
          </button>
          <div class="deck__where">
            <div
              class="deck__progress"
              [class.deck__progress--bar]="slides().length > maxTicks"
              role="progressbar"
              [attr.aria-valuenow]="index() + 1"
              [attr.aria-valuemax]="slides().length"
              aria-label="Progress"
            >
              @if (slides().length > maxTicks) {
                <span [style.width.%]="((index() + 1) / slides().length) * 100"></span>
              } @else {
                @for (s of slides(); track s.id; let i = $index) {
                  <i [class.is-done]="i < index()" [class.is-current]="i === index()"></i>
                }
              }
            </div>
            <span class="deck__count" aria-live="polite">
              Slide {{ index() + 1 }} of {{ slides().length }}
              @if (xpEarned() > 0) {
                <span class="deck__xp">⭐ {{ xpEarned() }} XP</span>
              }
            </span>
          </div>
          @if (index() < slides().length - 1) {
            <button
              type="button"
              class="deck__btn deck__btn--primary"
              (click)="go(1)"
              [disabled]="blocked()"
              [attr.aria-describedby]="blocked() ? 'deck-wait' : null"
            >
              Next →
            </button>
          } @else {
            <button
              type="button"
              class="deck__btn deck__btn--primary"
              (click)="finished.emit()"
              [disabled]="blocked()"
              [attr.aria-describedby]="blocked() ? 'deck-wait' : null"
            >
              {{ finishLabel() }}
            </button>
          }
        </div>
        @if (waiting()) {
          <p id="deck-wait" class="deck__wait">Answer the question to carry on.</p>
        } @else if (listening()) {
          <p id="deck-wait" class="deck__wait">
            {{
              playing()
                ? 'Listen to Coach Ray to the end to carry on.'
                : 'Press play and listen to Coach Ray to carry on.'
            }}
          </p>
        }
      </div>
    } @else {
      <p>This lesson has no slides yet.</p>
    }
  `,
  styles: [
    `
      :host {
        display: block;
        container-type: inline-size;
      }
      /* One dark stage for the slide, its narration and the controls. */
      .deck {
        --deck-amber: var(--sf-amber, #f5b82e);
        --deck-line: #343a45;
        display: flex;
        flex-direction: column;
        background: var(--sf-charcoal, #1b1e23);
        color: #fff;
        border-radius: var(--sf-radius-xl, 16px);
        overflow: hidden;
      }
      .deck__stage {
        overflow: hidden;
        --slide-radius: 0;
      }
      .deck__narration {
        display: flex;
        align-items: flex-start;
        gap: 14px;
        padding: 14px 20px;
        background: var(--sf-charcoal-2, #242830);
        border-top: 1px solid var(--deck-line);
      }
      .deck__narration audio {
        display: none;
      }
      .deck__play {
        flex: none;
        width: 44px;
        height: 44px;
        border-radius: 50%;
        border: 0;
        background: var(--deck-amber);
        display: grid;
        place-items: center;
        cursor: pointer;
      }
      .deck__play span {
        margin-left: 3px;
        border-left: 13px solid var(--sf-charcoal, #1b1e23);
        border-top: 8px solid transparent;
        border-bottom: 8px solid transparent;
      }
      .deck__play--on span {
        margin: 0;
        width: 12px;
        height: 14px;
        border: solid var(--sf-charcoal, #1b1e23);
        border-width: 0 4px;
        box-sizing: border-box;
      }
      .deck__voice {
        flex: 1;
        min-width: 0;
        display: flex;
        flex-direction: column;
        gap: 4px;
      }
      .deck__voice-head {
        display: flex;
        align-items: baseline;
        gap: 10px;
      }
      .deck__eyebrow {
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 0.12em;
        text-transform: uppercase;
        color: var(--deck-amber);
      }
      .deck__time {
        font-size: 12px;
        color: #9aa3af;
        font-variant-numeric: tabular-nums;
      }
      .deck__seek {
        width: 100%;
        height: 16px;
        margin: 0;
        accent-color: var(--deck-amber);
        cursor: pointer;
      }
      .deck__script {
        margin: 2px 0 0;
        font-size: 15px;
        line-height: 1.4;
        color: #fff;
      }
      .deck__script-rest {
        color: #9aa3af;
      }
      .deck__cc {
        flex: none;
        min-width: 44px;
        height: 44px;
        padding: 0 10px;
        border-radius: 999px;
        border: 1px solid var(--deck-line);
        background: transparent;
        color: #c9ced6;
        font: inherit;
        font-size: 12px;
        font-weight: 700;
        cursor: pointer;
      }
      .deck__cc--on {
        border-color: var(--deck-amber);
        color: var(--deck-amber);
      }
      .deck__controls {
        display: flex;
        align-items: center;
        gap: 20px;
        padding: 14px 20px;
        border-top: 1px solid var(--deck-line);
      }
      .deck__btn {
        flex: none;
        font: inherit;
        font-size: 15px;
        font-weight: 600;
        padding: 0 20px;
        min-height: 44px;
        border-radius: var(--sf-radius-md, 12px);
        border: 1px solid #4a515c;
        background: transparent;
        color: #fff;
        cursor: pointer;
      }
      .deck__btn:disabled {
        opacity: 0.4;
        cursor: default;
      }
      .deck__btn--primary {
        background: var(--sf-ember, #dc481b);
        border-color: var(--sf-ember, #dc481b);
      }
      .deck__btn--primary:hover {
        background: #c93f15;
      }
      .deck__play:focus-visible,
      .deck__cc:focus-visible,
      .deck__btn:focus-visible,
      .deck__seek:focus-visible {
        outline: 3px solid #fff;
        outline-offset: 2px;
      }
      .deck__where {
        flex: 1;
        min-width: 0;
        display: flex;
        align-items: center;
        gap: 12px;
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
        padding: 0 20px 12px;
        text-align: right;
        color: #475569;
        font-size: 0.9rem;
      }
      .deck__count {
        flex: none;
        font-size: 12px;
        color: #9aa3af;
        white-space: nowrap;
      }
      /* One tick per slide; a plain bar for a very long deck. */
      .deck__progress {
        flex: 1;
        display: flex;
        gap: 6px;
        height: 6px;
      }
      .deck__progress i {
        flex: 1;
        border-radius: 3px;
        background: #3a404a;
      }
      .deck__progress i.is-done {
        background: var(--sf-flame, #f69a3c);
      }
      .deck__progress i.is-current {
        background: var(--sf-grad-ember, linear-gradient(90deg, #dc481b, #f69a3c));
      }
      .deck__progress--bar {
        background: #3a404a;
        border-radius: 3px;
        overflow: hidden;
      }
      .deck__progress--bar span {
        display: block;
        height: 100%;
        background: var(--sf-grad-ember, linear-gradient(90deg, #dc481b, #f69a3c));
        transition: width 0.3s;
      }
      /* Phone: progress on its own row, then Back and a wide Next within thumb reach. */
      @container (max-width: 560px) {
        .deck__narration {
          padding: 12px 16px;
          gap: 12px;
        }
        .deck__controls {
          flex-wrap: wrap;
          gap: 12px;
          padding: 12px 16px 16px;
        }
        .deck__where {
          order: -1;
          flex-basis: 100%;
        }
        .deck__btn {
          min-height: 48px;
        }
        .deck__btn-word {
          display: none;
        }
        .deck__btn--primary {
          flex: 1;
          font-size: 16px;
        }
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
  /** Hold Next on a narrated slide until its clip has played to the end (learners). */
  readonly holdForNarration = input(false);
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

  /** Slides whose narration the learner has heard to the end in this visit. */
  private readonly heard = signal<ReadonlySet<string>>(new Set());
  /** The furthest point heard in the current clip; the slider can't go past it. */
  private readonly reached = signal(0);
  /** The current slide is narrated and the learner hasn't heard it all yet. Slides before
   * the one the deck reopened on were finished on an earlier visit, so they don't hold. */
  protected readonly listening = computed(() => {
    const slide = this.current();
    if (!this.holdForNarration() || !slide || !this.audioSrc()) return false;
    return this.index() >= this.startAt() && !this.heard().has(slide.id);
  });
  protected readonly blocked = computed(() => this.waiting() || this.listening());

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

  protected readonly audioSrc = computed(() => {
    const slide = this.current();
    return slide ? (this.narration().get(slide.id) ?? null) : null;
  });
  protected readonly script = computed(() => this.current()?.narration?.script ?? '');
  /** Captions are on until the learner turns them off. */
  protected readonly showScript = signal(true);
  protected readonly playing = signal(false);
  protected readonly time = signal(0);
  protected readonly duration = signal(0);
  /** Above this many slides the progress is one bar instead of a tick per slide. */
  protected readonly maxTicks = 24;

  /** The caption split at roughly the word being spoken, so the learner can follow along. */
  private readonly spokenWords = computed(() => {
    const words = this.script().split(/\s+/).filter(Boolean);
    const total = this.duration();
    const done = total > 0 ? Math.min(1, this.time() / total) : 0;
    return { words, at: this.time() > 0 ? Math.ceil(done * words.length) : words.length };
  });
  protected readonly spoken = computed(() => {
    const { words, at } = this.spokenWords();
    return words.slice(0, at).join(' ');
  });
  protected readonly unspoken = computed(() => {
    const { words, at } = this.spokenWords();
    return at < words.length ? ' ' + words.slice(at).join(' ') : '';
  });
  private readonly audio = viewChild<ElementRef<HTMLAudioElement>>('narrationAudio');

  constructor() {
    // Start the clip when the learner moves to a slide. Not on the slide the deck opens
    // on: nothing has been pressed yet, so the browser would refuse to play it.
    afterRenderEffect(() => {
      const el = this.audio()?.nativeElement;
      const src = this.audioSrc();
      untracked(() => {
        this.time.set(0);
        this.duration.set(0);
        this.reached.set(0);
        this.playing.set(false);
      });
      if (!el || !src || this.position() === null) return;
      try {
        void el.play()?.catch(() => undefined);
      } catch {
        // Autoplay refused or not supported: the learner presses play.
      }
    });
  }

  protected onAnswered(answer: SlideAnswer): void {
    this.given.update((m) => new Map(m).set(answer.blockId, answer));
  }

  go(by: -1 | 1): void {
    if (by > 0 && this.blocked()) return;
    const next = this.index() + by;
    if (next < 0 || next >= this.slides().length) return;
    this.forward.set(by > 0);
    this.position.set(next);
  }

  protected togglePlay(): void {
    const el = this.audio()?.nativeElement;
    if (!el) return;
    if (el.paused) void el.play()?.catch(() => undefined);
    else el.pause();
  }

  protected onEnded(): void {
    this.playing.set(false);
    this.markHeard();
  }

  /** Counts the current slide's narration as heard (it ended, or it can't play). */
  protected markHeard(): void {
    const slide = this.current();
    if (slide) this.heard.update((s) => new Set(s).add(slide.id));
  }

  protected onTime(event: Event): void {
    const el = event.target as HTMLAudioElement;
    const now = el.currentTime || 0;
    this.time.set(now);
    // Normal playback creeps forward a fraction of a second per update; anything bigger
    // is a jump, which doesn't count as heard.
    if (now <= this.reached() + 1.5) this.reached.set(Math.max(this.reached(), now));
    if (Number.isFinite(el.duration)) this.duration.set(el.duration);
  }

  protected seek(event: Event): void {
    const el = this.audio()?.nativeElement;
    let to = Number((event.target as HTMLInputElement).value);
    if (!el || !Number.isFinite(to)) return;
    // Until the slide is heard, the learner can go back but not skip ahead.
    if (this.listening()) {
      to = Math.min(to, this.reached());
      (event.target as HTMLInputElement).value = String(to);
    }
    el.currentTime = to;
    this.time.set(to);
  }

  /** Seconds as m:ss. */
  protected clock(seconds: number): string {
    const s = Math.max(0, Math.floor(seconds));
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
  }

  @HostListener('keydown', ['$event'])
  protected onKey(event: KeyboardEvent): void {
    if ((event.target as HTMLElement)?.closest('input, textarea, iframe')) return;
    if (event.key === 'ArrowRight') this.go(1);
    if (event.key === 'ArrowLeft') this.go(-1);
  }
}
