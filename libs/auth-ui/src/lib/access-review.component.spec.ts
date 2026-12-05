import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ASSURANCE_ENV } from '@assurance/auth';
import { axe, toHaveNoViolations } from 'jest-axe';
import { AccessReviewComponent, type AccessReviewRow } from './access-review.component';

expect.extend(toHaveNoViolations);

const row = (over: Partial<AccessReviewRow>): AccessReviewRow => ({
  id: 'm1',
  tenant: 'acme',
  email: 'boss@example.com',
  username: '',
  name: 'Boss',
  role: 'tenant_admin',
  status: 'active',
  mfa: true,
  lastSignIn: new Date().toISOString(),
  created: '2026-01-01T00:00:00Z',
  ...over,
});

describe('AccessReviewComponent', () => {
  let fixture: ComponentFixture<AccessReviewComponent>;
  let http: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [AccessReviewComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: ASSURANCE_ENV, useValue: { apiBaseUrl: 'https://api.test' } },
      ],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(AccessReviewComponent);
  });

  afterEach(() => http.verify());

  it('flags accounts without two-step or recent sign-ins, and signs off', async () => {
    fixture.detectChanges();
    http.expectOne('https://api.test/api/access-review').flush({
      members: [row({}), row({ id: 'm2', email: 'ivy@example.com', mfa: false, lastSignIn: null })],
      lastReview: null,
    });
    await fixture.whenStable();
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelectorAll('tbody tr').length).toBe(2);
    expect(el.querySelectorAll('.review__flag').length).toBe(2);
    expect(el.textContent).toContain('No review has been signed off yet.');
    expect(await axe(el)).toHaveNoViolations();

    const cmp = fixture.componentInstance as unknown as {
      notes: string;
      signOff: () => Promise<void>;
    };
    cmp.notes = 'no changes';
    const done = cmp.signOff();
    const req = http.expectOne('https://api.test/api/access-review/sign-off');
    expect(req.request.body).toEqual({ notes: 'no changes' });
    req.flush({
      members: [row({})],
      lastReview: { at: '2026-12-05T00:00:00Z', by: 'Boss', notes: 'no changes', members: 1 },
    });
    await done;
    fixture.detectChanges();
    expect(el.textContent).toContain('Last signed off');
  });
});
