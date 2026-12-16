import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';
import { firstValueFrom } from 'rxjs';

/*
 * Supervisor floor checks: lessons of type "signoff" (backend/apps/learning/floor_checks.py).
 * The lesson's key points are the checklist. Staff watch the learner on the floor, tick
 * every item and sign it off; that sign-off is the only thing that completes the lesson.
 */

export interface FloorCheckItem {
  title: string;
  body: string;
}

/** Stored on the learner's lesson progress (`runtime.signoff`) once signed. */
export interface FloorCheckSignoff {
  at: string;
  byName: string;
  note: string;
  checked?: string[];
}

export interface FloorCheckRow {
  lessonId: string;
  lessonTitle: string;
  courseId: string;
  courseTitle: string;
  memberId: string;
  memberName: string;
  checklist: FloorCheckItem[];
  signoff: FloorCheckSignoff | null;
}

export type FloorCheckStatus = 'pending' | 'done' | 'all';

export interface FloorCheckSignOffInput {
  memberId: string;
  /** One `true` per checklist item, in order: every item must be seen. */
  checks: boolean[];
  note?: string;
}

@Injectable({ providedIn: 'root' })
export class FloorCheckApi {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  private url(path: string): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(this.base, `/api/floor-checks${path}`);
  }

  list(status: FloorCheckStatus = 'pending'): Promise<FloorCheckRow[]> {
    const params = new HttpParams().set('status', status);
    return firstValueFrom(this.http.get<FloorCheckRow[]>(this.url(''), { params }));
  }

  signOff(
    lessonId: string,
    input: FloorCheckSignOffInput,
  ): Promise<{ signoff: FloorCheckSignoff; progressPct: number; completed: boolean }> {
    return firstValueFrom(
      this.http.post<{ signoff: FloorCheckSignoff; progressPct: number; completed: boolean }>(
        this.url(`/${lessonId}`),
        input,
      ),
    );
  }
}
