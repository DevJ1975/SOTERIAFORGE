import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';
import { firstValueFrom } from 'rxjs';

/** The member's profile picture after a change (backend/apps/accounts/views.py). */
export interface ApiAvatar {
  /** "" (initials), "preset:<slug>" or "photo". */
  avatar: string;
  avatarUrl: string | null;
}

/** Your own profile picture: a preset avatar or an uploaded photo. */
@Injectable({ providedIn: 'root' })
export class ProfileApi {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  private url(path: string): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(this.base, `/api/${path}`);
  }

  choosePreset(slug: string): Promise<ApiAvatar> {
    return firstValueFrom(this.http.put<ApiAvatar>(this.url('me/avatar'), { preset: slug }));
  }

  /** Upload a photo already shrunk with `shrinkAvatar`. */
  uploadPhoto(blob: Blob, fileName: string): Promise<ApiAvatar> {
    const body = new FormData();
    body.append('file', blob, fileName);
    return firstValueFrom(this.http.post<ApiAvatar>(this.url('me/avatar/photo'), body));
  }

  /** Back to initials. */
  clear(): Promise<ApiAvatar> {
    return firstValueFrom(this.http.delete<ApiAvatar>(this.url('me/avatar')));
  }
}
