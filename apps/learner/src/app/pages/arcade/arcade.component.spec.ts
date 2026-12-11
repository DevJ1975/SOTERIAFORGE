import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HttpErrorResponse } from '@angular/common/http';
import { provideRouter } from '@angular/router';
import {
  ArcadeApi,
  type ApiArcadeGame,
  type ApiArcadeProfile,
  type ApiGameBoard,
} from '@assurance/lms-core';
import { ArcadeComponent } from './arcade.component';

const game = (over: Partial<ApiArcadeGame>): ApiArcadeGame => ({
  key: 'construction-core/pfas',
  title: 'Inspect and don a harness',
  category: 'construction',
  kind: 'procedure',
  ranked: true,
  daily: false,
  lessonId: 'l1',
  courseId: 'c1',
  enrolled: true,
  best: null,
  ...over,
});

const profile = (over: Partial<ApiArcadeProfile> = {}): ApiArcadeProfile => ({
  name: 'A. Rigby',
  joined: false,
  handle: null,
  onBoards: false,
  tenantAllowsBoards: true,
  tenantInLeague: true,
  ...over,
});

const board: ApiGameBoard = {
  game: 'construction-core/pfas',
  season: '2026-11',
  top: [
    {
      rank: 1,
      handle: 'B. Spotts',
      crew: 'Anonymous crew',
      score: 100,
      mistakes: 0,
      clean: true,
      passed: true,
    },
    {
      rank: 2,
      handle: 'A. Rigby',
      crew: 'Acme Builders',
      score: 80,
      mistakes: 1,
      clean: false,
      passed: true,
    },
  ],
  me: {
    score: 80,
    mistakes: 1,
    clean: false,
    passed: true,
    rankedAttempts: 1,
    practiceRuns: 0,
    rank: 2,
    band: null,
    of: 2,
    onBoard: true,
  },
};

