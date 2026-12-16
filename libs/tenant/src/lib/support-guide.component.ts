import { DOCUMENT } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, input, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { orDefault } from './support-inputs';
import { type GuideAudience, type GuideLang, SUPPORT_GUIDES } from './support-guide-content';
import { IDEAS_GUIDES } from './ideas-guide-content';

/** Which how-to guide this page shows. Routes pass it as `data: { topic }`. */
export type GuideTopic = 'support' | 'ideas';

const GUIDES = { support: SUPPORT_GUIDES, ideas: IDEAS_GUIDES } as const;

/**
 * A step-by-step how-to guide, with a screenshot per step, in English or Spanish.
 * Started as the support guide; the Ideas board guide uses the same page (`topic`).
 */
@Component({
  selector: 'assurance-support-guide',
  standalone: true,
  imports: [RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <article class="sguide" [attr.lang]="lang()">
      <a class="sguide__back" [routerLink]="backLink()">← {{ backLabel() }}</a>
      <div class="sguide__lang" role="group" aria-label="Language / Idioma">
        <button type="button" [attr.aria-pressed]="lang() === 'en'" (click)="lang.set('en')">
          English
        </button>
        <button type="button" [attr.aria-pressed]="lang() === 'es'" (click)="lang.set('es')">
          Español
        </button>
      </div>
      <h1>{{ guide().title }}</h1>
      <p class="sguide__intro">{{ guide().intro }}</p>
      @for (step of guide().steps; track step.title) {
        <section class="sguide__step">
          <h2>{{ step.title }}</h2>
          @for (p of step.text; track $index) {
            <p>{{ p }}</p>
          }
          @if (step.shot) {
            <img
              [src]="assetBase() + '/' + step.shot"
              [alt]="step.alt ?? ''"
              loading="lazy"
              decoding="async"
            />
          }
        </section>
      }
      <section class="sguide__step">
        <h2>{{ guide().statusTitle }}</h2>
        <dl class="sguide__statuses">
          @for (s of guide().statuses; track s.name) {
            <dt>{{ s.name }}</dt>
            <dd>{{ s.meaning }}</dd>
          }
        </dl>
      </section>
      <section class="sguide__step">
        <h2>{{ guide().faqTitle }}</h2>
        @for (f of guide().faq; track f.q) {
          <details>
            <summary>{{ f.q }}</summary>
            <p>{{ f.a }}</p>
          </details>
        }
      </section>
    </article>
  `,
  styles: [
    `
      .sguide {
        max-width: 48rem;
        margin: 1.5rem auto;
        padding: 0 1rem;
        line-height: 1.55;
      }
      .sguide__back {
        display: inline-block;
        min-height: 44px;
        line-height: 44px;
        font-weight: 600;
      }
      .sguide__lang {
        float: right;
        display: flex;
        gap: 0.25rem;
      }
      .sguide__lang button {
        min-height: 44px;
        padding: 0 0.75rem;
        border: 1px solid var(--sf-line, #e5e0d6);
        border-radius: 10px;
        background: var(--sf-surface, #fff);
        font: inherit;
        cursor: pointer;
      }
      .sguide__lang [aria-pressed='true'] {
        background: var(--sf-ember-soft, #fde4da);
        border-color: var(--sf-ember, #dc481b);
        font-weight: 600;
      }
      .sguide h1 {
        clear: both;
        font-size: clamp(1.4rem, 4.5vw, 2rem);
      }
      .sguide__step {
        margin-top: 2rem;
      }
      .sguide__step h2 {
        font-size: 1.15rem;
      }
      .sguide img {
        display: block;
        width: 100%;
        height: auto;
        max-height: 34rem;
        object-fit: contain;
        object-position: left top;
        border: 1px solid var(--sf-line, #e5e0d6);
        border-radius: 12px;
        background: #fff;
      }
      .sguide__statuses dt {
        font-weight: 700;
        margin-top: 0.5rem;
      }
      .sguide__statuses dd {
        margin: 0;
      }
      .sguide details {
        padding: 0.5rem 0;
        border-bottom: 1px solid var(--sf-line, #e5e0d6);
      }
      .sguide summary {
        min-height: 44px;
        display: flex;
        align-items: center;
        cursor: pointer;
        font-weight: 600;
      }
    `,
  ],
})
export class SupportGuideComponent {
  readonly audience = input<GuideAudience, GuideAudience | undefined>('learner', {
    transform: (v) => v ?? 'learner',
  });
  readonly topic = input<GuideTopic, GuideTopic | undefined>('support', {
    transform: (v) => v ?? 'support',
  });
  readonly backLink = input('/support', { transform: orDefault('/support') });
  readonly backLabel = input('Support', { transform: orDefault('Support') });
  readonly assetBase = input('assets/support-guide', {
    transform: orDefault('assets/support-guide'),
  });

  protected readonly lang = signal<GuideLang>(
    (inject(DOCUMENT).documentElement.lang || '').startsWith('es') ? 'es' : 'en',
  );
  protected readonly guide = computed(() => GUIDES[this.topic()][this.audience()][this.lang()]);
}
