import {
  ChangeDetectionStrategy,
  Component,
  effect,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import {
  GamePlayerComponent,
  type ActivityGrade,
  type ActivityGrader,
  type ActivityResponses,
  type CardGameConfig,
  type GameResult,
} from '@assurance/games';
import { LearningApi, apiErrorMessage, type ApiCompletion } from '@assurance/lms-core';

const ASSET_REF = /^asset:([0-9a-f-]{36})$/i;

/**
 * An activity lesson (`game`): loads the game the lesson points at and plays it. What
 * the learner did goes to the server, which grades it with `forge_deck` and completes
 * the lesson on the first run that passes; the browser never sends a score. Sort boards
 * and inspections arrive without their answer key and show the server's marks. A
 * finished activity can be played again; the lesson keeps the completion it has.
 */
@Component({
  selector: 'assurance-game-lesson',
  standalone: true,
  imports: [GamePlayerComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <!-- data-report-*: which game this is, for the Report a problem button. -->
    <span
      hidden
      data-report-ctx
      [attr.data-report-game-id]="gameId()"
      [attr.data-report-game-title]="gameTitle()"
    ></span>
    @if (config(); as c) {
      @for (run of [round()]; track run) {
        <assurance-game-player
          [config]="c"
          [imageUrl]="imageUrl()"
          [cardImages]="cardImages()"
          [clipUrl]="clipUrl()"
          [grader]="grader"
          (completed)="finish($event)"
        />
      }
      @if (result()) {
        <div class="gl__after">
          @if (saveError()) {
            <p class="gl__error" role="alert">{{ saveError() }}</p>
            <button type="button" class="sf-btn sf-btn--primary" (click)="save()">
              Save my result
            </button>
          } @else if (notPassed(); as mark) {
            <p class="gl__note" role="status">
              You need {{ mark }}% to complete this lesson. Have another go.
            </p>
          }
          <button type="button" class="sf-btn sf-btn--secondary" (click)="again()">
            Try again
          </button>
        </div>
      }
    } @else if (error()) {
      <p class="sf-sub" role="alert">{{ error() }}</p>
    } @else {
      <p class="sf-sub">Loading activity…</p>
    }
  `,
  styles: [
    `
      .gl__after {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: var(--sf-space-3);
        margin-top: var(--sf-space-4);
      }
      .gl__note {
        flex-basis: 100%;
        margin: 0;
      }
      .gl__error {
        flex-basis: 100%;
        margin: 0;
        color: var(--sf-danger);
        font-weight: var(--sf-weight-semibold);
      }
    `,
  ],
})
export class GameLessonComponent {
  readonly lessonId = input.required<string>();
  /** The lesson's `assetRef`: the id of its game. */
  readonly gameId = input.required<string>();
  readonly completed = output<ApiCompletion>();
  /** The game's name, sent with a problem report so support knows which activity. */
  protected readonly gameTitle = signal<string | null>(null);

  private readonly api = inject(LearningApi);

  protected readonly config = signal<CardGameConfig | null>(null);
  protected readonly imageUrl = signal<string | null>(null);
  /** Picture cards on a sort board: card id -> resolved picture URL. */
  protected readonly cardImages = signal<Record<string, string>>({});
  /** The game's recorded read-aloud clip, resolved to a playable link. */
  protected readonly clipUrl = signal<string | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly result = signal<GameResult | null>(null);
  protected readonly saveError = signal<string | null>(null);
  /** Bumped by "Try again" so the player starts fresh. */
  protected readonly round = signal(0);
  /** The pass mark the last run missed, if it missed one. */
  protected readonly notPassed = signal<number | null>(null);
  private saved = false;

  /**
   * Sort boards and inspections are graded through here: the server grades the
   * responses and completes the lesson when the run passes.
   */
  protected readonly grader: ActivityGrader = (responses) =>
    // `.then` rather than `await`, so a failure is handled at once (zone.js reports a
    // rejection that native `await` only picks up a tick later).
    this.api.submitActivity(this.lessonId(), responses).then((res) => {
      this.record(res.completion);
      return res.result as ActivityGrade;
    });

  constructor() {
    effect(() => void this.load(this.gameId()));
  }

  private async load(gameId: string): Promise<void> {
    this.config.set(null);
    this.imageUrl.set(null);
    this.cardImages.set({});
    this.clipUrl.set(null);
    this.error.set(null);
    this.result.set(null);
    this.saveError.set(null);
    this.notPassed.set(null);
    this.saved = false;
    if (!gameId) {
      this.error.set('This lesson has no activity yet.');
      return;
    }
    try {
      const game = await this.api.game(gameId);
      if (gameId !== this.gameId()) return;
      this.gameTitle.set(game.title);
      const config = game.config as unknown as CardGameConfig;
      if (!config || typeof config.kind !== 'string') {
        this.error.set('This activity is not set up yet.');
        return;
      }
      if (config.kind === 'inspect_hotspots') {
        const asset = ASSET_REF.exec(config.imageUrl ?? '');
        if (asset) this.imageUrl.set((await this.api.assetUrl(asset[1])).url);
      }
      this.config.set(config);
      void this.loadCardPictures(gameId, config);
      void this.loadClip(gameId, config.audioUrl);
    } catch (e) {
      this.error.set(
        e instanceof HttpErrorResponse && e.status === 404
          ? 'This activity is no longer available.'
          : 'Could not load the activity. Please try again.',
      );
    }
  }

  /** Pictures on cards (a sort board's cards, a match game's faces, a story's beats):
   * the activity shows at once with labels, and each picture fills in as its signed URL
   * arrives. A picture that won't load leaves its card with the label. */
  private async loadCardPictures(gameId: string, config: CardGameConfig): Promise<void> {
    const pictures = await Promise.all(
      pictureRefs(config).map(async ([id, ref]) => {
        const asset = ASSET_REF.exec(ref);
        if (!asset) return null;
        try {
          return [id, (await this.api.assetUrl(asset[1])).url] as const;
        } catch {
          return null;
        }
      }),
    );
    if (gameId !== this.gameId()) return;
    this.cardImages.set(Object.fromEntries(pictures.filter((p) => p !== null)));
  }

  /** The read-aloud clip; without it the Listen button uses the device's voice. */
  private async loadClip(gameId: string, ref: string | undefined): Promise<void> {
    if (!ref) return;
    let url: string | null = ref.startsWith('https://') ? ref : null;
    const asset = ASSET_REF.exec(ref);
    if (asset) {
      try {
        url = (await this.api.assetUrl(asset[1])).url;
      } catch {
        url = null;
      }
    }
    if (gameId === this.gameId()) this.clipUrl.set(url);
  }

  protected finish(result: GameResult): void {
    this.result.set(result);
    if (result.grade) {
      // Graded by the server already (sort boards, inspections).
      this.notPassed.set(result.grade.passed ? null : result.grade.passMark);
      return;
    }
    void this.save();
  }

  /** Sends a run the player graded only for display; the server grades it again. */
  protected async save(): Promise<void> {
    const result = this.result();
    if (!result?.responses) return;
    this.saveError.set(null);
    try {
      const res = await this.api.submitActivity(
        this.lessonId(),
        result.responses as ActivityResponses,
      );
      this.notPassed.set(res.result.passed ? null : res.result.passMark);
      this.record(res.completion);
    } catch (e) {
      this.saveError.set(apiErrorMessage(e, 'Could not save your result. Please try again.'));
    }
  }

  /** The first passing run completes the lesson; later runs are practice. */
  private record(completion: ApiCompletion | null): void {
    if (!completion || this.saved) return;
    this.saved = true;
    this.completed.emit(completion);
  }

  protected again(): void {
    this.result.set(null);
    this.notPassed.set(null);
    this.round.update((n) => n + 1);
  }
}

/** Every picture an activity puts on a card, keyed by the id the player looks it up by. */
function pictureRefs(config: CardGameConfig): Array<readonly [string, string]> {
  const refs: Array<readonly [string, string]> = [];
  const add = (id: string, ref: string | undefined) => {
    if (ref) refs.push([id, ref] as const);
  };
  if (config.kind === 'sort_buckets') {
    config.cards.forEach((c) => add(c.id, c.imageUrl));
    // Boxes can carry pictures too; their ids share a map with the cards, so prefix them.
    config.buckets.forEach((b) => add(`bucket:${b.id}`, b.imageUrl));
  }
  if (config.kind === 'match_pairs')
    config.pairs.forEach((p) => {
      add(p.question.id, p.question.imageUrl);
      add(p.answer.id, p.answer.imageUrl);
    });
  if (config.kind === 'scenario_cards')
    config.scenarios.forEach((s) => {
      add(s.id, s.imageUrl);
      // A story beat's narration rides in the same map, keyed apart from its picture.
      add(`audio:${s.id}`, s.audioUrl);
      // Each choice's coaching clip, keyed by beat and choice.
      s.choices.forEach((c) => add(`audio:${s.id}:${c.id}`, c.audioUrl));
    });
  return refs;
}
