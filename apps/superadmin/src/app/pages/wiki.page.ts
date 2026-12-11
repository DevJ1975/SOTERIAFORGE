import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { CONSOLE_WIKI, WikiComponent } from '@assurance/tenant';

/** /wiki and /wiki/:slug: how-to guides with screenshots and FAQs, in English and Spanish. */
@Component({
  selector: 'assurance-superadmin-wiki-page',
  standalone: true,
  imports: [WikiComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<assurance-wiki [book]="book" [slug]="slug()" [q]="q()" />`,
})
export class WikiPageComponent {
  protected readonly book = CONSOLE_WIKI;
  /** Route param (withComponentInputBinding). */
  readonly slug = input<string | undefined>(undefined);
  /** Query param ?q= starts the search. */
  readonly q = input<string | undefined>(undefined);
}
