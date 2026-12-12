/*
 * Types for the in-app wiki: step-by-step how-to articles with screenshots, plus FAQs,
 * in English and Spanish. The admin app and the superadmin console each pass their own
 * book (admin-wiki-content.ts, console-wiki-content.ts) to <assurance-wiki>, so one
 * app's bundle never carries the other's pages.
 */

export type WikiLang = 'en' | 'es';

export interface WikiStep {
  title: string;
  /** Paragraphs; each item is one paragraph. */
  text: readonly string[];
  /** File in the book's asset folder (omit for a step without a picture). */
  shot?: string;
  alt?: string;
}

export interface WikiArticleText {
  title: string;
  /** One or two sentences: what this page helps you do. Shown in lists and search. */
  summary: string;
  steps: readonly WikiStep[];
  /** Short "good to know" notes shown after the steps. */
  tips?: readonly string[];
}

export interface WikiArticle {
  slug: string;
  /** Key into the book's categories. */
  category: string;
  /** In-app route of the page the article is about, for the "Open this page" button. */
  route?: string;
  /**
   * 'coming': the feature is still being finished; the article is a placeholder so
   * nobody guesses. It shows a notice instead of steps.
   */
  status?: 'ready' | 'coming';
  /** Extra words people might search for (both languages). */
  keywords?: readonly string[];
  en: WikiArticleText;
  es: WikiArticleText;
}

export interface WikiFaq {
  category: string;
  /** Article to read for the full steps. */
  slug?: string;
  en: { q: string; a: string };
  es: { q: string; a: string };
}

export interface WikiCategory {
  key: string;
  en: string;
  es: string;
}

export interface WikiBook {
  /** Used for the page title and the language toggle text. */
  en: { title: string; intro: string };
  es: { title: string; intro: string };
  /** Where the screenshots are served from, e.g. assets/wiki/admin. */
  assetBase: string;
  categories: readonly WikiCategory[];
  articles: readonly WikiArticle[];
  faqs: readonly WikiFaq[];
}

/** Lower-case and strip accents so "configuración" matches "configuracion". */
export function wikiFold(text: string): string {
  return text.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
}

function articleHaystack(a: WikiArticle, lang: WikiLang): string {
  const t = a[lang];
  return wikiFold(
    [
      t.title,
      t.summary,
      ...t.steps.flatMap((s) => [s.title, ...s.text]),
      ...(t.tips ?? []),
      ...(a.keywords ?? []),
    ].join(' '),
  );
}

/** Articles where every word of the query appears (title matches first). */
export function searchWikiArticles(
  book: WikiBook,
  lang: WikiLang,
  query: string,
): readonly WikiArticle[] {
  const words = wikiFold(query).split(/\s+/).filter(Boolean);
  if (!words.length) return book.articles;
  const hits = book.articles.filter((a) => {
    const hay = articleHaystack(a, lang);
    return words.every((w) => hay.includes(w));
  });
  const inTitle = (a: WikiArticle) => words.every((w) => wikiFold(a[lang].title).includes(w));
  return [...hits.filter(inTitle), ...hits.filter((a) => !inTitle(a))];
}

/** FAQs where every word of the query appears in the question or answer. */
export function searchWikiFaqs(book: WikiBook, lang: WikiLang, query: string): readonly WikiFaq[] {
  const words = wikiFold(query).split(/\s+/).filter(Boolean);
  if (!words.length) return book.faqs;
  return book.faqs.filter((f) => {
    const hay = wikiFold(`${f[lang].q} ${f[lang].a}`);
    return words.every((w) => hay.includes(w));
  });
}
