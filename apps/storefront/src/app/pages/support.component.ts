import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { OtisDock } from '../components/otis-dock.service';
import { RevealDirective } from '../components/motion.directives';
import { SupportFormComponent } from '../components/support-form.component';
import { SeoService } from '../core/seo.service';
import { SITE } from '../core/site-content';
import { HELP_GROUPS, SUPPORT_EMAIL, SUPPORT_FAQ } from '../core/support-content';

/** Support: quick routes, help topics for learners and admins, FAQ and a request form. */
@Component({
  selector: 'sf-support',
  standalone: true,
  imports: [RouterLink, RevealDirective, SupportFormComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="band band--dark support-hero">
      <img class="demo-page__bg" [src]="site + '/crew-huddle.webp'" alt="" aria-hidden="true" />
      <div class="site-wrap support-hero__inner" sfReveal>
        <p class="eyebrow">Support</p>
        <h1 class="section-title">How can we help?</h1>
        <p class="section-lede">
          Answers for learners and training admins, and a real person when you need one.
        </p>
        <ul class="support-quick">
          <li>
            <a routerLink="/login" class="support-quick__card">
              <strong>Student login</strong>
              <span>Find your company's Forge site and sign in.</span>
            </a>
          </li>
          <li>
            <button type="button" class="support-quick__card" (click)="dock.open()">
              <strong>Ask Otis</strong>
              <span>Quick answers about Soteria Forge, day or night.</span>
            </button>
          </li>
          <li>
            <a routerLink="/support" fragment="request" class="support-quick__card">
              <strong>Send a request</strong>
              <span>Our team replies within one business day.</span>
            </a>
          </li>
          <li>
            <a routerLink="/support/help" class="support-quick__card">
              <strong>Help center</strong>
              <span>Step-by-step guides in English and Spanish.</span>
            </a>
          </li>
          <li>
            <a [href]="'mailto:' + email" class="support-quick__card">
              <strong>Email us</strong>
              <span>{{ email }}</span>
            </a>
          </li>
        </ul>
      </div>
    </section>

    <section class="band band--cream" id="help">
      <div class="site-wrap">
        <div class="section-head" sfReveal>
          <p class="eyebrow">Help topics</p>
          <h2 class="section-title section-title--sm">Find your answer fast.</h2>
          <p class="section-lede">
            Need the full steps? The <a routerLink="/support/help">help center</a> has how-to guides
            for learners, admins and instructors, also
            <a routerLink="/support/help/es" lang="es">en español</a>.
          </p>
        </div>
        <div class="help-groups">
          @for (group of groups; track group.id) {
            <section class="help-group" [id]="group.id" sfReveal>
              <h3>{{ group.audience }}</h3>
              <p class="help-group__intro">{{ group.intro }}</p>
              @for (topic of group.topics; track topic.title) {
                <h4>{{ topic.title }}</h4>
                <ul class="ticks">
                  @for (point of topic.points; track point) {
                    <li>{{ point }}</li>
                  }
                </ul>
              }
            </section>
          }
        </div>
      </div>
    </section>

    <section class="band band--cream support-faq" id="faq">
      <div class="site-wrap">
        <div class="section-head section-head--center" sfReveal>
          <p class="eyebrow">FAQ</p>
          <h2 class="section-title section-title--sm">Common questions</h2>
        </div>
        <div class="faq" sfReveal>
          @for (item of faq; track item.q) {
            <details class="faq__item">
              <summary>{{ item.q }}</summary>
              <p>{{ item.a }}</p>
            </details>
          }
        </div>
      </div>
    </section>

    <section class="band band--dark" id="request">
      <div class="site-wrap demo-split">
        <div class="demo-split__pitch" sfReveal>
          <p class="eyebrow">Contact support</p>
          <h2 class="section-title">Still stuck? Tell us what happened.</h2>
          <ol class="steps">
            <li><strong>Send your request.</strong> Pick a topic and tell us what you saw.</li>
            <li><strong>We get back to you.</strong> Within one business day, by email.</li>
            <li>
              <strong>Learners:</strong> for a PIN or password reset, your supervisor or training
              admin is the fastest route.
            </li>
          </ol>
          <p class="demo-split__student">
            Prefer email? <a [href]="'mailto:' + email">{{ email }}</a>
          </p>
        </div>
        <div class="demo-split__card" sfReveal="120">
          <h2 class="demo-split__card-title">Support request</h2>
          <sf-support-form />
        </div>
      </div>
    </section>
  `,
})
export class SupportComponent {
  protected readonly dock = inject(OtisDock);
  protected readonly site = SITE;
  protected readonly email = SUPPORT_EMAIL;
  protected readonly groups = HELP_GROUPS;
  protected readonly faq = SUPPORT_FAQ;

  constructor() {
    inject(SeoService).setSeo({
      title: 'Support — Soteria Forge',
      description:
        'Help for Soteria Forge learners and training admins: signing in, lessons, the app, reports, FAQ and a support request form.',
      path: '/support',
      jsonLd: {
        '@context': 'https://schema.org',
        '@type': 'FAQPage',
        mainEntity: SUPPORT_FAQ.map((f) => ({
          '@type': 'Question',
          name: f.q,
          acceptedAnswer: { '@type': 'Answer', text: f.a },
        })),
      },
      type: 'website',
    });
  }
}
