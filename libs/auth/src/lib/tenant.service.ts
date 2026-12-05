import { DOCUMENT } from '@angular/common';
import { Injectable, computed, inject, signal } from '@angular/core';
import { type TenantResolution, resolveTenantFromHost } from '@assurance/shared';
import { ASSURANCE_ENV } from './assurance-environment';
import { DEVICE_TENANT_KEY } from './native-session';

/**
 * Resolves the active tenant and exposes it as a signal.
 *
 * - Web: from the request host (subdomain strategy). Runs identically in the
 *   browser and in SSR (the DOCUMENT's location is populated from the request URL).
 * - iPhone / iPad app (`env.native`): there is no subdomain, so the tenant is the one
 *   the device was signed in to, kept in device storage (`setDeviceTenant`).
 */
@Injectable({ providedIn: 'root' })
export class TenantService {
  private readonly env = inject(ASSURANCE_ENV);
  private readonly doc = inject(DOCUMENT);

  private readonly _resolution = signal<TenantResolution>(this.resolve());

  readonly resolution = this._resolution.asReadonly();
  readonly tenantId = computed(() => this._resolution().tenantId);
  readonly isB2c = computed(() => this._resolution().isB2c);

  /** Re-resolve (useful after client-side navigation across hosts in dev). */
  refresh(): void {
    this._resolution.set(this.resolve());
  }

  /**
   * App only: remember the tenant this device signed in to (null forgets it). The
   * tenant id is not a secret; the API still decides membership from the token.
   */
  setDeviceTenant(tenantId: string | null): void {
    if (!this.env.native) return;
    const storage = this.storage();
    try {
      if (tenantId) storage?.setItem(DEVICE_TENANT_KEY, tenantId);
      else storage?.removeItem(DEVICE_TENANT_KEY);
    } catch {
      // Storage unavailable: the tenant still applies for this session.
    }
    this._resolution.set(this.deviceResolution(tenantId));
  }

  private resolve(): TenantResolution {
    if (this.env.native) {
      let stored: string | null = null;
      try {
        stored = this.storage()?.getItem(DEVICE_TENANT_KEY) ?? null;
      } catch {
        stored = null;
      }
      return this.deviceResolution(stored);
    }
    const host = this.doc.location?.host ?? null;
    return resolveTenantFromHost(host, {
      rootDomain: this.env.rootDomain,
      customDomains: this.env.customDomains,
    });
  }

  private deviceResolution(tenantId: string | null): TenantResolution {
    return tenantId
      ? { tenantId, isB2c: false, via: 'device' }
      : { tenantId: null, isB2c: false, via: 'none' };
  }

  private storage(): Storage | null {
    return this.doc.defaultView?.localStorage ?? null;
  }
}
