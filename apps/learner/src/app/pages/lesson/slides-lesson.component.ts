import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { BuilderApi, type Deck, LearningApi, type SlideAnswer } from '@assurance/lms-core';
import { SlideDeckPlayerComponent, type SlideGrader } from '@assurance/player';

/**
 * A course builder lesson: plays the published slide deck, then offers to finish.
 * Questions on the slides are graded by the server, which pays their XP.
 */
@Component({
  selector: 'assurance-slides-lesson',
  standalone: true,
  imports: [SlideDeckPlayerComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (deck(); as d) {
      <assurance-slide-deck-player
        [deck]="d"
        [pictures]="pictures()"
        [narration]="narration()"
        [questionLabel]="questionLabel"
        [answers]="answers()"
        [grader]="grader"
        finishLabel="I've finished the slides"
        (finished)="finished.emit()"
      />
    } @else if (error()) {
      <p class="sf-sub" role="alert">{{ error() }}</p>
    } @else {
      <p class="sf-sub">Loading slides…</p>
    }
  `,
})
export class SlidesLessonComponent {
  readonly lessonId = input.required<string>();
  /** Lesson quiz questions, so a question slide can name its question. */
  readonly questions = input<{ id: string; prompt: string }[]>([]);
  readonly finished = output<void>();

  private readonly builder = inject(BuilderApi);
  private readonly learning = inject(LearningApi);

  protected readonly deck = signal<Deck | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly pictures = signal<ReadonlyMap<string, string>>(new Map());
  protected readonly answers = signal<SlideAnswer[]>([]);
  protected readonly grader: SlideGrader = (blockId, choiceIds) =>
    this.builder.answer(this.lessonId(), blockId, choiceIds);
  /** Slide id to a signed URL of its recorded narration. */
  protected readonly narration = signal<ReadonlyMap<string, string>>(new Map());
  private readonly prompts = computed(() => new Map(this.questions().map((q) => [q.id, q.prompt])));

  protected readonly questionLabel = (id: string): string =>
    `${this.prompts().get(id) ?? 'Question'} (answer it below)`;

  constructor() {
    effect(() => void this.load(this.lessonId()));
  }

  private async load(lessonId: string): Promise<void> {
    this.deck.set(null);
    this.error.set(null);
    this.answers.set([]);
    this.narration.set(new Map());
    try {
      const [{ deck, narration }, answers] = await Promise.all([
        this.builder.published(lessonId),
        // Not enrolled yet (403) or nothing answered: start fresh.
        this.builder.answers(lessonId).catch(() => [] as SlideAnswer[]),
      ]);
      if (lessonId !== this.lessonId()) return;
      this.answers.set(answers);
      this.deck.set(deck);
      await Promise.all([this.loadPictures(deck), this.loadNarration(narration ?? {})]);
    } catch (e) {
      this.error.set(
        e instanceof HttpErrorResponse && e.status === 404
          ? "This lesson's slides aren't published yet."
          : 'Could not load the slides. Please try again.',
      );
    }
  }

  /** A clip that can't be fetched is skipped: the slide still shows its text. */
  private async loadNarration(refs: Record<string, string>): Promise<void> {
    const pairs = await Promise.all(
      Object.entries(refs).map(async ([slideId, ref]) => {
        try {
          return [slideId, (await this.learning.assetUrl(ref.slice('asset:'.length))).url] as const;
        } catch {
          return null;
        }
      }),
    );
    this.narration.set(new Map(pairs.filter((p): p is readonly [string, string] => p !== null)));
  }

  private async loadPictures(deck: Deck): Promise<void> {
    const refs = new Set<string>();
    for (const s of deck.slides) {
      if (s.background?.kind === 'picture' && s.background.assetRef)
        refs.add(s.background.assetRef);
      for (const b of s.blocks) if (b.type === 'picture' && b.assetRef) refs.add(b.assetRef);
    }
    const pairs = await Promise.all(
      [...refs].map(async (ref) => {
        try {
          return [ref, (await this.learning.assetUrl(ref.slice('asset:'.length))).url] as const;
        } catch {
          return null;
        }
      }),
    );
    this.pictures.set(new Map(pairs.filter((p): p is readonly [string, string] => p !== null)));
  }
}
