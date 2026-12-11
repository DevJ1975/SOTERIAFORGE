import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { ASSURANCE_ENV, type AssuranceEnvironment } from '@assurance/auth';
import { CompletionDeliveryComponent } from './completion-delivery.component';

const testEnv: AssuranceEnvironment = {
  production: false,
  rootDomain: 'localhost',
  apiBaseUrl: 'http://api.test',
};

const SETTINGS = {
  notifySupervisor: true,
  hrEmails: '',
  hrMode: 'each',
  attachWalletCard: true,
  linkedinEnabled: true,
  linkedinOrganizationId: '',
  webhookUrl: '',
  webhookSecretSet: false,
  webhookPending: 0,
  webhookFailed: 0,
  webhookLastError: '',
  lrsConnected: false,
  signatureReady: true,
};

describe('CompletionDeliveryComponent', () => {
  let http: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [CompletionDeliveryComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideRouter([]),
        { provide: ASSURANCE_ENV, useValue: testEnv },
      ],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('loads the settings and saves them', async () => {
    const fixture = TestBed.createComponent(CompletionDeliveryComponent);
    fixture.detectChanges();
    http.expectOne('http://api.test/api/reports/completion-settings').flush(SETTINGS);
    await fixture.whenStable();
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Their supervisor');
    expect(el.textContent).toContain('connect your LRS');

    const component = fixture.componentInstance as unknown as {
      form: { hrEmails: string };
      save(): Promise<void>;
    };
    component.form.hrEmails = 'hr@acme.test';
    const saving = component.save();
    const req = http.expectOne('http://api.test/api/reports/completion-settings');
    expect(req.request.method).toBe('PUT');
    expect(req.request.body.hrEmails).toBe('hr@acme.test');
    req.flush({ ...SETTINGS, hrEmails: 'hr@acme.test' });
    await saving;
    fixture.detectChanges();
    expect(el.textContent).toContain('Saved.');
  });
});
