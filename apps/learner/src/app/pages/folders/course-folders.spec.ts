import type { ApiCourse, ApiCourseFolder, ApiMyEnrollment } from '@assurance/lms-core';
import { buildFolderViews, formatMinutes, introLines, shortTitle } from './course-folders';

const course = (id: string, title: string): ApiCourse => ({
  id,
  title,
  description: '',
  summary: '',
  coverRef: '',
  coverKind: '',
  status: 'published',
  tags: [],
  availableOffline: false,
  validForMonths: null,
  createdAt: '2026-01-01T00:00:00Z',
  updatedAt: '2026-01-01T00:00:00Z',
});

const enrolled = (courseId: string, over: Partial<ApiMyEnrollment> = {}): ApiMyEnrollment => ({
  id: `e-${courseId}`,
  courseId,
  memberId: 'm',
  assigned: false,
  dueAt: null,
  progressPct: 0,
  completedAt: null,
  lastActivityAt: null,
  createdAt: '2026-01-01T00:00:00Z',
  course: { id: courseId, title: 'x' },
  nextLesson: null,
  ...over,
});

const folder: ApiCourseFolder = {
  id: '00000000-0000-0000-0000-0000000000f1',
  slug: 'hazcom',
  title: 'Hazard Communication',
  summary: '',
  intro: '',
  trailerRef: '',
  trailerKind: '',
  posterRef: '',
  courses: [
    { courseId: 'a', note: 'Start here', minutes: 90 },
    { courseId: 'gone', note: '', minutes: 5 },
    { courseId: 'b', note: 'California sites', minutes: 13 },
    { courseId: 'c', note: 'Refresher', minutes: null },
  ],
};

const courses = [
  course('a', 'Hazard Communication: Your Right to Know'),
  course('b', 'Hazard Communication: California'),
  course('c', 'Read the Label'),
];

describe('course folders', () => {
  it('shortens titles that repeat the folder name, and only those', () => {
    expect(shortTitle('Forge Manufacturing · Lesson 3: Exits', 'Forge Manufacturing')).toBe(
      'Lesson 3: Exits',
    );
    expect(shortTitle('Hazard Communication: California', 'Hazard Communication')).toBe(
      'California',
    );
    expect(shortTitle('Read the Label', 'Hazard Communication')).toBe('Read the Label');
    expect(shortTitle('Hazard Communication', 'Hazard Communication')).toBe('Hazard Communication');
  });

  it('formats time as a plan, not a stopwatch', () => {
    expect(formatMinutes(null)).toBe('');
    expect(formatMinutes(45)).toBe('45 min');
    expect(formatMinutes(60)).toBe('1 h');
    expect(formatMinutes(103)).toBe('1 h 45 min');
    expect(formatMinutes(118)).toBe('2 h');
    expect(formatMinutes(9 * 60 + 20)).toBe('9 h');
  });

  it('keeps the folder order, skips courses it cannot see and picks the next one', () => {
    const [view] = buildFolderViews([folder], courses, [
      enrolled('a', { completedAt: '2026-02-01T00:00:00Z', progressPct: 100 }),
      enrolled('b', { progressPct: 50, assigned: true, dueAt: '2026-03-01T00:00:00Z' }),
    ]);
    expect(view.courses.map((c) => c.shortTitle)).toEqual([
      'Your Right to Know',
      'California',
      'Read the Label',
    ]);
    expect(view.courses.map((c) => c.position)).toEqual([1, 2, 3]);
    expect(view.courses.map((c) => c.state)).toEqual(['done', 'in-progress', 'not-started']);
    expect(view.done).toBe(1);
    expect(view.progressPct).toBe(50); // (100 + 50 + 0) / 3
    expect(view.minutes).toBe(103);
    expect(view.next?.course.id).toBe('b');
    expect(view.assignedOpen.map((c) => c.course.id)).toEqual(['b']);
    expect(view.started).toBe(true);
  });

  it('treats an assignment with no progress as not started', () => {
    const [view] = buildFolderViews([folder], courses, [enrolled('a', { assigned: true })]);
    expect(view.courses[0].state).toBe('not-started');
    expect(view.started).toBe(false);
    expect(view.assignedOpen.map((c) => c.course.id)).toEqual(['a']);
  });

  it('leaves out a folder with nothing the learner can open', () => {
    expect(buildFolderViews([folder], [], [])).toEqual([]);
  });

  it('has no next course once everything is done', () => {
    const done = { completedAt: '2026-02-01T00:00:00Z', progressPct: 100 };
    const [view] = buildFolderViews(
      [folder],
      courses,
      courses.map((c) => enrolled(c.id, done)),
    );
    expect(view.next).toBeNull();
    expect(view.progressPct).toBe(100);
  });
});

describe('introLines', () => {
  it('splits on new lines and drops blank ones', () => {
    expect(introLines('Start here.\n\n  Then this.  \n')).toEqual(['Start here.', 'Then this.']);
  });

  it('keeps a one-line note as one line', () => {
    expect(introLines('Just one thing.')).toEqual(['Just one thing.']);
  });
});
