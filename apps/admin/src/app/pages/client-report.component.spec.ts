import { HttpErrorResponse } from '@angular/common/http';
import { TestBed, type ComponentFixture } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { GamificationAdminApi, LearningApi } from '@assurance/lms-core';
import { ReportsApi, attachmentName, type ClientReport } from '@assurance/tenant';
import { ClientReportComponent, csvSafe, exportKind } from './client-report.component';

const counts = {
  assigned: 3,
  completed: 1,
  completedOnTime: 1,
  overdue: 1,
  dueSoon: 1,
  completionRate: 33.3,
  complianceRate: 66.7,
};

const reportData = (over: Partial<ClientReport> = {}): ClientReport => ({
  generatedAt: '2026-12-05T01:00:00Z',
  tenant: { id: 'lakewood', name: 'Lakewood Logistics' },
  period: { from: '2025-12-05', to: '2026-12-05' },
  filters: { courseId: null, cohortId: null },
  rules: { dueSoonDays: 30, expiringDays: 60 },
  summary: {
    ...counts,
    learners: 3,
    compliantLearners: 1,
    averageQuizScore: 84,
    firstAttemptPassRate: 50,
    knowledgeCheckFirstTryPct: null,
    simulatorAverageScore: null,
    practicalCurrentRate: 33.3,
  },
  compliance: {
    courses: [{ courseId: 'c1', title: 'Forklift Operator', ...counts }],
    cohorts: [],
    overdue: [
      {
        memberId: 'm2',
        memberName: 'Ben Ortiz',
        courseTitle: 'Forklift Operator',
        dueAt: '2026-12-01T00:00:00Z',
        daysOverdue: 4,
        progressPct: 33,
      },
    ],
    overdueTotal: 1,
    regulations: [
      { citation: '29 CFR 1910.178(l)', lessons: 2, learners: 3, covered: 1, coverageRate: 33.3 },
    ],
    practical: {
      operators: 1,
      current: 0,
      expiring: 0,
      expired: 1,
      needsPractice: 0,
      currentRate: 0,
      certifications: [
        {
          memberId: 'm2',
          memberName: 'Ben Ortiz',
          truckType: 'Counterbalance sit-down',
          site: '',
          evaluationDate: '2023-11-01',
          nextEvaluationDue: '2026-11-01',
          status: 'expired',
        },
      ],
      skills: [{ skillId: '01', name: 'Pre-shift inspection', observed: 1, passRate: 100 }],
    },
    workforce: {
      positions: [
        {
          positionId: 'p1',
          name: 'Forklift Operator',
          learners: 2,
          required: 4,
          completed: 1,
          overdue: 1,
          dueSoon: 0,
          expiring: 0,
          expired: 0,
          completionRate: 25,
          complianceRate: 75,
        },
      ],
      supervisors: [
        {
          supervisorId: 's1',
          name: 'Bo Boss',
          reports: 2,
          required: 4,
          completed: 1,
          overdue: 1,
          dueSoon: 0,
          expiring: 0,
          expired: 0,
          completionRate: 25,
          complianceRate: 75,
        },
      ],
    },
  },
  competency: {
    quizzes: [
      {
        quizTitle: 'Final exam',
        learners: 2,
        attempts: 3,
        averageBestScore: 84,
        passRate: 100,
        firstAttemptPassRate: 50,
        averageAttemptsToPass: 1.5,
      },
    ],
    simulations: [],
    weakTopics: [],
    learners: [
      {
        memberId: 'm2',
        memberName: 'Ben Ortiz',
        email: 'ben@example.com',
        assigned: 1,
        completed: 0,
        overdue: 1,
        dueSoon: 0,
        status: 'non_compliant',
        averageQuizScore: 70,
        quizzesPassed: 1,
        quizzesTaken: 1,
        firstTryPct: null,
        simulatorAverage: null,
      },
      {
        memberId: 'm1',
        memberName: 'Ada Lane',
        email: 'ada@example.com',
        assigned: 1,
        completed: 1,
        overdue: 0,
        dueSoon: 0,
        status: 'compliant',
        averageQuizScore: 98,
        quizzesPassed: 1,
        quizzesTaken: 1,
        firstTryPct: 90,
        simulatorAverage: null,
      },
    ],
  },
  trends: [
    {
      month: '2026-11-01',
      completions: 2,
      quizAttempts: 4,
      averageQuizScore: 80,
      firstAttemptPassRate: 50,
    },
    {
      month: '2026-12-01',
      completions: 1,
      quizAttempts: 0,
      averageQuizScore: null,
      firstAttemptPassRate: null,
    },
  ],
  ...over,
});

