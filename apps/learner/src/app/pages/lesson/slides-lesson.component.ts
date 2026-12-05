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
import { BuilderApi, type Deck, LearningApi } from '@assurance/lms-core';
import { SlideDeckPlayerComponent } from '@assurance/player';

/** A course builder lesson: plays the published slide deck, then offers to finish. */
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
        [questionLabel]="questionLabel"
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
  private readonly prompts = computed(() => new Map(this.questions().map((q) => [q.id, q.prompt])));

  protected readonly questionLabel = (id: string): string =>
    `${this.prompts().get(id) ?? 'Question'} (answer it below)`;

  constructor() {
    effect(() => void this.load(this.lessonId()));
  }

  private async load(lessonId: string): Promise<void> {
    this.deck.set(null);
    this.error.set(null);
    try {
      const { deck } = await this.builder.published(lessonId);
      if (lessonId !== this.lessonId()) return;
      this.deck.set(deck);
      await this.loadPictures(deck);
    } catch (e) {
      this.error.set(
        e instanceof HttpErrorResponse && e.status === 404
          ? "This lesson's slides aren't published yet."
          : 'Could not load the slides. Please try again.',
      );
    }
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
