import { TestBed, ComponentFixture } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { HttpErrorResponse } from '@angular/common/http';
import { AuthService, TenantService } from '@assurance/auth';
import { TutorService, CoachApi } from '@assurance/ai-tutor';
import { LearningApi, type ApiCourseOutline } from '@assurance/lms-core';
import { signal } from '@angular/core';
import { CourseDetailComponent } from './course-detail.component';
import {
  OfflineCourses,
  type OfflineCourse,
  type OfflineCourseState,
} from '../offline/offline-courses.service';

const IDLE: OfflineCourseState = {
  phase: 'idle',
  doneFiles: 0,
  totalFiles: 0,
  doneBytes: 0,
  totalBytes: 0,
  report: null,
  message: null,
};

function fakeOffline() {
  const states = signal<Record<string, OfflineCourseState>>({});
  const saved = signal<Record<string, OfflineCourse>>({});
  return {
    states,
    saved,
    state: (id: string) => states()[id] ?? IDLE,
    load: jest.fn(async () => undefined),
    prepare: jest.fn(),
    remove: jest.fn(async () => undefined),
  };
}

function outline(overrides: Partial<ApiCourseOutline> = {}): ApiCourseOutline {
  return {
    id: 'c1',
    title: 'Intro to Safety',
    description: 'Learn the basics',
    status: 'published',
    tags: [],
    availableOffline: false,
    createdAt: '',
    updatedAt: '',
    enrollment: {
      id: 'e1',
      courseId: 'c1',
      memberId: 'm1',
      assigned: false,
      dueAt: null,
      progressPct: 40,
      completedAt: null,
      completedVersion: '',
      lastActivityAt: null,
      createdAt: '',
    },
    modules: [
      {
        id: 'm1',
        courseId: 'c1',
        title: 'Foundations',
        label: 'Week 5',
        order: 1,
        lessons: [
          {
            id: 'l1',
            title: 'Hazards',
            order: 1,
            contentType: 'video',
            estimatedMinutes: 10,
            frameworkTags: ['OSHA'],
            hasQuiz: true,
            completed: true,
          },
          {
            id: 'l2',
            title: 'PPE',
            order: 2,
            contentType: 'scorm',
            estimatedMinutes: 5,
            frameworkTags: [],
            hasQuiz: false,
            completed: false,
          },
        ],
      },
    ],
    ...overrides,
  };
}

async function flush(): Promise<void> {
  await new Promise((r) => setTimeout(r, 0));
}

