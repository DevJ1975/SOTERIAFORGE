import { z } from 'zod';
import { CONTENT_TYPES, PUBLISH_STATUSES } from '../constants';

/*
 * Forge API learning responses (backend/apps/learning, backend/apps/assessments): the
 * course → module → lesson model. `learning-contract.spec.ts` checks every schema here
 * against the committed OpenAPI document (`backend/openapi.json`), so a serializer change
 * that these schemas don't follow fails CI.
 *
 * Nullable fields are `.nullable()`, never optional: the API always sends the key.
 */

const uuid = z.string().uuid();
const dateTime = z.string().datetime({ offset: true });
const int = z.number().int();

export const apiCourse = z.object({
  id: uuid,
  title: z.string(),
  description: z.string(),
  /** A sentence or two for the course card; the description stays on the course page. */
  summary: z.string(),
  /** The card's picture or short video ("asset:<id>"), or "". */
  coverRef: z.string(),
  coverKind: z.string(),
  status: z.enum(PUBLISH_STATUSES),
  tags: z.array(z.string()),
  availableOffline: z.boolean(),
  /** Months a completion certificate stays current; null: it never expires. */
  validForMonths: int.nullable(),
  /**
   * The content version ("0.4.0"), or "" for a course built in the admin app. Set from
   * the content's own files when it is loaded; see docs/course-versioning.md.
   */
  version: z.string(),
  createdAt: dateTime,
  updatedAt: dateTime,
});
export type ApiCourse = z.infer<typeof apiCourse>;

/** One version in a course's changelog, newest first (backend/apps/learning/versioning.py). */
export const apiCourseRelease = z.object({
  version: z.string(),
  /** The day it was released, YYYY-MM-DD. */
  date: z.string(),
  /**
   * Which number went up from the version before. "major" on a released course (1.0
   * and later) is a safety or assessment change that can call for retraining.
   */
  kind: z.enum(['major', 'minor', 'patch']),
  changes: z.array(
    z.object({
      section: z.enum(['Added', 'Changed', 'Fixed', 'Removed']),
      items: z.array(z.string()),
    }),
  ),
});
export type ApiCourseRelease = z.infer<typeof apiCourseRelease>;

export const apiEnrollment = z.object({
  id: uuid,
  courseId: uuid,
  memberId: uuid,
  assigned: z.boolean(),
  dueAt: dateTime.nullable(),
  progressPct: int,
  completedAt: dateTime.nullable(),
  /** The course version this pass was finished on ("" while unfinished). */
  completedVersion: z.string(),
  lastActivityAt: dateTime.nullable(),
  createdAt: dateTime,
});
export type ApiEnrollment = z.infer<typeof apiEnrollment>;

export const apiLessonSummary = z.object({
  id: uuid,
  title: z.string(),
  order: int,
  contentType: z.enum(CONTENT_TYPES),
  estimatedMinutes: int.nullable(),
  frameworkTags: z.array(z.string()),
  hasQuiz: z.boolean(),
  completed: z.boolean(),
  /** Set on an accessible alternative: the lesson it stands in for. */
  alternativeFor: uuid.nullable().default(null),
});
export type ApiLessonSummary = z.infer<typeof apiLessonSummary>;

export const apiModuleOutline = z.object({
  id: uuid,
  courseId: uuid,
  title: z.string(),
  label: z.string(),
  order: int,
  lessons: z.array(apiLessonSummary),
});
export type ApiModuleOutline = z.infer<typeof apiModuleOutline>;

export const apiCourseOutline = apiCourse.extend({
  /** What changed in each version, newest first. */
  changelog: z.array(apiCourseRelease),
  modules: z.array(apiModuleOutline),
  enrollment: apiEnrollment.nullable(),
});
export type ApiCourseOutline = z.infer<typeof apiCourseOutline>;

/** A picture on a question or answer: an `asset:` ref or https URL, and its description. */
export const apiQuizImage = z.object({ src: z.string(), alt: z.string() });
export type ApiQuizImage = z.infer<typeof apiQuizImage>;

/** A question as learners see it: no correct flags, answer key or feedback. */
export const apiQuestion = z.object({
  id: z.string(),
  type: z.enum(['mcq', 'multi_select', 'true_false', 'ordering', 'matching', 'fill_in']),
  prompt: z.string(),
  points: int,
  /** Choice options, or the items to put in order (shown in a stable shuffle). */
  options: z.array(
    z.object({
      id: z.string(),
      text: z.string(),
      /** A picture answer; its `alt` names it when `text` is blank. */
      image: apiQuizImage.optional(),
    }),
  ),
  /** Matching only: answer with `"left:right"` strings in `selectedOptionIds`. */
  matching: z
    .object({
      left: z.array(z.string()),
      right: z.array(z.string()),
      /** Pictures for items, by item text. A pictured left item is a drop target. */
      images: z.record(z.string(), apiQuizImage).optional(),
    })
    .optional(),
  /** A photo of what the question asks about (`asset:` ref or https URL). */
  image: apiQuizImage.optional(),
  /** A recorded Coach Ray clip reading the question aloud (`asset:` ref or https URL). */
  audio: z.string().optional(),
  /** A must-know question: a wrong answer fails the attempt whatever the score. */
  critical: z.boolean().optional(),
});
export type ApiQuestion = z.infer<typeof apiQuestion>;

