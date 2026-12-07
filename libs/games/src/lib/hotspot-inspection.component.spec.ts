import { ComponentFixture, TestBed } from '@angular/core/testing';
import { SfxService } from '@assurance/sfx';
import { axe, toHaveNoViolations } from 'jest-axe';
import type { GameResult, InspectHotspotsConfig } from './card-game.model';
import { HotspotInspectionComponent } from './hotspot-inspection.component';

expect.extend(toHaveNoViolations);

const config: InspectHotspotsConfig = {
  kind: 'inspect_hotspots',
  title: 'Inspect this truck',
  imageUrl: '/truck.jpg',
  imageAlt: 'A forklift from the side',
  spots: [
    { id: 'forks', label: 'Forks', x: 10, y: 80, finding: 'Straight, no cracks.', defect: false },
    {
      id: 'chains',
      label: 'Lift chains',
      x: 30,
      y: 40,
      finding: 'Right chain is slack.',
      defect: true,
    },
    { id: 'horn', label: 'Horn', x: 50, y: 40, finding: 'Loud and clear.', defect: false },
  ],
};

describe('HotspotInspectionComponent', () => {
  let fixture: ComponentFixture<HotspotInspectionComponent>;
  let el: HTMLElement;
  let results: GameResult[];

  function render(cfg: InspectHotspotsConfig = config, imageUrl: string | null = null) {
    TestBed.configureTestingModule({
      imports: [HotspotInspectionComponent],
      providers: [{ provide: SfxService, useValue: { preload: jest.fn(), play: jest.fn() } }],
    });
    fixture = TestBed.createComponent(HotspotInspectionComponent);
    fixture.componentRef.setInput('config', cfg);
    fixture.componentRef.setInput('imageUrl', imageUrl);
    results = [];
    fixture.componentInstance.completed.subscribe((r) => results.push(r));
    fixture.detectChanges();
    el = fixture.nativeElement;
  }

  function button(text: string): HTMLButtonElement {
    const found = Array.from(el.querySelectorAll('button')).find((b) =>
      (b.textContent ?? '').includes(text),
    );
    if (!found) throw new Error(`No button "${text}"`);
    return found;
  }

  /** Clicks a decision and waits for the (async) grading. */
  async function decide(text: string) {
    button(text).click();
    await new Promise((r) => setTimeout(r));
    fixture.detectChanges();
  }

  function judge(index: number, verdict: 'OK' | 'Defect') {
    (el.querySelectorAll('.hsi__spot')[index] as HTMLButtonElement).click();
    fixture.detectChanges();
    button(verdict).click();
    fixture.detectChanges();
  }

  it('places a numbered button on the picture for each spot', () => {
    render();
    const spots = Array.from(el.querySelectorAll<HTMLButtonElement>('.hsi__spot'));
    expect(spots.map((s) => s.textContent?.trim())).toEqual(['1', '2', '3']);
    expect(spots[1].style.left).toBe('30%');
    expect(spots[1].style.top).toBe('40%');
    expect(spots[1].getAttribute('aria-label')).toBe('2. Lift chains');
    expect(el.querySelector('img')?.getAttribute('alt')).toBe('A forklift from the side');
  });

  it('uses the resolved picture URL when the host gives one', () => {
    render({ ...config, imageUrl: 'asset:7d1b8a52-55a5-4a8e-9a37-0d7a3f9e2b11' }, '/signed.jpg');
    expect(el.querySelector('img')?.getAttribute('src')).toBe('/signed.jpg');
  });

  it('shows the finding when a spot is opened, and cannot decide before all are judged', () => {
    render();
    (el.querySelectorAll('.hsi__spot')[1] as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(el.querySelector('.hsi__finding')?.textContent).toContain('Right chain is slack.');
    expect(button('Tag out and report').disabled).toBe(true);
    expect(el.textContent).toContain('Checked 0 of 3');
  });

  it('scores a full inspection and the right decision at 100', async () => {
    render();
    judge(0, 'OK');
    judge(1, 'Defect');
    judge(2, 'OK');
    expect(el.querySelectorAll('.hsi__spot')[1].getAttribute('aria-label')).toBe(
      '2. Lift chains, marked defect',
    );
    await decide('Tag out and report');
    expect(results).toHaveLength(1);
    expect(results[0]).toMatchObject({
      kind: 'inspect_hotspots',
      totalItems: 4,
      correctCount: 4,
      score: 100,
      responses: { verdicts: { forks: 'ok', chains: 'defect', horn: 'ok' }, decision: 'remove' },
    });
    expect(el.querySelector('.hsi__done')?.textContent).toContain('Right call');
  });

  it('counts a missed defect against the score', async () => {
    render();
    judge(0, 'OK');
    judge(1, 'OK');
    judge(2, 'OK');
    await decide('Tag out and report');
    expect(results[0]).toMatchObject({ correctCount: 3, score: 75 });
    expect(el.textContent).toContain('✗ Wrong');
  });

  it('scores 0 when a truck with a defect is put to work', async () => {
    render();
    judge(0, 'OK');
    judge(1, 'Defect');
    judge(2, 'OK');
    await decide('Begin shift');
    expect(results[0].score).toBe(0);
    expect(el.querySelector('.hsi__done')?.textContent).toContain('went to work anyway');
  });

  it('marks tagging out a sound truck as the wrong decision', async () => {
    const sound = { ...config, spots: config.spots.map((s) => ({ ...s, defect: false })) };
    render(sound);
    judge(0, 'OK');
    judge(1, 'OK');
    judge(2, 'OK');
    await decide('Tag out and report');
    expect(results[0]).toMatchObject({ correctCount: 3, totalItems: 4, score: 75 });
    expect(el.querySelector('.hsi__done')?.textContent).toContain('Nothing was wrong');
  });

  it("plays a learner copy with no defect flags and shows the grader's marks", async () => {
    const copy = {
      ...config,
      spots: config.spots.map((spot) => {
        const learnerSpot = { ...spot };
        delete learnerSpot.defect;
        return learnerSpot;
      }),
    };
    const grader = jest.fn().mockResolvedValue({
      kind: 'inspect_hotspots',
      totalItems: 4,
      correctCount: 3,
      score: 75,
      passMark: null,
      passed: true,
      unsafe: false,
      items: [
        { id: 'forks', correct: true, expected: ['ok'] },
        { id: 'chains', correct: false, expected: ['defect'] },
        { id: 'horn', correct: true, expected: ['ok'] },
        { id: 'decision', correct: true, expected: ['remove'] },
      ],
    });
    render(copy);
    fixture.componentRef.setInput('grader', grader);
    fixture.detectChanges();
    expect(el.querySelector('[role="alert"]')).toBeNull();
    judge(0, 'OK');
    judge(1, 'OK');
    judge(2, 'OK');
    await decide('Tag out and report');
    expect(grader).toHaveBeenCalledWith({
      verdicts: { forks: 'ok', chains: 'ok', horn: 'ok' },
      decision: 'remove',
    });
    expect(results[0]).toMatchObject({ score: 75, correctCount: 3 });
    expect(el.textContent).toContain('✗ Wrong');
    (el.querySelectorAll('.hsi__spot')[1] as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(el.querySelector('.hsi__answer')?.textContent).toContain('This was a defect.');
  });

  it('keeps the run open when grading fails', async () => {
    render();
    fixture.componentRef.setInput('grader', jest.fn().mockRejectedValue(new Error('offline')));
    fixture.detectChanges();
    judge(0, 'OK');
    judge(1, 'Defect');
    judge(2, 'OK');
    await decide('Tag out and report');
    expect(results).toEqual([]);
    expect(el.querySelector('[role="alert"]')?.textContent).toContain('Could not check');
    expect(button('Tag out and report').disabled).toBe(false);
  });

  it('reports a broken config instead of rendering', () => {
    render({ ...config, spots: [] });
    expect(el.querySelector('[role="alert"]')?.textContent).toContain('at least 2 spots');
  });

  it('has no accessibility violations', async () => {
    render();
    judge(1, 'Defect');
    expect(await axe(el)).toHaveNoViolations();
  });
});