describe('CourseDetailComponent', () => {
  let fixture: ComponentFixture<CourseDetailComponent>;
  const api = { course: jest.fn(), enroll: jest.fn() };
  let offline: ReturnType<typeof fakeOffline>;

  async function render(): Promise<HTMLElement> {
    fixture = TestBed.createComponent(CourseDetailComponent);
    fixture.componentRef.setInput('id', 'c1');
    fixture.detectChanges();
    await flush();
    fixture.detectChanges();
    return fixture.nativeElement;
  }

  beforeEach(() => {
    jest.clearAllMocks();
    offline = fakeOffline();
    TestBed.configureTestingModule({
      imports: [CourseDetailComponent],
      providers: [
        provideRouter([]),
        { provide: LearningApi, useValue: api },
        { provide: OfflineCourses, useValue: offline },
        { provide: AuthService, useValue: { principal: () => null } },
        { provide: TenantService, useValue: { tenantId: () => null } },
        { provide: TutorService, useValue: {} },
        { provide: CoachApi, useValue: { courses: async () => [], profiles: async () => [] } },
      ],
    });
  });

  it('shows a loading state first', () => {
    api.course.mockReturnValue(new Promise(() => undefined));
    fixture = TestBed.createComponent(CourseDetailComponent);
    fixture.componentRef.setInput('id', 'c1');
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Loading course');
  });

  it('renders title, progress, total minutes, module label and lessons', async () => {
    api.course.mockResolvedValue(outline());
    const el = await render();
    const text = el.textContent ?? '';
    expect(text).toContain('Intro to Safety');
    expect(text).toContain('40% complete');
    expect(text).toContain('Total: 15 min');
    expect(text).toContain('Week 5');
    expect(text).toContain('Knowledge check');
    expect(text).toContain('OSHA');
    expect(text).toContain('Completed');
    expect(text).toContain('Not completed');
    const links = Array.from(el.querySelectorAll<HTMLAnchorElement>('a.cd__lesson'));
    expect(links.map((a) => a.getAttribute('href'))).toEqual([
      '/courses/c1/lessons/l1',
      '/courses/c1/lessons/l2',
    ]);
    expect(api.enroll).not.toHaveBeenCalled();
  });

  it('shows the optional test-out apart, leaves it out of the totals and marks tested-out lessons', async () => {
    const base = outline();
    const [hazards, ppe] = base.modules[0].lessons;
    api.course.mockResolvedValue(
      outline({
        modules: [
          {
            ...base.modules[0],
            lessons: [
              {
                id: 't0',
                title: 'Already know this? Test out',
                order: 0,
                contentType: 'quiz',
                estimatedMinutes: 10,
                frameworkTags: [],
                hasQuiz: true,
                completed: false,
                alternativeFor: null,
                role: 'test_out',
                testedOut: false,
              },
              { ...hazards, testedOut: true },
              ppe,
            ],
          },
        ],
      }),
    );
    const el = await render();
    const text = el.textContent ?? '';
    const card = el.querySelector('.cd__testout');
    expect(card?.textContent).toContain('Optional');
    expect(card?.textContent).toContain('Score 90% or better');
    expect(card?.textContent).toContain('one try');
    // Still 15 min and 2 lessons: the test-out isn't part of the course's time.
    expect(text).toContain('Total: 15 min');
    expect(text).toContain('2 lessons');
    expect(text).toContain('Tested out');
  });

  it('shows the version and what changed since the version the learner finished', async () => {
    api.course.mockResolvedValue(
      outline({
        version: '2.0.0',
        changelog: [
          {
            version: '2.0.0',
            date: '2026-12-15',
            kind: 'major',
            changes: [{ section: 'Changed', items: ['Lesson 6: eyewash first.'] }],
          },
          {
            version: '1.1.0',
            date: '2026-12-12',
            kind: 'minor',
            changes: [{ section: 'Added', items: ['Lesson 2: a new hunt.'] }],
          },
          {
            version: '1.0.0',
            date: '2026-12-11',
            kind: 'major',
            changes: [{ section: 'Added', items: ['First version.'] }],
          },
        ],
        enrollment: { ...outline().enrollment!, completedVersion: '1.0.0' },
      }),
    );
    const text = (await render()).textContent ?? '';
    expect(text).toContain('Version 2.0.0');
    expect(text).toContain('You finished version 1.0.0');
    expect(text).toContain('Lesson 6: eyewash first.');
    expect(text).toContain('Lesson 2: a new hunt.');
    expect(text).not.toContain('First version.');
  });

  it('shows no version block for a course built in the admin app', async () => {
    api.course.mockResolvedValue(outline({ version: '', changelog: [] }));
    expect((await render()).querySelector('sf-course-changelog')).toBeNull();
  });

  it('enrolls a published course with no enrollment, then refreshes', async () => {
    api.course
      .mockResolvedValueOnce(outline({ enrollment: null }))
      .mockResolvedValueOnce(outline());
    api.enroll.mockResolvedValue({});
    const el = await render();
    expect(api.enroll).toHaveBeenCalledWith('c1');
    expect(api.course).toHaveBeenCalledTimes(2);
    expect(el.textContent).toContain('40% complete');
  });

  it('does not enroll in an unpublished course', async () => {
    api.course.mockResolvedValue(outline({ enrollment: null, status: 'draft' }));
    await render();
    expect(api.enroll).not.toHaveBeenCalled();
  });

  it('shows the API error and retries', async () => {
    api.course.mockImplementationOnce(async () => {
      throw new HttpErrorResponse({ status: 404, error: { detail: 'Course not found.' } });
    });
    const el = await render();
    expect(el.querySelector('[role="alert"]')?.textContent).toContain('Course not found.');

    api.course.mockResolvedValue(outline());
    el.querySelector<HTMLButtonElement>('[role="alert"] button')!.click();
    await flush();
    fixture.detectChanges();
    expect(el.textContent).toContain('Intro to Safety');
  });
  it('saves the course for offline use when it opens', async () => {
    api.course.mockResolvedValue(outline());
    await render();
    expect(offline.load).toHaveBeenCalled();
    expect(offline.prepare).toHaveBeenCalledWith('c1');
  });

  it('shows download progress and which lessons need a connection', async () => {
    api.course.mockResolvedValue(outline());
    const el = await render();
    offline.states.set({
      c1: {
        phase: 'downloading',
        doneFiles: 1,
        totalFiles: 3,
        doneBytes: 25 * 1024 ** 2,
        totalBytes: 100 * 1024 ** 2,
        message: null,
        report: {
          courseId: 'c1',
          title: 'Intro to Safety',
          status: 'published',
          offlineReady: false,
          lessonCount: 2,
          fullLessons: 1,
          partialLessons: 0,
          onlineLessons: 1,
          answersNeedConnection: true,
          fileCount: 3,
          totalBytes: 100 * 1024 ** 2,
          assets: [],
          lessons: [
            {
              lessonId: 'l1',
              title: 'Hazards',
              contentType: 'video',
              availability: 'full',
              reasons: [],
              answersNeedConnection: true,
              assetRefs: [],
            },
            {
              lessonId: 'l2',
              title: 'PPE',
              contentType: 'scorm',
              availability: 'none',
              reasons: ['package'],
              answersNeedConnection: false,
              assetRefs: [],
            },
          ],
        },
      },
    });
    fixture.detectChanges();
    const text = el.textContent ?? '';
    expect(text).toContain('Saving for offline');
    expect(text).toContain('1 of 3 files');
    expect(el.querySelector('.cd__bar')?.getAttribute('aria-valuenow')).toBe('25');
    expect(text).toContain('Needs connection: SCORM package');
    const tags = Array.from(el.querySelectorAll('.cd__needs-net')).map((t) => t.textContent);
    expect(tags).toHaveLength(1);
  });

  it('says when the course is ready offline and can remove it', async () => {
    api.course.mockResolvedValue(outline());
    const el = await render();
    offline.states.set({
      c1: { ...IDLE, phase: 'saved', totalFiles: 2, doneFiles: 2, totalBytes: 48 * 1024 ** 2 },
    });
    offline.saved.set({ c1: { courseId: 'c1' } as OfflineCourse });
    fixture.detectChanges();
    expect(el.textContent).toContain('Ready offline');
    expect(el.textContent).toContain('2 files (48 MB) on this device');
    const remove = Array.from(el.querySelectorAll('button')).find((b) =>
      b.textContent?.includes('Remove from this device'),
    );
    remove!.click();
    expect(offline.remove).toHaveBeenCalledWith('c1');
  });

  it('says saving is paused with no connection', async () => {
    api.course.mockResolvedValue(outline());
    const el = await render();
    offline.states.set({ c1: { ...IDLE, phase: 'waiting' } });
    fixture.detectChanges();
    expect(el.textContent).toContain("Saving continues when you're back online");
  });
});
