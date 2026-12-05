import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import {
  STOREFRONT_ENV,
  type StorefrontEnvironment,
} from '../../environments/storefront-environment';
import { PLACEHOLDER_COURSES } from '../core/catalog-data';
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

  it('renders every placeholder course', () => {
    const fixture = TestBed.createComponent(CatalogComponent);
    fixture.detectChanges();
    const text = fixture.nativeElement.textContent as string;
    for (const course of PLACEHOLDER_COURSES) {
      expect(text).toContain(course.title);
    }
  });

  it('sends Request access to the contact page with the course', () => {
    const fixture = TestBed.createComponent(CatalogComponent);
    fixture.detectChanges();
    const links = Array.from<HTMLAnchorElement>(
      fixture.nativeElement.querySelectorAll('a.catalog__request'),
    );
    expect(links).toHaveLength(PLACEHOLDER_COURSES.length);
    expect(links[0].getAttribute('href')).toBe(`/contact?course=${PLACEHOLDER_COURSES[0].id}`);
  });

  it('has no checkout or buy action', () => {
    const fixture = TestBed.createComponent(CatalogComponent);
    fixture.detectChanges();
    expect((fixture.nativeElement.textContent as string).toLowerCase()).not.toContain('buy');
  });
});
