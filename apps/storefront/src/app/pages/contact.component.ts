import { ChangeDetectionStrategy, Component, inject, input } from '@angular/core';
import { DemoFormComponent } from '../components/demo-form.component';
import { RevealDirective } from '../components/motion.directives';
import { SITE } from '../core/site-content';
import { SeoService } from '../core/seo.service';

export { TEAM_SIZES } from '../components/demo-form.component';

/**
 * Book a demo (also /contact): the form goes to the Forge API, which stores the lead
 * and syncs it to GoHighLevel. A free 90-day trial follows the demo.
 */
@Component({
  selector: 'assurance-contact',
  standalone: true,
  imports: [DemoFormComponent, RevealDirective],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="band band--dark demo-page">
      <img class="demo-page__bg" [src]="site + '/live-class.webp'" alt="" aria-hidden="true" />
      <div class="site-wrap demo-split">
        <div class="demo-split__pitch" sfReveal>
          <p class="eyebrow">Book a demo · Free 90-day trial</p>
          <h1 class="section-title">See Soteria Forge on your own use case.</h1>
          <ol class="steps">
            <li>
              <strong>30-minute live demo.</strong> Simulator, live classes, matrix and reports, on
              your training.
            </li>
            <li>
              <strong>Your free 90-day trial.</strong> Full access for your team, with setup help.
            </li>
            <li>
              <strong>First course live.</strong> Import what you have or start from our safety
              library.
            </li>
          </ol>
        </div>
        <div class="demo-split__card" sfReveal="120">
          <h2 class="demo-split__card-title">Request your demo</h2>
          <sf-demo-form [course]="course()" />
        </div>
      </div>
    </section>
  `,
})
export class ContactComponent {
  protected readonly site = SITE;
  /** `?course=<catalog id>` from a catalog card. */
  readonly course = input<string>();

  constructor() {
    inject(SeoService).setSeo({
      title: 'Book a demo — Soteria Forge',
      description:
        'Book a 30-minute live demo of Soteria Forge safety training on your own use case. Your team gets a free 90-day trial after the demo, no credit card.',
      path: '/demo',
      type: 'website',
    });
  }
}
