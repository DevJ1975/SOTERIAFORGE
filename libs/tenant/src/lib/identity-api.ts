import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';
import { firstValueFrom } from 'rxjs';

/*
 * Company sign-in and HR feeds (backend/apps/identity): single sign-on providers,
 * SCIM tokens for Entra ID / Okta, and the employee CSV import.
 */

export type ProviderKind = 'oidc' | 'saml';
export type ProviderPreset = 'microsoft' | 'google' | 'okta' | 'other';

export interface DirectorySettings {
  ssoRequired: boolean;
  defaultRole: 'learner' | 'instructor';
  scimSendInvites: boolean;
  /** Read only: what to paste into the identity provider. */
  oidcRedirectUri?: string;
  samlAcsUrl?: string;
  scimBaseUrl?: string;
}

export interface IdentityProvider {
  id?: string;
  name: string;
  kind: ProviderKind;
  preset: ProviderPreset;
  enabled: boolean;
  issuer: string;
  clientId: string;
  /** Write only; blank keeps the stored secret. */
  clientSecret?: string;
  hasClientSecret?: boolean;
  idpEntityId: string;
  idpSsoUrl: string;
  idpCertificate: string;
  emailDomains: string[];
  autoCreate: boolean;
  samlEntityId?: string;
  samlMetadataUrl?: string;
  linkedMembers?: number;
}

export interface ScimToken {
  id: string;
  label: string;
  prefix: string;
  createdAt: string;
  lastUsedAt: string | null;
  /** Only in the answer that creates it. */
  token?: string;
}

export interface ImportRow {
  row: number;
  action: 'created' | 'updated' | 'unchanged' | 'deactivated' | 'error';
  name: string;
  email: string;
  username: string;
  errors: string[];
  warnings: string[];
  pin: string;
}

export interface ImportResult {
  dryRun: boolean;
  created: number;
  updated: number;
  unchanged: number;
  deactivated: number;
  errors: number;
  unknownColumns: string[];
  rows: ImportRow[];
}

export interface ImportOptions {
  dryRun: boolean;
  sendInvites: boolean;
  deactivateMissing: boolean;
}

@Injectable({ providedIn: 'root' })
export class IdentityService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  private url(path: string): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(this.base, `/api/identity/${path}`);
  }

  settings(): Promise<DirectorySettings> {
    return firstValueFrom(this.http.get<DirectorySettings>(this.url('settings')));
  }

  saveSettings(settings: DirectorySettings): Promise<DirectorySettings> {
    return firstValueFrom(this.http.put<DirectorySettings>(this.url('settings'), settings));
  }

  providers(): Promise<IdentityProvider[]> {
    return firstValueFrom(this.http.get<IdentityProvider[]>(this.url('providers')));
  }

  saveProvider(provider: IdentityProvider): Promise<IdentityProvider> {
    return firstValueFrom(
      provider.id
        ? this.http.put<IdentityProvider>(this.url(`providers/${provider.id}`), provider)
        : this.http.post<IdentityProvider>(this.url('providers'), provider),
    );
  }

  deleteProvider(id: string): Promise<unknown> {
    return firstValueFrom(this.http.delete(this.url(`providers/${id}`)));
  }

  scimTokens(): Promise<ScimToken[]> {
    return firstValueFrom(this.http.get<ScimToken[]>(this.url('scim-tokens')));
  }

  createScimToken(label: string): Promise<ScimToken> {
    return firstValueFrom(this.http.post<ScimToken>(this.url('scim-tokens'), { label }));
  }

  revokeScimToken(id: string): Promise<unknown> {
    return firstValueFrom(this.http.delete(this.url(`scim-tokens/${id}`)));
  }

  importCsv(file: File, options: ImportOptions): Promise<ImportResult> {
    const form = new FormData();
    form.append('file', file);
    form.append('dryRun', String(options.dryRun));
    form.append('sendInvites', String(options.sendInvites));
    form.append('deactivateMissing', String(options.deactivateMissing));
    return firstValueFrom(this.http.post<ImportResult>(this.url('import'), form));
  }

  template(): Promise<Blob> {
    return firstValueFrom(this.http.get(this.url('import/template'), { responseType: 'blob' }));
  }
}
