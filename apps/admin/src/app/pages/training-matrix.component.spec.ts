import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { ASSURANCE_ENV, type AssuranceEnvironment } from '@assurance/auth';
import { TrainingMatrixComponent } from './training-matrix.component';

const testEnv: AssuranceEnvironment = {
  production: false,
  rootDomain: 'localhost',
  apiBaseUrl: 'http://api.test',
};
const API = 'http://api.test/api/workforce';

const matrix = {
  positions: [
    {
      id: 'p1',
      name: 'Forklift Operator',
      code: '',
      description: '',
      active: true,
      kind: 'position',
      holders: 1,
      templateModule: 'forge-manufacturing',
      templateKey: 'forklift-operator',
      templateVersion: '2026.12.1',
    },
  ],
  courses: [
    { id: 'c1', title: 'Forklift safety' },
    { id: 'c2', title: 'Onboarding' },
  ],
  requirements: [
    {
      positionId: 'p1',
      courseId: 'c1',
      onboarding: false,
      startOffsetDays: 0,
      dueWithinDays: 30,
      refresherMonths: 36,
      cite: '29 CFR 1910.178(l)',
    },
  ],
  pending: [
    {
      id: 'pd1',
      positionId: 'p1',
      courseKey: 'site-orientation',
      title: 'Site orientation (your own)',
      reason: 'tenant',
      cite: 'Employer program',
      note: '',
      onboarding: true,
      dueWithinDays: 1,
      refresherMonths: null,
    },
  ],
};

const worker = {
  id: 'm1',
  name: 'Sam',
  email: '',
  role: 'learner',
  status: 'active',
  supervisorId: null,
  hireDate: null,
  notifyRoute: 'auto',
  positions: [],
};

interface Internals {
  editCell(p: string, c: string): void;
  saveCell(): Promise<void>;
  rules: { onboarding: boolean; dueWithinDays: number | null };
  editEmployee(id: string): Promise<void>;
  form: { positions: { positionId: string; startsOn: string }[]; supervisorId: string | null };
  addPositionId: string | null;
  addStartsOn: string;
  addHolding(): void;
  saveEmployee(): Promise<void>;
  notice(): string | null;
  routeLabel(e: typeof worker): string;
}

