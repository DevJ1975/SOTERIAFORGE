import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { ASSURANCE_ENV } from '@assurance/auth';

/** The legal pages hosted on the public site (storefront), in footer order. */
export const LEGAL_PAGES: readonly { readonly path: string; readonly label: string }[] = [
  { path: '/terms', label: 'Terms' },
  { path: '/privacy', label: 'Privacy' },
  { path: '/dpa', label: 'DPA' },
  { path: '/subprocessors', label: 'Subprocessors' },
];

/** `https://<rootDomain>` for the public site, or null on localhost (no storefront there). */
export function legalBase(rootDomain: string | undefined): string | null {
  if (!rootDomain || rootDomain === 'localhost') return null;
  return `https://${rootDomain}`;
}

/**
 * Links to the terms, privacy policy, DPA and subprocessor list on the public
 * site. Used in the sign-in shell and in the footers of the learner, admin and
 * superadmin apps. Renders nothing when there is no public site (localhost).
 */
@Component({
  selector: 'sf-legal-links',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (base; as b) {
      <nav class="sf-legal-links" aria-label="Legal">
        @for (page of pages; track page.path) {
          <a [href]="b + page.path" target="_blank" rel="noopener">{{ page.label }}</a>
        }
      </nav>
    }
  `,
  styles: [
    `
      :host {
        display: contents;
      }
      .sf-legal-links {
        display: flex;
        flex-wrap: wrap;
        gap: 0.25rem var(--sf-space-4, 1rem);
        font-size: var(--sf-text-sm, 0.875rem);
      }
      .sf-legal-links a {
        color: inherit;
      }
    `,
  ],
})
export class LegalLinksComponent {
  protected readonly base = legalBase(inject(ASSURANCE_ENV, { optional: true })?.rootDomain);
  protected readonly pages = LEGAL_PAGES;
}