describe('ClientReportComponent', () => {
  let fixture: ComponentFixture<ClientReportComponent>;
  const client = jest.fn();
  const clientExport = jest.fn();
  const certificates = jest.fn();
  const expiringCertificates = jest.fn();
  const courses = jest.fn();
  const cohorts = jest.fn();
  const el = () => fixture.nativeElement as HTMLElement;
  const text = () => el().textContent ?? '';

  async function settle(): Promise<void> {
    fixture.detectChanges();
    await fixture.whenStable();
    await new Promise((resolve) => setTimeout(resolve));
    fixture.detectChanges();
  }

  async function create(): Promise<void> {
    TestBed.configureTestingModule({
      imports: [ClientReportComponent],
      providers: [
        provideRouter([]),
        {
          provide: ReportsApi,
          useValue: { client, clientExport, certificates, expiringCertificates },
        },
        { provide: LearningApi, useValue: { courses } },
        { provide: GamificationAdminApi, useValue: { cohorts } },
      ],
    });
    fixture = TestBed.createComponent(ClientReportComponent);
    await settle();
  }

  beforeEach(() => {
    client.mockReset().mockResolvedValue(reportData());
    clientExport
      .mockReset()
      .mockResolvedValue({ blob: new Blob(['x']), filename: 'lakewood-report.pdf' });
    certificates
      .mockReset()
      .mockResolvedValue({ blob: new Blob(['x']), filename: 'lakewood-certificates.pdf' });
    expiringCertificates.mockReset().mockResolvedValue([]);
    courses.mockReset().mockResolvedValue([{ id: 'c1', title: 'Forklift Operator' }]);
    cohorts.mockReset().mockResolvedValue([]);
  });

  it('shows the scorecard, compliance, practical and competency sections', async () => {
    await create();
    const scope = client.mock.calls[0][0];
    expect(scope.courseId).toBeNull();
    expect(scope.from).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    expect(text()).toContain('Compliance rate');
    expect(text()).toContain('66.7%');
    expect(text()).toContain('Overdue training (1)');
    expect(text()).toContain('Ben Ortiz');
    expect(text()).toContain('29 CFR 1910.178(l)');
    expect(text()).toContain('Final exam');
    expect(text()).toContain('Required training by position');
    expect(text()).toContain('Forklift Operator');
    expect(text()).toContain('Bo Boss');
    const chips = Array.from(el().querySelectorAll('.cr__chip')).map((c) => c.textContent?.trim());
    expect(chips).toEqual(['Expired', 'Overdue', 'Compliant']);
  });

  it('shows which game versions each simulator was played on', async () => {
    const base = reportData();
    client.mockResolvedValue({
      ...base,
      competency: {
        ...base.competency,
        simulations: [
          {
            lessonTitle: 'Fire check',
            runs: 4,
            learners: 3,
            averageScore: 82,
            passRate: 75,
            appVersions: [
              { version: '1.4.0', runs: 3 },
              { version: '', runs: 1 },
            ],
          },
        ],
      },
    });
    await create();
    expect(text()).toContain('Game versions');
    expect(text()).toContain('v1.4.0 (3), unknown (1)');
  });

  it('lists certifications that expire soon, linked to their public check', async () => {
    expiringCertificates.mockResolvedValue([
      {
        code: '7K3M-Q9TD-2HXW',
        enrollmentId: 'e1',
        memberId: 'm1',
        recipient: 'Maria Delgado',
        course: 'Forklift Operator',
        completedOn: '2023-12-10',
        expiresOn: '2027-01-20',
        daysLeft: 41,
        verifyUrl: 'https://soteriaforge.online/verify/7K3M-Q9TD-2HXW',
      },
    ]);
    await create();
    expect(expiringCertificates).toHaveBeenCalledWith(90);
    expect(text()).toContain('Expiring certifications (1)');
    const link = el().querySelector<HTMLAnchorElement>('a[href*="/verify/"]');
    expect(link?.textContent).toContain('7K3M-Q9TD-2HXW');
  });

  it('filters the roster by status', async () => {
    await create();
    fixture.componentInstance.statusFilter.set('compliant');
    fixture.detectChanges();
    const tables = el().querySelectorAll('table');
    const rows = tables[tables.length - 1].querySelectorAll('tbody tr');
    expect(rows).toHaveLength(1);
    expect(rows[0].textContent).toContain('Ada Lane');
  });

  it('puts every table in a sideways scroller so narrow phones never overflow', async () => {
    await create();
    const tables = Array.from(el().querySelectorAll('table'));
    expect(tables.length).toBeGreaterThan(0);
    for (const table of tables) {
      const box = table.parentElement as HTMLElement;
      expect(box.classList).toContain('cr__scroll');
      // Keyboard users can scroll it too.
      expect(box.getAttribute('tabindex')).toBe('0');
      expect(box.getAttribute('aria-labelledby')).toBe(table.getAttribute('aria-labelledby'));
    }
  });

  it('downloads the chosen formats with the current scope', async () => {
    await create();
    const component = fixture.componentInstance;
    component.courseId = 'c1';
    component.wantPptx = true;
    URL.createObjectURL = jest.fn(() => 'blob:x');
    URL.revokeObjectURL = jest.fn();
    const click = jest
      .spyOn(HTMLAnchorElement.prototype, 'click')
      .mockImplementation(() => undefined);
    await component.download();
    expect(clientExport).toHaveBeenCalledWith(
      'both',
      expect.objectContaining({ courseId: 'c1', cohortId: null }),
    );
    expect(URL.createObjectURL).toHaveBeenCalled();
    expect(click).toHaveBeenCalled();

    clientExport.mockImplementation(async () => {
      throw new HttpErrorResponse({ status: 403, error: { detail: 'Admins only.' } });
    });
    await component.download();
    fixture.detectChanges();
    expect(text()).toContain('Admins only.');
  });

  it('downloads the certificates earned in the scope', async () => {
    await create();
    const component = fixture.componentInstance;
    component.courseId = 'c1';
    URL.createObjectURL = jest.fn(() => 'blob:x');
    URL.revokeObjectURL = jest.fn();
    const click = jest
      .spyOn(HTMLAnchorElement.prototype, 'click')
      .mockImplementation(() => undefined);
    await component.downloadCertificates();
    expect(certificates).toHaveBeenCalledWith(expect.objectContaining({ courseId: 'c1' }));
    expect(click).toHaveBeenCalled();

    certificates.mockImplementation(async () => {
      throw new HttpErrorResponse({ status: 400, error: { detail: 'No completed courses.' } });
    });
    await component.downloadCertificates();
    fixture.detectChanges();
    expect(text()).toContain('No completed courses.');
  });

  it('shows a load failure', async () => {
    client.mockImplementation(async () => {
      throw new HttpErrorResponse({ status: 400, error: { from: ['Use a YYYY-MM-DD date.'] } });
    });
    await create();
    expect(text()).toContain('Use a YYYY-MM-DD date.');
    expect(el().querySelector('table')).toBeNull();
  });

  it('maps ticked formats to an export kind', () => {
    expect(exportKind(true, true)).toBe('both');
    expect(exportKind(true, false)).toBe('pdf');
    expect(exportKind(false, true)).toBe('pptx');
    expect(exportKind(false, false)).toBeNull();
  });

  it('neutralises spreadsheet formulas and reads attachment names', () => {
    expect(csvSafe('=HYPERLINK("x")')).toBe(`'=HYPERLINK("x")`);
    expect(csvSafe('Ada')).toBe('Ada');
    expect(attachmentName('attachment; filename="a-b.pptx"', 'pptx')).toBe('a-b.pptx');
    expect(attachmentName(null, 'both')).toBe('client-report.zip');
  });
});
