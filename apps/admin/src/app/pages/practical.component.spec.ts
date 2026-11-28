import { HttpErrorResponse } from '@angular/common/http';
import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { AuthService } from '@assurance/auth';
import {
  PracticalApi,
  type PracticalChecklist,
  type PracticalEvaluation,
} from '@assurance/lms-core';
import { MemberAdminService } from '@assurance/tenant';
import { PracticalComponent, localToday } from './practical.component';

const checklist: PracticalChecklist = {
  skills: [
    { id: '01', name: 'Pre-shift inspection' },
    { id: '02', name: 'Belt on and start-up' },
    { id: '03', name: 'Travel and people' },
  ],
  truckTypes: [
    { id: 'counterbalance_sit_down', label: 'Counterbalance sit-down' },
    { id: 'other', label: 'Other' },
  ],
  results: [
    { id: 'pass', label: 'Pass' },
    { id: 'needs_practice', label: 'Needs practice' },
    { id: 'not_observed', label: 'Not observed' },
  ],
  reEvaluationYears: 3,
};

const person = (id: string, displayName: string) => ({ id, displayName, email: `${id}@x.test` });

const evaluation = (over: Partial<PracticalEvaluation> = {}): PracticalEvaluation => ({
  id: 'e1',
  operator: person('m1', 'Olivia Operator'),
  evaluator: person('me', 'Tom Trainer'),
  courseId: null,
  courseTitle: null,
  truckType: 'counterbalance_sit_down',
  truckTypeLabel: 'Counterbalance sit-down',
  truckModel: '8FGCU25',
  site: 'Dock 4',
  trainingDate: '2026-11-20',
  evaluationDate: '2026-11-27',
  skills: [],
  result: 'pass',
  notes: '',
  nextEvaluationDue: '2029-11-27',
  supersedesId: null,
  supersededById: null,
  createdAt: '2026-11-27T15:00:00Z',
  ...over,
});

describe('localToday', () => {
  it('formats the device date', () => {
    expect(localToday(new Date(2026, 0, 5, 23, 30))).toBe('2026-01-05');
  });
});

