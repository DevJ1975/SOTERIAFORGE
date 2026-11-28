import { TestBed, type ComponentFixture } from '@angular/core/testing';
import { AuDebriefComponent, debriefLine } from './au-debrief.component';
import type { AuSession, AuVerdict } from './standards-api';

describe('AuDebriefComponent', () => {
  let fixture: ComponentFixture<AuDebriefComponent>;
  const VIOLATION = 'https://soteriaforge.com/xapi/extensions/forklift-violation';
  const belt = {
    verb: 'violated',
    display: 'Tried to move with the seat belt off',
    extensions: {
      [VIOLATION]: { code: 'seat_belt_off', t: 73.4, points: 10, skill: '02 Belt on and start-up' },
    },
  };
  const verdict = (over: Partial<AuVerdict> = {}): AuVerdict => ({
    score: 70,
    passed: false,
    critical: null,
    struckOut: false,
    tooFast: false,
    missedRequired: [],
    faultId: null,
    strikes: 1,
    deductionPoints: 10,
    ...over,
  });
  const session = (over: Partial<AuSession> = {}): AuSession => ({
    id: 's',
    active: false,
    initialized: true,
    completed: false,
    success: false,
    terminated: true,
    score: 70,
    completion: null,
    events: [],
    verdict: null,
    ...over,
  });
  const text = (): string => (fixture.nativeElement as HTMLElement).textContent ?? '';

  function render(s: AuSession): void {
    fixture.componentRef.setInput('session', s);
    fixture.detectChanges();
  }

  beforeEach(async () => {
    await TestBed.configureTestingModule({ imports: [AuDebriefComponent] }).compileComponents();
    fixture = TestBed.createComponent(AuDebriefComponent);
  });

  it('reads the time, points and skill a game puts in its result extension', () => {
    expect(debriefLine(belt)).toEqual({
      text: 'Tried to move with the seat belt off',
      seconds: 73.4,
      points: 10,
      skill: '02 Belt on and start-up',
      critical: false,
    });
    expect(debriefLine({ verb: 'finished-run', display: '', extensions: {} }).text).toBe(
      'finished run',
    );
  });

  it('explains a failed replay: strike-out, critical error and missed milestones', () => {
    const pedestrian = {
      verb: 'violated',
      display: 'Struck a pedestrian',
      extensions: {
        [VIOLATION]: { t: 90, points: 0, skill: '03 Travel and people', critical: true },
      },
    };
    render(
      session({
        events: [belt, pedestrian],
        verdict: verdict({
          struckOut: true,
          critical: 'struck_pedestrian',
          missedRequired: ['deliver-2', 'shutdown'],
        }),
      }),
    );
    expect(text()).toContain('Run not passed');
    expect(text()).toContain('Score 70 / 100');
    expect(text()).toContain('A critical error ends the run: Struck a pedestrian.');
    expect(text()).toContain('Too many violations in one run.');
    expect(text()).toContain('Not reached: deliver 2, shutdown.');
    expect(text()).toContain('1:13');
    const items = (fixture.nativeElement as HTMLElement).querySelectorAll(
      '.au-debrief__timeline li',
    );
    expect(items.length).toBe(2);
    expect(items[1].classList).toContain('au-debrief__critical');
    // Skills come from mistakes that cost points; a critical stop shows in the timeline.
    expect(text()).toContain('02 Belt on and start-up');
    expect(text()).not.toContain('03 Travel and people');
  });

  it('says "too fast" only when nothing else explains the result', () => {
    // A strike-out ends the run early by design: that is not a run "too fast to be real".
    render(session({ events: [belt], verdict: verdict({ struckOut: true, tooFast: true }) }));
    expect(text()).toContain('Too many violations in one run.');
    expect(text()).not.toContain('sooner than it could have been played');

    render(session({ events: [], verdict: verdict({ tooFast: true }) }));
    expect(text()).toContain('The run ended sooner than it could have been played.');
  });

  it('says a clean pass is clean', () => {
    render(
      session({
        success: true,
        completed: true,
        score: 100,
        verdict: verdict({ passed: true, score: 100 }),
      }),
    );
    expect(text()).toContain('Run passed');
    expect(text()).toContain('No mistakes were recorded in this run.');
    expect((fixture.nativeElement as HTMLElement).querySelector('.au-debrief__reasons')).toBeNull();
  });

  it('works for content with no scenario and no events', () => {
    render(session({ success: null, completed: true, score: null }));
    expect(text()).toContain('Lesson complete');
    expect(text()).not.toContain('Score');
  });

  it('shows what the arcade made of the run', () => {
    render(
      session({
        success: true,
        score: 100,
        verdict: verdict({ passed: true, score: 100 }),
        arcade: {
          ranked: true,
          improved: true,
          score: 100,
          clean: true,
          cleanBonus: 20,
          attemptsLeft: 2,
          points: 120,
        },
      }),
    );
    expect(text()).toContain('New season best: 100');
    expect(text()).toContain('clean run, +20 bonus');
    expect(text()).toContain('2 ranked runs left');
    render(session({ arcade: { ranked: false, reason: 'log is longer than the session' } }));
    expect(text()).toContain("couldn't be ranked. Your lesson result still stands.");
    render(session({ arcade: null }));
    expect(text()).not.toContain('Arcade');
  });
});
