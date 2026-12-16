import { TestBed, ComponentFixture } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import {
  ASSURANCE_ENV,
  type AssuranceEnvironment,
  AuthService,
  TenantService,
} from '@assurance/auth';
import { GamificationApi, LearningApi } from '@assurance/lms-core';
import { DashboardComponent } from './dashboard.component';

const testEnv: AssuranceEnvironment = {
  production: false,
  rootDomain: 'localhost',
  apiBaseUrl: '',
};

const mockAuthService = {
  principal: () => ({
    uid: 'user-1',
    email: 'alice@example.com',
    displayName: 'Alice',
    claims: { role: 'learner' as const, tenantId: 'tenant-1', entitlements: [] },
  }),
};

const mockTenantService = {
  tenantId: () => 'tenant-1',
};

const mockApi = { myEnrollments: jest.fn().mockResolvedValue([]) };
// An async throw (not Promise.reject) so the rejection is handled where it is created.
const offline = async () => {
  throw new Error('offline');
};
const mockGamification = { progress: jest.fn(offline), badges: jest.fn(offline) };

describe('DashboardComponent (Forge Home)', () => {
  let fixture: ComponentFixture<DashboardComponent>;
  let el: HTMLElement;

  beforeEach(async () => {
    jest.clearAllMocks();
    mockApi.myEnrollments.mockResolvedValue([]);
    mockGamification.progress.mockImplementation(offline);
    mockGamification.badges.mockImplementation(offline);

    await TestBed.configureTestingModule({
      imports: [DashboardComponent],
      providers: [
        provideRouter([]),
        { provide: ASSURANCE_ENV, useValue: testEnv },
        { provide: AuthService, useValue: mockAuthService },
        { provide: TenantService, useValue: mockTenantService },
        { provide: LearningApi, useValue: mockApi },
        { provide: GamificationApi, useValue: mockGamification },
      ],
    }).compileComponents();

    fixture = TestBed.createComponent(DashboardComponent);
    el = fixture.nativeElement;
  });

  async function settle(): Promise<void> {
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  }

  it('creates the component', () => {
    fixture.detectChanges();
    expect(fixture.componentInstance).toBeTruthy();
  });

  it('greets the learner by first name with a time-of-day greeting', async () => {
    await settle();
    expect(el.querySelector('h1')?.textContent).toMatch(
      /^Good (morning|afternoon|evening), Alice\.$/,
    );
  });

  it('loads the score card from the progress API on init', async () => {
    await settle();
    expect(mockGamification.progress).toHaveBeenCalledTimes(1);
  });

  it('shows the server streak and real activity days in the Pulse card', async () => {
    // Active today, yesterday and four days ago: a 2-day streak, 3 active days.
    const strip = Array.from({ length: 14 }, (_, i) => [13, 12, 9].includes(i));
    mockGamification.progress.mockResolvedValue({
      totalXp: 90,
      todayXp: 20,
      level: 1,
      xpIntoLevel: 90,
      xpToNext: 282,
      streakDays: 2,
      strip,
      crew: null,
    });
    await settle();
    const pulse = el.querySelector('assurance-home-pulse-card') as HTMLElement;
    expect(pulse.querySelector('.hp__num')?.textContent).toBe('2');
    const days = pulse.querySelectorAll('sf-streak-strip .sf-streak__day');
    expect(Array.from(days).map((d) => d.classList.contains('is-done'))).toEqual(strip);
    expect(pulse.querySelector('sf-streak-strip')?.getAttribute('aria-label')).toBe(
      'Active 3 of the last 14 days',
    );
  });

  it('shows a broken streak as zero', async () => {
    mockGamification.progress.mockResolvedValue({
      totalXp: 0,
      todayXp: 0,
      level: 1,
      xpIntoLevel: 0,
      xpToNext: 282,
      streakDays: 0,
      strip: Array.from({ length: 14 }, () => false),
      crew: null,
    });
    await settle();
    const pulse = el.querySelector('assurance-home-pulse-card') as HTMLElement;
    expect(pulse.querySelector('.hp__num')?.textContent).toBe('0');
  });

  it('shows a zero streak and an empty 14-day strip when the progress API is unavailable', async () => {
    const warn = jest.spyOn(console, 'warn').mockImplementation(() => undefined);
    await settle(); // default mock rejects
    const pulse = el.querySelector('assurance-home-pulse-card') as HTMLElement;
    expect(pulse.querySelector('.hp__num')?.textContent).toBe('0');
    const strip = pulse.querySelector('sf-streak-strip') as HTMLElement;
    expect(strip.querySelectorAll('.sf-streak__day').length).toBe(14);
    expect(strip.querySelectorAll('.sf-streak__day.is-done').length).toBe(0);
    warn.mockRestore();
  });

  it('shows an honest empty state, not mock-up numbers, before any course starts', async () => {
    await settle();
    const card = el.querySelector('assurance-home-continue-card') as HTMLElement;
    expect(card.querySelector('sf-progress-ring')?.getAttribute('aria-valuenow')).toBe('0');
    expect(card.textContent).toContain('No course in progress');
    expect(card.textContent).not.toContain('AI Cyber Defender');
    const browse = card.querySelector('a.sf-btn--primary') as HTMLAnchorElement;
    expect(browse.textContent).toContain('Browse courses');
    expect(browse.getAttribute('href')).toBe('/courses');
  });

  it('never shows the design mock-up schedule, live session or coach nudge', async () => {
    await settle();
    for (const sel of [
      'assurance-home-live-session-card',
      'assurance-home-week-card',
      'assurance-home-coach-card',
    ]) {
      expect(el.querySelector(sel)).toBeNull();
    }
    expect(el.textContent).not.toContain('Lab Day');
    expect(el.textContent).not.toContain('Crew Alpha');
    expect(el.textContent).not.toContain('Knowledge check 4');
  });

  function enrollment(over: Record<string, unknown>) {
    return {
      id: 'e1',
      courseId: 'c1',
      memberId: 'user-1',
      assigned: false,
      dueAt: null,
      progressPct: 40,
      completedAt: null,
      lastActivityAt: '2026-01-02T00:00:00Z',
      createdAt: '2026-01-01T00:00:00Z',
      course: { id: 'c1', title: 'Real Course' },
      nextLesson: {
        id: 'l1',
        title: 'Lesson One',
        moduleTitle: 'Basics',
        moduleLabel: 'Week 2',
        estimatedMinutes: 9,
      },
      ...over,
    };
  }

  it('shows the most recently active unfinished enrollment on the Continue card', async () => {
    mockApi.myEnrollments.mockResolvedValue([
      enrollment({ id: 'old', lastActivityAt: '2025-01-01T00:00:00Z' }),
      enrollment({
        id: 'done',
        completedAt: '2026-02-01T00:00:00Z',
        lastActivityAt: '2026-03-01T00:00:00Z',
      }),
      enrollment({
        id: 'new',
        courseId: 'c2',
        lastActivityAt: null,
        createdAt: '2026-02-01T00:00:00Z',
        course: { id: 'c2', title: 'Newest Course' },
        nextLesson: {
          id: 'l9',
          title: 'Intro',
          moduleTitle: 'Start',
          moduleLabel: '',
          estimatedMinutes: null,
        },
        progressPct: 10,
      }),
    ]);
    await settle();
    const card = el.querySelector('assurance-home-continue-card') as HTMLElement;
    expect(card.textContent).toContain('Newest Course');
    expect(card.textContent).toContain('Course');
    const resume = card.querySelector('a.sf-btn--primary') as HTMLAnchorElement;
    expect(resume.textContent).toContain('Resume Intro');
    expect(resume.getAttribute('href')).toBe('/courses/c2/lessons/l9');
    expect(card.textContent).not.toContain('min left');
    expect(el.querySelector('assurance-home-pulse-card')?.textContent).toContain('ready');
  });

  it('says Start, not Resume, on a course the learner has not begun', async () => {
    mockApi.myEnrollments.mockResolvedValue([
      enrollment({
        id: 'fresh',
        courseId: 'c3',
        lastActivityAt: null,
        course: { id: 'c3', title: 'Day One' },
        nextLesson: {
          id: 'l1',
          title: 'Welcome',
          moduleTitle: 'Start',
          moduleLabel: '',
          estimatedMinutes: null,
        },
        progressPct: 0,
      }),
    ]);
    await settle();
    const button = el.querySelector(
      'assurance-home-continue-card a.sf-btn--primary',
    ) as HTMLAnchorElement;
    expect(button.textContent).toContain('Start Welcome');
    expect(button.textContent).not.toContain('Resume');
  });

  it('builds subtitle and time left from the next lesson', async () => {
    mockApi.myEnrollments.mockResolvedValue([enrollment({})]);
    await settle();
    const card = el.querySelector('assurance-home-continue-card') as HTMLElement;
    expect(card.textContent).toContain('Week 2 · Basics');
    expect(card.textContent).toContain('9 min left');
  });

  it('shows the empty state and does not claim a lesson is ready when the request fails', async () => {
    mockApi.myEnrollments.mockRejectedValue(new Error('boom'));
    await settle();
    const card = el.querySelector('assurance-home-continue-card') as HTMLElement;
    expect(card.textContent).toContain('No course in progress');
    expect(el.querySelector('assurance-home-pulse-card')?.textContent).not.toContain('ready');
  });

  it('shows the mission badges, each with a state word', async () => {
    await settle();
    const card = el.querySelector('assurance-home-badges-card') as HTMLElement;
    // The badge request fails here: nothing is shown as earned.
    expect(card.querySelector('.hb__count')?.textContent?.trim()).toBe('0 of 8 earned');
    const metas = Array.from(card.querySelectorAll('.sf-badge__meta')).map((m) =>
      m.textContent?.trim(),
    );
    expect(metas).not.toContain('Earned');
    expect(metas).not.toContain('In progress');
    expect(metas).toContain('Locked');
  });

  it('shows the badges the API says the member has earned', async () => {
    const row = (key: string, state: string, kind = 'mission') => ({
      id: key,
      key,
      name: key,
      description: '',
      icon: 'not-an-icon',
      kind,
      state,
      progress: null,
      earnedAt: null,
      awardId: null,
    });
    mockGamification.badges.mockResolvedValue([
      row('recruit', 'earned'),
      row('ai', 'credential', 'credential'),
      row('operator', 'progress'),
      row('red', 'locked'),
    ]);
    await settle();
    const card = el.querySelector('assurance-home-badges-card') as HTMLElement;
    expect(card.querySelector('.hb__count')?.textContent?.trim()).toBe('2 of 4 earned');
    const metas = Array.from(card.querySelectorAll('.sf-badge__meta')).map((m) =>
      m.textContent?.trim(),
    );
    expect(metas).toContain('Earned');
    expect(metas).toContain('In progress');
  });

  it('uses kit icons, never emoji', async () => {
    await settle();
    expect(el.textContent).not.toMatch(/\p{Extended_Pictographic}/u);
  });
});
