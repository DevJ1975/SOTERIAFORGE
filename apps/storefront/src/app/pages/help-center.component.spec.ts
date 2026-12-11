import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { BehaviorSubject } from 'rxjs';
import {
  STOREFRONT_ENV,
  type StorefrontEnvironment,
} from '../../environments/storefront-environment';
import { HELP_ARTICLES, findArticle } from '../core/help-articles';
import { HelpArticleComponent } from './help-article.component';
import { HelpCenterComponent } from './help-center.component';

const testEnv: StorefrontEnvironment = {
  production: false,
  rootDomain: 'localhost',
  contactEmail: 'hello@example.test',
};

function route(params: Record<string, string>, data: Record<string, string>) {
  return {
    snapshot: { fragment: null },
    paramMap: new BehaviorSubject(convertToParamMap(params)),
    data: new BehaviorSubject(data),
  };
}

function render<T>(cmp: new (...args: never[]) => T, r: ReturnType<typeof route>): HTMLElement {
  TestBed.configureTestingModule({
    imports: [cmp],
    providers: [
      provideRouter([]),
      { provide: STOREFRONT_ENV, useValue: testEnv },
      { provide: ActivatedRoute, useValue: r },
    ],
  });
  const fixture = TestBed.createComponent(cmp);
  fixture.detectChanges();
  return fixture.nativeElement as HTMLElement;
}

describe('HelpCenterComponent', () => {
  afterEach(() => (document.documentElement.lang = 'en'));

  it('lists every article, grouped by audience', () => {
    const el = render(HelpCenterComponent, route({}, {}));
    expect(el.querySelectorAll('.help-section').length).toBe(3);
    expect(el.querySelectorAll('.help-card').length).toBe(HELP_ARTICLES.length);
    expect(el.textContent).toContain('Sign in for the first time');
  });

  it('shows Spanish on the /es route and sets the page language', () => {
    const el = render(HelpCenterComponent, route({}, { lang: 'es' }));
    expect(el.textContent).toContain('Inicia sesión por primera vez');
    expect(document.documentElement.lang).toBe('es');
    expect(el.querySelector('.help-card')?.getAttribute('href')).toContain('/support/help/es/');
  });
});

describe('HelpArticleComponent', () => {
  afterEach(() => (document.documentElement.lang = 'en'));

  it('renders the steps and tips of an article', () => {
    const a = findArticle('training-matrix')!;
    const el = render(HelpArticleComponent, route({ slug: a.slug }, {}));
    expect(el.querySelector('h1')?.textContent).toBe(a.en.title);
    expect(el.querySelectorAll('.help-steps li').length).toBe(a.en.steps.length);
    expect(el.querySelectorAll('.help-tips li').length).toBe(a.en.tips!.length);
    expect(document.title).toContain(a.en.title);
  });

  it('renders Spanish and says when an article is missing', () => {
    const a = findArticle('ask-otis')!;
    expect(
      render(HelpArticleComponent, route({ slug: a.slug }, { lang: 'es' })).querySelector('h1')
        ?.textContent,
    ).toBe(a.es.title);
    TestBed.resetTestingModule();
    expect(render(HelpArticleComponent, route({ slug: 'nope' }, {})).textContent).toContain(
      'couldn’t find',
    );
  });
});
