import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';
import { firstValueFrom } from 'rxjs';

/*
 * Academy programs (backend/apps/programs): the public classes, cohorts and webinars
 * sold through the academy tenant. Only academy members can call these; an employer
 * tenant's learners get 403.
 */

/** The academy tenant id (backend PUBLIC_TENANT_ID). */
export const ACADEMY_TENANT_ID = 'academy';

export interface ProgramOfferingSummary {
  id: string;
  name: string;
  startsOn: string;
  endsOn: string | null;
  timezone: string;
  program: { id: string; slug: string; title: string; kind: string; hours: number | null };
}

/** A company offering the learner a seat in a class; they accept or decline it. */
export interface SeatInviteSummary {
  id: string;
  companyName: string;
  offering: ProgramOfferingSummary;
}

export interface MyPrograms {
  classes: (ProgramOfferingSummary & { crew: string })[];
  coordinating: unknown[];
  invites: SeatInviteSummary[];
}

@Injectable({ providedIn: 'root' })
export class ProgramsApi {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  private url(path: string): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(this.base, `/api/programs/${path}`);
  }

  mine(): Promise<MyPrograms> {
    return firstValueFrom(this.http.get<MyPrograms>(this.url('mine')));
  }

  /** Accept (take the seat and get enrolled) or decline a company's seat invite. */
  answerInvite(inviteId: string, accept: boolean): Promise<unknown> {
    return firstValueFrom(this.http.post(this.url(`invites/${inviteId}`), { accept }));
  }
}
