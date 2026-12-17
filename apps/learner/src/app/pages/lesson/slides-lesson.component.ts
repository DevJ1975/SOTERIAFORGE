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
import {
  BuilderApi,
  type Deck,
  LearningApi,
  type PublishedDeck,
  type SlideAnswer,
} from '@assurance/lms-core';
import { SlideDeckPlayerComponent, type SlideGrader } from '@assurance/player';
import { ImmersiveLessonComponent } from './immersive/immersive-lesson.component';

/**
 * A course builder lesson: plays the published slide deck, then offers to finish.
 * Questions on the slides are graded by the server, which pays their XP. A Forge
 * Immersive lesson (format 2) plays in the immersive player instead.
 */
@Component({
  selector: 'assurance-slides-lesson',
  standalone: true,
  imports: [SlideDeckPlayerComponent, ImmersiveLessonComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (immersive(); as p) {
      <assurance-immersive-lesson
        [lessonId]="lessonId()"
        [published]="p"
        finishLabel="I've finished the lesson"
        (finished)="finished.emit()"
      />
    } @else if (deck(); as d) {
      <assurance-slide-deck-player
        [deck]="d"
        [pictures]="pictures()"
        [narration]="narration()"
        [holdForNarration]="true"
        [clips]="clips()"
        [questionLabel]="questionLabel"
        [answers]="answers()"
        [grader]="grader"
        [startAt]="startAt()"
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
  /** Slide to open on (0-based), e.g. from `?slide=` on a problem report's link. */
  readonly startAt = input(0);
  readonly finished = output<void>();

  private readonly builder = inject(BuilderApi);
  private readonly learning = inject(LearningApi);

  protected readonly deck = signal<Deck | null>(null);
  /** A Forge Immersive lesson (format 2), played by the immersive player. */
  protected readonly immersive = signal<PublishedDeck | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly pictures = signal<ReadonlyMap<string, string>>(new Map());
  protected readonly answers = signal<SlideAnswer[]>([]);
  protected readonly grader: SlideGrader = (blockId, choiceIds) =>
    this.builder.answer(this.lessonId(), blockId, choiceIds);
  /** Slide id to a signed URL of its recorded narration. */
  protected readonly narration = signal<ReadonlyMap<string, string>>(new Map());
  /** Slide id to a signed URL of the video uploaded for it. */
  protected readonly clips = signal<ReadonlyMap<string, string>>(new Map());
  private readonly prompts = computed(() => new Map(this.questions().map((q) => [q.id, q.prompt])));

  protected readonly questionLabel = (id: string): string =>
    `${this.prompts().get(id) ?? 'Question'} (answer it below)`;

  constructor() {
    effect(() => void this.load(this.lessonId()));
  }

  private async load(lessonId: string): Promise<void> {
    this.deck.set(null);
    this.immersive.set(null);
    this.error.set(null);
    this.answers.set([]);
    this.narration.set(new Map());
    this.clips.set(new Map());
    try {
      const published = await this.builder.published(lessonId);
      if (lessonId !== this.lessonId()) return;
      if (published.deck.format === 2) {
        this.immersive.set(published);
        return;
      }
      const [{ deck, narration, clips }, answers] = await Promise.all([
        published,
        // Not enrolled yet (403) or nothing answered: start fresh.
        this.builder.answers(lessonId).catch(() => [] as SlideAnswer[]),
      ]);
      if (lessonId !== this.lessonId()) return;
      this.answers.set(answers);
      this.deck.set(deck);
      await Promise.all([
        this.loadPictures(deck),
        this.slideMedia(narration ?? {}).then((m) => this.narration.set(m)),
        this.slideMedia(clips ?? {}).then((m) => this.clips.set(m)),
      ]);
    } catch (e) {
      this.error.set(
        e instanceof HttpErrorResponse && e.status === 404
          ? "This lesson's slides aren't published yet."
          : 'Could not load the slides. Please try again.',
      );
    }
  }

  /** Signed URLs by slide id. A file that can't be fetched is skipped: the slide still shows. */
  private async slideMedia(refs: Record<string, string>): Promise<ReadonlyMap<string, string>> {
    const pairs = await Promise.all(
      Object.entries(refs).map(async ([slideId, ref]) => {
        try {
          return [slideId, (await this.learning.assetUrl(ref.slice('asset:'.length))).url] as const;
        } catch {
          return null;
        }
      }),
    );
    return new Map(pairs.filter((p): p is readonly [string, string] => p !== null));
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
