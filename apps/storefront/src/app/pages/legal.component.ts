import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { SeoService } from '../core/seo.service';
import {
  LEGAL_CONTACT,
  LEGAL_DOCS,
  LEGAL_DRAFT,
  LEGAL_LINKS,
  LEGAL_UPDATED,
  type LegalDoc,
  type LegalDocKey,
} from './legal-content';

/**
 * `/terms`, `/privacy`, `/dpa` and `/subprocessors`: which one comes from the
 * route's `data.doc`.
 */
@Component({
  selector: 'assurance-legal',
  standalone: true,
  imports: [RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <article class="legal">
      <h1>{{ doc.title }}</h1>
      <p class="legal__meta">Last updated {{ updated }}</p>
      @if (draft) {
        <p class="legal__draft" role="note">
          Draft for review. This text has not yet been approved by counsel and may change.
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
        Trainovation Technologies, LLC, Las Vegas, Nevada. Questions, privacy and data requests:
        <a [href]="'mailto:' + contactEmail">{{ contactEmail }}</a>
      </p>
      <nav class="legal__nav" aria-label="Legal documents">
        @for (link of links; track link.key) {
          <a [routerLink]="'/' + link.key" [attr.aria-current]="link.key === key ? 'page' : null">{{
            link.label
          }}</a>
        }
      </nav>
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
      .legal__nav {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem 1.25rem;
        margin-top: 2.5rem;
        padding-top: 1rem;
        border-top: 1px solid rgb(0 0 0 / 0.12);
      }
      .legal__nav a[aria-current='page'] {
        font-weight: 600;
        text-decoration: none;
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
  protected readonly key: LegalDocKey = docKey(inject(ActivatedRoute).snapshot.data['doc']);
  protected readonly doc: LegalDoc = LEGAL_DOCS[this.key];
  protected readonly draft = LEGAL_DRAFT;
  protected readonly updated = LEGAL_UPDATED;
  protected readonly contactEmail = LEGAL_CONTACT;
  protected readonly links = LEGAL_LINKS;

  constructor() {
    inject(SeoService).setSeo({
      title: `${this.doc.title} — Soteria Forge`,
      description: this.doc.description,
      path: `/${this.key}`,
      type: 'website',
    });
  }

  protected isList(para: string | readonly string[]): para is readonly string[] {
    return typeof para !== 'string';
  }
}

function docKey(value: unknown): LegalDocKey {
  return typeof value === 'string' && value in LEGAL_DOCS ? (value as LegalDocKey) : 'privacy';
}