describe('ArcadeComponent', () => {
  let fixture: ComponentFixture<ArcadeComponent>;
  const api = {
    games: jest.fn(),
    daily: jest.fn(),
    standings: jest.fn(),
    league: jest.fn(),
    profile: jest.fn(),
    board: jest.fn(),
    join: jest.fn(),
    leave: jest.fn(),
  };
  const el = () => fixture.nativeElement as HTMLElement;
  const text = () => el().textContent ?? '';
  // Buttons on the page itself, not in the featured-cabinets carousel.
  const button = (label: string) =>
    Array.from(el().querySelectorAll('button:not(.car button)')).find((b) =>
      b.textContent?.trim().startsWith(label),
    );

  async function settle(): Promise<void> {
    await new Promise((resolve) => setTimeout(resolve));
    await fixture.whenStable();
    fixture.detectChanges();
  }

  async function render(): Promise<void> {
    fixture = TestBed.createComponent(ArcadeComponent);
    fixture.detectChanges();
    await settle();
  }

  beforeEach(async () => {
    jest.resetAllMocks();
    api.games.mockResolvedValue({
      season: '2026-11',
      games: [
        game({ best: { score: 90, clean: false, passed: true, rankedAttempts: 1 } }),
        game({
          key: 'gi/loto',
          title: 'Lock out a machine',
          category: 'general-industry',
          daily: true,
        }),
        game({
          key: 'gi/quiz',
          title: 'LOTO lightning round',
          category: 'general-industry',
          kind: 'quiz',
          ranked: false,
        }),
      ],
    });
    api.daily.mockResolvedValue({
      day: '2026-11-28',
      game: { key: 'gi/loto', title: 'Lock out a machine', category: 'general-industry' },
      lessonId: 'l1',
      rankedAttemptUsed: false,
    });
    api.standings.mockResolvedValue({
      season: '2026-11',
      top: [
        {
          rank: 1,
          handle: 'B. Spotts',
          crew: 'Anonymous crew',
          points: 240,
          cleanRuns: 2,
          games: 2,
        },
      ],
      me: null,
    });
    api.league.mockResolvedValue({
      season: '2026-11',
      minParticipants: 5,
      table: [],
      mine: { needed: 3 },
    });
    api.profile.mockResolvedValue(profile());
    api.board.mockResolvedValue(board);
    await TestBed.configureTestingModule({
      imports: [ArcadeComponent],
      providers: [provideRouter([]), { provide: ArcadeApi, useValue: api }],
    }).compileComponents();
  });

  it('shows the cabinets, ranked simulators first, with the daily challenge', async () => {
    await render();
    const titles = Array.from(el().querySelectorAll('.arc__cab h3')).map((h) =>
      h.textContent?.trim(),
    );
    expect(titles).toEqual([
      'Inspect and don a harness',
      'Lock out a machine',
      'LOTO lightning round',
    ]);
    expect(text()).toContain('Daily challenge · 2026-11-28');
    expect(text()).toContain('Press start');
    expect(text()).toContain('090');
    expect(text()).toContain('2 ranked runs left');
    expect(text()).toContain('Practice: not ranked.');
    expect(text()).not.toMatch(/second|timer|fastest/i);
  });

  it('filters by category', async () => {
    await render();
    button('Equipment')?.click();
    fixture.detectChanges();
    expect(text()).toContain('No simulators here yet.');
    button('General industry')?.click();
    fixture.detectChanges();
    expect(el().querySelectorAll('.arc__cab')).toHaveLength(2);
  });

  it('opens a game board with initials, last names and crews', async () => {
    await render();
    button('High scores')?.click();
    await settle();
    expect(api.board).toHaveBeenCalledWith('construction-core/pfas');
    const lines = Array.from(el().querySelectorAll('.arc__line')).map((l) => l.textContent);
    expect(lines[0]).toContain('B. Spotts');
    expect(lines[1]).toContain('Acme Builders');
    expect(text()).toContain('Your best: 080 · 1 mistakes · 2nd place');
  });

  it('explains the league threshold', async () => {
    await render();
    button('League')?.click();
    fixture.detectChanges();
    expect(text()).toContain('No crew has enough players yet.');
    expect(text()).toContain('Your crew needs 3 more players to appear.');
  });

  it('joins the boards as first initial and last name, only with an adult confirmation', async () => {
    await render();
    expect(text()).toContain("You'd appear as A. Rigby");
    const submit = button('Show me as A. Rigby') as HTMLButtonElement;
    expect(submit.disabled).toBe(true);
    // An async throw (not Promise.reject) so the rejection is handled where it is created.
    api.join.mockImplementationOnce(async () => {
      throw new HttpErrorResponse({ status: 400, error: { name: ['Ask your admin.'] } });
    });
    const adult = el().querySelector('input[name="adult"]') as HTMLInputElement;
    adult.click();
    await settle();
    submit.click();
    await settle();
    expect(api.join).toHaveBeenCalledWith(true);
    expect(text()).toContain('Ask your admin.');

    api.join.mockResolvedValueOnce(profile({ joined: true, handle: 'A. Rigby', onBoards: true }));
    submit.click();
    await settle();
    expect(text()).toContain('On the boards as A. Rigby');
  });

  it('asks for a name before a nameless member can join', async () => {
    api.profile.mockResolvedValue(profile({ name: '' }));
    await render();
    expect(text()).toContain('Your profile has no first and last name yet');
    expect(el().querySelector('input[name="adult"]')).toBeNull();
  });

  it('respects an organization that keeps boards off', async () => {
    api.profile.mockResolvedValue(profile({ tenantAllowsBoards: false }));
    await render();
    expect(text()).toContain("Your organization hasn't turned on public boards");
    expect(el().querySelector('input[name="adult"]')).toBeNull();
  });

  it('says so when the arcade is unavailable', async () => {
    api.games.mockImplementation(async () => {
      throw new Error('down');
    });
    await render();
    expect(el().querySelector('[role="alert"]')?.textContent).toContain('unavailable');
  });

  it('runs the featured-cabinets carousel above the cabinets', async () => {
    await render();
    const carousel = el().querySelector('assurance-arcade-carousel');
    expect(carousel).not.toBeNull();
    expect(carousel?.querySelectorAll('.car__slide').length).toBeGreaterThan(0);
  });
});
