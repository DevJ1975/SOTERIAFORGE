import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ASSURANCE_ENV } from '@assurance/auth';
import { PracticalApi, practicalOverall } from './practical-api';

const base = 'https://api.example.com';

describe('PracticalApi', () => {
  let api: PracticalApi;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: ASSURANCE_ENV, useValue: { apiBaseUrl: base } },
      ],
    });
    api = TestBed.inject(PracticalApi);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
    TestBed.resetTestingModule();
  });

  it('loads the checklist', async () => {
    const pending = api.checklist();
    http.expectOne(`${base}/api/practical/checklist`).flush({
      skills: [],
      truckTypes: [],
      results: [],
      reEvaluationYears: 3,
    });
    expect((await pending).reEvaluationYears).toBe(3);
  });

  it('lists evaluations with only the filters that are set', async () => {
    const pending = api.evaluations({
      result: 'needs_practice',
      operator: '',
      dueBefore: '2027-01-01',
    });
    const req = http.expectOne((r) => r.url === `${base}/api/practical/evaluations`);
    expect(req.request.method).toBe('GET');
    expect(req.request.params.get('result')).toBe('needs_practice');
    expect(req.request.params.get('dueBefore')).toBe('2027-01-01');
    expect(req.request.params.has('operator')).toBe(false);
    req.flush([]);
    expect(await pending).toEqual([]);
  });

  it('reads one evaluation and records a new one', async () => {
    const one = api.evaluation('e1');
    http.expectOne(`${base}/api/practical/evaluations/e1`).flush({ id: 'e1' });
    expect((await one).id).toBe('e1');

    const input = {
      operatorId: 'm1',
      truckType: 'other' as const,
      trainingDate: '2026-11-20',
      evaluationDate: '2026-11-27',
      skills: [{ id: '01', result: 'pass' as const }],
    };
    const created = api.record(input);
    const post = http.expectOne(`${base}/api/practical/evaluations`);
    expect(post.request.method).toBe('POST');
    expect(post.request.body).toEqual(input);
    post.flush({ id: 'e2' });
    expect((await created).id).toBe('e2');
  });

  it('previews the overall result the server computes', () => {
    expect(practicalOverall(['pass', 'pass'])).toBe('pass');
    expect(practicalOverall(['pass', 'not_observed'])).toBe('needs_practice');
    expect(practicalOverall(['pass', null])).toBe('needs_practice');
    expect(practicalOverall([])).toBe('needs_practice');
  });
});
