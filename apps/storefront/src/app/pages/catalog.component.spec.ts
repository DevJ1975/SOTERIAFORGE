import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import {
  STOREFRONT_ENV,
  type StorefrontEnvironment,
} from '../../environments/storefront-environment';
import { CATALOG_COURSES } from '../core/catalog-data';
import { CatalogComponent } from './catalog.component';

const testEnv: StorefrontEnvironment = {
  production: false,
  rootDomain: 'localhost',
  contactEmail: 'hello@example.test',
  apiBaseUrl: 'https://api.example.test',
};

describe('CatalogComponent', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [CatalogComponent],
      providers: [provideRouter([]), { provide: STOREFRONT_ENV, useValue: testEnv }],
    }).compileComponents();
  });

  it('renders every catalog course', () => {
    const fixture = TestBed.createComponent(CatalogComponent);
    fixture.detectChanges();
    const text = fixture.nativeElement.textContent as string;
    for (const course of CATALOG_COURSES) {
      expect(text).toContain(course.title);
    }
  });

  it('sends Request access to the contact page with the course', () => {
    const fixture = TestBed.createComponent(CatalogComponent);
    fixture.detectChanges();
    const links = Array.from<HTMLAnchorElement>(
      fixture.nativeElement.querySelectorAll('a.catalog__request'),
    );
    expect(links).toHaveLength(CATALOG_COURSES.length);
    expect(links[0].getAttribute('href')).toBe(`/contact?course=${CATALOG_COURSES[0].id}`);
  });

  it('keeps coming-soon courses apart from the ones available now', () => {
    const fixture = TestBed.createComponent(CatalogComponent);
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    const [now, soon] = Array.from(el.querySelectorAll('ul.catalog__grid'));
    for (const c of CATALOG_COURSES) {
      const list = c.status === 'available' ? now : soon;
      expect(list.textContent).toContain(c.title);
    }
  });

  it('follows the claim rules: covers, never meets or compliant, and no OSHA card', () => {
    for (const c of CATALOG_COURSES) {
      const text = [c.description, c.covers, ...c.facts].join(' ');
      expect(text).not.toMatch(/\b(meets|satisfies|compliant|compliance with)\b/i);
      expect(text).not.toMatch(/(earn|get|receive|issues?) (an |your )?OSHA (10|30) card/i);
    }
  });

  it('has no checkout or buy action', () => {
    const fixture = TestBed.createComponent(CatalogComponent);
    fixture.detectChanges();
    expect((fixture.nativeElement.textContent as string).toLowerCase()).not.toContain('buy');
  });
});
