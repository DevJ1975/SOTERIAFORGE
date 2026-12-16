import { DOCUMENT } from '@angular/common';
import { TestBed } from '@angular/core/testing';
import { ASSURANCE_ENV } from './assurance-environment';
import { TRAINER_COMPANY_KEY, TenantService } from './tenant.service';

/** A DOCUMENT stand-in on a given host, with its own localStorage. */
function docOn(hostname: string, store = new Map<string, string>()) {
  const localStorage = {
    getItem: (k: string) => store.get(k) ?? null,
    setItem: (k: string, v: string) => void store.set(k, v),
    removeItem: (k: string) => void store.delete(k),
  };
  return { location: { host: hostname, hostname }, defaultView: { localStorage } };
}

function serviceOn(hostname: string, store?: Map<string, string>): TenantService {
  TestBed.resetTestingModule();
  TestBed.configureTestingModule({
    providers: [
      { provide: DOCUMENT, useValue: docOn(hostname, store) },
      { provide: ASSURANCE_ENV, useValue: { rootDomain: 'soteriaforge.online' } },
    ],
  });
  return TestBed.inject(TenantService);
}

describe('TenantService', () => {
  it('reads the company from a company host, as before', () => {
    const tenant = serviceOn('granite.soteriaforge.online');
    expect(tenant.isTrainerPortal).toBe(false);
    expect(tenant.tenantId()).toBe('granite');
  });

  it('never treats the trainer portal as a company called "trainer"', () => {
    const tenant = serviceOn('trainer.soteriaforge.online');
    expect(tenant.isTrainerPortal).toBe(true);
    expect(tenant.tenantId()).toBeNull();
  });

  it('remembers the company a trainer picks on the portal', () => {
    const store = new Map<string, string>();
    serviceOn('trainer.soteriaforge.online', store).chooseCompany('granite');
    expect(store.get(TRAINER_COMPANY_KEY)).toBe('granite');
    // A fresh page load on the same device picks it up again.
    expect(serviceOn('trainer.soteriaforge.online', store).tenantId()).toBe('granite');
  });

  it('forgets the company when asked', () => {
    const store = new Map([[TRAINER_COMPANY_KEY, 'granite']]);
    const tenant = serviceOn('trainer.soteriaforge.online', store);
    tenant.chooseCompany(null);
    expect(tenant.tenantId()).toBeNull();
    expect(store.has(TRAINER_COMPANY_KEY)).toBe(false);
  });

  it('ignores a saved value that is not a tenant id', () => {
    const store = new Map([[TRAINER_COMPANY_KEY, 'Bad Value!']]);
    expect(serviceOn('trainer.soteriaforge.online', store).tenantId()).toBeNull();
  });

  it('ignores a company pick off the portal, where the address names the company', () => {
    const store = new Map<string, string>();
    const tenant = serviceOn('granite.soteriaforge.online', store);
    tenant.chooseCompany('acme');
    expect(tenant.tenantId()).toBe('granite');
    expect(store.size).toBe(0);
  });
});
