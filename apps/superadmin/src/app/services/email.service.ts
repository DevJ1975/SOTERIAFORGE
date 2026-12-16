import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';
import { firstValueFrom } from 'rxjs';

/*
 * The console's "Email" page talks to backend/apps/mailer/views.py.
 *
 * Every email Forge sends (invites, password resets, sign-in codes, certificates,
 * reminders, support and Ideas notices) goes through one queue, so this one log
 * answers "did that email go out?" for any organization. Bodies are never sent to
 * the browser: they can hold sign-in links and codes.
 */

export type EmailStatus = 'queued' | 'sent' | 'failed' | 'suppressed' | 'bounced';

export interface EmailRow {
  id: string;
  createdAt: string;
  sentAt: string | null;
  tenantId: string | null;
  tenantName: string;
  kind: string;
  to: string;
  subject: string;
  status: EmailStatus;
  attempts: number;
  lastError: string;
  urgent: boolean;
}

export interface EmailSetup {
  transport: string;
  host: string;
  fromAddress: string;
  replyTo: string;
  /** False means emails are only written to the server log, never delivered. */
  delivers: boolean;
  perHour: number;
  perDay: number;
  /** Set when the mail provider said "slow down": sending resumes at this time. */
  pausedUntil: string | null;
  /** Addresses told about new support tickets (FORGE_SUPPORT_NOTIFY_EMAIL). */
  supportNotify: string[];
}

export interface EmailCounts {
  sentLastHour: number;
  sentToday: number;
  queued: number;
  failedThisWeek: number;
}

export interface Suppressed {
  email: string;
  reason: string;
  detail: string;
  created_at: string;
}

export interface EmailLog {
  setup: EmailSetup;
  counts: EmailCounts;
  kinds: string[];
  suppressed: Suppressed[];
  emails: EmailRow[];
}

export interface EmailFilters {
  status?: string;
  tenant?: string;
  kind?: string;
  q?: string;
}

@Injectable({ providedIn: 'root' })
export class EmailService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  private url(path: string): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(this.base, `/api/platform/email${path}`);
  }

  log(filters: EmailFilters = {}): Promise<EmailLog> {
    // Only send the filters that are set: an empty "status=" would match nothing.
    let params = new HttpParams();
    for (const [key, value] of Object.entries(filters)) {
      if (value) params = params.set(key, value);
    }
    return firstValueFrom(this.http.get<EmailLog>(this.url(''), { params }));
  }

  sendTest(to: string, language: 'en' | 'es'): Promise<EmailRow> {
    return firstValueFrom(this.http.post<EmailRow>(this.url('/test'), { to, language }));
  }

  retry(id: string): Promise<EmailRow> {
    return firstValueFrom(this.http.post<EmailRow>(this.url(`/${id}/retry`), {}));
  }

  unsuppress(email: string): Promise<void> {
    return firstValueFrom(this.http.post<void>(this.url('/unsuppress'), { email }));
  }
}
