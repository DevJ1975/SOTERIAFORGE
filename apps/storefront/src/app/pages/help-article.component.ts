import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  effect,
  inject,
} from '@angular/core';
import { DOCUMENT } from '@angular/common';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { map } from 'rxjs';
import { SeoService } from '../core/seo.service';
import {
  HELP_ARTICLES,
  HELP_AUDIENCES,
  HELP_LANGS,
  HELP_UI,
  type HelpLang,
  asHelpLang,
  helpLink,
  findArticle,
} from '../core/help-articles';

/** One help article (/support/help/:slug), English, or Spanish at /support/help/es/:slug. */
@Component({
  selector: 'sf-help-article',
  standalone: true,
  imports: [RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="band band--cream help-article-band">
      <div class="site-wrap help-article-wrap">
        <nav class="help-crumbs help-crumbs--light" aria-label="Breadcrumb">
          <a routerLink="/support">Support</a>
          <span aria-hidden="true">/</span>
          <a [routerLink]="link(lang())">{{ ui().eyebrow }}</a>
        </nav>
        @if (article(); as a) {
          <article class="help-article" [attr.lang]="lang()">
            <div class="help-article__top">
              <p class="eyebrow">{{ audienceName() }} · {{ a.minutes }} {{ ui().minutes }}</p>
              <div
                class="help-lang help-lang--light"
                role="group"
                [attr.aria-label]="ui().language"
              >
                @for (l of langs; track l) {
                  <a
                    class="help-lang__btn"
                    [routerLink]="link(l, a.slug)"
                    [attr.aria-current]="l === lang() ? 'true' : null"
                    [attr.hreflang]="l"
                    [attr.lang]="l"
                    >{{ l === 'en' ? 'English' : 'Español' }}</a
                  >
                }
              </div>
            </div>
            <h1 class="help-article__title">{{ text()!.title }}</h1>
            <p class="help-article__summary">{{ text()!.summary }}</p>

            <h2 class="help-article__h2">{{ ui().steps }}</h2>
            <ol class="help-steps">
              @for (step of text()!.steps; track $index) {
                <li>{{ step }}</li>
              }
            </ol>

            @if (text()!.tips?.length) {
              <aside class="help-tips">
                <h2 class="help-article__h2">{{ ui().tips }}</h2>
                <ul class="ticks">
                  @for (tip of text()!.tips; track $index) {
                    <li>{{ tip }}</li>
                  }
                </ul>
              </aside>
            }
          </article>

          @if (related().length) {
            <section class="help-related" [attr.lang]="lang()">
              <h2 class="help-article__h2">{{ ui().related }} {{ audienceName() }}</h2>
              <ul class="help-cards help-cards--tight">
                @for (r of related(); track r.slug) {
                  <li>
                    <a class="help-card" [routerLink]="link(lang(), r.slug)">
                      <strong>{{ r[lang()].title }}</strong>
                      <span>{{ r[lang()].summary }}</span>
                    </a>
                  </li>
                }
              </ul>
            </section>
          }
        } @else {
          <p class="help-none">
            {{ ui().notFound }}
            <a [routerLink]="link(lang())">{{ ui().back }}</a>
          </p>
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
export class HelpArticleComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly seo = inject(SeoService);
  private readonly doc = inject(DOCUMENT);
  protected readonly langs = HELP_LANGS;
  protected readonly link = helpLink;

  private readonly slug = toSignal(this.route.paramMap.pipe(map((p) => p.get('slug') ?? '')), {
    initialValue: '',
  });
  protected readonly lang = toSignal(this.route.data.pipe(map((d) => asHelpLang(d['lang']))), {
    initialValue: 'en' as HelpLang,
  });
  protected readonly ui = computed(() => HELP_UI[this.lang()]);
  protected readonly article = computed(() => findArticle(this.slug()));
  protected readonly text = computed(() => this.article()?.[this.lang()]);
  protected readonly audienceName = computed(() => {
    const a = this.article();
    return (a && HELP_AUDIENCES.find((x) => x.id === a.audience)?.[this.lang()].name) ?? '';
  });
  protected readonly related = computed(() => {
    const a = this.article();
    return a ? HELP_ARTICLES.filter((x) => x.audience === a.audience && x.slug !== a.slug) : [];
  });

  constructor() {
    effect(() => {
      const a = this.article();
      const lang = this.lang();
      const t = a?.[lang];
      const path = helpLink(lang, a?.slug).join('/').replace('//', '/');
      this.seo.setSeo({
        title: `${t?.title ?? HELP_UI[lang].notFound} — Soteria Forge`,
        description: t?.summary ?? HELP_UI[lang].lede,
        path,
        type: 'article',
      });
      this.doc.documentElement.lang = lang;
    });
    inject(DestroyRef).onDestroy(() => (this.doc.documentElement.lang = 'en'));
  }
}
