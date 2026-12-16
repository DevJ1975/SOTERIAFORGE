import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';
import { firstValueFrom } from 'rxjs';

/*
 * Error log (backend/apps/errorlog): server errors and app crashes, kept per tenant.
 * Tenant admins read their own tenant's log in the admin app; the platform console
 * reads every tenant's. The apps report crashes with `provideForgeErrorLog` (libs/ui).
 */

export type ErrorSource = 'server' | 'app';

export interface ErrorEvent {
  id: string;
  occurredAt: string;
  source: ErrorSource;
  sourceLabel: string;
  app: string;
  statusCode: number | null;
  method: string;
  path: string;
  errorType: string;
  message: string;
  member: { id: string; name: string } | null;
  requestId: string;
  userAgent: string;
  release: string;
  tenantId: string | null;
  /** Platform console only. */
  tenantName?: string;
  tenantNumber?: string;
  /** Traceback or stack trace: platform console only. */
  detail?: string;
}

export interface ErrorLogPage {
  count: number;
  days: number;
  summary: { total: number; server: number; app: number; lastDay: number };
  results: ErrorEvent[];
  /** Platform console: tenants with entries in the period (for the filter). */
  tenants: { id: string; name: string; number: string }[] | null;
  canSeeDetail: boolean;
}

export interface ErrorLogQuery {
  days?: number;
  source?: ErrorSource | '';
  tenant?: string;
  q?: string;
  offset?: number;
}

/** Plain-words names for where an error happened. */
export const ERROR_APP_LABELS: Record<string, string> = {
  api: 'Forge server',
  learner: 'Learner portal',
  admin: 'Admin app',
  superadmin: 'Platform console',
  storefront: 'Public website',
  other: 'Other',
};

@Injectable({ providedIn: 'root' })
export class ErrorLogService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  private url(path: string): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(this.base, `/api/errors${path}`);
  }

  list(query: ErrorLogQuery = {}): Promise<ErrorLogPage> {
    let params = new HttpParams();
    for (const [key, value] of Object.entries(query)) {
      if (value !== undefined && value !== '') params = params.set(key, String(value));
    }
    return firstValueFrom(this.http.get<ErrorLogPage>(this.url(''), { params }));
  }

  get(id: string): Promise<ErrorEvent> {
    return firstValueFrom(this.http.get<ErrorEvent>(this.url(`/${encodeURIComponent(id)}`)));
  }
}
