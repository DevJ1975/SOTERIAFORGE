import { DOCUMENT } from '@angular/common';
import { Injectable, computed, inject, signal } from '@angular/core';
import {
  TRAINER_PORTAL_LABEL,
  type TenantResolution,
  resolveTenantFromHost,
} from '@assurance/shared';
import { ASSURANCE_ENV } from './assurance-environment';

/** Where the trainer portal remembers which company this device signs in to. */
export const TRAINER_COMPANY_KEY = 'forge.trainer.company';

/**
 * Resolves the active tenant from the request host (subdomain strategy) and exposes it
 * as a signal. Runs identically in the browser and in SSR (the DOCUMENT's location is
 * populated from the request URL).
 *
 * One exception: the Forge Engage trainer portal (trainer.<root>). It serves trainers
 * from every company on one address, so the host can't name the tenant. There the
 * trainer picks their company once (by its 6-digit Tenant ID) and this device
 * remembers it; everything downstream (sign-in, the X-Forge-Tenant header, the tenant
 * guard) then works exactly as it does on <company>.<root>.
 */
@Injectable({ providedIn: 'root' })
export class TenantService {
  private readonly env = inject(ASSURANCE_ENV);
  private readonly doc = inject(DOCUMENT);

  /** True on trainer.<root>, the trainer portal. */
  readonly isTrainerPortal = this.onTrainerHost();

  private readonly _resolution = signal<TenantResolution>(this.resolve());

  readonly resolution = this._resolution.asReadonly();
  readonly tenantId = computed(() => this._resolution().tenantId);
  readonly isB2c = computed(() => this._resolution().isB2c);

  /** Re-resolve (useful after client-side navigation across hosts in dev). */
  refresh(): void {
    this._resolution.set(this.resolve());
  }

  /**
   * Trainer portal only: remember (or, with null, forget) the company this device signs
   * in to. Ignored on every other host, where the address already names the company.
   */
  chooseCompany(tenantId: string | null): void {
    if (!this.isTrainerPortal) return;
    try {
      if (tenantId) this.storage()?.setItem(TRAINER_COMPANY_KEY, tenantId);
      else this.storage()?.removeItem(TRAINER_COMPANY_KEY);
    } catch {
      // Storage blocked (private mode): the choice lasts for this page only.
    }
    this._resolution.set(
      tenantId
        ? { tenantId, isB2c: false, via: 'trainer-portal' }
        : { tenantId: null, isB2c: false, via: 'none' },
    );
  }

  private resolve(): TenantResolution {
    if (this.isTrainerPortal) {
      const saved = this.savedCompany();
      return saved
        ? { tenantId: saved, isB2c: false, via: 'trainer-portal' }
        : { tenantId: null, isB2c: false, via: 'none' };
    }
    const host = this.doc.location?.host ?? null;
    return resolveTenantFromHost(host, {
      rootDomain: this.env.rootDomain,
      customDomains: this.env.customDomains,
    });
  }

  private onTrainerHost(): boolean {
    const host = (this.doc.location?.hostname ?? '').toLowerCase();
    return host === `${TRAINER_PORTAL_LABEL}.${this.env.rootDomain.toLowerCase()}`;
  }

  private savedCompany(): string | null {
    try {
      const saved = this.storage()?.getItem(TRAINER_COMPANY_KEY) ?? '';
      // Same shape as a tenant id (`[a-z0-9-]+`); anything else is ignored, not sent.
      return /^[a-z0-9-]{1,63}$/.test(saved) ? saved : null;
    } catch {
      return null;
    }
  }

  private storage(): Storage | null {
    return this.doc.defaultView?.localStorage ?? null;
  }
}
