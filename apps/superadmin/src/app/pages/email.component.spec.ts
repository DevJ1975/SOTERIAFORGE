import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { ASSURANCE_ENV, type AssuranceEnvironment } from '@assurance/auth';
import { type EmailLog, EmailService } from '../services/email.service';
import { TenantsService } from '../services/tenants.service';
import { EmailComponent } from './email.component';

const testEnv: AssuranceEnvironment = {
  production: false,
  rootDomain: 'localhost',
  apiBaseUrl: 'https://api.example.com',
};

const queued = {
  id: 'e1',
  createdAt: '2026-12-16T03:00:00Z',
  sentAt: null,
  tenantId: 'acme',
  tenantName: 'Acme Corp',
  kind: 'invite',
  to: 'pat@example.com',
  subject: 'You’re invited to Acme Corp',
  status: 'queued' as const,
  attempts: 2,
  lastError: 'HTTP 429',
  urgent: true,
};

const log = (delivers = true): EmailLog => ({
  setup: {
    transport: 'ghl',
    host: 'GoHighLevel',
    fromAddress: 'Soteria Forge <no-reply@trainovate.biz>',
    replyTo: 'support@soteriaforge.online',
    delivers,
    perHour: 180,
    perDay: 480,
    pausedUntil: null,
    supportNotify: ['support@soteriaforge.online'],
  },
  counts: { sentLastHour: 3, sentToday: 12, queued: 1, failedThisWeek: 0 },
  kinds: ['invite', 'test'],
  suppressed: [
    {
      email: 'old@example.com',
      reason: 'bounce',
      detail: '550',
      created_at: '2026-12-10T00:00:00Z',
    },
  ],
  emails: [queued],
});

const api = {
  log: jest.fn(async () => log()),
  sendTest: jest.fn(async () => ({
    ...queued,
    id: 't1',
    kind: 'test',
    status: 'sent' as const,
    lastError: '',
  })),
  retry: jest.fn(async () => ({ ...queued, status: 'sent' as const })),
  unsuppress: jest.fn(async () => undefined),
};

describe('EmailComponent', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    TestBed.configureTestingModule({
      imports: [EmailComponent],
      providers: [
        provideRouter([]),
        { provide: ASSURANCE_ENV, useValue: testEnv },
        { provide: EmailService, useValue: api },
        { provide: TenantsService, useValue: { list: jest.fn(async () => []) } },
      ],
    });
  });

  async function create() {
    const fixture = TestBed.createComponent(EmailComponent);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    return fixture;
  }

  it('shows the setup, counts, log and who hears about support tickets', async () => {
    const el: HTMLElement = (await create()).nativeElement;
    expect(el.querySelector('[data-testid="setup"]')?.textContent).toContain('GoHighLevel');
    expect(el.querySelector('[data-testid="setup"]')?.textContent).toContain('Sending');
    expect(el.querySelector('[data-testid="support-notify"]')?.textContent).toContain(
      'support@soteriaforge.online',
    );
    const table = el.querySelector('[data-testid="log"]')?.textContent ?? '';
    expect(table).toContain('pat@example.com');
    expect(table).toContain('Invite');
    expect(table).toContain('HTTP 429');
    expect(el.querySelector('[data-testid="not-delivering"]')).toBeNull();
  });

  it('warns when email is not delivering', async () => {
    api.log.mockImplementationOnce(async () => log(false));
    const el: HTMLElement = (await create()).nativeElement;
    expect(el.querySelector('[data-testid="not-delivering"]')).not.toBeNull();
  });

  it('sends a test email in the chosen language', async () => {
    const fixture = await create();
    const page = fixture.componentInstance as unknown as {
      testTo: string;
      testLanguage: string;
      sendTest(): Promise<void>;
    };
    page.testTo = ' jay@example.com ';
    page.testLanguage = 'es';
    await page.sendTest();
    fixture.detectChanges();
    expect(api.sendTest).toHaveBeenCalledWith('jay@example.com', 'es');
    expect(
      fixture.nativeElement.querySelector('[data-testid="test-result"]')?.textContent,
    ).toContain('Sent');
  });

  it('retries a queued email and allows a blocked address again', async () => {
    const fixture = await create();
    const el: HTMLElement = fixture.nativeElement;
    (el.querySelector('[data-testid="retry"] button') as HTMLButtonElement).click();
    await fixture.whenStable();
    expect(api.retry).toHaveBeenCalledWith('e1');
    (el.querySelector('[data-testid="suppressed"] button') as HTMLButtonElement).click();
    await fixture.whenStable();
    expect(api.unsuppress).toHaveBeenCalledWith('old@example.com');
  });
});