describe('PracticalComponent', () => {
  let fixture: ComponentFixture<PracticalComponent>;
  const api = { checklist: jest.fn(), evaluations: jest.fn(), record: jest.fn() };
  const members = { listMembers: jest.fn() };
  const el = () => fixture.nativeElement as HTMLElement;
  const buttons = (text: string) =>
    Array.from(el().querySelectorAll('button')).filter((b) => b.textContent?.trim() === text);
  const click = (text: string) => buttons(text)[0].click();

  async function settle(): Promise<void> {
    await new Promise((resolve) => setTimeout(resolve));
    await fixture.whenStable();
    fixture.detectChanges();
  }

  async function render(): Promise<void> {
    fixture = TestBed.createComponent(PracticalComponent);
    fixture.detectChanges();
    await settle();
  }

  function choose(selector: string, value: string): void {
    const input = el().querySelector(selector) as HTMLInputElement | HTMLSelectElement;
    input.value = value;
    input.dispatchEvent(new Event(input instanceof HTMLSelectElement ? 'change' : 'input'));
  }

  function markAll(result = 'pass'): void {
    for (const radio of Array.from(
      el().querySelectorAll<HTMLInputElement>(`input[type="radio"][value="${result}"]`),
    )) {
      radio.checked = true;
      radio.dispatchEvent(new Event('change'));
    }
  }

  async function fillForm(): Promise<void> {
    click('New evaluation');
    await settle();
    choose('select[name="operator"]', 'm1');
    choose('select[name="truckType"]', 'counterbalance_sit_down');
    choose('input[name="trainingDate"]', '2026-11-20');
    choose('input[name="evaluationDate"]', '2026-11-27');
    await settle();
  }

  beforeEach(async () => {
    jest.resetAllMocks();
    api.checklist.mockResolvedValue(checklist);
    api.evaluations.mockResolvedValue([evaluation()]);
    api.record.mockImplementation(async (input) => evaluation({ id: 'e2', ...input }));
    members.listMembers.mockResolvedValue([
      {
        id: 'm1',
        displayName: 'Olivia Operator',
        email: 'o@x.test',
        role: 'learner',
        status: 'active',
      },
      {
        id: 'me',
        displayName: 'Tom Trainer',
        email: 't@x.test',
        role: 'instructor',
        status: 'active',
      },
      { id: 'm3', displayName: 'Gone', email: 'g@x.test', role: 'learner', status: 'deactivated' },
    ]);
    await TestBed.configureTestingModule({
      imports: [PracticalComponent],
      providers: [
        provideRouter([]),
        { provide: PracticalApi, useValue: api },
        { provide: MemberAdminService, useValue: members },
        { provide: AuthService, useValue: { uid: signal('me') } },
      ],
    }).compileComponents();
  });

  it('lists evaluations with operator, date, result in words and next due', async () => {
    await render();
    const text = el().textContent ?? '';
    expect(text).toContain('Olivia Operator');
    expect(text).toContain('Nov 27, 2026');
    expect(text).toContain('✓ Pass');
    expect(text).toContain('Nov 27, 2029');
    expect(text).toContain('your organization certifies its operators');
  });

  it('filters the list by result on the server', async () => {
    await render();
    click('Needs practice');
    await settle();
    expect(api.evaluations).toHaveBeenLastCalledWith({ result: 'needs_practice' });
  });

  it('offers only active members other than the evaluator', async () => {
    await render();
    click('New evaluation');
    await settle();
    const options = Array.from(el().querySelectorAll('select[name="operator"] option')).map((o) =>
      o.textContent?.trim(),
    );
    expect(options).toEqual(['Choose the operator', 'Olivia Operator']);
    expect((el().querySelector('input[name="evaluationDate"]') as HTMLInputElement).value).toBe(
      localToday(),
    );
  });

  it('uses large touch targets for each of the three results on every skill', async () => {
    await render();
    click('New evaluation');
    await settle();
    expect(el().querySelectorAll('fieldset')).toHaveLength(3);
    expect(el().querySelectorAll('.pe__choice')).toHaveLength(9);
    expect(el().querySelector('legend')?.textContent).toContain('Pre-shift inspection');
  });

  it('will not submit until every skill is marked', async () => {
    await render();
    await fillForm();
    click('Review and record');
    await settle();
    expect(el().querySelector('[role="alert"]')?.textContent).toContain('Mark every skill');
    expect(api.record).not.toHaveBeenCalled();
  });

  it('previews the overall result, confirms, then records', async () => {
    await render();
    await fillForm();
    markAll('pass');
    await settle();
    expect(el().querySelector('.pe__preview')?.textContent).toContain('Overall: ✓ Pass');

    const second = el().querySelector(
      'input[name="skill-02"][value="not_observed"]',
    ) as HTMLInputElement;
    second.checked = true;
    second.dispatchEvent(new Event('change'));
    await settle();
    expect(el().querySelector('.pe__preview')?.textContent).toContain('Needs practice');
    expect(el().querySelector('.pe__preview')?.textContent).toContain('1 skill not passed');

    click('Review and record');
    await settle();
    expect(el().querySelector('[role="alertdialog"]')?.textContent).toContain('Olivia Operator');
    expect(api.record).not.toHaveBeenCalled();

    click('Confirm and record');
    await settle();
    expect(api.record).toHaveBeenCalledTimes(1);
    const sent = api.record.mock.calls[0][0];
    expect(sent.operatorId).toBe('m1');
    expect(sent.truckType).toBe('counterbalance_sit_down');
    expect(sent.skills).toEqual([
      { id: '01', result: 'pass', note: '' },
      { id: '02', result: 'not_observed', note: '' },
      { id: '03', result: 'pass', note: '' },
    ]);
    expect(sent).not.toHaveProperty('result');
    expect(el().querySelector('[role="status"]')?.textContent).toContain(
      'Recorded Olivia Operator',
    );
  });

  it('shows the server’s reason when recording fails', async () => {
    // An async throw (not Promise.reject) so the rejection is handled where it is created.
    api.record.mockImplementation(async () => {
      throw new HttpErrorResponse({
        status: 400,
        error: { operatorId: ['Choose an active member of this tenant.'] },
      });
    });
    await render();
    await fillForm();
    markAll('pass');
    await settle();
    click('Review and record');
    await settle();
    click('Confirm and record');
    await settle();
    expect(el().querySelector('[role="alert"]')?.textContent).toContain(
      'Choose an active member of this tenant.',
    );
  });

  it('records a correction that supersedes the original', async () => {
    await render();
    click('Record a correction');
    await settle();
    expect(el().textContent).toContain('supersedes the earlier one');
    markAll('pass');
    choose('input[name="evaluationDate"]', '2026-11-27');
    await settle();
    click('Review and record');
    await settle();
    click('Confirm and record');
    await settle();
    const sent = api.record.mock.calls[0][0];
    expect(sent.supersedesId).toBe('e1');
    expect(sent.operatorId).toBe('m1');
  });

  it('marks corrected records and offers no second correction', async () => {
    api.evaluations.mockResolvedValue([evaluation({ supersededById: 'e2' })]);
    await render();
    expect(el().textContent).toContain('Corrected by a later record.');
    expect(buttons('Record a correction')).toHaveLength(0);
  });
});
