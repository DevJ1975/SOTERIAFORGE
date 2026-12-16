import type { ApiCourse, ApiCourseFolder, ApiMyEnrollment } from '@assurance/lms-core';

/*
 * Joining folders, courses and the learner's enrollments into what the Courses page and
 * a folder page show. Kept as plain functions so the rules (what "done" means, which
 * course is up next, how titles are shortened) are tested in one place and both pages
 * agree.
 */

export type CourseState = 'done' | 'in-progress' | 'not-started';

export interface FolderCourse {
  course: ApiCourse;
  enrollment: ApiMyEnrollment | null;
  /** The title without the folder's name in front ("Lesson 3: Exit Routes..."). */
  shortTitle: string;
  note: string;
  minutes: number | null;
  state: CourseState;
  /** 1-based place in the folder's teaching order. */
  position: number;
}

export interface FolderView {
  folder: ApiCourseFolder;
  courses: FolderCourse[];
  done: number;
  /** Average progress over every course in the folder, not started ones counting 0. */
  progressPct: number;
  /** Sum of the courses' estimates, or null when none has one. */
  minutes: number | null;
  /** The first course in order that isn't finished: the one "Continue" opens. */
  next: FolderCourse | null;
  /** Courses an admin assigned that aren't done, earliest due date first. */
  assignedOpen: FolderCourse[];
  /** The learner has finished or made progress in at least one course here. */
  started: boolean;
}

export function courseState(enrollment: ApiMyEnrollment | null): CourseState {
  if (!enrollment) return 'not-started';
  if (enrollment.completedAt) return 'done';
  // Enrolled (or assigned) but nothing done yet still reads as "Not started" / "Start".
  return enrollment.progressPct > 0 ? 'in-progress' : 'not-started';
}

/**
 * "Forge Manufacturing · Lesson 3: Exit Routes" in the Forge Manufacturing folder reads as
 * "Lesson 3: Exit Routes". Inside a folder the folder's own name is noise, and on a folded
 * phone it pushes the part that matters onto a second line. Titles that don't start with
 * the folder name are left alone.
 */
export function shortTitle(title: string, folderTitle: string): string {
  for (const sep of [' · ', ': ', ' - ', ' — ']) {
    const prefix = folderTitle + sep;
    if (title.startsWith(prefix) && title.length > prefix.length) {
      return title.slice(prefix.length);
    }
  }
  return title;
}

/** "45 min", "1 h 30 min", "9 h": rounded so a plan, not a stopwatch. */
export function formatMinutes(minutes: number | null): string {
  if (!minutes || minutes <= 0) return '';
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.floor(minutes / 60);
  const rest = Math.round((minutes % 60) / 5) * 5;
  if (hours >= 4 || rest === 0) return `${Math.round(minutes / 60)} h`;
  return rest === 60 ? `${hours + 1} h` : `${hours} h ${rest} min`;
}

export function buildFolderViews(
  folders: readonly ApiCourseFolder[],
  courses: readonly ApiCourse[],
  enrollments: readonly ApiMyEnrollment[],
): FolderView[] {
  const byId = new Map(courses.map((c) => [c.id, c]));
  const enrollmentFor = new Map(enrollments.map((e) => [e.courseId, e]));
  const views: FolderView[] = [];
  for (const folder of folders) {
    const items: FolderCourse[] = [];
    for (const entry of folder.courses) {
      // A course the folder names but /api/courses didn't return (just unpublished, say)
      // is skipped rather than shown as a broken row.
      const course = byId.get(entry.courseId);
      if (!course) continue;
      const enrollment = enrollmentFor.get(course.id) ?? null;
      items.push({
        course,
        enrollment,
        shortTitle: shortTitle(course.title, folder.title),
        note: entry.note,
        minutes: entry.minutes,
        state: courseState(enrollment),
        position: items.length + 1,
      });
    }
    if (items.length === 0) continue;
    const done = items.filter((i) => i.state === 'done').length;
    const pct = Math.round(
      items.reduce(
        (sum, i) => sum + (i.state === 'done' ? 100 : (i.enrollment?.progressPct ?? 0)),
        0,
      ) / items.length,
    );
    const timed = items.filter((i) => i.minutes);
    views.push({
      folder,
      courses: items,
      done,
      progressPct: pct,
      minutes: timed.length ? timed.reduce((s, i) => s + (i.minutes ?? 0), 0) : null,
      next: items.find((i) => i.state !== 'done') ?? null,
      assignedOpen: items
        .filter((i) => i.enrollment?.assigned && i.state !== 'done')
        .sort((a, b) =>
          (a.enrollment?.dueAt ?? '9999').localeCompare(b.enrollment?.dueAt ?? '9999'),
        ),
      started: items.some((i) => i.state !== 'not-started'),
    });
  }
  return views;
}

/** Ids of every course that sits in a folder, so the page lists the rest separately. */
export function filedCourseIds(views: readonly FolderView[]): Set<string> {
  return new Set(views.flatMap((v) => v.courses.map((c) => c.course.id)));
}

/**
 * Split a folder's "Before you start" note into its lines.
 *
 * Authors write one point per line in folders.json. Adults scan rather
 * than read a block of text on a phone, so the folder page shows each
 * line as its own bullet. A single-line note stays a plain paragraph.
 */
export function introLines(intro: string): string[] {
  return intro
    .split('\n')
    .map((line) => line.trim())
    .filter((line) => line.length > 0);
}
