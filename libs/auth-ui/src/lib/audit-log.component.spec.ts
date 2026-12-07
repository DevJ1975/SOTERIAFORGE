import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ASSURANCE_ENV } from '@assurance/auth';
import { axe, toHaveNoViolations } from 'jest-axe';
import { AuditLogComponent, type AuditRow } from './audit-log.component';

expect.extend(toHaveNoViolations);

const row = (id: number, action: string): AuditRow => ({
  id,
  at: '2026-12-05T01:00:00Z',
  action,
  tenant: 'acme',
  actor: 'm1',
  actorLabel: 'Boss',
  targetType: 'Member',
  targetId: 'm2',
  details: { role: 'instructor' },
  ip: '203.0.113.9',
  userAgent: 'Firefox',
  requestId: 'abc',
});

describe('AuditLogComponent', () => {
  let fixture: ComponentFixture<AuditLogComponent>;
  let http: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [AuditLogComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: ASSURANCE_ENV, useValue: { apiBaseUrl: 'https://api.test' } },
      ],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(AuditLogComponent);
  });

  afterEach(() => http.verify());

  it('loads, filters and pages the trail accessibly', async () => {
    fixture.detectChanges();
    http.expectOne('https://api.test/api/audit').flush({
      next: 'https://api.test/api/audit?cursor=x',
      previous: null,
      results: [row(1, 'member.role.set')],
    });
    await fixture.whenStable();
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelectorAll('tbody tr').length).toBe(1);
    expect(el.textContent).toContain('member.role.set');
    expect(await axe(el)).toHaveNoViolations();

    const cmp = fixture.componentInstance as unknown as {
      action: string;
      since: string;
      search: () => Promise<void>;
      more: () => Promise<void>;
    };
    const more = cmp.more();
    http
      .expectOne('https://api.test/api/audit?cursor=x')
      .flush({ next: null, previous: null, results: [row(2, 'auth.login')] });
    await more;
    fixture.detectChanges();
    expect(el.querySelectorAll('tbody tr').length).toBe(2);

    cmp.action = 'auth.';
    cmp.since = '2026-12-01';
    const searched = cmp.search();
    const req = http.expectOne((r) => r.url === 'https://api.test/api/audit');
    expect(req.request.params.get('action')).toBe('auth.');
    expect(req.request.params.get('since')).toBe('2026-12-01');
    req.flush({ next: null, previous: null, results: [] });
    await searched;
  });
});
