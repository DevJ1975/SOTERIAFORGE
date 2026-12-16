import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  ElementRef,
  computed,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import {
  ArcadeApi,
  type ApiArcadeGame,
  type ApiArcadeProfile,
  type ApiDaily,
  type ApiGameBoard,
  type ApiLeague,
  type ApiStandings,
  type ArcadeCategory,
} from '@assurance/lms-core';
import { SfIconComponent } from '@assurance/ui';
import { ArcadeCarouselComponent } from './arcade-carousel.component';

const CATEGORIES: readonly { id: ArcadeCategory | 'all'; label: string }[] = [
  { id: 'all', label: 'All cabinets' },
  { id: 'construction', label: 'Construction' },
  { id: 'general-industry', label: 'General industry' },
  { id: 'equipment', label: 'Equipment' },
];

type Board = 'game' | 'season' | 'league';

/**
 * The Forge Arcade (docs/arcade.md): every simulator lesson as a cabinet, the daily
 * challenge, and the boards across tenants. Arcade feel, safety rules:
 *
 * - Scores are the server's replay of each run; this page only shows them.
 * - Ranked on score, then fewer mistakes, then who got there first. Never on speed,
 *   and there is no timer anywhere.
 * - A learner appears on the boards (shared across companies) only as first initial and
 *   last name, only after choosing to and saying they are 18 or over, and only if their
 *   employer allows it. The league ranks
 *   employers, not people, and only those with enough players.
 */
