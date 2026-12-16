import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';
import { firstValueFrom } from 'rxjs';

/*
 * Announcements (backend/apps/notify): news pushed to the iPhone and iPad app and kept
 * under its Updates screen. An organization's admins send to their own members
 * (`notify/announcements`); Soteria Forge superadmins send to everyone
 * (`notify/platform-announcements`).
 */

export interface ApiAnnouncementInput {
  title: string;
  body: string;
  /** Optional https:// page for "Learn more". */
  url?: string;
}

export interface ApiAnnouncement {
  id: string;
  title: string;
  body: string;
  url: string;
  createdAt: string;
  source: 'forge' | 'organization';
  sourceName: string;
}

/** As the sender sees it: who it was for and how many got a push. */
export interface ApiSentAnnouncement extends ApiAnnouncement {
  audience: number;
  pushed: number;
  sentBy: string;
}

@Injectable({ providedIn: 'root' })
export class AnnouncementsApi {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  private url(platform: boolean): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(
      this.base,
      platform ? '/api/notify/platform-announcements' : '/api/notify/announcements',
    );
  }

  /** What was sent: this organization's, or (platform) Soteria Forge's to everyone. */
  list(platform = false): Promise<ApiSentAnnouncement[]> {
    return firstValueFrom(this.http.get<ApiSentAnnouncement[]>(this.url(platform)));
  }

  send(input: ApiAnnouncementInput, platform = false): Promise<ApiSentAnnouncement> {
    return firstValueFrom(this.http.post<ApiSentAnnouncement>(this.url(platform), input));
  }
}
