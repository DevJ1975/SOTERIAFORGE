import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';
import { firstValueFrom } from 'rxjs';

/* Superadmin invites and the demo reset (backend/apps/tenants/invite_views.py). */

export type InviteRole = 'tenant_admin' | 'instructor' | 'learner' | 'demo_tester';

export interface InviteRow {
  id: string;
  email: string;
  displayName: string;
  role: string;
  status: 'invited' | 'active' | 'deactivated';
  demoTester: boolean;
  accessExpiresAt: string | null;
  signInUrl: string;
  invitedAt: string;
  /** "en", "es", or "" for the organization's default. */
  emailLanguage?: string;
  /** The newest invite email to them: did it go out? Null: none sent yet. */
  inviteEmail?: InviteEmail | null;
}

/** One email's fate, from the mail queue (backend/apps/mailer). */
export interface InviteEmail {
  status: 'queued' | 'sent' | 'failed' | 'suppressed' | 'bounced';
  at: string;
  error: string;
}

export interface InviteList {
  tenantId: string;
  isDemo: boolean;
  roles: InviteRole[];
  /** False while no mail host is set up: share the link instead. */
  emailDelivers: boolean;
  lastResetAt: string | null;
  invites: InviteRow[];
}

export interface InviteInput {
  email: string;
  displayName?: string;
  role: InviteRole;
  sendEmail: boolean;
  /** Demo testers only. */
  accessDays?: number;
  /** Language of their emails: '' = the organization's default. */
  emailLanguage?: '' | 'en' | 'es';
}

export type EmailOutcome = 'sent' | 'queued' | 'not_configured' | 'skipped' | 'no_email';

export interface InviteLink {
  member: InviteRow;
  inviteLink: string;
  signInUrl: string;
  email: EmailOutcome;
}

export interface DemoResetResult {
  resetAt: string;
  people: number;
  passwordsRestored: number;
  peopleRemoved: number;
  peopleDeactivated: number;
  hiddenCourses: number;
  enrollmentsWithHistory: number;
  cleared: number;
}

@Injectable({ providedIn: 'root' })
export class InvitesService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  private url(path: string): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(this.base, `/api/${path}`);
  }

  list(tenantId: string): Promise<InviteList> {
    return firstValueFrom(this.http.get<InviteList>(this.url(`tenants/${tenantId}/invites`)));
  }

  invite(tenantId: string, input: InviteInput): Promise<InviteLink> {
    return firstValueFrom(
      this.http.post<InviteLink>(this.url(`tenants/${tenantId}/invites`), input),
    );
  }

  /** A fresh link (the old one stops working); `sendEmail` also emails it ("Resend email"). */
  newLink(tenantId: string, memberId: string, sendEmail = false): Promise<InviteLink> {
    return firstValueFrom(
      this.http.post<InviteLink>(this.url(`tenants/${tenantId}/invites/${memberId}/link`), {
        sendEmail,
      }),
    );
  }

  /** Take back an unaccepted invite, or end a demo tester's access. */
  remove(tenantId: string, memberId: string): Promise<void> {
    return firstValueFrom(
      this.http.delete<void>(this.url(`tenants/${tenantId}/invites/${memberId}`)),
    );
  }

  resetDemo(tenantId: string, confirm: string, keepTesters: boolean): Promise<DemoResetResult> {
    return firstValueFrom(
      this.http.post<DemoResetResult>(this.url(`tenants/${tenantId}/demo-reset`), {
        confirm,
        keepTesters,
      }),
    );
  }
}
