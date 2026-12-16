import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { LearningApi } from '@assurance/lms-core';
import { SfxService } from '@assurance/sfx';
import { GameLessonComponent } from './game-lesson.component';

/** As learners get it from the API: no answer key (the server grades). */
const sort = {
  kind: 'sort_buckets',
  title: 'Name the parts',
  cards: [{ id: 'forks', label: 'Forks' }],
  buckets: [
    { id: 'lift', label: 'Lifts the load', correctCardIds: [] },
    { id: 'protect', label: 'Protects you', correctCardIds: [] },
  ],
};

const scenarios = {
  kind: 'scenario_cards',
  title: 'What would you do?',
  scenarios: [
    {
      id: 's1',
      prompt: 'A pedestrian steps out.',
      choices: [
        { id: 'a', text: 'Stop', isCorrect: true },
        { id: 'b', text: 'Keep going', isCorrect: false },
      ],
    },
  ],
};

function graded(score: number, extra: Record<string, unknown> = {}) {
  return {
    kind: 'sort_buckets',
    totalItems: 1,
    correctCount: score === 100 ? 1 : 0,
    score,
    passMark: null,
    passed: true,
    unsafe: false,
    items: [{ id: 'forks', correct: score === 100, expected: ['lift'] }],
    ...extra,
  };
}

const inspection = {
  kind: 'inspect_hotspots',
  title: 'Inspect this truck',
  imageUrl: 'asset:7d1b8a52-55a5-4a8e-9a37-0d7a3f9e2b11',
  imageAlt: 'A forklift from the side',
  spots: [
    { id: 'forks', label: 'Forks', x: 10, y: 80, finding: 'No cracks.' },
    { id: 'chains', label: 'Chains', x: 30, y: 40, finding: 'Slack.' },
  ],
};

