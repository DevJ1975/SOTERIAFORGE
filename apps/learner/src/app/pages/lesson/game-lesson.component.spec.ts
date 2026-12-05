import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { LearningApi } from '@assurance/lms-core';
import { SfxService } from '@assurance/sfx';
import { GameLessonComponent } from './game-lesson.component';

const sort = {
  kind: 'sort_buckets',
  title: 'Name the parts',
  cards: [{ id: 'forks', label: 'Forks' }],
  buckets: [
    { id: 'lift', label: 'Lifts the load', correctCardIds: ['forks'] },
    { id: 'protect', label: 'Protects you', correctCardIds: [] },
  ],
};

const inspection = {
  kind: 'inspect_hotspots',
  title: 'Inspect this truck',
  imageUrl: 'asset:7d1b8a52-55a5-4a8e-9a37-0d7a3f9e2b11',
  imageAlt: 'A forklift from the side',
  spots: [
    { id: 'forks', label: 'Forks', x: 10, y: 80, finding: 'No cracks.', defect: false },
    { id: 'chains', label: 'Chains', x: 30, y: 40, finding: 'Slack.', defect: true },
  ],
};

describe('GameLessonComponent', () => {
  const api = { game: jest.fn(), assetUrl: jest.fn(), complete: jest.fn() };

  async function render() {
    TestBed.configureTestingModule({
      imports: [GameLessonComponent],
      providers: [
        { provide: LearningApi, useValue: api },
        { provide: SfxService, useValue: { preload: jest.fn(), play: jest.fn() } },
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
    for (let i = 0; i < 3; i++) {
      fixture.detectChanges();
      await fixture.whenStable();
    }
    fixture.detectChanges();
  }

  beforeEach(() => {
    api.game.mockReset();
    api.assetUrl.mockReset();
    api.complete.mockReset();
  });

  function playSort(el: HTMLElement) {
    el.querySelector<HTMLButtonElement>('.sb__card')?.click();
  }

  it('plays the drag-and-drop board and completes the lesson with the score', async () => {
    api.game.mockResolvedValue({ id: 'g1', title: 'Parts', config: sort });
    api.complete.mockResolvedValue({ progressPct: 40 });
    const { fixture, el, completions } = await render();
    expect(el.querySelector('assurance-sort-board')).not.toBeNull();

    playSort(el);
    fixture.detectChanges();
    el.querySelector<HTMLButtonElement>('.sb__bucket .sb__zone-btn')?.click();
    fixture.detectChanges();
    el.querySelector<HTMLButtonElement>('.sb__action')?.click();
    await settle(fixture);

    expect(api.complete).toHaveBeenCalledWith('l1', 100);
    expect(completions).toEqual([{ progressPct: 40 }]);
    expect(el.textContent).toContain('Try again');
  });

  it('resolves the inspection picture from its asset ref', async () => {
    api.game.mockResolvedValue({ id: 'g1', title: 'Inspect', config: inspection });
    api.assetUrl.mockResolvedValue({ url: '/signed/truck.jpg', expiresIn: 300 });
    const { el } = await render();
    expect(api.assetUrl).toHaveBeenCalledWith('7d1b8a52-55a5-4a8e-9a37-0d7a3f9e2b11');
    expect(el.querySelector('img')?.getAttribute('src')).toBe('/signed/truck.jpg');
  });

  it('offers to save again when saving the result fails, and saves only once', async () => {
    api.game.mockResolvedValue({ id: 'g1', title: 'Parts', config: sort });
    api.complete.mockRejectedValueOnce(new Error('offline')).mockResolvedValue({ progressPct: 40 });
    const { fixture, el, completions } = await render();
    playSort(el);
    fixture.detectChanges();
    el.querySelector<HTMLButtonElement>('.sb__bucket .sb__zone-btn')?.click();
    fixture.detectChanges();
    el.querySelector<HTMLButtonElement>('.sb__action')?.click();
    await settle(fixture);
    expect(el.querySelector('[role="alert"]')?.textContent).toContain('Could not save');
    expect(completions).toEqual([]);

    Array.from(el.querySelectorAll('button'))
      .find((b) => b.textContent?.includes('Save my result'))
      ?.click();
    await settle(fixture);
    expect(api.complete).toHaveBeenCalledTimes(2);
    expect(completions).toHaveLength(1);
    expect(el.querySelector('[role="alert"]')).toBeNull();
  });

  it('says so when the activity is gone', async () => {
    api.game.mockRejectedValue(new HttpErrorResponse({ status: 404 }));
    const { el } = await render();
    expect(el.textContent).toContain('no longer available');
  });
});
