import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import {
  STOREFRONT_ENV,
  type StorefrontEnvironment,
} from '../../environments/storefront-environment';
import { ContactComponent } from './contact.component';

const testEnv: StorefrontEnvironment = {
  production: false,
  rootDomain: 'localhost',
  contactEmail: 'hello@example.test',
  apiBaseUrl: 'https://api.example.test',
};

function setup(course?: string) {
  TestBed.configureTestingModule({
    imports: [ContactComponent],
    providers: [
      provideRouter([]),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: STOREFRONT_ENV, useValue: testEnv },
    ],
  });
  const fixture = TestBed.createComponent(ContactComponent);
  if (course) fixture.componentRef.setInput('course', course);
  fixture.detectChanges();
  return { fixture, http: TestBed.inject(HttpTestingController) };
}

function find<T extends Element>(el: HTMLElement, selector: string): T {
  const found = el.querySelector<T>(selector);
  if (!found) throw new Error(`no ${selector}`);
  return found;
}

function fill(el: HTMLElement, name: string, value: string) {
  const input = find<HTMLInputElement>(el, `[formcontrolname="${name}"]`);
  input.value = value;
  input.dispatchEvent(new Event('input'));
}

const flush = () => new Promise((resolve) => setTimeout(resolve));

describe('ContactComponent', () => {
  it('posts the lead to the API, consent unticked by default, then thanks them', async () => {
    const { fixture, http } = setup('forklift-safety');
    const el: HTMLElement = fixture.nativeElement;
    const consent = find<HTMLInputElement>(el, '[formcontrolname="marketingOptIn"]');
    expect(consent.checked).toBe(false);
    fill(el, 'name', 'Dana Ortiz');
    fill(el, 'email', 'dana@builders.example');
    fill(el, 'company', 'Builders Inc');
    find(el, 'form').dispatchEvent(new Event('submit'));

    const req = http.expectOne('https://api.example.test/api/public/leads');
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toMatchObject({
      name: 'Dana Ortiz',
      email: 'dana@builders.example',
      company: 'Builders Inc',
      marketingOptIn: false,
      website: '',
      interest: 'Powered Industrial Truck Safety',
    });
    req.flush({ received: true }, { status: 201, statusText: 'Created' });
    await flush();
    fixture.detectChanges();
    expect(el.textContent).toContain('Thanks!');
    http.verify();
  });

  it('does not send an incomplete form', () => {
    const { fixture, http } = setup();
    const el: HTMLElement = fixture.nativeElement;
    fill(el, 'name', 'Dana');
    find(el, 'form').dispatchEvent(new Event('submit'));
    fixture.detectChanges();
    http.expectNone('https://api.example.test/api/public/leads');
    expect(el.querySelector('[role="alert"]')?.textContent).toContain('valid work email');
  });

  it('explains a rate limit and offers email', async () => {
    const { fixture, http } = setup();
    const el: HTMLElement = fixture.nativeElement;
    fill(el, 'name', 'Dana Ortiz');
    fill(el, 'email', 'dana@builders.example');
    fill(el, 'company', 'Builders Inc');
    find(el, 'form').dispatchEvent(new Event('submit'));
    http
      .expectOne('https://api.example.test/api/public/leads')
      .flush({}, { status: 429, statusText: 'Too Many Requests' });
    await flush();
    fixture.detectChanges();
    expect(el.querySelector('[role="alert"]')?.textContent).toContain('try again later');
    expect(el.querySelector('a[href="mailto:hello@example.test"]')).not.toBeNull();
  });
});
