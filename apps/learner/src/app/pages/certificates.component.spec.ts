import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ASSURANCE_ENV, type AssuranceEnvironment } from '@assurance/auth';
import { CertificatesComponent } from './certificates.component';

const testEnv: AssuranceEnvironment = {
  production: false,
  rootDomain: 'localhost',
  apiBaseUrl: 'http://api.test',
};

const ROW = {
  code: '7KQ2-M9XA-4FRT',
  enrollmentId: 'e1',
  course: 'General Industry: Manufacturing',
  completedOn: '2026-12-11',
  expiresOn: '2029-12-11',
  status: 'current',
  badgeState: 'current',
  certificateUrl: '/api/reports/certificates/e1',
  cardUrl: '/api/reports/cards/e1',
  badgeUrl: '/api/public/certificates/7KQ27M9XA4FRT/badge.svg',
  verifyUrl: 'https://soteriaforge.online/verify/7KQ2-M9XA-4FRT',
  linkedinUrl: 'https://www.linkedin.com/profile/add?startTask=CERTIFICATION_NAME',
};

describe('CertificatesComponent', () => {
  let http: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [CertificatesComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: ASSURANCE_ENV, useValue: testEnv },
      ],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  async function render(rows: unknown[]) {
    const fixture = TestBed.createComponent(CertificatesComponent);
    fixture.detectChanges();
    http.expectOne('http://api.test/api/reports/my-certificates').flush(rows);
    await fixture.whenStable();
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  it('shows the certificate with its badge, card and LinkedIn button', async () => {
    const el = await render([ROW]);
    expect(el.textContent).toContain('General Industry: Manufacturing');
    expect(el.textContent).toContain('7KQ2-M9XA-4FRT');
    expect(el.textContent).toContain('Wallet card (PDF)');
    const badge = el.querySelector('img.cert__badge') as HTMLImageElement;
    expect(badge.getAttribute('src')).toBe(`http://api.test${ROW.badgeUrl}`);
    const linkedin = el.querySelector('.cert__btn--linkedin') as HTMLAnchorElement;
    expect(linkedin.href).toBe(ROW.linkedinUrl);
    expect(linkedin.rel).toContain('noopener');
  });

  it('hides LinkedIn when the tenant turned it off or the certificate expired', async () => {
    const el = await render([
      { ...ROW, linkedinUrl: '' },
      { ...ROW, code: 'X', status: 'expired', badgeState: 'expired' },
    ]);
    expect(el.querySelector('.cert__btn--linkedin')).toBeNull();
    expect(el.textContent).toContain('Expired');
  });

  it('says so when there are none yet', async () => {
    const el = await render([]);
    expect(el.textContent).toContain('No certificates yet');
  });
});
