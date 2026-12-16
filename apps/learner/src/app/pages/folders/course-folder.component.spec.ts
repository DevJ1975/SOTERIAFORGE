import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { LearningApi } from '@assurance/lms-core';
import type { ApiCourse, ApiCourseFolder, ApiMyEnrollment } from '@assurance/lms-core';
import { CourseFolderComponent } from './course-folder.component';

const course = (id: string, title: string, summary = ''): ApiCourse => ({
  id,
  title,
  description: '',
  summary,
  coverRef: '',
  coverKind: '',
  status: 'published',
  tags: [],
  availableOffline: false,
  validForMonths: null,
  createdAt: '2026-01-01T00:00:00Z',
  updatedAt: '2026-01-01T00:00:00Z',
});

const folder: ApiCourseFolder = {
  id: '00000000-0000-0000-0000-0000000000f1',
  slug: 'forklift',
  title: 'Forklift Operator',
  summary: 'Learn the truck.',
  intro: 'Take them in order.\nThese courses do not certify you to drive.',
  trailerRef: '',
  trailerKind: '',
  posterRef: '',
  courses: [
    { courseId: 'd', note: 'Start here', minutes: 44 },
    { courseId: 'w', note: 'Simulator', minutes: 120 },
  ],
};

describe('CourseFolderComponent', () => {
  const api = {
    courses: jest.fn(),
    myEnrollments: jest.fn(),
    courseFolders: jest.fn(),
    assetUrl: jest.fn(),
  };
  let fixture: ComponentFixture<CourseFolderComponent>;
  const el = (): HTMLElement => fixture.nativeElement as HTMLElement;

  async function open(enrollments: ApiMyEnrollment[] = []): Promise<void> {
    api.myEnrollments.mockResolvedValue(enrollments);
    fixture.componentRef.setInput('slug', 'forklift');
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  }

  beforeEach(async () => {
    jest.clearAllMocks();
    api.courses.mockResolvedValue([
      course('w', 'Forklift Operator: Warehouse'),
      course('d', 'Forklift Operator: Demo', 'Meet Coach Ray.'),
    ]);
    api.courseFolders.mockResolvedValue([folder]);
    await TestBed.configureTestingModule({
      imports: [CourseFolderComponent],
      providers: [provideRouter([]), { provide: LearningApi, useValue: api }],
    }).compileComponents();
    fixture = TestBed.createComponent(CourseFolderComponent);
  });

  it('lists the courses in folder order with short titles, time and the intro', async () => {
    await open();
    const titles = [...el().querySelectorAll('.cf__title')].map((h) => h.textContent?.trim());
    expect(titles).toEqual(['Demo', 'Warehouse']);
    expect(el().textContent).toContain('Before you start');
    expect(el().textContent).toContain('do not certify');
    // One point per line in folders.json becomes one bullet on the page.
    expect(el().querySelectorAll('.cf__intro li').length).toBe(2);
    expect(el().querySelector('.cf__eyebrow')?.textContent).toContain('Training program');
    expect(el().textContent).toContain('About 2 h 45 min in all');
    expect(el().querySelector('.cf__cta')?.textContent).toContain('Start: Demo');
  });

  it('points Continue at the first unfinished course and marks it up next', async () => {
    await open([
      {
        id: 'e1',
        courseId: 'd',
        memberId: 'm',
        assigned: false,
        dueAt: null,
        progressPct: 100,
        completedAt: '2026-02-01T00:00:00Z',
        lastActivityAt: null,
        createdAt: '2026-01-01T00:00:00Z',
        course: { id: 'd', title: 'x' },
        nextLesson: null,
      },
    ]);
    const cta = el().querySelector('.cf__cta');
    expect(cta?.textContent).toContain('Continue: Warehouse');
    expect(cta?.getAttribute('href')).toBe('/courses/w?folder=forklift');
    const next = el().querySelector('.cf__item--next');
    expect(next?.textContent).toContain('Up next');
    expect(el().textContent).toContain('1 of 2 done');
  });

  it('says so when the folder has nothing this learner can open', async () => {
    api.courseFolders.mockResolvedValue([]);
    await open();
    expect(el().textContent).toContain('This folder is empty');
  });
});
