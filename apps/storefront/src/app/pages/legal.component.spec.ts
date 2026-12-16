import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, provideRouter } from '@angular/router';
import {
  STOREFRONT_ENV,
  type StorefrontEnvironment,
} from '../../environments/storefront-environment';
import { LegalComponent } from './legal.component';
import { PRIVACY_POLICY, TERMS_OF_SERVICE } from './legal-content';

const testEnv: StorefrontEnvironment = {
  production: false,
  rootDomain: 'localhost',
  contactEmail: 'hello@example.test',
};

function render(doc: string): HTMLElement {
  TestBed.configureTestingModule({
    imports: [LegalComponent],
    providers: [
      provideRouter([]),
      { provide: STOREFRONT_ENV, useValue: testEnv },
      { provide: ActivatedRoute, useValue: { snapshot: { data: { doc } } } },
    ],
  });
  const fixture = TestBed.createComponent(LegalComponent);
  fixture.detectChanges();
  return fixture.nativeElement as HTMLElement;
}

describe('LegalComponent', () => {
  it('renders the privacy policy with every section and the contact address', () => {
    const el = render('privacy');
    expect(el.querySelector('h1')?.textContent).toBe(PRIVACY_POLICY.title);
    const headings = Array.from(el.querySelectorAll('h2')).map((h) => h.textContent);
    for (const s of PRIVACY_POLICY.sections) expect(headings).toContain(s.heading);
    expect(el.querySelector('a[href="mailto:support@soteriaforge.online"]')).not.toBeNull();
    expect(el.querySelectorAll('li').length).toBeGreaterThan(0);
  });

  it('renders the terms for the terms route', () => {
    const el = render('terms');
    expect(el.querySelector('h1')?.textContent).toBe(TERMS_OF_SERVICE.title);
  });
});
