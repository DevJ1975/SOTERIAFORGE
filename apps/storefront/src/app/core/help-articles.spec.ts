import {
  HELP_ARTICLES,
  HELP_AUDIENCES,
  asHelpLang,
  findArticle,
  searchArticles,
} from './help-articles';

describe('help articles', () => {
  it('have unique, URL-safe slugs', () => {
    const slugs = HELP_ARTICLES.map((a) => a.slug);
    expect(new Set(slugs).size).toBe(slugs.length);
    for (const s of slugs) expect(s).toMatch(/^[a-z0-9-]+$/);
  });

  it('cover every audience in English and Spanish, step for step', () => {
    for (const aud of HELP_AUDIENCES) {
      expect(HELP_ARTICLES.some((a) => a.audience === aud.id)).toBe(true);
    }
    for (const a of HELP_ARTICLES) {
      for (const lang of ['en', 'es'] as const) {
        expect(a[lang].title.trim()).not.toBe('');
        expect(a[lang].summary.trim()).not.toBe('');
        expect(a[lang].steps.length).toBeGreaterThan(0);
      }
      expect(a.es.steps.length).toBe(a.en.steps.length);
      expect(a.es.tips?.length ?? 0).toBe(a.en.tips?.length ?? 0);
    }
  });

  it('search matches all words, ignores accents and ranks title hits first', () => {
    const pin = searchArticles('pin', 'en');
    expect(pin[0].slug).toBe('reset-password-or-pin');
    expect(searchArticles('contrasena', 'es').map((a) => a.slug)).toContain(
      'reset-password-or-pin',
    );
    expect(searchArticles('live class', 'en', 'instructors').map((a) => a.slug)).toEqual([
      'run-a-live-class',
    ]);
    expect(searchArticles('zzzz', 'en')).toEqual([]);
    expect(searchArticles('', 'en', 'admins').every((a) => a.audience === 'admins')).toBe(true);
  });

  it('looks up articles and languages safely', () => {
    expect(findArticle('ask-otis')?.audience).toBe('learners');
    expect(findArticle('nope')).toBeUndefined();
    expect(asHelpLang('es')).toBe('es');
    expect(asHelpLang('fr')).toBe('en');
    expect(asHelpLang(null)).toBe('en');
  });
});
