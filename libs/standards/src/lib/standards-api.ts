import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';
import { firstValueFrom, timeout } from 'rxjs';
import type { ApiCompletion } from '@assurance/lms-core';

export interface StandardsPackage {
  id: string;
  title: string;
  status: 'pending' | 'processing' | 'ready' | 'failed' | 'archived';
  sha256: string;
  scorm_version: '' | '1.2' | '2004';
  error: string;
  created_at: string;
}

export type StandardsCompletion = ApiCompletion;

export interface StandardsLaunch {
  id: string;
  url: string;
  origin: string;
  expiresAt: string;
}

/** cmi5 launch parameters for a `cmi5` or `unity` lesson (docs/unity-cmi5-contract.md). */
export interface AuLaunch {
  id: string;
  auUrl: string;
  endpoint: string;
  fetch: string;
  /** JSON-serialised xAPI Agent. */
  actor: string;
  registration: string;
  activityId: string;
  expiresAt: string;
}

/** What the launched content has reported so far. */
/** Something the content reported during the run, other than the cmi5 lifecycle. */
export interface AuEvent {
  /** The verb's last path segment, e.g. `violated`. */
  verb: string;
  display: string;
  /** The statement's `result.extensions`: the content's own details. */
  extensions: Record<string, unknown>;
}

/** The server's replay of a simulator run (forge-sim); `null` when the lesson has no scenario. */
export interface AuVerdict {
  score: number;
  passed: boolean;
  critical: string | null;
  struckOut: boolean | null;
  tooFast: boolean | null;
  missedRequired: string[] | null;
  faultId: string | null;
  strikes: number | null;
  deductionPoints: number | null;
}

export interface AuSession {
  id: string;
  active: boolean;
  initialized: boolean;
  completed: boolean;
  success: boolean | null;
  terminated: boolean;
  score: number | null;
  completion: StandardsCompletion | null;
  events: AuEvent[];
  verdict: AuVerdict | null;
  /** What the Forge Arcade made of a judged run; null for lessons that aren't games. */
  arcade?: AuArcadeResult | null;
}

/** `apps/arcade/scoring.py`: a ranked run, or why it was practice. */
export interface AuArcadeResult {
  ranked: boolean;
  reason?: string;
  season?: string;
  attempt?: number;
  attemptsLeft?: number;
  improved?: boolean;
  score?: number;
  clean?: boolean;
  points?: number;
  cleanBonus?: number;
  /** Badges this run earned (arcade badges, or any other rule it reached). */
  badges?: { id: string; key: string; name: string; icon: string; kind: string }[];
}

export interface StandardsCommit {
  sequence: number;
  cmi: Record<string, unknown>;
}

export interface StandardsDelivery {
  id: string;
  attempts: number;
  next_attempt_at: string;
  delivered_at: string | null;
  last_error: string;
}

export interface StandardsConfiguration {
  enabled: boolean;
  storageConfigured: boolean;
  contentOriginConfigured: boolean;
  xapiRecordingEnabled: boolean;
  lrsConfigured: boolean;
}

/** Delivery of this tenant's queued xAPI statements (backend `lrs_views._delivery`). */
export interface LrsDelivery {
  pending: number;
  failing: number;
  delivered: number;
  lastDeliveredAt: string | null;
  oldestPendingAt: string | null;
  lastError: string;
}

/** The tenant's own LRS. The secret is write-only: only `hasSecret` comes back. */
export interface LrsSettings {
  connected: boolean;
  endpoint: string;
  key: string;
  hasSecret: boolean;
  enabled: boolean;
  identifyBy: LrsIdentifyBy;
  lastCheck: { ok: boolean | null; message: string; checkedAt: string | null };
  delivery: LrsDelivery;
  /** What Forge sends while connected, in plain words. */
  events: string[];
}

/** `account`: the Forge account id only. `email`: the work email, so the LMS can match people. */
export type LrsIdentifyBy = 'account' | 'email';

export interface LrsInput {
  endpoint: string;
  key: string;
  /** Blank keeps the stored secret while the address stays the same. */
  secret: string;
  enabled: boolean;
  identifyBy: LrsIdentifyBy;
}

export type DispatchFormat = 'scorm12' | 'cmi5';

/** A course exported as a thin package another LMS imports (backend `Dispatch`). */
export interface StandardsDispatch {
  id: string;
  courseId: string;
  courseTitle: string;
  format: DispatchFormat;
  /** Origins the LMS serves the package from; the learner app reports only to these. */
  lmsOrigins: string[];
  revoked: boolean;
  createdAt: string;
  launchUrl: string;
}

export interface NewDispatchInput {
  courseId: string;
  format: DispatchFormat;
  lmsOrigins: string[];
}

/** The signed-in learner's standing in a dispatched course. */
export interface DispatchSession {
  dispatchId: string;
  courseId: string;
  courseTitle: string;
  format: DispatchFormat;
  lmsOrigins: string[];
  enrolled: boolean;
  progressPct: number;
  completed: boolean;
  completedAt: string | null;
  scorePct: number | null;
}

export interface DispatchPackageFile {
  blob: Blob;
  filename: string;
}

/** The filename in a `Content-Disposition: attachment` header, if it has a safe one. */
export function attachmentFilename(header: string | null): string | null {
  if (!header) return null;
  const star = /filename\*=(?:UTF-8'')?([^;]+)/i.exec(header);
  const plain = /filename="?([^";]+)"?/i.exec(header);
  let name = plain?.[1] ?? null;
  if (star) {
    try {
      name = decodeURIComponent(star[1].trim().replace(/^"|"$/g, ''));
    } catch {
      // keep the plain filename
    }
  }
  name = name?.trim().replace(/[\\/]/g, '_') ?? null;
  return name || null;
}

