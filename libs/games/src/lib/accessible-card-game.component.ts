import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  OnInit,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { SfxService } from '@assurance/sfx';
import {
  type CardGameConfig,
  type FlipRevealConfig,
  type GameResult,
  type MatchPairsConfig,
  type ScenarioCardsConfig,
  type SortBucketsConfig,
  validateCardGameConfig,
} from './card-game.model';
import { FxBurstService } from './fx/fx-burst.service';

interface MatchCell {
  /** `${pairId}:q` or `${pairId}:a` — stable, unique. */
  id: string;
  pairId: string;
  label: string;
  /** The face's own id, which keys its resolved picture in `images`. */
  faceId: string;
  imageUrl?: string;
}

/**
 * Keyboard- and screen-reader-accessible renderer for the four card-game kinds,
 * built from native semantic HTML (buttons, selects, radio fieldsets) instead of
 * a canvas. This is the default game renderer (see `GamePlayerComponent`); the
 * Phaser canvas host is retained in the library but no longer wired in.
 *
 * Graded kinds (match_pairs, sort_buckets, scenario_cards) compute a 0–100 score
 * reported via the `completed` output; flip_reveal is completion-only. The server
 * grades `responses` (what the learner did) itself; this score is only shown here.
 */
@Component({
  selector: 'assurance-accessible-card-game',
  standalone: true,
  imports: [FormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (configError()) {
      <p class="acg__error" role="alert">{{ configError() }}</p>
    } @else {
      <section class="acg" [attr.aria-label]="config().title">
        <h2 class="acg__title">{{ config().title }}</h2>

        <!-- Polite live region: progress + feedback announcements. -->
        <p class="acg__status" role="status" aria-live="polite">{{ announce() }}</p>

        @switch (config().kind) {
          @case ('flip_reveal') {
            <ul class="acg__grid" role="list">
              @for (card of flip().cards; track card.id) {
                <li>
                  <button
                    type="button"
                    class="acg__card"
                    [class.acg__card--revealed]="isRevealed(card.id)"
                    [attr.aria-expanded]="isRevealed(card.id)"
                    (click)="reveal(card.id)"
                  >
                    <span class="acg__card-face">{{ card.label }}</span>
                    @if (isRevealed(card.id)) {
                      <span class="acg__card-reveal">{{ card.revealText }}</span>
                    }
                  </button>
                </li>
              }
            </ul>
          }

          @case ('match_pairs') {
            @if (timeLimit()) {
              <p class="acg__clock" [class.acg__clock--low]="secondsLeft() <= 10" aria-live="off">
                <span aria-hidden="true">⏱</span> {{ secondsLeft() }}s
              </p>
            }
            @if (timeUp()) {
              <div class="acg__timeup" role="alert">
                <p>Time's up. {{ matchedCount() }} of {{ match().pairs.length }} matched.</p>
                <button type="button" class="acg__action" (click)="restartMatch()">
                  Play again
                </button>
              </div>
            }
            <ul class="acg__grid" role="list">
              @for (cell of matchCells(); track cell.id) {
                <li>
                  <button
                    type="button"
                    class="acg__card"
                    [class.acg__card--matched]="isMatched(cell)"
                    [class.acg__card--selected]="isSelected(cell)"
                    [class.acg__card--miss]="missed().includes(cell.id)"
                    [attr.data-cell]="cell.id"
                    [attr.aria-pressed]="isSelected(cell)"
                    [attr.aria-label]="isMatched(cell) ? cell.label + ' (matched)' : cell.label"
                    [disabled]="isMatched(cell) || done() || timeUp()"
                    (click)="pick(cell)"
                  >
                    @if (faceImage(cell); as src) {
                      <img class="acg__face-img" [src]="src" alt="" />
                    }
                    {{ cell.label }}
                  </button>
                </li>
              }
            </ul>
          }

          @case ('sort_buckets') {
            <ul class="acg__rows" role="list">
              @for (card of sort().cards; track card.id) {
                <li class="acg__row">
                  <label [attr.for]="'acg-sort-' + card.id">{{ card.label }}</label>
                  <select
                    [id]="'acg-sort-' + card.id"
                    [ngModel]="placement()[card.id] ?? ''"
                    [ngModelOptions]="{ standalone: true }"
                    [disabled]="done()"
                    (ngModelChange)="setBucket(card.id, $event)"
                  >
                    <option value="">— choose —</option>
                    @for (bucket of sort().buckets; track bucket.id) {
                      <option [value]="bucket.id">{{ bucket.label }}</option>
                    }
                  </select>
                </li>
              }
            </ul>
            @if (!done()) {
              <button
                type="button"
                class="acg__action"
                [disabled]="!allPlaced()"
                (click)="checkSort()"
              >
                Check answers
              </button>
            }
          }

          @case ('scenario_cards') {
            @for (scenario of scenario().scenarios; track scenario.id) {
              <fieldset class="acg__scenario">
                <legend>{{ scenario.prompt }}</legend>
                @for (choice of scenario.choices; track choice.id) {
                  <label class="acg__choice">
                    <input
                      type="radio"
                      [name]="'acg-scenario-' + scenario.id"
                      [value]="choice.id"
                      [checked]="answers()[scenario.id] === choice.id"
                      [disabled]="done()"
                      (change)="setAnswer(scenario, choice)"
                    />
                    {{ choice.text }}
                  </label>
                }
                @if (feedback()[scenario.id]; as fb) {
                  <p class="acg__feedback">{{ fb }}</p>
                }
              </fieldset>
            }
            @if (!done()) {
              <button
                type="button"
                class="acg__action"
                [disabled]="!allAnswered()"
                (click)="finishScenarios()"
              >
                Finish
              </button>
            }
          }
        }

        @if (done()) {
          <p class="acg__done" role="status">{{ doneMessage() }}</p>
        }
      </section>
    }
  `,
  styles: [
    `
      .acg__title {
        margin: 0 0 0.5rem;
        font-size: 1.25rem;
      }
      .acg__status {
        min-height: 1.25rem;
        font-size: 0.875rem;
        color: var(--assurance-color-text-muted, #6b7280);
      }
      .acg__grid {
        list-style: none;
        margin: 0;
        padding: 0;
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(8rem, 1fr));
        gap: 0.75rem;
      }
      .acg__card {
        width: 100%;
        min-height: 5rem;
        padding: 0.75rem;
        border: 1px solid rgb(27 30 35 / 0.12);
        border-radius: 12px;
        background: linear-gradient(180deg, #ffffff 0%, #faf7f1 100%);
        box-shadow:
          0 1px 0 rgb(255 255 255 / 0.9) inset,
          0 2px 4px rgb(27 30 35 / 0.08),
          0 6px 14px rgb(27 30 35 / 0.05);
        transition:
          transform 180ms cubic-bezier(0.2, 0.8, 0.2, 1),
          box-shadow 180ms ease,
          border-color 180ms ease;
        cursor: pointer;
        display: flex;
        flex-direction: column;
        gap: 0.25rem;
        text-align: left;
        font: inherit;
      }
      .acg__card--selected {
        outline: 3px solid var(--sf-amber, #f5b82e);
        outline-offset: 1px;
        transform: translateY(-3px) scale(1.03);
        box-shadow:
          0 0 0 6px rgb(245 184 46 / 0.2),
          0 12px 24px rgb(27 30 35 / 0.14);
      }
      .acg__card--matched {
        color: var(--sf-ink, #1b1e23);
        opacity: 1;
        cursor: default;
        background: linear-gradient(180deg, #f0fbf6, #e1f5eb);
        border-color: #1e9e6a;
        animation: acg-match 520ms cubic-bezier(0.2, 1.4, 0.4, 1);
      }
      .acg__card--miss {
        animation: acg-miss 420ms ease;
        border-color: #dc2626;
      }
      @keyframes acg-match {
        0% {
          transform: scale(1);
        }
        40% {
          transform: scale(1.08) rotate(-1deg);
          box-shadow: 0 0 0 8px rgb(30 158 106 / 0.2);
        }
        100% {
          transform: scale(1);
        }
      }
      @keyframes acg-miss {
        20% {
          transform: translateX(-6px);
        }
        40% {
          transform: translateX(6px);
        }
        60% {
          transform: translateX(-3px);
        }
        80% {
          transform: translateX(2px);
        }
      }
      @media (prefers-reduced-motion: reduce) {
        .acg__card,
        .acg__card--selected,
        .acg__card--matched,
        .acg__card--miss {
          animation: none;
          transition: none;
          transform: none;
        }
      }
      /* A picture face (a pictogram): shown whole, above its label. */
      .acg__face-img {
        display: block;
        width: 100%;
        max-width: 5rem;
        aspect-ratio: 1;
        object-fit: contain;
        margin: 0 auto;
        pointer-events: none;
      }
      .acg__clock {
        margin: 0 0 0.5rem;
        font-size: 1.25rem;
        font-weight: 700;
        font-variant-numeric: tabular-nums;
      }
      .acg__clock--low {
        color: #b42318;
      }
      .acg__timeup {
        margin: 0 0 0.75rem;
        padding: 0.75rem 1rem;
        border-radius: var(--assurance-radius, 0.5rem);
        background: #fff4e5;
      }
      .acg__timeup p {
        margin: 0;
        font-weight: 600;
      }
      .acg__card-reveal {
        font-size: 0.8125rem;
        color: var(--assurance-color-text-muted, #6b7280);
      }
      .acg__rows {
        list-style: none;
        margin: 0;
        padding: 0;
        display: flex;
        flex-direction: column;
        gap: 0.5rem;
      }
      .acg__row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 1rem;
      }
      .acg__row select {
        min-width: 10rem;
        min-height: 2.5rem;
      }
      .acg__scenario {
        border: 1px solid var(--assurance-border, #d1d5db);
        border-radius: var(--assurance-radius, 0.5rem);
        margin: 0 0 1rem;
        padding: 0.75rem 1rem;
      }
      .acg__choice {
        display: flex;
        align-items: center;
        gap: 0.5rem;
        padding: 0.25rem 0;
      }
      .acg__feedback {
        margin: 0.5rem 0 0;
        font-size: 0.875rem;
      }
      .acg__action {
        margin-top: 1rem;
        min-height: 2.75rem;
        padding: 0 1.25rem;
        border: 0;
        border-radius: var(--assurance-radius, 0.5rem);
        background: var(--assurance-primary, #0b5fff);
        color: #fff;
        font: inherit;
        cursor: pointer;
      }
      .acg__action:disabled {
        opacity: 0.5;
        cursor: not-allowed;
      }
      .acg__done {
        margin-top: 1rem;
        font-weight: 600;
      }
      .acg__error {
        color: #b00020;
      }
    `,
  ],
})
export class AccessibleCardGameComponent implements OnInit {
  readonly config = input.required<CardGameConfig>();
  /** Resolved pictures for picture faces, by face id (the host resolves `asset:` refs). */
  readonly images = input<Readonly<Record<string, string>>>({});
  readonly completed = output<GameResult>();

  private readonly sfx = inject(SfxService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly fx = inject(FxBurstService);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  /** Matches in a row, so each one chimes a step higher. */
  private streak = 0;
  /** The two cells of a wrong pair, shaking for a moment. */
  protected readonly missed = signal<string[]>([]);

  protected readonly configError = signal<string | null>(null);
  protected readonly announce = signal('');
  protected readonly done = signal(false);
  protected readonly doneMessage = signal('');

  // flip_reveal
  protected readonly revealed = signal<ReadonlySet<string>>(new Set());
  // match_pairs
  protected readonly matchCells = signal<MatchCell[]>([]);
  private readonly matched = signal<ReadonlySet<string>>(new Set());
  private readonly firstPickId = signal<string | null>(null);
  private readonly attempts = signal(0);
  protected readonly matchedCount = computed(() => this.matched().size);
  // A timed round (Pictogram Blitz): `timeLimitSeconds` on the config.
  protected readonly timeLimit = computed(() => {
    const cfg = this.config();
    return cfg.kind === 'match_pairs' && (cfg.timeLimitSeconds ?? 0) > 0
      ? (cfg.timeLimitSeconds as number)
      : 0;
  });
  protected readonly secondsLeft = signal(0);
  protected readonly timeUp = signal(false);
  private clock: ReturnType<typeof setInterval> | null = null;
  // sort_buckets
  protected readonly placement = signal<Record<string, string>>({});
  // scenario_cards
  protected readonly answers = signal<Record<string, string>>({});
  protected readonly feedback = signal<Record<string, string>>({});

  // Narrowing helpers for the template (only read inside the matching @case).
  protected readonly flip = computed(() => this.config() as FlipRevealConfig);
  protected readonly match = computed(() => this.config() as MatchPairsConfig);
  protected readonly sort = computed(() => this.config() as SortBucketsConfig);
  protected readonly scenario = computed(() => this.config() as ScenarioCardsConfig);

  protected readonly allPlaced = computed(() => {
    const p = this.placement();
    return this.sort().cards.every((c) => !!p[c.id]);
  });
  protected readonly allAnswered = computed(() => {
    const a = this.answers();
    return this.scenario().scenarios.every((s) => !!a[s.id]);
  });

  ngOnInit(): void {
    const cfg = this.config();
    const errors = validateCardGameConfig(cfg);
    if (errors.length > 0) {
      this.configError.set(errors[0]);
      return;
    }
    this.sfx.preload(['card-flip', 'select', 'match', 'correct', 'incorrect', 'lesson-complete']);
    this.destroyRef.onDestroy(() => this.stopClock());
    if (cfg.kind === 'match_pairs') {
      this.matchCells.set(this.buildMatchCells(cfg));
      this.startClock();
    } else if (cfg.kind === 'sort_buckets') {
      this.placement.set(Object.fromEntries(cfg.cards.map((c) => [c.id, ''])));
    } else if (cfg.kind === 'scenario_cards') {
      this.answers.set(Object.fromEntries(cfg.scenarios.map((s) => [s.id, ''])));
    }
  }

  // ---- flip_reveal --------------------------------------------------------
  protected isRevealed(id: string): boolean {
    return this.revealed().has(id);
  }
  protected reveal(id: string): void {
    if (this.revealed().has(id)) return;
    const next = new Set(this.revealed());
    next.add(id);
    this.revealed.set(next);
    this.sfx.play('card-flip');
    const total = this.flip().cards.length;
    this.announce.set(`Revealed ${next.size} of ${total}.`);
    if (next.size === total) {
      this.finish(
        {
          kind: 'flip_reveal',
          totalItems: total,
          correctCount: total,
          responses: { revealed: [...next] },
        },
        'All cards revealed.',
      );
    }
  }

  // ---- match_pairs --------------------------------------------------------
  private buildMatchCells(cfg: MatchPairsConfig): MatchCell[] {
    const cells: MatchCell[] = [];
    for (const p of cfg.pairs) {
      for (const [side, face] of [
        ['q', p.question],
        ['a', p.answer],
      ] as const) {
        cells.push({
          id: `${p.id}:${side}`,
          pairId: p.id,
          label: face.label,
          faceId: face.id,
          imageUrl: face.imageUrl,
        });
      }
    }
    if (cfg.shuffle !== false) {
      for (let i = cells.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [cells[i], cells[j]] = [cells[j], cells[i]];
      }
    }
    return cells;
  }
  /** The face's picture: one the host resolved, or a URL the config carries directly. */
  protected faceImage(cell: MatchCell): string | null {
    const resolved = this.images()[cell.faceId];
    if (resolved) return resolved;
    const url = cell.imageUrl ?? '';
    return /^(https:\/\/|data:image\/)/.test(url) ? url : null;
  }

  // The clock runs only for a timed round. Running out ends the round unfinished: nothing
  // is sent to the server, and "Play again" deals a fresh board.
  private startClock(): void {
    this.stopClock();
    const limit = this.timeLimit();
    if (!limit) return;
    this.secondsLeft.set(limit);
    this.timeUp.set(false);
    this.clock = setInterval(() => {
      const left = this.secondsLeft() - 1;
      this.secondsLeft.set(Math.max(0, left));
      if (left === 10) this.announce.set('Ten seconds left.');
      if (left <= 0) {
        this.stopClock();
        this.timeUp.set(true);
        this.firstPickId.set(null);
        this.sfx.play('incorrect');
      }
    }, 1000);
  }
  private stopClock(): void {
    if (this.clock !== null) clearInterval(this.clock);
    this.clock = null;
  }
  protected restartMatch(): void {
    this.matched.set(new Set());
    this.attempts.set(0);
    this.firstPickId.set(null);
    this.matchCells.set(this.buildMatchCells(this.match()));
    this.announce.set('New round. The clock is running.');
    this.startClock();
  }

  protected isMatched(cell: MatchCell): boolean {
    return this.matched().has(cell.pairId);
  }
  protected isSelected(cell: MatchCell): boolean {
    return this.firstPickId() === cell.id;
  }
  protected pick(cell: MatchCell): void {
    if (this.done() || this.timeUp() || this.isMatched(cell)) return;
    const first = this.firstPickId();
    if (first === cell.id) {
      this.firstPickId.set(null);
      return;
    }
    if (!first) {
      this.firstPickId.set(cell.id);
      this.sfx.play('select');
      this.announce.set(`Selected ${cell.label}. Choose its match.`);
      return;
    }
    const firstCell = this.matchCells().find((c) => c.id === first);
    this.firstPickId.set(null);
    if (!firstCell) return;
    this.attempts.update((a) => a + 1);
    if (firstCell.pairId === cell.pairId) {
      const next = new Set(this.matched());
      next.add(cell.pairId);
      this.matched.set(next);
      this.announce.set(`Matched ${firstCell.label} with ${cell.label}.`);
      const totalPairs = this.match().pairs.length;
      this.streak++;
      // Each match in a row chimes a whole tone higher (capped at an octave).
      const rate = Math.pow(2, Math.min(this.streak - 1, 6) / 6);
      if (next.size < totalPairs) this.sfx.play('match', { rate });
      this.fx.burstFrom(this.cellEl(firstCell.id), 'correct');
      this.fx.burstFrom(this.cellEl(cell.id), 'correct');
      if (next.size === totalPairs) {
        this.stopClock();
        const score = Math.min(100, Math.round((totalPairs / this.attempts()) * 100));
        this.finish(
          {
            kind: 'match_pairs',
            totalItems: totalPairs,
            correctCount: totalPairs,
            score,
            responses: { attempts: this.attempts() },
          },
          this.timeLimit()
            ? `All pairs matched with ${this.secondsLeft()} seconds to spare — ${score}%.`
            : `All pairs matched — ${score}%.`,
        );
      }
    } else {
      this.streak = 0;
      this.sfx.play('incorrect');
      this.missed.set([firstCell.id, cell.id]);
      setTimeout(() => this.missed.set([]), 450);
      this.announce.set(`${firstCell.label} and ${cell.label} do not match. Try again.`);
    }
  }

  private cellEl(id: string): Element | null {
    // Cell ids are config ids plus ':q'/':a'; compare attributes rather than build a
    // selector, so no id can break the query.
    return (
      Array.from(this.host.nativeElement.querySelectorAll('[data-cell]')).find(
        (el) => el.getAttribute('data-cell') === id,
      ) ?? null
    );
  }

  // ---- sort_buckets -------------------------------------------------------
  protected setBucket(cardId: string, bucketId: string): void {
    this.placement.set({ ...this.placement(), [cardId]: bucketId });
  }
  protected checkSort(): void {
    const cfg = this.sort();
    const placement = this.placement();
    let correct = 0;
    for (const card of cfg.cards) {
      const bucket = cfg.buckets.find((b) => b.id === placement[card.id]);
      if (bucket?.correctCardIds.includes(card.id)) correct++;
    }
    const total = cfg.cards.length;
    const score = Math.round((correct / total) * 100);
    this.finish(
      {
        kind: 'sort_buckets',
        totalItems: total,
        correctCount: correct,
        score,
        responses: { placements: { ...placement } },
      },
      `You placed ${correct} of ${total} correctly — ${score}%.`,
    );
  }

  // ---- scenario_cards -----------------------------------------------------
  protected setAnswer(
    scenario: ScenarioCardsConfig['scenarios'][number],
    choice: ScenarioCardsConfig['scenarios'][number]['choices'][number],
  ): void {
    this.answers.set({ ...this.answers(), [scenario.id]: choice.id });
    if (this.scenario().showImmediateFeedback !== false) {
      const msg = choice.feedback ?? (choice.isCorrect ? 'Correct.' : 'Not the best choice.');
      this.feedback.set({ ...this.feedback(), [scenario.id]: msg });
      this.sfx.play(choice.isCorrect ? 'correct' : 'incorrect');
      this.announce.set(msg);
    }
  }
  protected finishScenarios(): void {
    const cfg = this.scenario();
    const answers = this.answers();
    let correct = 0;
    for (const s of cfg.scenarios) {
      const choice = s.choices.find((c) => c.id === answers[s.id]);
      if (choice?.isCorrect) correct++;
    }
    const total = cfg.scenarios.length;
    const score = Math.round((correct / total) * 100);
    this.finish(
      {
        kind: 'scenario_cards',
        totalItems: total,
        correctCount: correct,
        score,
        responses: { choices: { ...answers } },
      },
      `You answered ${correct} of ${total} correctly — ${score}%.`,
    );
  }

  // ---- shared -------------------------------------------------------------
  private finish(result: GameResult, message: string): void {
    if (this.done()) return;
    this.done.set(true);
    this.doneMessage.set(message);
    this.announce.set(message);
    this.sfx.play('lesson-complete');
    if ((result.score ?? 0) >= 80) this.fx.burstFrom(this.host.nativeElement, 'confetti');
    this.completed.emit(result);
  }
}
