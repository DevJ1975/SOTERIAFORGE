import { existsSync } from 'node:fs';
import { join } from 'node:path';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { ADMIN_WIKI } from './admin-wiki-content';
import { CONSOLE_WIKI } from './console-wiki-content';
import { WikiComponent } from './wiki.component';
import { type WikiBook, searchWikiArticles, searchWikiFaqs, wikiFold } from './wiki-types';

const BOOKS: [string, WikiBook, string][] = [
  ['admin', ADMIN_WIKI, 'admin'],
  ['console', CONSOLE_WIKI, 'console'],
];

describe.each(BOOKS)('%s wiki content', (_name, book, folder) => {
  it('has unique slugs and known categories', () => {
    const slugs = book.articles.map((a) => a.slug);
    expect(new Set(slugs).size).toBe(slugs.length);
    const cats = new Set(book.categories.map((c) => c.key));
    for (const a of book.articles) expect(cats.has(a.category)).toBe(true);
    for (const f of book.faqs) expect(cats.has(f.category)).toBe(true);
  });

  it('says the same thing in English and Spanish', () => {
    for (const a of book.articles) {
      expect(a.es.steps.length).toBe(a.en.steps.length);
      expect(a.es.tips?.length ?? 0).toBe(a.en.tips?.length ?? 0);
      a.en.steps.forEach((s, i) => {
        expect(a.es.steps[i].shot).toBe(s.shot);
        expect(a.es.steps[i].text.length).toBe(s.text.length);
      });
    }
  });

  it('gives every finished guide steps and at least one picture, and every picture exists', () => {
    const dir = join(__dirname, '..', 'assets', 'wiki', folder);
    for (const a of book.articles) {
      if (a.status === 'coming') {
        expect(a.en.steps.length).toBe(0);
        continue;
      }
      expect(a.en.steps.length).toBeGreaterThan(0);
      const shots = a.en.steps.filter((s) => s.shot);
      expect(shots.length).toBeGreaterThan(0);
      for (const s of shots) {
        expect(s.alt).toBeTruthy();
        expect(existsSync(join(dir, s.shot ?? ''))).toBe(true);
      }
    }
  });

  it('only links FAQs to guides that exist', () => {
    const slugs = new Set(book.articles.map((a) => a.slug));
    for (const f of book.faqs) if (f.slug) expect(slugs.has(f.slug)).toBe(true);
  });
});

describe('wiki search', () => {
  it('ignores accents and case', () => {
    expect(wikiFold('Configuración')).toBe('configuracion');
  });

  it('finds guides by any word, title matches first', () => {
    const hits = searchWikiArticles(ADMIN_WIKI, 'en', 'PIN');
    expect(hits[0].slug).toBe('field-workers-pins');
    expect(searchWikiArticles(ADMIN_WIKI, 'es', 'matriz').map((a) => a.slug)).toContain(
      'training-matrix',
    );
    expect(searchWikiArticles(ADMIN_WIKI, 'en', 'zzzz-nothing')).toHaveLength(0);
  });

  it('finds FAQs', () => {
    expect(searchWikiFaqs(ADMIN_WIKI, 'en', 'authenticator').length).toBeGreaterThan(0);
    expect(searchWikiFaqs(CONSOLE_WIKI, 'es', 'subdominio').length).toBeGreaterThan(0);
  });
});

describe('WikiComponent', () => {
  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({ providers: [provideRouter([])] });
  });

  function render(slug?: string) {
    const fixture = TestBed.createComponent(WikiComponent);
    fixture.componentRef.setInput('book', ADMIN_WIKI);
    fixture.componentRef.setInput('slug', slug);
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  it('lists every guide grouped by topic, and the FAQs', () => {
    const el = render();
    expect(el.querySelector('h1')?.textContent).toContain('Admin wiki');
    expect(el.querySelectorAll('.wiki__card').length).toBe(ADMIN_WIKI.articles.length);
    expect(el.querySelectorAll('details').length).toBe(ADMIN_WIKI.faqs.length);
  });

  it('filters as you type', () => {
    const fixture = TestBed.createComponent(WikiComponent);
    fixture.componentRef.setInput('book', ADMIN_WIKI);
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    const input = el.querySelector('input[type=search]') as HTMLInputElement;
    input.value = 'xAPI';
    input.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    const titles = [...el.querySelectorAll('.wiki__card strong')].map((n) => n.textContent);
    expect(titles.length).toBeLessThan(ADMIN_WIKI.articles.length);
    expect(titles.join(' ')).toContain('LRS');
  });

  it('shows one guide with its pictures, and switches to Spanish', () => {
    const el = render('invite-members');
    expect(el.querySelector('h1')?.textContent).toContain('Invite people by email');
    expect(el.querySelector('img')?.getAttribute('src')).toBe('assets/wiki/admin/members.png');
    (el.querySelectorAll('.wiki__lang button')[1] as HTMLButtonElement).click();
    expect(localStorage.getItem('forge.wiki.lang')).toBe('es');
  });

  it('marks unfinished features instead of guessing', () => {
    const fixture = TestBed.createComponent(WikiComponent);
    const article = ADMIN_WIKI.articles[0];
    const coming = {
      ...article,
      slug: 'not-ready',
      status: 'coming' as const,
      en: { ...article.en, steps: [] },
      es: { ...article.es, steps: [] },
    };
    fixture.componentRef.setInput('book', { ...ADMIN_WIKI, articles: [coming] });
    fixture.componentRef.setInput('slug', 'not-ready');
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('.wiki__coming')).not.toBeNull();
    expect(el.querySelectorAll('.wiki__step').length).toBe(0);
  });

  it('shows the completion delivery guide', () => {
    const el = render('certificate-delivery');
    expect(el.querySelector('.wiki__coming')).toBeNull();
    expect(el.querySelectorAll('.wiki__step').length).toBe(4);
  });
});
