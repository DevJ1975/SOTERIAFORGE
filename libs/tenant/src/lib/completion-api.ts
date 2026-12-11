import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';
import { firstValueFrom } from 'rxjs';

/*
 * Course completion delivery (backend/apps/learning/delivery.py,
 * docs/completion-delivery.md): a learner's certificates, wallet cards and badges,
 * and the tenant admin's settings for who hears about completions.
 */

export type CertificateStatus = 'current' | 'expired' | 'revoked' | 'renewed';
export type BadgeState = 'current' | 'expiring' | 'expired' | 'revoked' | 'renewed';
export type HrMode = 'off' | 'each' | 'daily';

export interface MyCertificate {
  code: string;
  enrollmentId: string;
  course: string;
  completedOn: string;
  expiresOn: string | null;
  status: CertificateStatus;
  badgeState: BadgeState;
  /** API paths (need the sign-in token): fetch as blobs. */
  certificateUrl: string;
  cardUrl: string;
  /** Public API path: anyone with the code may load it. */
  badgeUrl: string;
  verifyUrl: string;
  /** LinkedIn's "Add to profile" form, filled in; "" when the tenant turned it off. */
  linkedinUrl: string;
}

export interface CompletionSettings {
  notifySupervisor: boolean;
  hrEmails: string;
  hrMode: HrMode;
  attachWalletCard: boolean;
  linkedinEnabled: boolean;
  linkedinOrganizationId: string;
  webhookUrl: string;
  webhookSecretSet: boolean;
  webhookPending: number;
  webhookFailed: number;
  webhookLastError: string;
  lrsConnected: boolean;
  signatureReady: boolean;
}

export type CompletionSettingsInput = Pick<
  CompletionSettings,
  | 'notifySupervisor'
  | 'hrEmails'
  | 'hrMode'
  | 'attachWalletCard'
  | 'linkedinEnabled'
  | 'linkedinOrganizationId'
  | 'webhookUrl'
> & {
  /** Blank keeps the saved secret; "-" clears it. */
  webhookSecret?: string;
};

export interface CompletionFile {
  blob: Blob;
  filename: string;
}

function fileName(header: string | null, fallback: string): string {
  const match = header ? /filename="([^"]+)"/.exec(header) : null;
  return match ? match[1] : fallback;
}

@Injectable({ providedIn: 'root' })
export class CompletionService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  /** An absolute URL for an API path the server handed back (e.g. "/api/reports/..."). */
  apiUrl(path: string): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(this.base, path);
  }

  mine(): Promise<MyCertificate[]> {
    return firstValueFrom(
      this.http.get<MyCertificate[]>(this.apiUrl('/api/reports/my-certificates')),
    );
  }

  /** A certificate or wallet card PDF (paths from `mine()`). */
  async file(path: string, fallback: string): Promise<CompletionFile> {
    const response = await firstValueFrom(
      this.http.get(this.apiUrl(path), { responseType: 'blob', observe: 'response' }),
    );
    return {
      blob: response.body ?? new Blob(),
      filename: fileName(response.headers.get('Content-Disposition'), fallback),
    };
  }

  settings(): Promise<CompletionSettings> {
    return firstValueFrom(
      this.http.get<CompletionSettings>(this.apiUrl('/api/reports/completion-settings')),
    );
  }

  saveSettings(body: CompletionSettingsInput): Promise<CompletionSettings> {
    return firstValueFrom(
      this.http.put<CompletionSettings>(this.apiUrl('/api/reports/completion-settings'), body),
    );
  }

  testWebhook(): Promise<{ ok: boolean; message: string }> {
    return firstValueFrom(
      this.http.post<{ ok: boolean; message: string }>(
        this.apiUrl('/api/reports/completion-settings/test'),
        null,
      ),
    );
  }
}
