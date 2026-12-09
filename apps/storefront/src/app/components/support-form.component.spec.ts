import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import {
  STOREFRONT_ENV,
  type StorefrontEnvironment,
} from '../../environments/storefront-environment';
import { SupportFormComponent } from './support-form.component';

const testEnv: StorefrontEnvironment = {
  production: false,
  rootDomain: 'localhost',
  contactEmail: 'hello@example.test',
  apiBaseUrl: 'https://api.example.test',
};

function setup() {
  TestBed.configureTestingModule({
    imports: [SupportFormComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: STOREFRONT_ENV, useValue: testEnv },
    ],
  });
  const fixture = TestBed.createComponent(SupportFormComponent);
  fixture.detectChanges();
  return { fixture, http: TestBed.inject(HttpTestingController) };
}

function fill(el: HTMLElement, name: string, value: string) {
  const input = el.querySelector<HTMLInputElement>(`[formcontrolname="${name}"]`)!;
  input.value = value;
  input.dispatchEvent(new Event('input'));
}

const flush = () => new Promise((resolve) => setTimeout(resolve));

describe('SupportFormComponent', () => {
  it('sends a support request to the leads API with its topic and role', async () => {
    const { fixture, http } = setup();
    const el: HTMLElement = fixture.nativeElement;
    fill(el, 'name', 'Sam Lee');
    fill(el, 'email', 'sam@builders.example');
    fill(el, 'message', 'My PIN stopped working.');
    el.querySelector<HTMLInputElement>('input[type="radio"]')!.click();
    [...el.querySelectorAll<HTMLButtonElement>('.chip')]
      .find((b) => b.textContent?.includes('Signing in'))!
      .click();
    el.querySelector('form')!.dispatchEvent(new Event('submit'));

    const req = http.expectOne('https://api.example.test/api/public/leads');
    expect(req.request.body).toMatchObject({
      kind: 'support',
      name: 'Sam Lee',
      company: '',
      interest: 'Signing in (learner)',
      message: 'My PIN stopped working.',
    });
    req.flush({ received: true }, { status: 201, statusText: 'Created' });
    await flush();
    fixture.detectChanges();
    expect(el.textContent).toContain("We're on it");
  });

  it('asks for the missing details instead of sending', () => {
    const { fixture, http } = setup();
    const el: HTMLElement = fixture.nativeElement;
    el.querySelector('form')!.dispatchEvent(new Event('submit'));
    fixture.detectChanges();
    http.expectNone('https://api.example.test/api/public/leads');
    expect(el.textContent).toContain('what you need help with');
    expect(el.querySelector('a[href="mailto:support@soteriaforge.online"]')).not.toBeNull();
  });
});