@Component({
  selector: 'assurance-arcade-page',
  standalone: true,
  imports: [FormsModule, RouterLink, SfIconComponent, ArcadeCarouselComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="arc">
      <header class="arc__marquee">
        <p class="arc__eyebrow">Soteria Forge</p>
        <h1 class="arc__title">Arcade</h1>
        <p class="arc__lede">
          Every simulator, scored by the server. Safe calls build your streak; clean runs earn a
          bonus. No clock: nothing here rewards rushing.
        </p>
      </header>

      @if (error()) {
        <p class="arc__panel arc__error" role="alert">{{ error() }}</p>
      }

      @if (games(); as all) {
        <assurance-arcade-carousel [games]="all" (board)="openBoard($event)" />
      }

      @if (daily(); as d) {
        @if (d.game) {
          <section class="arc__panel arc__daily" aria-labelledby="arc-daily">
            <div>
              <p class="arc__eyebrow">Daily challenge · {{ d.day }}</p>
              <h2 class="arc__h2" id="arc-daily">{{ d.game.title }}</h2>
              <p class="arc__sub">
                Same run for everyone today. One ranked attempt; after that it is practice.
              </p>
            </div>
            @if (dailyLink(); as link) {
              <a class="arc__start" [routerLink]="link" [queryParams]="{ challenge: 'daily' }">
                {{ d.rankedAttemptUsed ? 'Practice' : 'Press start' }}
                <sf-icon name="play" size="sm" />
              </a>
            } @else {
              <p class="arc__sub">Not in your courses yet.</p>
            }
          </section>
        }
      }

      <section aria-labelledby="arc-cabinets">
        <div class="arc__row">
          <h2 class="arc__h2" id="arc-cabinets">Cabinets</h2>
          <div class="arc__tabs" role="group" aria-label="Category">
            @for (c of categories; track c.id) {
              <button
                type="button"
                class="arc__chip"
                [attr.aria-pressed]="category() === c.id"
                (click)="category.set(c.id)"
              >
                {{ c.label }}
              </button>
            }
          </div>
        </div>

        @if (games() === null) {
          <p class="arc__sub" role="status">Loading cabinets…</p>
        } @else if (shown().length === 0) {
          <p class="arc__sub">No simulators here yet.</p>
        } @else {
          <ul class="arc__grid">
            @for (g of shown(); track g.key) {
              <li class="arc__cab" [class.is-daily]="g.daily">
                <p class="arc__eyebrow">
                  {{ label(g.category) }} ·
                  {{ g.kind === 'quiz' ? 'Lightning round' : 'Simulator' }}
                </p>
                <h3 class="arc__h3">{{ g.title }}</h3>
                <p class="arc__hi">
                  @if (g.best; as b) {
                    <span class="arc__score">{{ pad(b.score) }}</span>
                    @if (b.clean) {
                      <span class="arc__tag arc__tag--clean">Clean run</span>
                    }
                    @if (g.ranked) {
                      <span class="arc__sub">{{ attemptsLeft(b.rankedAttempts) }}</span>
                    }
                  } @else {
                    <span class="arc__score arc__score--none">---</span>
                    <span class="arc__sub">Not played this season</span>
                  }
                </p>
                <p class="arc__sub">
                  @if (!g.ranked) {
                    Practice: not ranked.
                  }
                </p>
                <div class="arc__actions">
                  @if (g.lessonId && g.courseId && g.enrolled) {
                    <a
                      class="arc__start"
                      [routerLink]="['/courses', g.courseId, 'lessons', g.lessonId]"
                    >
                      Play <sf-icon name="play" size="sm" />
                    </a>
                  } @else if (g.courseId) {
                    <a class="arc__link" [routerLink]="['/courses', g.courseId]">Open the course</a>
                  } @else {
                    <span class="arc__sub">Not in your courses yet</span>
                  }
                  @if (g.ranked) {
                    <button type="button" class="arc__link" (click)="openBoard(g)">
                      High scores
                    </button>
                  }
                </div>
              </li>
            }
          </ul>
        }
      </section>

      <section class="arc__panel" aria-labelledby="arc-boards" #boards>
        <div class="arc__row">
          <h2 class="arc__h2" id="arc-boards">High scores · {{ season() }}</h2>
          <div class="arc__tabs" role="group" aria-label="Board">
            <button
              type="button"
              class="arc__chip"
              [attr.aria-pressed]="boardTab() === 'season'"
              (click)="boardTab.set('season')"
            >
              Season
            </button>
            <button
              type="button"
              class="arc__chip"
              [attr.aria-pressed]="boardTab() === 'league'"
              (click)="boardTab.set('league')"
            >
              League
            </button>
            @if (gameBoard(); as gb) {
              <button
                type="button"
                class="arc__chip"
                [attr.aria-pressed]="boardTab() === 'game'"
                (click)="boardTab.set('game')"
              >
                {{ boardTitle() }}
              </button>
            }
          </div>
        </div>

        @switch (boardTab()) {
          @case ('season') {
            <p class="arc__sub">
              Season points: your best of your first three ranked runs on each simulator, plus a
              bonus for each clean run. Breadth beats grinding one cabinet.
            </p>
            @if (standings(); as s) {
              <ol class="arc__board">
                @for (r of s.top; track r.rank + r.handle) {
                  <li class="arc__line">
                    <span class="arc__rank">{{ ordinal(r.rank) }}</span>
                    <span class="arc__handle">{{ r.handle }}</span>
                    <span class="arc__crew">{{ r.crew }}</span>
                    <span class="arc__score">{{ r.points }}</span>
                  </li>
                } @empty {
                  <li class="arc__sub">No ranked runs yet this season. Be first.</li>
                }
              </ol>
              @if (s.me; as me) {
                <p class="arc__you">
                  You: {{ me.points }} points · {{ me.cleanRuns }} clean runs ·
                  {{ place(me) }}
                </p>
              }
            }
          }
          @case ('league') {
            <p class="arc__sub">
              Employers, not people: average season points per player. A crew needs
              {{ league()?.minParticipants ?? 5 }} players to appear.
            </p>
            @if (league(); as l) {
              <ol class="arc__board">
                @for (r of l.table; track r.rank + r.crew) {
                  <li class="arc__line">
                    <span class="arc__rank">{{ ordinal(r.rank) }}</span>
                    <span class="arc__handle">{{ r.crew }}</span>
                    <span class="arc__crew"
                      >{{ r.participants }} players · {{ r.cleanRuns }} clean</span
                    >
                    <span class="arc__score">{{ r.average }}</span>
                  </li>
                } @empty {
                  <li class="arc__sub">No crew has enough players yet.</li>
                }
              </ol>
              @if (l.mine?.needed) {
                <p class="arc__you">Your crew needs {{ l.mine?.needed }} more players to appear.</p>
              }
            }
          }
          @case ('game') {
            @if (gameBoard(); as gb) {
              <ol class="arc__board">
                @for (r of gb.top; track r.rank + r.handle) {
                  <li class="arc__line">
                    <span class="arc__rank">{{ ordinal(r.rank) }}</span>
                    <span class="arc__handle">{{ r.handle }}</span>
                    <span class="arc__crew">
                      {{ r.crew }}
                      @if (r.clean) {
                        <span class="arc__tag arc__tag--clean">Clean</span>
                      }
                    </span>
                    <span class="arc__score">{{ pad(r.score) }}</span>
                  </li>
                } @empty {
                  <li class="arc__sub">No ranked runs yet.</li>
                }
              </ol>
              @if (gb.me; as me) {
                <p class="arc__you">
                  Your best: {{ pad(me.score) }} · {{ me.mistakes }} mistakes · {{ place(me) }}
                </p>
              }
            }
          }
        }
      </section>

      <section class="arc__panel" aria-labelledby="arc-handle">
        <h2 class="arc__h2" id="arc-handle">Your name on the boards</h2>
        @if (profile(); as p) {
          @if (!p.tenantAllowsBoards) {
            <p class="arc__sub">
              Your organization hasn't turned on public boards. Your scores still count for your
              {{ p.tenantInLeague ? "crew's league standing" : 'own record' }}, and you see your own
              rank here.
            </p>
          } @else if (p.handle) {
            <p>
              On the boards as <strong class="arc__handle">{{ p.handle }}</strong
              >.
            </p>
            <div class="arc__actions">
              <button type="button" class="arc__link" (click)="leave(false)">
                Leave the boards
              </button>
              <button type="button" class="arc__link" (click)="leave(true)">
                Leave and delete my arcade results
              </button>
            </div>
          } @else if (!p.name) {
            <p class="arc__sub">
              Your profile has no first and last name yet. Ask your admin to add it, then you can
              join the boards.
            </p>
          } @else {
            <p class="arc__sub">
              Optional. The boards are shared with players at other companies. You'd appear as
              <strong class="arc__handle">{{ p.name }}</strong> (first initial and last name), next
              to your organization's label.
            </p>
            <form class="arc__form" (ngSubmit)="join()">
              <label class="arc__check">
                <input type="checkbox" name="adult" [(ngModel)]="adult" required />
                <span>I am 18 or over</span>
              </label>
              <button type="submit" class="arc__start" [disabled]="!adult">
                Show me as {{ p.name }}
              </button>
            </form>
            @if (handleError()) {
              <p class="arc__error" role="alert">{{ handleError() }}</p>
            }
          }
        }
      </section>
    </div>
  `,
  styles: [
    `
      :host {
        --arc-ink: #0a0d18;
        --arc-panel: #121831;
        --arc-line: #263056;
        --arc-neon: #33f2d9;
        --arc-amber: #ffc233;
        --arc-pink: #ff6bd6;
        --arc-paper: #eef2ff;
        --arc-dim: #a7b4d9;
        display: block;
      }
      .arc {
        background: radial-gradient(1200px 500px at 20% -10%, #1b2560 0%, var(--arc-ink) 60%);
        color: var(--arc-paper);
        border-radius: var(--sf-radius-lg, 16px);
        padding: var(--sf-space-6, 24px);
        display: grid;
        /* One column that can shrink: otherwise a wide child (a board row, the
           carousel) stretches the track past the page on an unfolded iPhone Duo. */
        grid-template-columns: minmax(0, 1fr);
        gap: var(--sf-space-6, 24px);
      }
      .arc__marquee {
        text-align: center;
      }
      .arc__title {
        font:
          900 clamp(2.5rem, 6vw, 4rem) / 1 ui-monospace,
          'SF Mono',
          Menlo,
          monospace;
        letter-spacing: 0.12em;
        text-transform: uppercase;
        margin: 0;
        color: var(--arc-neon);
        text-shadow:
          0 0 12px rgb(51 242 217 / 60%),
          0 0 2px var(--arc-neon);
      }
      .arc__eyebrow {
        font:
          700 0.75rem/1.2 ui-monospace,
          Menlo,
          monospace;
        letter-spacing: 0.14em;
        text-transform: uppercase;
        color: var(--arc-pink);
        margin: 0 0 4px;
      }
      .arc__lede,
      .arc__sub {
        color: var(--arc-dim);
        margin: 4px 0;
      }
      .arc__h2 {
        font:
          800 1.25rem/1.2 ui-monospace,
          Menlo,
          monospace;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        margin: 0;
      }
      .arc__h3 {
        font-size: 1.05rem;
        margin: 0 0 8px;
      }
      .arc__panel {
        background: var(--arc-panel);
        border: 1px solid var(--arc-line);
        border-radius: 12px;
        padding: 20px;
      }
      .arc__daily {
        display: flex;
        flex-wrap: wrap;
        gap: 16px;
        align-items: center;
        justify-content: space-between;
        border-color: var(--arc-amber);
        box-shadow: 0 0 24px rgb(255 194 51 / 18%);
      }
      .arc__row {
        display: flex;
        flex-wrap: wrap;
        gap: 12px;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 12px;
      }
      .arc__tabs {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
      }
      .arc__chip {
        background: transparent;
        color: var(--arc-dim);
        border: 1px solid var(--arc-line);
        border-radius: 999px;
        padding: 6px 14px;
        font: inherit;
        cursor: pointer;
      }
      .arc__chip[aria-pressed='true'] {
        color: var(--arc-ink);
        background: var(--arc-neon);
        border-color: var(--arc-neon);
      }
      .arc__grid {
        list-style: none;
        padding: 0;
        margin: 0;
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
        gap: 16px;
      }
      .arc__cab {
        background: linear-gradient(180deg, #172050, var(--arc-panel));
        border: 1px solid var(--arc-line);
        border-radius: 12px;
        padding: 16px;
        display: flex;
        flex-direction: column;
      }
      .arc__cab.is-daily {
        border-color: var(--arc-amber);
      }
      .arc__hi {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        align-items: baseline;
        margin: 0;
      }
      .arc__score {
        font:
          900 1.6rem/1 ui-monospace,
          Menlo,
          monospace;
        color: var(--arc-amber);
        font-variant-numeric: tabular-nums;
      }
      .arc__score--none {
        color: var(--arc-line);
      }
      .arc__tag {
        font:
          700 0.7rem/1 ui-monospace,
          Menlo,
          monospace;
        text-transform: uppercase;
        border-radius: 4px;
        padding: 3px 6px;
      }
      .arc__tag--clean {
        background: rgb(51 242 217 / 15%);
        color: var(--arc-neon);
      }
      .arc__actions {
        margin-top: auto;
        display: flex;
        flex-wrap: wrap;
        gap: 12px;
        align-items: center;
        padding-top: 12px;
      }
      .arc__start {
        display: inline-flex;
        gap: 8px;
        align-items: center;
        background: var(--arc-neon);
        color: var(--arc-ink);
        border: 0;
        border-radius: 8px;
        padding: 10px 16px;
        font:
          800 0.9rem/1 ui-monospace,
          Menlo,
          monospace;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        text-decoration: none;
        cursor: pointer;
      }
      .arc__start[disabled] {
        opacity: 0.5;
        cursor: not-allowed;
      }
      .arc__link {
        background: none;
        border: 0;
        padding: 0;
        color: var(--arc-neon);
        font: inherit;
        text-decoration: underline;
        cursor: pointer;
      }
      .arc__board {
        list-style: none;
        padding: 0;
        margin: 12px 0 0;
      }
      .arc__line {
        display: grid;
        grid-template-columns: 3.5rem 1fr 1fr auto;
        gap: 12px;
        align-items: center;
        padding: 10px 4px;
        border-bottom: 1px dashed var(--arc-line);
        font-family: ui-monospace, Menlo, monospace;
      }
      .arc__rank {
        color: var(--arc-pink);
        font-weight: 800;
      }
      .arc__handle {
        color: var(--arc-paper);
        font-weight: 800;
        font-family: ui-monospace, Menlo, monospace;
      }
      .arc__crew {
        color: var(--arc-dim);
      }
      .arc__you {
        margin: 12px 0 0;
        color: var(--arc-amber);
        font-family: ui-monospace, Menlo, monospace;
      }
      .arc__form {
        display: flex;
        flex-wrap: wrap;
        gap: 16px;
        align-items: end;
      }
      .arc__field {
        display: grid;
        gap: 4px;
      }
      .arc__field input {
        background: var(--arc-ink);
        color: var(--arc-paper);
        border: 1px solid var(--arc-line);
        border-radius: 8px;
        padding: 8px 10px;
        font:
          700 1rem ui-monospace,
          Menlo,
          monospace;
      }
      .arc__check {
        display: flex;
        gap: 8px;
        align-items: center;
      }
      .arc__error {
        color: #ff8f8f;
      }
      .arc a:focus-visible,
      .arc button:focus-visible,
      .arc input:focus-visible {
        outline: 3px solid var(--arc-amber);
        outline-offset: 2px;
      }
      @media (prefers-reduced-motion: no-preference) {
        .arc__cab {
          transition: transform 120ms ease;
        }
        .arc__cab:hover {
          transform: translateY(-2px);
        }
      }
    `,
  ],
})
export class ArcadeComponent implements OnInit {
  private readonly api = inject(ArcadeApi);
  private readonly boards = viewChild<ElementRef<HTMLElement>>('boards');

  protected readonly categories = CATEGORIES;
  protected readonly category = signal<ArcadeCategory | 'all'>('all');
  protected readonly games = signal<ApiArcadeGame[] | null>(null);
  protected readonly season = signal('');
  protected readonly daily = signal<ApiDaily | null>(null);
  protected readonly standings = signal<ApiStandings | null>(null);
  protected readonly league = signal<ApiLeague | null>(null);
  protected readonly gameBoard = signal<ApiGameBoard | null>(null);
  protected readonly boardTitle = signal('');
  protected readonly boardTab = signal<Board>('season');
  protected readonly profile = signal<ApiArcadeProfile | null>(null);
  protected readonly error = signal('');
  protected readonly handleError = signal('');
  protected adult = false;

  protected readonly shown = computed(() => {
    const all = this.games() ?? [];
    const c = this.category();
    const list = c === 'all' ? all : all.filter((g) => g.category === c);
    // Ranked simulators first, then practice rounds; alphabetical within each.
    return [...list].sort(
      (a, b) => Number(b.ranked) - Number(a.ranked) || a.title.localeCompare(b.title),
    );
  });

  protected readonly dailyLink = computed(() => {
    const d = this.daily();
    const game = (this.games() ?? []).find((g) => g.key === d?.game?.key);
    if (!d?.lessonId || !game?.courseId || !game.enrolled) return null;
    return ['/courses', game.courseId, 'lessons', d.lessonId];
  });

  ngOnInit(): void {
    // Each panel loads on its own, so one slow or failing board doesn't blank the page.
    void this.load(async () => {
      const games = await this.api.games();
      this.games.set(games.games);
      this.season.set(games.season);
    }, true);
    void this.load(async () => this.daily.set(await this.api.daily()));
    void this.load(async () => this.standings.set(await this.api.standings()));
    void this.load(async () => this.league.set(await this.api.league()));
    void this.load(async () => this.profile.set(await this.api.profile()));
  }

  private async load(step: () => Promise<void>, cabinets = false): Promise<void> {
    try {
      await step();
    } catch (err) {
      if (cabinets) this.games.set([]);
      this.error.set(this.message(err, 'The arcade is unavailable right now. Try again soon.'));
    }
  }

  protected async openBoard(game: ApiArcadeGame): Promise<void> {
    try {
      this.gameBoard.set(await this.api.board(game.key));
      this.boardTitle.set(game.title);
      this.boardTab.set('game');
      // From the carousel or a cabinet card, bring the board into view.
      this.boards()?.nativeElement.scrollIntoView?.({ block: 'start' });
    } catch (err) {
      this.error.set(this.message(err, 'That board is unavailable right now.'));
    }
  }

  protected async join(): Promise<void> {
    this.handleError.set('');
    try {
      this.profile.set(await this.api.join(this.adult));
      this.standings.set(await this.api.standings());
    } catch (err) {
      this.handleError.set(this.message(err, 'Could not join the boards.'));
    }
  }

  protected async leave(erase: boolean): Promise<void> {
    await this.api.leave(erase);
    this.profile.set(await this.api.profile());
    this.standings.set(await this.api.standings());
    if (erase) this.games.set((await this.api.games()).games);
  }

  protected label(category: ArcadeCategory): string {
    return CATEGORIES.find((c) => c.id === category)?.label ?? category;
  }

  protected pad(score: number): string {
    return String(score).padStart(3, '0');
  }

  protected ordinal(rank: number): string {
    const s = ['th', 'st', 'nd', 'rd'];
    const v = rank % 100;
    return rank + (s[(v - 20) % 10] ?? s[v] ?? s[0]);
  }

  protected attemptsLeft(used: number): string {
    const left = Math.max(0, 3 - used);
    return left === 0
      ? 'Ranked runs used: practice'
      : `${left} ranked ${left === 1 ? 'run' : 'runs'} left`;
  }

  protected place(me: { rank?: number | null; band?: string | null; onBoard: boolean }): string {
    if (!me.onBoard) return 'not on the public board';
    if (me.rank) return `${this.ordinal(me.rank)} place`;
    return me.band ?? 'keep going';
  }

  private message(err: unknown, fallback: string): string {
    if (err instanceof HttpErrorResponse && err.status === 400) {
      const detail = err.error?.name?.[0] ?? err.error?.confirmAdult?.[0];
      if (typeof detail === 'string') return detail;
    }
    return fallback;
  }
}