export const apiLessonQuiz = z.object({
  id: uuid,
  title: z.string(),
  /** `check`: one question at a time, first try recorded. `graded`: submit all at once. */
  mode: z.enum(['check', 'graded']),
  passThreshold: int,
  maxAttempts: int.nullable(),
  questions: z.array(apiQuestion),
  /** The questions are this attempt's draw from a bank; the next attempt gets others. */
  drawn: z.boolean().optional(),
  answered: z.record(z.string(), z.object({ firstCorrect: z.boolean(), solved: z.boolean() })),
});
export type ApiLessonQuiz = z.infer<typeof apiLessonQuiz>;

export const apiLesson = z.object({
  id: uuid,
  courseId: uuid,
  moduleId: uuid,
  moduleTitle: z.string(),
  moduleLabel: z.string(),
  title: z.string(),
  order: int,
  contentType: z.enum(CONTENT_TYPES),
  assetRef: z.string(),
  externalUrl: z.string(),
  scormVersion: z.string(),
  /** SCORM packages imported through Forge, played by the managed player. */
  standardsManaged: z.boolean(),
  estimatedMinutes: int.nullable(),
  xpReward: int,
  frameworkTags: z.array(z.string()),
  keyPoints: z.array(z.object({ title: z.string(), body: z.string().optional() })),
  transcript: z.string(),
  /** Accessible alternatives (a simulator's text version); doing one counts for this lesson. */
  alternatives: z.array(z.object({ id: uuid, title: z.string() })).default([]),
  /** Set on an alternative: the lesson it stands in for. */
  alternativeFor: uuid.nullable().default(null),
  quiz: apiLessonQuiz.nullable(),
  progress: z
    .object({
      completedAt: dateTime.nullable(),
      score: int.nullable(),
      runtime: z.record(z.string(), z.unknown()),
    })
    .nullable(),
});
export type ApiLesson = z.infer<typeof apiLesson>;

export const apiMyEnrollment = apiEnrollment.extend({
  course: z.object({ id: uuid, title: z.string() }),
  nextLesson: z
    .object({
      id: uuid,
      title: z.string(),
      moduleTitle: z.string(),
      moduleLabel: z.string(),
      estimatedMinutes: int.nullable(),
    })
    .nullable(),
});
export type ApiMyEnrollment = z.infer<typeof apiMyEnrollment>;

export const apiAwardBadge = z.object({
  id: z.string(),
  key: z.string(),
  name: z.string(),
  icon: z.string(),
  kind: z.enum(['mission', 'credential']),
});
export type ApiAwardBadge = z.infer<typeof apiAwardBadge>;

/** What a first completion earned: the data behind the award overlay. */
export const apiAward = z.object({
  /** XP paid by this completion (0 when only the streak moved). */
  awarded: int,
  totalXp: int,
  level: int,
  leveledUp: z.boolean(),
  streakDays: int,
  streakExtended: z.boolean(),
  /** Badges this completion earned (empty when none). */
  badges: z.array(apiAwardBadge),
});
export type ApiAward = z.infer<typeof apiAward>;

export const apiCompletion = z.object({
  progressPct: int,
  completed: z.boolean(),
  firstCompletion: z.boolean(),
  /** Present only on a first completion; a replay never pays twice. */
  award: apiAward.nullable(),
});
export type ApiCompletion = z.infer<typeof apiCompletion>;

export const apiCheckResult = z.object({
  questionId: z.string(),
  correct: z.boolean(),
  firstTry: z.boolean(),
  solved: z.boolean(),
  feedback: z.string().nullable(),
  completion: apiCompletion.nullable(),
});
export type ApiCheckResult = z.infer<typeof apiCheckResult>;

/** One item of a graded activity (POST lessons/{id}/activity). */
export const apiActivityItem = z.object({
  id: z.string(),
  correct: z.boolean(),
  /** The right answer(s); empty until the lesson is complete. */
  expected: z.array(z.string()),
  feedback: z.string().optional(),
});

/** The server's grade of an activity run (forge_deck `grade_activity`). */
export const apiActivityGrade = z.object({
  kind: z.string(),
  totalItems: int,
  correctCount: int,
  score: int.nullable(),
  passMark: int.nullable(),
  passed: z.boolean(),
  unsafe: z.boolean(),
  items: z.array(apiActivityItem),
});
export type ApiActivityGrade = z.infer<typeof apiActivityGrade>;

export const apiActivityResult = z.object({
  result: apiActivityGrade,
  /** Present when this run completed the lesson (the first run that passes). */
  completion: apiCompletion.nullable(),
});
export type ApiActivityResult = z.infer<typeof apiActivityResult>;

