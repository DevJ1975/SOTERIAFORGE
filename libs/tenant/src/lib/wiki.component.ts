import { DOCUMENT } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  type WikiArticle,
  type WikiBook,
  type WikiFaq,
  type WikiLang,
  searchWikiArticles,
  searchWikiFaqs,
} from './wiki-types';

const LANG_KEY = 'forge.wiki.lang';

const UI = {
  en: {
    search: 'Search the wiki',
    searchHint: 'Try "invite", "PIN", "certificate" or "report"',
    all: 'All topics',
    articles: 'How-to guides',
    faq: 'Frequently asked questions',
    noArticles:
      'No guide matches that. Try fewer or different words, or check the questions below.',
    noFaq: 'No question matches that.',
    back: 'All guides',
    open: 'Open this page',
    tips: 'Good to know',
    related: 'Questions about this',
    coming:
      'This feature is still being finished. Its step-by-step guide will be added here as soon as it ships, so nobody has to guess. Until then, open a support ticket if you need it.',
    comingTag: 'Coming soon',
    notFound: 'That guide was not found. It may have been renamed.',
    found: (n: number) => `${n} ${n === 1 ? 'guide' : 'guides'}`,
    readGuide: 'Read the full guide',
    stillStuck: 'Still stuck? Open a support ticket and we will help.',
    support: 'Support tickets',
  },
  es: {
    search: 'Buscar en la wiki',
    searchHint: 'Prueba "invitar", "PIN", "certificado" o "informe"',
    all: 'Todos los temas',
    articles: 'Guías paso a paso',
    faq: 'Preguntas frecuentes',
    noArticles:
      'Ninguna guía coincide. Prueba con menos palabras o con otras, o revisa las preguntas de abajo.',
    noFaq: 'Ninguna pregunta coincide.',
    back: 'Todas las guías',
    open: 'Abrir esta página',
    tips: 'Bueno saber',
    related: 'Preguntas sobre esto',
    coming:
      'Esta función todavía se está terminando. Su guía paso a paso se agregará aquí en cuanto salga, para que nadie tenga que adivinar. Mientras tanto, abre un ticket de soporte si la necesitas.',
    comingTag: 'Próximamente',
    notFound: 'No se encontró esa guía. Puede que haya cambiado de nombre.',
    found: (n: number) => `${n} ${n === 1 ? 'guía' : 'guías'}`,
    readGuide: 'Leer la guía completa',
    stillStuck: '¿Sigues atorado? Abre un ticket de soporte y te ayudamos.',
    support: 'Tickets de soporte',
  },
} as const;

/**
 * The in-app wiki: searchable how-to guides with screenshots and FAQs, in English and
 * Spanish. Give it a book and, for one article, its slug (route /wiki/:slug).
 */
