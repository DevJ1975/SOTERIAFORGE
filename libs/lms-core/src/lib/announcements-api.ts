import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';
import { firstValueFrom } from 'rxjs';

/** Who in a company an announcement is for (backend/apps/notify/models.py). */
export type AnnouncementAudience = 'everyone' | 'learners' | 'staff';

/** One announcement, as backend/apps/notify/announcements.py `json()` returns it. */
export interface Announcement {
  id: string;
  title: string;
  body: string;
  link: string;
  /** True when Soteria Forge sent it, not the company's own admins. */
  fromForge: boolean;
  audience: AnnouncementAudience;
  createdAt: string;
  // Only in an admin's manage list:
  sentPush?: boolean;
  pushedTo?: number;
  removed?: boolean;
}

export interface AnnouncementInput {
  title: string;
  body: string;
  link: string;
  audience: AnnouncementAudience;
  /** Also send it as a notification to people who have the app. */
  push: boolean;
}

/** One send from the console: the same message to many companies. */
export interface PlatformSend extends Announcement {
  batch: string;
  companies: number;
  pushedTo: number;
}

export interface PlatformResult {
  batch: string;
  companies: number;
  pushedTo: number;
}

/**
 * Announcements: company admins message their own people (admin app), and Soteria
 * Forge staff message every company at once (console). Both land in the app's
 * Messages and, when `push` is on, as a notification on phones and iPads.
 */
@Injectable({ providedIn: 'root' })
export class AnnouncementsApi {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  private url(path: string): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(this.base, `/api/${path}`);
  }

  /** Every announcement this company has sent, removed ones included (admins). */
  async manage(): Promise<Announcement[]> {
    const res = await firstValueFrom(
      this.http.get<{ announcements: Announcement[] }>(this.url('announcements'), {
        params: { manage: '1' },
      }),
    );
    return res.announcements;
  }

  send(input: AnnouncementInput): Promise<Announcement> {
    return firstValueFrom(this.http.post<Announcement>(this.url('announcements'), input));
  }

  remove(id: string): Promise<void> {
    return firstValueFrom(this.http.delete<void>(this.url(`announcements/${id}`)));
  }

  // --- Console (Soteria Forge staff) ----------------------------------------

  async platformSends(): Promise<PlatformSend[]> {
    const res = await firstValueFrom(
      this.http.get<{ sends: PlatformSend[] }>(this.url('platform/announcements')),
    );
    return res.sends;
  }

  /** `tenants` empty means every active company. */
  sendToCompanies(input: AnnouncementInput & { tenants: string[] }): Promise<PlatformResult> {
    return firstValueFrom(
      this.http.post<PlatformResult>(this.url('platform/announcements'), input),
    );
  }
}
