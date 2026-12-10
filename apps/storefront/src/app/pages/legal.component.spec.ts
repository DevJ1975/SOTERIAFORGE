import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, provideRouter } from '@angular/router';
import {
  STOREFRONT_ENV,
  type StorefrontEnvironment,
} from '../../environments/storefront-environment';
import { LegalComponent } from './legal.component';
import {
  DATA_PROCESSING_AGREEMENT,
  LEGAL_CONTACT,
  PRIVACY_POLICY,
  SUBPROCESSORS,
  TERMS_OF_SERVICE,
} from './legal-content';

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
    expect(el.querySelector(`a[href="mailto:${LEGAL_CONTACT}"]`)).not.toBeNull();
    expect(el.querySelectorAll('li').length).toBeGreaterThan(0);
  });

  it('renders the terms for the terms route', () => {
    const el = render('terms');
    expect(el.querySelector('h1')?.textContent).toBe(TERMS_OF_SERVICE.title);
  });

  it('renders the DPA with its annexes and links to every legal page', () => {
    const el = render('dpa');
    expect(el.querySelector('h1')?.textContent).toBe(DATA_PROCESSING_AGREEMENT.title);
    const headings = Array.from(el.querySelectorAll('h2')).map((h) => h.textContent ?? '');
    expect(headings.some((h) => h.startsWith('Annex 2'))).toBe(true);
    const nav = Array.from(el.querySelectorAll('.legal__nav a')).map((a) => a.getAttribute('href'));
    expect(nav).toEqual(['/terms', '/privacy', '/dpa', '/subprocessors']);
    expect(el.querySelector('.legal__nav a[aria-current="page"]')?.getAttribute('href')).toBe(
      '/dpa',
    );
  });

  it('lists every subprocessor on the subprocessors page', () => {
    const el = render('subprocessors');
    const items = Array.from(el.querySelectorAll('li')).map((li) => li.textContent ?? '');
    for (const s of SUBPROCESSORS) expect(items.some((i) => i.startsWith(s.name))).toBe(true);
  });

  it('falls back to the privacy policy for an unknown doc', () => {
    expect(render('nope').querySelector('h1')?.textContent).toBe(PRIVACY_POLICY.title);
  });

  it('shows the draft notice while counsel has not signed off', () => {
    expect(render('terms').querySelector('.legal__draft')).not.toBeNull();
  });
});