@Component({
  selector: 'assurance-wiki',
  standalone: true,
  imports: [RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <article class="wiki" [attr.lang]="lang()">
      <div class="wiki__bar">
        @if (slug()) {
          <a class="wiki__back" routerLink="/wiki">← {{ ui().back }}</a>
        } @else {
          <span></span>
        }
        <div class="wiki__lang" role="group" aria-label="Language / Idioma">
          <button type="button" [attr.aria-pressed]="lang() === 'en'" (click)="setLang('en')">
            English
          </button>
          <button type="button" [attr.aria-pressed]="lang() === 'es'" (click)="setLang('es')">
            Español
          </button>
        </div>
      </div>

      @if (slug()) {
        @if (article(); as a) {
          <p class="wiki__crumb">{{ categoryName(a.category) }}</p>
          <h1>{{ a[lang()].title }}</h1>
          <p class="wiki__intro">{{ a[lang()].summary }}</p>
          @if (a.route && a.status !== 'coming') {
            <a class="wiki__open" [routerLink]="a.route">{{ ui().open }} →</a>
          }
          @if (a.status === 'coming') {
            <p class="wiki__coming" role="note">{{ ui().coming }}</p>
          }
          @for (step of a[lang()].steps; track step.title) {
            <section class="wiki__step">
              <h2>{{ step.title }}</h2>
              @for (p of step.text; track $index) {
                <p>{{ p }}</p>
              }
              @if (step.shot) {
                <img
                  [src]="book().assetBase + '/' + step.shot"
                  [alt]="step.alt ?? ''"
                  loading="lazy"
                  decoding="async"
                />
              }
            </section>
          }
          @if (a[lang()].tips?.length) {
            <section class="wiki__tips">
              <h2>{{ ui().tips }}</h2>
              <ul>
                @for (t of a[lang()].tips; track $index) {
                  <li>{{ t }}</li>
                }
              </ul>
            </section>
          }
          @if (relatedFaqs().length) {
            <section class="wiki__step">
              <h2>{{ ui().related }}</h2>
              @for (f of relatedFaqs(); track f.en.q) {
                <details>
                  <summary>{{ f[lang()].q }}</summary>
                  <p>{{ f[lang()].a }}</p>
                </details>
              }
            </section>
          }
          <p class="wiki__stuck">
            {{ ui().stillStuck }} <a routerLink="/support">{{ ui().support }}</a>
          </p>
        } @else {
          <p class="wiki__coming" role="alert">{{ ui().notFound }}</p>
        }
      } @else {
        <h1>{{ book()[lang()].title }}</h1>
        <p class="wiki__intro">{{ book()[lang()].intro }}</p>

        <div class="wiki__search" role="search">
          <label for="wiki-q">{{ ui().search }}</label>
          <input
            id="wiki-q"
            type="search"
            [value]="query()"
            [placeholder]="ui().searchHint"
            autocomplete="off"
            (input)="query.set($any($event.target).value)"
          />
        </div>

        <div class="wiki__chips" role="group" [attr.aria-label]="ui().all">
          <button
            type="button"
            [attr.aria-pressed]="category() === null"
            (click)="category.set(null)"
          >
            {{ ui().all }}
          </button>
          @for (c of book().categories; track c.key) {
            <button
              type="button"
              [attr.aria-pressed]="category() === c.key"
              (click)="category.set(c.key)"
            >
              {{ c[lang()] }}
            </button>
          }
        </div>

        <h2 class="wiki__section">
          {{ ui().articles }} <small>{{ ui().found(articles().length) }}</small>
        </h2>
        @if (!articles().length) {
          <p>{{ ui().noArticles }}</p>
        }
        @for (group of groups(); track group.key) {
          <h3 class="wiki__group">{{ group.name }}</h3>
          <ul class="wiki__cards">
            @for (a of group.articles; track a.slug) {
              <li>
                <a class="wiki__card" [routerLink]="['/wiki', a.slug]">
                  <strong>{{ a[lang()].title }}</strong>
                  @if (a.status === 'coming') {
                    <span class="wiki__tag">{{ ui().comingTag }}</span>
                  }
                  <span>{{ a[lang()].summary }}</span>
                </a>
              </li>
            }
          </ul>
        }

        <h2 class="wiki__section" id="faq">{{ ui().faq }}</h2>
        @if (!faqs().length) {
          <p>{{ ui().noFaq }}</p>
        }
        @for (f of faqs(); track f.en.q) {
          <details>
            <summary>{{ f[lang()].q }}</summary>
            <p>{{ f[lang()].a }}</p>
            @if (f.slug) {
              <p>
                <a [routerLink]="['/wiki', f.slug]">{{ ui().readGuide }} →</a>
              </p>
            }
          </details>
        }
      }
    </article>
  `,
  styles: [
    `
      .wiki {
        max-width: 56rem;
        margin: 1.5rem auto;
        padding: 0 1rem 3rem;
        line-height: 1.55;
      }
      .wiki__bar {
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 0.5rem;
        flex-wrap: wrap;
      }
      .wiki__back {
        display: inline-block;
        min-height: 44px;
        line-height: 44px;
        font-weight: 600;
      }
      .wiki__lang {
        display: flex;
        gap: 0.25rem;
      }
      .wiki button {
        min-height: 44px;
        padding: 0 0.75rem;
        border: 1px solid var(--sf-line, #e5e0d6);
        border-radius: 10px;
        background: var(--sf-surface, #fff);
        color: inherit;
        font: inherit;
        cursor: pointer;
      }
      .wiki [aria-pressed='true'] {
        background: var(--sf-ember-soft, #fde4da);
        border-color: var(--sf-ember, #dc481b);
        font-weight: 600;
      }
      .wiki h1 {
        font-size: clamp(1.4rem, 4.5vw, 2rem);
        margin: 0.5rem 0;
      }
      .wiki__intro {
        font-size: 1.05rem;
        color: var(--sf-ink-2, #4a4540);
      }
      .wiki__crumb {
        margin: 0.75rem 0 0;
        font-size: 0.85rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        color: var(--sf-ember, #dc481b);
      }
      .wiki__open {
        display: inline-flex;
        align-items: center;
        min-height: 44px;
        padding: 0 1rem;
        border-radius: 10px;
        background: var(--sf-ember, #dc481b);
        color: #fff;
        font-weight: 600;
        text-decoration: none;
      }
      .wiki__search {
        margin: 1.25rem 0 0.75rem;
      }
      .wiki__search label {
        display: block;
        font-weight: 600;
        margin-bottom: 0.25rem;
      }
      .wiki__search input {
        width: 100%;
        box-sizing: border-box;
        min-height: 48px;
        padding: 0 0.9rem;
        border: 1px solid var(--sf-line, #d9d3c7);
        border-radius: 12px;
        font: inherit;
        font-size: 1rem;
      }
      .wiki__chips {
        display: flex;
        flex-wrap: wrap;
        gap: 0.4rem;
      }
      .wiki__section {
        margin-top: 2rem;
        font-size: 1.3rem;
      }
      .wiki__section small {
        font-weight: 400;
        font-size: 0.9rem;
        color: var(--sf-ink-3, #6b655d);
      }
      .wiki__group {
        margin: 1.25rem 0 0.5rem;
        font-size: 1rem;
        color: var(--sf-ink-2, #4a4540);
      }
      .wiki__cards {
        list-style: none;
        margin: 0;
        padding: 0;
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(15.5rem, 1fr));
        gap: 0.6rem;
      }
      .wiki__card {
        display: flex;
        flex-direction: column;
        gap: 0.25rem;
        height: 100%;
        box-sizing: border-box;
        padding: 0.85rem 1rem;
        border: 1px solid var(--sf-line, #e5e0d6);
        border-radius: 12px;
        background: var(--sf-surface, #fff);
        color: inherit;
        text-decoration: none;
      }
      .wiki__card:hover,
      .wiki__card:focus-visible {
        border-color: var(--sf-ember, #dc481b);
      }
      .wiki__card span {
        font-size: 0.92rem;
        color: var(--sf-ink-3, #6b655d);
      }
      .wiki__card .wiki__tag {
        align-self: flex-start;
        padding: 0 0.5rem;
        border-radius: 999px;
        background: #fff4d6;
        color: #7a5600;
        font-size: 0.8rem;
        font-weight: 600;
      }
      .wiki__coming {
        padding: 0.9rem 1rem;
        border-radius: 12px;
        background: #fff4d6;
        color: #5c4100;
      }
      .wiki__step {
        margin-top: 2rem;
      }
      .wiki__step h2,
      .wiki__tips h2 {
        font-size: 1.15rem;
      }
      .wiki img {
        display: block;
        width: 100%;
        height: auto;
        max-height: 36rem;
        object-fit: contain;
        object-position: left top;
        border: 1px solid var(--sf-line, #e5e0d6);
        border-radius: 12px;
        background: #fff;
      }
      .wiki__tips {
        margin-top: 2rem;
        padding: 0.5rem 1.25rem 0.75rem;
        border-left: 4px solid var(--sf-ember, #dc481b);
        background: var(--sf-surface-2, #faf7f2);
        border-radius: 0 12px 12px 0;
      }
      .wiki details {
        padding: 0.4rem 0;
        border-bottom: 1px solid var(--sf-line, #e5e0d6);
      }
      .wiki summary {
        min-height: 44px;
        display: flex;
        align-items: center;
        cursor: pointer;
        font-weight: 600;
      }
      .wiki__stuck {
        margin-top: 2.5rem;
        color: var(--sf-ink-3, #6b655d);
      }
    `,
  ],
})
export class WikiComponent {
  private readonly doc = inject(DOCUMENT);

  readonly book = input.required<WikiBook>();
  /** Article to show; empty shows the wiki home. */
  readonly slug = input<string | undefined>(undefined);
  /** Starting search text (route query ?q=). */
  readonly q = input<string | undefined>(undefined);

  protected readonly lang = signal<WikiLang>(this.startLang());
  protected readonly query = signal('');
  protected readonly category = signal<string | null>(null);
  protected readonly ui = computed(() => UI[this.lang()]);

  constructor() {
    effect(() => {
      const q = this.q();
      if (q) this.query.set(q);
    });
    // A new article starts at the top of the page.
    effect(() => {
      this.slug();
      this.doc.documentElement.scrollTop = 0;
      if (this.doc.body) this.doc.body.scrollTop = 0;
    });
  }

  protected readonly article = computed<WikiArticle | undefined>(() =>
    this.book().articles.find((a) => a.slug === this.slug()),
  );

  protected readonly articles = computed(() => {
    const cat = this.category();
    return searchWikiArticles(this.book(), this.lang(), this.query()).filter(
      (a) => !cat || a.category === cat,
    );
  });

  protected readonly groups = computed(() => {
    const list = this.articles();
    const searching = this.query().trim().length > 0;
    if (searching) return [{ key: 'hits', name: '', articles: list }];
    return this.book()
      .categories.map((c) => ({
        key: c.key,
        name: c[this.lang()],
        articles: list.filter((a) => a.category === c.key),
      }))
      .filter((g) => g.articles.length);
  });

  protected readonly faqs = computed<readonly WikiFaq[]>(() => {
    const cat = this.category();
    return searchWikiFaqs(this.book(), this.lang(), this.query()).filter(
      (f) => !cat || f.category === cat,
    );
  });

  protected readonly relatedFaqs = computed<readonly WikiFaq[]>(() => {
    const a = this.article();
    if (!a) return [];
    const exact = this.book().faqs.filter((f) => f.slug === a.slug);
    return exact.length ? exact : [];
  });

  protected categoryName(key: string): string {
    return this.book().categories.find((c) => c.key === key)?.[this.lang()] ?? '';
  }

  protected setLang(lang: WikiLang): void {
    this.lang.set(lang);
    try {
      this.doc.defaultView?.localStorage?.setItem(LANG_KEY, lang);
    } catch {
      /* storage blocked: the choice lasts for this page only */
    }
  }

  private startLang(): WikiLang {
    try {
      const saved = this.doc.defaultView?.localStorage?.getItem(LANG_KEY);
      if (saved === 'en' || saved === 'es') return saved;
    } catch {
      /* ignore */
    }
    return (this.doc.documentElement.lang || '').startsWith('es') ? 'es' : 'en';
  }
}