@Injectable({ providedIn: 'root' })
export class StandardsApi {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  private url(path: string): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(this.base, `/api/standards/${path}`);
  }

  packages(): Promise<StandardsPackage[]> {
    return firstValueFrom(this.http.get<StandardsPackage[]>(this.url('packages')));
  }

  upload(title: string, file: File): Promise<StandardsPackage> {
    const body = new FormData();
    body.append('title', title);
    body.append('file', file);
    return firstValueFrom(
      this.http.post<StandardsPackage>(this.url('packages'), body).pipe(timeout(120_000)),
    );
  }

  attach(packageId: string, moduleId: string, title: string): Promise<{ lessonId: string }> {
    return firstValueFrom(
      this.http.post<{ lessonId: string }>(this.url(`packages/${packageId}/attach`), {
        moduleId,
        title,
      }),
    );
  }

  archive(packageId: string): Promise<void> {
    return firstValueFrom(this.http.delete<void>(this.url(`packages/${packageId}`)));
  }

  launch(lessonId: string): Promise<StandardsLaunch> {
    return firstValueFrom(
      this.http
        .post<StandardsLaunch>(this.url(`lessons/${lessonId}/launch`), {})
        .pipe(timeout(30_000)),
    );
  }

  commit(
    launchId: string,
    body: StandardsCommit,
  ): Promise<{ sequence: number; completion: StandardsCompletion | null }> {
    return firstValueFrom(
      this.http
        .post<{
          sequence: number;
          completion: StandardsCompletion | null;
        }>(this.url(`launches/${launchId}/commit`), body)
        .pipe(timeout(30_000)),
    );
  }

  /** `challenge: 'daily'` plays today's arcade challenge: the same seeded run for everyone. */
  cmi5Launch(lessonId: string, challenge?: 'daily'): Promise<AuLaunch> {
    return firstValueFrom(
      this.http
        .post<AuLaunch>(this.url(`lessons/${lessonId}/cmi5/launch`), challenge ? { challenge } : {})
        .pipe(timeout(30_000)),
    );
  }

  cmi5Session(sessionId: string): Promise<AuSession> {
    return firstValueFrom(
      this.http.get<AuSession>(this.url(`cmi5/sessions/${sessionId}`)).pipe(timeout(15_000)),
    );
  }

  deliveries(): Promise<StandardsDelivery[]> {
    return firstValueFrom(this.http.get<StandardsDelivery[]>(this.url('deliveries')));
  }

  configuration(): Promise<StandardsConfiguration> {
    return firstValueFrom(this.http.get<StandardsConfiguration>(this.url('configuration')));
  }

  // --- The tenant's own LRS (tenant admins) ---------------------------------

  lrs(): Promise<LrsSettings> {
    return firstValueFrom(this.http.get<LrsSettings>(this.url('lrs')));
  }

  /** Saves and, while enabled, tests the connection (up to ~25 s against a slow LRS). */
  saveLrs(input: LrsInput): Promise<LrsSettings> {
    return firstValueFrom(this.http.put<LrsSettings>(this.url('lrs'), input).pipe(timeout(45_000)));
  }

  checkLrs(): Promise<LrsSettings> {
    return firstValueFrom(
      this.http.post<LrsSettings>(this.url('lrs/check'), {}).pipe(timeout(45_000)),
    );
  }

  retryLrs(): Promise<LrsSettings> {
    return firstValueFrom(this.http.post<LrsSettings>(this.url('lrs/retry'), {}));
  }

  disconnectLrs(): Promise<void> {
    return firstValueFrom(this.http.delete<void>(this.url('lrs')));
  }

  // --- LMS export packages ("dispatches") ---------------------------------

  dispatches(): Promise<StandardsDispatch[]> {
    return firstValueFrom(this.http.get<StandardsDispatch[]>(this.url('dispatches')));
  }

  createDispatch(input: NewDispatchInput): Promise<StandardsDispatch> {
    return firstValueFrom(this.http.post<StandardsDispatch>(this.url('dispatches'), input));
  }

  updateDispatch(
    dispatchId: string,
    changes: { lmsOrigins?: string[]; revoked?: boolean },
  ): Promise<StandardsDispatch> {
    return firstValueFrom(
      this.http.patch<StandardsDispatch>(this.url(`dispatches/${dispatchId}`), changes),
    );
  }

  async dispatchPackage(dispatch: {
    id: string;
    format: DispatchFormat;
  }): Promise<DispatchPackageFile> {
    const response = await firstValueFrom(
      this.http
        .get(this.url(`dispatches/${dispatch.id}/package`), {
          observe: 'response',
          responseType: 'blob',
        })
        .pipe(timeout(60_000)),
    );
    return {
      blob: response.body ?? new Blob([], { type: 'application/zip' }),
      filename:
        attachmentFilename(response.headers.get('Content-Disposition')) ??
        `forge-${dispatch.format}.zip`,
    };
  }

  dispatchSession(dispatchId: string): Promise<DispatchSession> {
    return firstValueFrom(
      this.http
        .get<DispatchSession>(this.url(`dispatches/${dispatchId}/session`))
        .pipe(timeout(15_000)),
    );
  }
}
