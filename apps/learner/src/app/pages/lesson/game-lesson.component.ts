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
import { GamePlayerComponent, type CardGameConfig, type GameResult } from '@assurance/games';
import { LearningApi, apiErrorMessage, type ApiCompletion } from '@assurance/lms-core';

const ASSET_REF = /^asset:([0-9a-f-]{36})$/i;

/**
 * An activity lesson (`game`): loads the game the lesson points at, plays it, and
 * completes the lesson with the score when the learner finishes. A finished activity
 * can be played again; the lesson keeps the completion it already has.
 */
@Component({
  selector: 'assurance-game-lesson',
  standalone: true,
  imports: [GamePlayerComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (config(); as c) {
      @for (run of [round()]; track run) {
        <assurance-game-player [config]="c" [imageUrl]="imageUrl()" (completed)="finish($event)" />
      }
      @if (result()) {
        <div class="gl__after">
          @if (saveError()) {
            <p class="gl__error" role="alert">{{ saveError() }}</p>
            <button type="button" class="sf-btn sf-btn--primary" (click)="save()">
              Save my result
            </button>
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

  private readonly api = inject(LearningApi);

  protected readonly config = signal<CardGameConfig | null>(null);
  protected readonly imageUrl = signal<string | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly result = signal<GameResult | null>(null);
  protected readonly saveError = signal<string | null>(null);
  /** Bumped by "Try again" so the player starts fresh. */
  protected readonly round = signal(0);
  private saved = false;

  constructor() {
    effect(() => void this.load(this.gameId()));
  }

  private async load(gameId: string): Promise<void> {
    this.config.set(null);
    this.imageUrl.set(null);
    this.error.set(null);
    this.result.set(null);
    this.saveError.set(null);
    this.saved = false;
    if (!gameId) {
      this.error.set('This lesson has no activity yet.');
      return;
    }
    try {
      const game = await this.api.game(gameId);
      if (gameId !== this.gameId()) return;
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
    } catch (e) {
      this.error.set(
        e instanceof HttpErrorResponse && e.status === 404
          ? 'This activity is no longer available.'
          : 'Could not load the activity. Please try again.',
      );
    }
  }

  protected finish(result: GameResult): void {
    this.result.set(result);
    if (!this.saved) void this.save();
  }

  /** The first finished run completes the lesson; later runs are practice. */
  protected async save(): Promise<void> {
    const result = this.result();
    if (!result || this.saved) return;
    this.saveError.set(null);
    try {
      const completion = await this.api.complete(this.lessonId(), result.score);
      this.saved = true;
      this.completed.emit(completion);
    } catch (e) {
      this.saveError.set(apiErrorMessage(e, 'Could not save your result. Please try again.'));
    }
  }

  protected again(): void {
    this.result.set(null);
    this.round.update((n) => n + 1);
  }
}
