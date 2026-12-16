import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HttpErrorResponse } from '@angular/common/http';
import { provideRouter } from '@angular/router';
import { StandardsApi, type LrsSettings } from '@assurance/standards';
import { LrsComponent } from './lrs.component';

function settings(overrides: Partial<LrsSettings> = {}): LrsSettings {
  return {
    connected: false,
    endpoint: '',
    key: '',
    hasSecret: false,
    enabled: false,
    identifyBy: 'account',
    lastCheck: { ok: null, message: '', checkedAt: null },
    delivery: {
      pending: 0,
      failing: 0,
      delivered: 0,
      lastDeliveredAt: null,
      oldestPendingAt: null,
      lastError: '',
    },
    events: ['Course started (attempted)', 'Course completed'],
    ...overrides,
  };
}

describe('LrsComponent', () => {
  let fixture: ComponentFixture<LrsComponent>;
  const api = {
    lrs: jest.fn(),
    saveLrs: jest.fn(),
    checkLrs: jest.fn(),
    retryLrs: jest.fn(),
    disconnectLrs: jest.fn(),
  };
  const el = () => fixture.nativeElement as HTMLElement;

  async function settle(): Promise<void> {
    await new Promise((resolve) => setTimeout(resolve));
    await fixture.whenStable();
    fixture.detectChanges();
  }

  async function type(name: string, value: string): Promise<void> {
    const input = el().querySelector<HTMLInputElement>(`input[name="${name}"]`)!;
    input.value = value;
    input.dispatchEvent(new Event('input'));
    await settle();
  }

  async function create(initial: LrsSettings): Promise<void> {
    api.lrs.mockResolvedValue(initial);
    await TestBed.configureTestingModule({
      imports: [LrsComponent],
      providers: [provideRouter([]), { provide: StandardsApi, useValue: api }],
    }).compileComponents();
    fixture = TestBed.createComponent(LrsComponent);
    fixture.detectChanges();
    await settle();
  }

  beforeEach(() => jest.resetAllMocks());

  it('connects an LRS and shows the test result', async () => {
    await create(settings());
    expect(el().textContent).toContain('Course started (attempted)');
    await type('endpoint', ' https://lrs.example.com/xapi ');
    await type('key', 'forge-key');
    await type('secret', 's3cret');
    api.saveLrs.mockImplementation(async () =>
      settings({
        connected: true,
        enabled: true,
        endpoint: 'https://lrs.example.com/xapi',
        key: 'forge-key',
        hasSecret: true,
        lastCheck: {
          ok: true,
          message: 'Connected. The LRS accepted the key and secret.',
          checkedAt: '2026-12-10T18:00:00Z',
        },
      }),
    );
    el().querySelector('form')!.dispatchEvent(new Event('submit'));
    await settle();
    expect(api.saveLrs).toHaveBeenCalledWith({
      endpoint: 'https://lrs.example.com/xapi',
      key: 'forge-key',
      secret: 's3cret',
      enabled: true,
      identifyBy: 'account',
    });
    expect(el().textContent).toContain('Saved and connected.');
    expect(el().textContent).toContain('The LRS accepted the key and secret.');
    // The secret field is cleared; the saved secret is only hinted at.
    const secret = el().querySelector<HTMLInputElement>('input[name="secret"]')!;
    expect(secret.value).toBe('');
    expect(secret.placeholder).toContain('Leave blank to keep it');
  });

  it('shows why the address was refused', async () => {
    await create(settings());
    await type('endpoint', 'http://lrs.example.com');
    await type('key', 'k');
    api.saveLrs.mockImplementation(async () => {
      throw new HttpErrorResponse({
        status: 400,
        error: { endpoint: ['The LRS address must start with https://.'] },
      });
    });
    el().querySelector('form')!.dispatchEvent(new Event('submit'));
    await settle();
    expect(el().querySelector('[role="alert"]')?.textContent).toContain('must start with https://');
  });

  it('shows failing deliveries and sends them again', async () => {
    const failing = settings({
      connected: true,
      enabled: true,
      endpoint: 'https://lrs.example.com/xapi',
      key: 'k',
      hasSecret: true,
      delivery: {
        pending: 3,
        failing: 3,
        delivered: 10,
        lastDeliveredAt: null,
        oldestPendingAt: null,
        lastError: 'LRS HTTP 401',
      },
    });
    await create(failing);
    expect(el().textContent).toContain('Latest error: LRS HTTP 401');
    api.retryLrs.mockResolvedValue(failing);
    const retry = Array.from(el().querySelectorAll('button')).find((b) =>
      b.textContent?.includes('Send failed records again'),
    )!;
    retry.click();
    await settle();
    expect(api.retryLrs).toHaveBeenCalled();
    expect(el().textContent).toContain('sent again in the next few minutes');
  });
});
