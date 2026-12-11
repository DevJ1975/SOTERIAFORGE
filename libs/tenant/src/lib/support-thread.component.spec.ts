import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { ASSURANCE_ENV, type AssuranceEnvironment } from '@assurance/auth';
import type { SupportThread } from './support-api';
import { SupportThreadComponent } from './support-thread.component';

const testEnv: AssuranceEnvironment = {
  production: false,
  rootDomain: 'localhost',
  apiBaseUrl: 'http://api.test',
};

const URL = 'http://api.test/api/support/tickets/482917-000012';

function thread(asStaff: boolean): SupportThread {
  return {
    asStaff,
    ticket: {
      id: 't1',
      number: '482917-000012',
      subject: 'Simulator stays on loading',
      category: 'lesson',
      categoryLabel: 'A lesson or the simulator',
      priority: 'high',
      status: 'open',
      statusLabel: 'Open',
      createdAt: '2026-12-11T05:00:00Z',
      lastActivityAt: '2026-12-11T05:00:00Z',
      resolvedAt: null,
      unread: false,
      ...(asStaff
        ? {
            tenantId: 'acme',
            requester: { id: 'm1', name: 'Ana', email: 'ana@example.com', username: '' },
            device: 'Safari',
          }
        : {}),
    },
    messages: [
      {
        id: 'x1',
        authorName: 'Ana',
        staff: false,
        body: 'It never starts.',
        statusChange: null,
        statusChangeLabel: null,
        createdAt: '2026-12-11T05:00:00Z',
      },
    ],
  };
}

describe('SupportThreadComponent', () => {
  let http: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [SupportThreadComponent],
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

  async function open(asStaff: boolean) {
    const fixture = TestBed.createComponent(SupportThreadComponent);
    fixture.componentRef.setInput('number', '482917-000012');
    fixture.detectChanges();
    await Promise.resolve();
    http.expectOne(URL).flush(thread(asStaff));
    await fixture.whenStable();
    fixture.detectChanges();
    return fixture;
  }

  it('shows the learner the number, status meaning and a close button', async () => {
    const fixture = await open(false);
    const el: HTMLElement = fixture.nativeElement;
    expect(el.querySelector('[data-testid="ticket-number"]')?.textContent).toContain(
      '482917-000012',
    );
    expect(el.textContent).toContain('It never starts.');
    expect(el.textContent).toContain('My problem is fixed, close it');
    expect(el.querySelector('select')).toBeNull();
  });

  it('lets the learner close their ticket', async () => {
    const fixture = await open(false);
    const close = Array.from(
      (fixture.nativeElement as HTMLElement).querySelectorAll('button'),
    ).find((b) => b.textContent?.includes('close it'));
    close?.click();
    const req = http.expectOne(`${URL}/replies`);
    expect(req.request.body).toEqual({ body: '', status: 'closed' });
    req.flush({ ticket: { ...thread(false).ticket, status: 'closed' }, message: null });
  });

  it('gives staff the requester details and a status choice that defaults to waiting', async () => {
    const fixture = await open(true);
    const el: HTMLElement = fixture.nativeElement;
    expect(el.textContent).toContain('ana@example.com');
    expect(el.textContent).toContain('Stops work');
    const page = fixture.componentInstance as unknown as {
      body: string;
      send(): Promise<void>;
    };
    page.body = 'Try Chrome.';
    const done = page.send();
    const req = http.expectOne(`${URL}/replies`);
    expect(req.request.body).toEqual({ body: 'Try Chrome.', status: 'waiting' });
    req.flush({ ticket: { ...thread(true).ticket, status: 'waiting' }, message: null });
    await done;
  });
});