export const apiAttemptResult = z.object({
  earnedPoints: int,
  totalPoints: int,
  scorePct: int,
  passed: z.boolean(),
  perQuestion: z.array(
    z.object({
      questionId: z.string(),
      correct: z.boolean(),
      awardedPoints: int,
      /** Present (true) on critical questions only. */
      critical: z.boolean().optional(),
    }),
  ),
  attemptsUsed: int,
  attemptsRemaining: int.nullable(),
  completion: apiCompletion.nullable(),
});
export type ApiAttemptResult = z.infer<typeof apiAttemptResult>;

/** Response schema → OpenAPI component it must match (checked by the contract spec). */
/** What needs a connection in a lesson (`GET /api/courses/{id}/offline`). */
export const OFFLINE_REASONS = [
  'vimeo',
  'youtube',
  'link',
  'package',
  'simulation',
  'quiz',
  'game',
  'not_published',
] as const;
export type OfflineReason = (typeof OFFLINE_REASONS)[number];

export const apiOfflineLesson = z.object({
  lessonId: uuid,
  title: z.string(),
  contentType: z.string(),
  /** full: plays offline. partial: plays, some slides stream. none: needs a connection. */
  availability: z.enum(['full', 'partial', 'none']),
  reasons: z.array(z.enum(OFFLINE_REASONS)),
  answersNeedConnection: z.boolean(),
  assetRefs: z.array(z.string()),
});
export type ApiOfflineLesson = z.infer<typeof apiOfflineLesson>;

export const apiOfflineAsset = z.object({
  ref: z.string(),
  size: int,
  contentType: z.string(),
});
export type ApiOfflineAsset = z.infer<typeof apiOfflineAsset>;

export const apiCourseOfflineSummary = z.object({
  courseId: uuid,
  title: z.string(),
  status: z.string(),
  offlineReady: z.boolean(),
  lessonCount: int,
  fullLessons: int,
  partialLessons: int,
  onlineLessons: int,
  answersNeedConnection: z.boolean(),
  fileCount: int,
  totalBytes: int,
  lessons: z.array(apiOfflineLesson),
});
export type ApiCourseOfflineSummary = z.infer<typeof apiCourseOfflineSummary>;

export const apiCourseOffline = apiCourseOfflineSummary.extend({
  assets: z.array(apiOfflineAsset),
});
export type ApiCourseOffline = z.infer<typeof apiCourseOffline>;

/** The admin app's Versions panel for one course (staff only). */
export const apiCourseVersions = z.object({
  version: z.string(),
  changelog: z.array(apiCourseRelease),
  /** Finished passes by the version they were finished on; "" = before versions. */
  completions: z.array(z.object({ version: z.string(), learners: int })),
  /** Learners who finished an older major version (empty while the course is 0.x). */
  retrainingDue: z.array(
    z.object({
      enrollmentId: uuid,
      memberId: uuid,
      name: z.string(),
      completedAt: dateTime,
      completedVersion: z.string(),
    }),
  ),
});
export type ApiCourseVersions = z.infer<typeof apiCourseVersions>;

export const apiRetrainResult = z.object({ reopened: int, skipped: int });
export type ApiRetrainResult = z.infer<typeof apiRetrainResult>;

/**
 * A folder on the learner's Courses page (`GET /api/course-folders`): related courses in
 * teaching order, with a short muted preview video. Only grouping: each course keeps its
 * own enrollment, progress and certificate, which the app reads from the course calls.
 */
export const apiCourseFolder = z.object({
  id: uuid,
  slug: z.string(),
  title: z.string(),
  summary: z.string(),
  /** "Before you start": what an adult learner should know up front. */
  intro: z.string(),
  /** The preview ("asset:<id>") and its kind ("video", "image" or ""). */
  trailerRef: z.string(),
  trailerKind: z.string(),
  /** Still shown before the preview plays, and instead of it with reduced motion. */
  posterRef: z.string(),
  courses: z.array(
    z.object({
      courseId: uuid,
      /** A short tag: "Start here", "California sites", "Refresher"... */
      note: z.string(),
      /** Sum of the course's lesson estimates; null when none are set. */
      minutes: int.nullable(),
    }),
  ),
});
export type ApiCourseFolder = z.infer<typeof apiCourseFolder>;

export const LEARNING_API_CONTRACT = {
  CourseFolder: apiCourseFolder,
  Course: apiCourse,
  CourseVersions: apiCourseVersions,
  RetrainResult: apiRetrainResult,
  CourseOutline: apiCourseOutline,
  LessonDetail: apiLesson,
  MyEnrollment: apiMyEnrollment,
  Completion: apiCompletion,
  CheckResult: apiCheckResult,
  ActivityGrade: apiActivityGrade,
  ActivityResult: apiActivityResult,
  AttemptResult: apiAttemptResult,
  CourseOfflineSummary: apiCourseOfflineSummary,
  CourseOffline: apiCourseOffline,
} as const;
