import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  effect,
  inject,
  signal,
} from '@angular/core';
import { DOCUMENT } from '@angular/common';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { map } from 'rxjs';
import { RevealDirective } from '../components/motion.directives';
import { SeoService } from '../core/seo.service';
import { SITE } from '../core/site-content';
import {
  HELP_ARTICLES,
  HELP_AUDIENCES,
  HELP_LANGS,
  HELP_UI,
  type HelpAudience,
  type HelpLang,
  asHelpLang,
  helpLink,
  searchArticles,
} from '../core/help-articles';

/** Help center: every how-to article, by audience, searchable, in English or Spanish. */
@Component({
  selector: 'sf-help-center',
  standalone: true,
  imports: [RouterLink, RevealDirective],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="band band--dark support-hero">
      <img class="demo-page__bg" [src]="site + '/crew-huddle.webp'" alt="" aria-hidden="true" />
      <div class="site-wrap support-hero__inner" sfReveal>
        <nav class="help-crumbs" aria-label="Breadcrumb">
          <a routerLink="/support">Support</a>
          <span aria-hidden="true">/</span>
          <span aria-current="page">{{ ui().eyebrow }}</span>
        </nav>
        <div class="help-head">
          <div>
            <p class="eyebrow">{{ ui().eyebrow }}</p>
            <h1 class="section-title">{{ ui().heading }}</h1>
            <p class="section-lede">{{ ui().lede }}</p>
          </div>
          <div class="help-lang" role="group" [attr.aria-label]="ui().language">
            @for (l of langs; track l) {
              <a
                class="help-lang__btn"
                [routerLink]="link(l)"
                [attr.aria-current]="l === lang() ? 'true' : null"
                [attr.hreflang]="l"
                [attr.lang]="l"
                >{{ l === 'en' ? 'English' : 'Español' }}</a
              >
            }
          </div>
        </div>
        <form class="help-search" role="search" (submit)="$event.preventDefault()">
          <label class="sf-visually-hidden" for="help-q">{{ ui().search }}</label>
          <input
            id="help-q"
            class="help-search__input"
            type="search"
            autocomplete="off"
            [placeholder]="ui().searchPlaceholder"
            [value]="query()"
            (input)="query.set($any($event.target).value)"
          />
        </form>
        <div class="help-filter" role="group" [attr.aria-label]="ui().eyebrow">
          <button
            type="button"
            class="help-filter__chip"
            [attr.aria-pressed]="audience() === null"
            (click)="audience.set(null)"
          >
            {{ ui().all }}
          </button>
          @for (a of audiences; track a.id) {
            <button
              type="button"
              class="help-filter__chip"
              [attr.aria-pressed]="audience() === a.id"
              (click)="audience.set(a.id)"
            >
              {{ a[lang()].name }}
            </button>
          }
        </div>
      </div>
    </section>

    <section class="band band--cream" [attr.lang]="lang()">
      <div class="site-wrap">
        <p class="sf-visually-hidden" aria-live="polite">
          {{ results().length }} {{ lang() === 'es' ? 'artículos' : 'articles' }}
        </p>
        @if (query().trim()) {
          @if (results().length) {
            <ul class="help-cards">
              @for (a of results(); track a.slug) {
                <li>
                  <a class="help-card" [routerLink]="link(lang(), a.slug)">
                    <span class="help-card__aud">{{ audienceName(a.audience) }}</span>
                    <strong>{{ a[lang()].title }}</strong>
                    <span>{{ a[lang()].summary }}</span>
                  </a>
                </li>
              }
            </ul>
          } @else {
            <p class="help-none">
              {{ ui().none }} <a routerLink="/support" fragment="request">{{ ui().request }}</a>
            </p>
          }
        } @else {
          @for (group of groups(); track group.id) {
            <section class="help-section" [id]="group.id">
              <h2 class="help-section__title">{{ group.name }}</h2>
              <p class="help-group__intro">{{ group.intro }}</p>
              <ul class="help-cards">
                @for (a of group.articles; track a.slug) {
                  <li>
                    <a class="help-card" [routerLink]="link(lang(), a.slug)">
                      <strong>{{ a[lang()].title }}</strong>
                      <span>{{ a[lang()].summary }}</span>
                      <span class="help-card__min">{{ a.minutes }} {{ ui().minutes }}</span>
                    </a>
                  </li>
                }
              </ul>
            </section>
          }
        }
        <div class="help-stuck">
          <strong>{{ ui().stillStuck }}</strong>
          <span>{{ ui().stillStuckBody }}</span>
          <a
            class="site-btn site-btn--ember site-btn--sm"
            routerLink="/support"
            fragment="request"
            >{{ ui().request }}</a
          >
        </div>
      </div>
    </section>
  `,
})
export class HelpCenterComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly seo = inject(SeoService);
  private readonly doc = inject(DOCUMENT);
  protected readonly site = SITE;
  protected readonly langs = HELP_LANGS;
  protected readonly link = helpLink;
  protected readonly audiences = HELP_AUDIENCES;

  protected readonly lang = toSignal(this.route.data.pipe(map((d) => asHelpLang(d['lang']))), {
    initialValue: 'en' as HelpLang,
  });
  protected readonly ui = computed(() => HELP_UI[this.lang()]);
  protected readonly query = signal('');
  protected readonly audience = signal<HelpAudience | null>(null);

  protected readonly results = computed(() =>
    searchArticles(this.query(), this.lang(), this.audience()),
  );

  protected readonly groups = computed(() => {
    const lang = this.lang();
    const only = this.audience();
    return HELP_AUDIENCES.filter((a) => !only || a.id === only).map((a) => ({
      id: a.id,
      name: a[lang].name,
      intro: a[lang].intro,
      articles: HELP_ARTICLES.filter((x) => x.audience === a.id),
    }));
  });

  constructor() {
    // Seed the audience filter from #learners / #admins / #instructors links.
    const frag = this.route.snapshot.fragment;
    if (frag && HELP_AUDIENCES.some((a) => a.id === frag)) {
      this.audience.set(frag as HelpAudience);
    }
    effect(() => {
      const lang = this.lang();
      const es = lang === 'es';
      this.seo.setSeo({
        title: es ? 'Centro de ayuda — Soteria Forge' : 'Help center — Soteria Forge',
        description: es
          ? 'Guías paso a paso de Soteria Forge para estudiantes, administradores de formación e instructores.'
          : 'Step-by-step Soteria Forge guides for learners, training admins and instructors.',
        path: es ? '/support/help/es' : '/support/help',
      });
      this.doc.documentElement.lang = lang;
    });
    inject(DestroyRef).onDestroy(() => (this.doc.documentElement.lang = 'en'));
  }

  protected audienceName(id: HelpAudience): string {
    return HELP_AUDIENCES.find((a) => a.id === id)?.[this.lang()].name ?? '';
  }
}
