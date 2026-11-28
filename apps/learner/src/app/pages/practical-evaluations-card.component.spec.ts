import { ComponentFixture, TestBed } from '@angular/core/testing';
import { PracticalApi, type PracticalEvaluation } from '@assurance/lms-core';
import { PracticalEvaluationsCardComponent } from './practical-evaluations-card.component';

const evaluation = (over: Partial<PracticalEvaluation> = {}): PracticalEvaluation => ({
  id: 'e1',
  operator: { id: 'me', displayName: 'Olivia Operator', email: 'o@x.test' },
  evaluator: { id: 't1', displayName: 'Tom Trainer', email: 't@x.test' },
  courseId: null,
  courseTitle: null,
  truckType: 'stand_up_reach',
  truckTypeLabel: 'Stand-up reach',
  truckModel: 'Raymond 7500',
  site: 'Building 2',
  trainingDate: '2026-11-20',
  evaluationDate: '2026-11-27',
  skills: [
    { id: '01', name: 'Pre-shift inspection', result: 'pass', note: '' },
    { id: '05', name: 'Rack work', result: 'needs_practice', note: 'Tilt back before lowering.' },
    { id: '08', name: 'Yard and rail', result: 'not_observed', note: '' },
  ],
  result: 'needs_practice',
  notes: 'Re-check rack work next week.',
  nextEvaluationDue: '2029-11-27',
  supersedesId: null,
  supersededById: null,
  createdAt: '2026-11-27T15:00:00Z',
  ...over,
});

describe('PracticalEvaluationsCardComponent', () => {
  let fixture: ComponentFixture<PracticalEvaluationsCardComponent>;
  const evaluations = jest.fn();
  const el = () => fixture.nativeElement as HTMLElement;

  async function render(): Promise<void> {
    fixture = TestBed.createComponent(PracticalEvaluationsCardComponent);
    fixture.detectChanges();
    await new Promise((resolve) => setTimeout(resolve));
    await fixture.whenStable();
    fixture.detectChanges();
  }

  beforeEach(() => {
    evaluations.mockReset().mockResolvedValue([evaluation()]);
    TestBed.configureTestingModule({
      imports: [PracticalEvaluationsCardComponent],
      providers: [{ provide: PracticalApi, useValue: { evaluations } }],
    });
  });

  it('shows result, evaluator, date, truck and next due', async () => {
    await render();
    const text = el().textContent ?? '';
    expect(text).toContain('Needs practice');
    expect(text).toContain('Tom Trainer');
    expect(text).toContain('November 27, 2026');
    expect(text).toContain('Stand-up reach');
    expect(text).toContain('Raymond 7500');
    expect(text).toContain('Building 2');
    expect(text).toContain('November 27, 2029');
  });

  it('lists each skill result in words, with notes', async () => {
    await render();
    const skills = Array.from(el().querySelectorAll('.pe__skill')).map((li) =>
      Array.from(li.querySelectorAll('span'))
        .map((span) => span.textContent?.trim())
        .join(' | '),
    );
    expect(skills).toEqual([
      '✓ | Pre-shift inspection | Pass',
      '! | Rack work | Needs practice | Tilt back before lowering.',
      '– | Yard and rail | Not observed',
    ]);
    expect(el().textContent).toContain('Re-check rack work next week.');
  });

  it('says the employer certifies, not Soteria Forge', async () => {
    await render();
    expect(el().textContent).toContain('Your employer certifies operators');
  });

  it('marks a record that a later one corrected', async () => {
    evaluations.mockResolvedValue([
      evaluation({ id: 'e2', result: 'pass', supersedesId: 'e1' }),
      evaluation({ supersededById: 'e2' }),
    ]);
    await render();
    expect(el().textContent).toContain('✓ Pass');
    expect(el().querySelectorAll('.pe__item.is-old')).toHaveLength(1);
    expect(el().textContent).toContain('Corrected by a later record');
  });

  it('handles none yet and a failed load', async () => {
    evaluations.mockResolvedValue([]);
    await render();
    expect(el().textContent).toContain('No practical evaluation recorded yet.');

    // An async throw (not Promise.reject) so the rejection is handled where it is created.
    evaluations.mockImplementation(async () => {
      throw new Error('offline');
    });
    await render();
    expect(el().querySelector('[role="alert"]')?.textContent).toContain('could not be loaded');
  });
});
