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
}

export type EmailOutcome = 'sent' | 'queued' | 'not_configured' | 'skipped';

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

  newLink(tenantId: string, memberId: string): Promise<InviteLink> {
    return firstValueFrom(
      this.http.post<InviteLink>(this.url(`tenants/${tenantId}/invites/${memberId}/link`), {}),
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
