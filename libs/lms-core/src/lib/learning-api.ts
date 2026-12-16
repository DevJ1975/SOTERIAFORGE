import { HttpClient, HttpErrorResponse, type HttpEvent } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';
import type {
  ApiActivityResult,
  ApiAttemptResult,
  ApiCheckResult,
  ApiCompletion,
  ApiCourse,
  ApiCourseFolder,
  ApiCourseOffline,
  ApiCourseOfflineSummary,
  ApiCourseOutline,
  ApiEnrollment,
  ApiLesson,
  ApiMyEnrollment,
} from '@assurance/shared';
import { type Observable, firstValueFrom } from 'rxjs';

/*
 * Forge API learning endpoints (backend/apps/learning, backend/apps/assessments).
 * Response types come from the zod schemas in @assurance/shared, which a contract test
 * checks against the API's OpenAPI document (backend/openapi.json).
 */

export type {
  ApiActivityGrade,
  ApiActivityResult,
  ApiAttemptResult,
  ApiAward,
  ApiAwardBadge,
  ApiCheckResult,
  ApiCompletion,
  ApiCourse,
  ApiCourseFolder,
  ApiCourseOffline,
  ApiCourseOfflineSummary,
  ApiCourseOutline,
  ApiCourseRelease,
  ApiCourseVersions,
  ApiRetrainResult,
  ApiEnrollment,
  ApiLesson,
  ApiLessonQuiz,
  ApiOfflineAsset,
  ApiOfflineLesson,
  OfflineReason,
  ApiLessonSummary,
  ApiModuleOutline,
  ApiMyEnrollment,
  ApiQuestion,
  ContentType,
} from '@assurance/shared';

/** One answer: options for choice/matching, `text` for fill-in, `order` for ordering. */
export interface ApiAnswer {
  questionId: string;
  selectedOptionIds?: string[];
  text?: string;
  order?: string[];
}

/** The API's `{"detail": ...}` message when there is one, else `fallback`. */
export function apiErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof HttpErrorResponse) {
    const body: unknown = error.error;
    if (body && typeof body === 'object' && 'detail' in body && typeof body.detail === 'string') {
      return body.detail;
    }
  }
  return fallback;
}

@Injectable({ providedIn: 'root' })
export class LearningApi {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  private url(path: string): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(this.base, `/api/${path}`);
  }

  courses(): Promise<ApiCourse[]> {
    return firstValueFrom(this.http.get<ApiCourse[]>(this.url('courses')));
  }

  /** The Courses page's folders (Forklift, Forge Manufacturing, HazCom...), in order. */
  courseFolders(): Promise<ApiCourseFolder[]> {
    return firstValueFrom(this.http.get<ApiCourseFolder[]>(this.url('course-folders')));
  }

  course(courseId: string): Promise<ApiCourseOutline> {
    return firstValueFrom(this.http.get<ApiCourseOutline>(this.url(`courses/${courseId}`)));
  }

  /** Idempotent: returns the existing enrollment without resetting progress. */
  enroll(courseId: string): Promise<ApiEnrollment> {
    return firstValueFrom(
      this.http.post<ApiEnrollment>(this.url(`courses/${courseId}/enroll`), {}),
    );
  }

  myEnrollments(): Promise<ApiMyEnrollment[]> {
    return firstValueFrom(this.http.get<ApiMyEnrollment[]>(this.url('enrollments/me')));
  }

  lesson(lessonId: string): Promise<ApiLesson> {
    return firstValueFrom(this.http.get<ApiLesson>(this.url(`lessons/${lessonId}`)));
  }

  /** Seat time: seconds the lesson was open and in view since the last report. */
  seatTime(lessonId: string, seconds: number): Promise<{ secondsSpent: number }> {
    return firstValueFrom(
      this.http.post<{ secondsSpent: number }>(this.url(`lessons/${lessonId}/time`), { seconds }),
    );
  }

  complete(lessonId: string, score?: number): Promise<ApiCompletion> {
    return firstValueFrom(
      this.http.post<ApiCompletion>(
        this.url(`lessons/${lessonId}/complete`),
        score === undefined ? {} : { score },
      ),
    );
  }

  /**
   * Sends what the learner did in an activity lesson. The server grades it (never a
   * score from here) and completes the lesson on the first run that passes.
   */
  submitActivity(lessonId: string, responses: object): Promise<ApiActivityResult> {
    return firstValueFrom(
      this.http.post<ApiActivityResult>(this.url(`lessons/${lessonId}/activity`), { responses }),
    );
  }

  check(lessonId: string, answer: ApiAnswer): Promise<ApiCheckResult> {
    return firstValueFrom(
      this.http.post<ApiCheckResult>(this.url(`lessons/${lessonId}/check`), answer),
    );
  }

  /** A game (activity) a `game` lesson points at; `config` is its card-game config. */
  game(gameId: string): Promise<{ id: string; title: string; config: Record<string, unknown> }> {
    return firstValueFrom(
      this.http.get<{ id: string; title: string; config: Record<string, unknown> }>(
        this.url(`games/${gameId}`),
      ),
    );
  }

  /** What of a course plays with no connection, and the files to keep for it. */
  courseOffline(courseId: string): Promise<ApiCourseOffline> {
    return firstValueFrom(this.http.get<ApiCourseOffline>(this.url(`courses/${courseId}/offline`)));
  }

  /** Staff: every course's offline readiness (admin Courses page). */
  coursesOffline(): Promise<ApiCourseOfflineSummary[]> {
    return firstValueFrom(this.http.get<ApiCourseOfflineSummary[]>(this.url('courses/offline')));
  }

  /**
   * A tenant asset's bytes through the API, with download progress events, so the app
   * can keep the file on the device for offline lessons.
   */
  assetFile(assetId: string): Observable<HttpEvent<Blob>> {
    return this.http.get(this.url(`assets/${encodeURIComponent(assetId)}/file`), {
      responseType: 'blob',
      observe: 'events',
      reportProgress: true,
    });
  }

  /** A short-lived signed URL for a tenant asset (a lesson's `asset:<id>` reference). */
  assetUrl(assetId: string): Promise<{ url: string; expiresIn: number }> {
    return firstValueFrom(
      this.http.get<{ url: string; expiresIn: number }>(
        this.url(`assets/${encodeURIComponent(assetId)}/url`),
      ),
    );
  }

  /**
   * `idempotencyKey` makes a resend of the same submission safe: the server returns the
   * original result instead of spending another attempt.
   */
  submitQuiz(
    lessonId: string,
    responses: ApiAnswer[],
    idempotencyKey?: string,
  ): Promise<ApiAttemptResult> {
    return firstValueFrom(
      this.http.post<ApiAttemptResult>(
        this.url(`lessons/${lessonId}/attempts`),
        { responses },
        idempotencyKey ? { headers: { 'Idempotency-Key': idempotencyKey } } : {},
      ),
    );
  }
}