describe('TrainingMatrixComponent', () => {
  let http: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [TrainingMatrixComponent],
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: ASSURANCE_ENV, useValue: testEnv },
      ],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  async function load() {
    const fixture = TestBed.createComponent(TrainingMatrixComponent);
    fixture.detectChanges();
    http.expectOne(`${API}/matrix`).flush(matrix);
    http.expectOne(`${API}/employees`).flush([worker]);
    await fixture.whenStable();
    fixture.detectChanges();
    return { fixture, comp: fixture.componentInstance as unknown as Internals };
  }

  it('draws positions against courses with the ticked cells', async () => {
    const { fixture } = await load();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Forklift Operator');
    const cells = el.querySelectorAll('.tm__cell');
    expect(cells.length).toBe(2);
    expect(cells[0].classList).toContain('on');
    expect(cells[0].textContent).toContain('30d');
    expect(cells[1].classList).not.toContain('on');
  });

  it('shows the people count and blueprint courses waiting for a course', async () => {
    const { fixture } = await load();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('.tm__pos')?.textContent).toContain('1 person');
    expect(el.querySelector('.tm__pending')?.textContent).toContain('Link your own course');
  });

  it('links an own course to a pending blueprint course', async () => {
    const { comp } = await load();
    const c = comp as unknown as {
      linkChoice: Record<string, string>;
      linkPending(p: (typeof matrix.pending)[number]): Promise<void>;
    };
    c.linkChoice['pd1'] = 'c2';
    const linking = c.linkPending(matrix.pending[0]);
    const post = http.expectOne(`${API}/pending/pd1`);
    expect(post.request.body).toEqual({ courseId: 'c2' });
    post.flush({});
    await Promise.resolve();
    http.expectOne(`${API}/matrix`).flush(matrix);
    await linking;
    expect(comp.notice()).toContain('now required');
  });

  it('ticks a cell with its rules', async () => {
    const { comp } = await load();
    comp.editCell('p1', 'c2');
    comp.rules.onboarding = true;
    comp.rules.dueWithinDays = 7;
    const saved = comp.saveCell();
    const put = http.expectOne(`${API}/positions/p1/requirements/c2`);
    expect(put.request.method).toBe('PUT');
    expect(put.request.body).toEqual({
      onboarding: true,
      startOffsetDays: 0,
      dueWithinDays: 7,
      refresherMonths: null,
    });
    put.flush({});
    await Promise.resolve();
    http.expectOne(`${API}/matrix`).flush(matrix);
    await saved;
    expect(comp.notice()).toContain('Saved');
  });

  it('gives an employee a position and reports what loaded', async () => {
    const { comp } = await load();
    const opening = comp.editEmployee('m1');
    http.expectOne(`${API}/employees/m1`).flush({ employee: worker, training: [] });
    await opening;
    comp.addPositionId = 'p1';
    comp.addStartsOn = '2026-12-07';
    comp.addHolding();
    const saving = comp.saveEmployee();
    const put = http.expectOne(`${API}/employees/m1`);
    expect(put.request.body.positions).toEqual([{ positionId: 'p1', startsOn: '2026-12-07' }]);
    put.flush({
      employee: { ...worker, positions: [{ positionId: 'p1', startsOn: '2026-12-07' }] },
      training: [],
      sync: { enrolled: 1, scheduled: 1, withdrawn: 0 },
    });
    await Promise.resolve();
    http.expectOne(`${API}/employees`).flush([worker]);
    http.expectOne(`${API}/matrix`).flush(matrix);
    await saving;
    expect(comp.notice()).toContain('1 course(s) loaded now, 1 scheduled');
  });

  it('says notices go to the supervisor for staff without email', async () => {
    const { comp } = await load();
    expect(comp.routeLabel(worker)).toBe('Supervisor (no email)');
  });
});

describe('TrainingMatrixComponent retakes', () => {
  let http: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [TrainingMatrixComponent],
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: ASSURANCE_ENV, useValue: testEnv },
      ],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('starts a retake of finished training', async () => {
    const fixture = TestBed.createComponent(TrainingMatrixComponent);
    fixture.detectChanges();
    http.expectOne(`${API}/matrix`).flush(matrix);
    http.expectOne(`${API}/employees`).flush([worker]);
    await fixture.whenStable();
    const comp = fixture.componentInstance as unknown as Internals & {
      retake(m: string, c: string): Promise<void>;
      open(tab: string): void;
    };
    comp.open('employees');
    const item = {
      courseId: 'c1',
      courseTitle: 'Forklift safety',
      positionId: 'p1',
      positionName: 'Forklift Operator',
      onboarding: false,
      availableOn: '2025-01-01',
      dueOn: null,
      expiresOn: '2026-12-20',
      progressPct: 100,
      state: 'expiring',
      cycle: 1,
    };
    const opening = comp.editEmployee('m1');
    http.expectOne(`${API}/employees/m1`).flush({ employee: worker, training: [item] });
    await opening;
    fixture.detectChanges();
    const button = Array.from(
      (fixture.nativeElement as HTMLElement).querySelectorAll('button'),
    ).find((b) => b.textContent?.includes('Start retake'));
    expect(button).toBeTruthy();

    const started = comp.retake('m1', 'c1');
    const post = http.expectOne(`${API}/employees/m1/retake/c1`);
    expect(post.request.method).toBe('POST');
    post.flush({
      employee: worker,
      training: [{ ...item, state: 'not_started', cycle: 2, progressPct: 0 }],
    });
    await started;
    expect(comp.notice()).toContain('Retake started');
  });
});
