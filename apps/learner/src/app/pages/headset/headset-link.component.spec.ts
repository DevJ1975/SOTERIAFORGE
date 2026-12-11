import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { ASSURANCE_ENV, type AssuranceEnvironment } from '@assurance/auth';
import { HeadsetLinkComponent } from './headset-link.component';

const testEnv: AssuranceEnvironment = {
  production: false,
  rootDomain: 'localhost',
  apiBaseUrl: 'http://api.test',
};

describe('HeadsetLinkComponent', () => {
  let http: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [HeadsetLinkComponent],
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

  async function submit(code: string) {
    const fixture = TestBed.createComponent(HeadsetLinkComponent);
    fixture.detectChanges();
    await fixture.whenStable();
    const input: HTMLInputElement = fixture.nativeElement.querySelector('#hs-code');
    input.value = code;
    input.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    const button: HTMLButtonElement = fixture.nativeElement.querySelector('button[type=submit]');
    expect(button.disabled).toBe(false);
    button.click();
    return fixture;
  }

  it('sends the code and says the headset is linked', async () => {
    const fixture = await submit('kq7f-m3tx');
    const req = http.expectOne('http://api.test/api/auth/headset/approve');
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({ userCode: 'kq7f-m3tx' });
    req.flush({ label: 'Meta Quest 3', name: 'Ana Reyes' });
    await fixture.whenStable();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Meta Quest 3 is linked');
    expect(fixture.nativeElement.textContent).toContain('Ana Reyes');
  });

  it('shows the server message for a wrong code', async () => {
    const fixture = await submit('AAAA-AAAA');
    http
      .expectOne('http://api.test/api/auth/headset/approve')
      .flush({ detail: "That code didn't work." }, { status: 404, statusText: 'Not Found' });
    await fixture.whenStable();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('[role=alert]').textContent).toContain(
      "That code didn't work.",
    );
  });
});