describe('GameLessonComponent', () => {
  const api = {
    game: jest.fn(),
    assetUrl: jest.fn(),
    complete: jest.fn(),
    submitActivity: jest.fn(),
  };

  async function render() {
    TestBed.configureTestingModule({
      imports: [GameLessonComponent],
      providers: [
        { provide: LearningApi, useValue: api },
        {
          provide: SfxService,
          useValue: { preload: jest.fn(), play: jest.fn(), playStreak: jest.fn(), panFor: () => 0 },
        },
      ],
    });
    const fixture = TestBed.createComponent(GameLessonComponent);
    fixture.componentRef.setInput('lessonId', 'l1');
    fixture.componentRef.setInput('gameId', 'g1');
    const completions: unknown[] = [];
    fixture.componentInstance.completed.subscribe((c) => completions.push(c));
    await settle(fixture);
    return { fixture, el: fixture.nativeElement as HTMLElement, completions };
  }

  async function settle(fixture: { whenStable(): Promise<unknown>; detectChanges(): void }) {
    for (let i = 0; i < 4; i++) {
      fixture.detectChanges();
      await fixture.whenStable();
    }
    fixture.detectChanges();
  }

  beforeEach(() => {
    api.game.mockReset();
    api.assetUrl.mockReset();
    api.complete.mockReset();
    api.submitActivity.mockReset();
  });

  function playSort(fixture: { detectChanges(): void }, el: HTMLElement) {
    el.querySelector<HTMLButtonElement>('.sb__card')?.click();
    fixture.detectChanges();
    el.querySelector<HTMLButtonElement>('.sb__bucket .sb__zone-btn')?.click();
    fixture.detectChanges();
    el.querySelector<HTMLButtonElement>('.sb__action')?.click();
  }

  it("sends the placements, never a score, and shows the server's marks", async () => {
    api.game.mockResolvedValue({ id: 'g1', title: 'Parts', config: sort });
    api.submitActivity.mockResolvedValue({ result: graded(100), completion: { progressPct: 40 } });
    const { fixture, el, completions } = await render();
    expect(el.querySelector('assurance-sort-board')).not.toBeNull();

    playSort(fixture, el);
    await settle(fixture);

    expect(api.submitActivity).toHaveBeenCalledWith('l1', { placements: { forks: 'lift' } });
    expect(api.complete).not.toHaveBeenCalled();
    expect(completions).toEqual([{ progressPct: 40 }]);
    expect(el.querySelector('.sb__card--right')).not.toBeNull();
    expect(el.textContent).toContain('1 of 1 correctly: 100%');
    expect(el.textContent).toContain('Try again');
  });

  it('marks a card wrong when the server says so, even with no answer key here', async () => {
    api.game.mockResolvedValue({ id: 'g1', title: 'Parts', config: sort });
    api.submitActivity.mockResolvedValue({ result: graded(0), completion: { progressPct: 40 } });
    const { fixture, el } = await render();
    playSort(fixture, el);
    await settle(fixture);
    expect(el.querySelector('.sb__card--wrong')).not.toBeNull();
    expect(el.textContent).toContain('0 of 1 correctly: 0%');
  });

  it('does not complete the lesson below the pass mark, and says what is needed', async () => {
    api.game.mockResolvedValue({ id: 'g1', title: 'Parts', config: sort });
    api.submitActivity.mockResolvedValue({
      result: graded(0, { passMark: 80, passed: false }),
      completion: null,
    });
    const { fixture, el, completions } = await render();
    playSort(fixture, el);
    await settle(fixture);
    expect(completions).toEqual([]);
    expect(el.textContent).toContain('You need 80% to complete this lesson');
  });

  it('lets the learner check again when grading fails', async () => {
    api.game.mockResolvedValue({ id: 'g1', title: 'Parts', config: sort });
    api.submitActivity
      .mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValue({ result: graded(100), completion: { progressPct: 40 } });
    const { fixture, el, completions } = await render();
    playSort(fixture, el);
    await settle(fixture);
    expect(el.querySelector('[role="alert"]')?.textContent).toContain('Could not check');
    expect(completions).toEqual([]);

    el.querySelector<HTMLButtonElement>('.sb__action')?.click();
    await settle(fixture);
    expect(api.submitActivity).toHaveBeenCalledTimes(2);
    expect(completions).toHaveLength(1);
  });

  it("sends a scenario run's choices for grading, and offers to save again on failure", async () => {
    api.game.mockResolvedValue({ id: 'g1', title: 'Choices', config: scenarios });
    api.submitActivity
      .mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValue({ result: graded(100), completion: { progressPct: 40 } });
    const { fixture, el, completions } = await render();
    Array.from(el.querySelectorAll<HTMLInputElement>('input[type="radio"]'))[0]?.click();
    fixture.detectChanges();
    Array.from(el.querySelectorAll('button'))
      .find((b) => /finish|submit|check/i.test(b.textContent ?? ''))
      ?.click();
    await settle(fixture);
    expect(api.submitActivity).toHaveBeenCalledWith('l1', { choices: { s1: 'a' } });
    expect(el.querySelector('[role="alert"]')?.textContent).toContain('Could not save');

    Array.from(el.querySelectorAll('button'))
      .find((b) => b.textContent?.includes('Save my result'))
      ?.click();
    await settle(fixture);
    expect(api.submitActivity).toHaveBeenCalledTimes(2);
    expect(completions).toHaveLength(1);
  });

  it('resolves the inspection picture from its asset ref', async () => {
    api.game.mockResolvedValue({ id: 'g1', title: 'Inspect', config: inspection });
    api.assetUrl.mockResolvedValue({ url: '/signed/truck.jpg', expiresIn: 300 });
    const { el } = await render();
    expect(api.assetUrl).toHaveBeenCalledWith('7d1b8a52-55a5-4a8e-9a37-0d7a3f9e2b11');
    expect(el.querySelector('img')?.getAttribute('src')).toBe('/signed/truck.jpg');
    // A learner's copy has no defect flags, and still plays.
    expect(el.querySelector('.hsi__error')).toBeNull();
  });

  it('says so when the activity is gone', async () => {
    api.game.mockRejectedValue(new HttpErrorResponse({ status: 404 }));
    const { el } = await render();
    expect(el.textContent).toContain('no longer available');
  });
});
