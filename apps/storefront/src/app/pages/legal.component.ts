import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { SeoService } from '../core/seo.service';
import {
  LEGAL_DRAFT,
  LEGAL_UPDATED,
  PRIVACY_POLICY,
  TERMS_OF_SERVICE,
  type LegalDoc,
} from './legal-content';

/** `/privacy` and `/terms`: which one comes from the route's `data.doc`. */
import { SUPPORT_EMAIL } from '../core/support-content';
@Component({
  selector: 'assurance-legal',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <article class="legal">
      <h1>{{ doc.title }}</h1>
      <p class="legal__meta">Last updated {{ updated }}</p>
      @if (draft) {
        <p class="legal__draft" role="note">
          Draft for review. This text has not yet been approved and may change.
        </p>
      }
      @for (section of doc.sections; track section.heading) {
        <h2>{{ section.heading }}</h2>
        @for (para of section.body; track $index) {
          @if (isList(para)) {
            <ul>
              @for (item of para; track $index) {
                <li>{{ item }}</li>
              }
            </ul>
          } @else {
            <p>{{ para }}</p>
          }
        }
      }
      <h2>Contact</h2>
      <p>
        Questions or requests: <a [href]="'mailto:' + contactEmail">{{ contactEmail }}</a>
      </p>
    </article>
  `,
  styles: [
    `
      .legal {
        max-width: 44rem;
        margin: clamp(1.5rem, 6vw, 3rem) auto;
        padding: 0 1rem;
        line-height: 1.6;
      }
      .legal h1 {
        font-size: clamp(1.75rem, 5vw, 2.25rem);
        margin-bottom: 0.25rem;
      }
      .legal h2 {
        font-size: 1.2rem;
        margin: 1.75rem 0 0.5rem;
      }
      .legal__meta {
        opacity: 0.7;
        margin-top: 0;
      }
      .legal__draft {
        padding: 0.75rem 1rem;
        border-left: 4px solid var(--sf-ember);
        background: rgb(0 0 0 / 0.04);
      }
    `,
  ],
})
export class LegalComponent {
  protected readonly doc: LegalDoc =
    inject(ActivatedRoute).snapshot.data['doc'] === 'terms' ? TERMS_OF_SERVICE : PRIVACY_POLICY;
  protected readonly draft = LEGAL_DRAFT;
  protected readonly updated = LEGAL_UPDATED;
  /** Privacy and terms questions go to support, not sales. */
  protected readonly contactEmail = SUPPORT_EMAIL;

  constructor() {
    inject(SeoService).setSeo({
      title: `${this.doc.title} — Soteria Forge`,
      description: this.doc.description,
      path: this.doc === TERMS_OF_SERVICE ? '/terms' : '/privacy',
      type: 'website',
    });
  }

  protected isList(para: string | readonly string[]): para is readonly string[] {
    return typeof para !== 'string';
  }
}
