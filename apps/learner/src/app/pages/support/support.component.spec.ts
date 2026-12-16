import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { ASSURANCE_ENV, type AssuranceEnvironment } from '@assurance/auth';
import type { SupportTicket } from '@assurance/tenant';
import { SupportNewComponent } from './support-new.component';
import { SupportComponent } from './support.component';

const testEnv: AssuranceEnvironment = {
  production: false,
  rootDomain: 'localhost',
  apiBaseUrl: 'http://api.test',
};

const ticket = (over: Partial<SupportTicket> = {}): SupportTicket => ({
  id: 't1',
  number: '482917-000012',
  subject: 'Simulator stays on loading',
  category: 'lesson',
  categoryLabel: 'A lesson or the simulator',
  priority: 'normal',
  status: 'waiting',
  statusLabel: 'Waiting on you',
  createdAt: '2026-12-11T05:00:00Z',
  lastActivityAt: '2026-12-11T06:00:00Z',
  resolvedAt: null,
  unread: true,
  messageCount: 2,
  ...over,
});

describe('Learner support pages', () => {
  let http: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [SupportComponent, SupportNewComponent],
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: ASSURANCE_ENV, useValue: testEnv },
      ],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('lists my tickets with their tenant-prefixed number, status and a new-reply badge', async () => {
    const fixture = TestBed.createComponent(SupportComponent);
    fixture.detectChanges();
    http.expectOne('http://api.test/api/support/tickets').flush({ tickets: [ticket()] });
    await fixture.whenStable();
    fixture.detectChanges();
    const el: HTMLElement = fixture.nativeElement;
    expect(el.textContent).toContain('482917-000012');
    expect(el.textContent).toContain('Waiting on you');
    expect(el.textContent).toContain('New reply');
    expect(el.querySelector('a[href="/support/new"]')).not.toBeNull();
    expect(el.querySelector('a[href="/support/guide"]')).not.toBeNull();
  });

  it('shows an empty state when there are no tickets', async () => {
    const fixture = TestBed.createComponent(SupportComponent);
    fixture.detectChanges();
    http.expectOne('http://api.test/api/support/tickets').flush({ tickets: [] });
    await fixture.whenStable();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('No tickets yet');
  });

  it('opens a ticket and goes to it', async () => {
    const router = TestBed.inject(Router);
    const nav = jest.spyOn(router, 'navigate').mockResolvedValue(true);
    const fixture = TestBed.createComponent(SupportNewComponent);
    fixture.detectChanges();
    http.expectOne('http://api.test/api/support/options').flush({
      categories: [{ value: 'lesson', label: 'A lesson or the simulator' }],
      priorities: [],
      statuses: [],
      canAnswer: false,
    });
    await fixture.whenStable();
    const page = fixture.componentInstance as unknown as {
      draft: { subject: string; body: string; priority: string };
      send(): Promise<void>;
    };
    page.draft.subject = 'Simulator stays on loading';
    page.draft.body = 'It never starts.';
    page.draft.priority = 'high';
    const done = page.send();
    const req = http.expectOne('http://api.test/api/support/tickets');
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({
      subject: 'Simulator stays on loading',
      body: 'It never starts.',
      category: 'lesson',
      priority: 'high',
    });
    req.flush(ticket({ status: 'open', unread: false }));
    await done;
    expect(nav).toHaveBeenCalledWith(['/support', '482917-000012']);
  });

  it('fills in the subject and topic when opened from a lesson', async () => {
    const route = TestBed.inject(ActivatedRoute);
    Object.defineProperty(route, 'snapshot', {
      value: {
        queryParamMap: convertToParamMap({
          subject: 'Question about: SDS Sprint',
          category: 'lesson',
        }),
      },
    });
    const fixture = TestBed.createComponent(SupportNewComponent);
    fixture.detectChanges();
    http.expectOne('http://api.test/api/support/options').flush({
      categories: [
        { value: 'other', label: 'Something else' },
        { value: 'lesson', label: 'A lesson or the simulator' },
      ],
      priorities: [],
      statuses: [],
      canAnswer: false,
    });
    await fixture.whenStable();
    const page = fixture.componentInstance as unknown as {
      draft: { subject: string; category: string };
    };
    expect(page.draft.subject).toBe('Question about: SDS Sprint');
    expect(page.draft.category).toBe('lesson');
  });
});
