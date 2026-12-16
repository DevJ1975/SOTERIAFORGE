import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { LoopVideoComponent } from '../components/loop-video.component';
import { CATALOG_COURSES, STATUS_LABEL } from '../core/catalog-data';
import { SeoService } from '../core/seo.service';

// The course list is static (see core/catalog-data.ts), so the whole page renders on the
// server with no data fetching. The homepage "#library" section reads the same list, which
// is why the two can never disagree about what is available now and what is coming.

@Component({
  selector: 'assurance-catalog',
  standalone: true,
  imports: [RouterLink, LoopVideoComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="catalog">
      <p class="eyebrow">Soteria Forge</p>
      <h1>Course catalog</h1>
      <p class="catalog__intro">
        Every course is narrated, hands-on and built photo-first, with a Listen button on every
        activity and question. Courses are assigned by your organization: tell us what your team
        needs and we will set you up.
      </p>

      <h2 class="catalog__heading">Available now</h2>
      <ul class="catalog__grid">
        @for (course of available; track course.id) {
          <li class="catalog__card">
            <div class="catalog__media">
              <sf-loop-video [src]="course.trailer" [label]="course.trailerLabel" ratio="16 / 9" />
              <span class="catalog__status catalog__status--now">{{ label[course.status] }}</span>
            </div>
            <div class="catalog__body">
              <p class="catalog__aud">{{ course.audience }}</p>
              <h3>{{ course.title }}</h3>
              <p>{{ course.description }}</p>
              <ul class="catalog__facts" aria-label="Course facts">
                @for (f of course.facts; track f) {
                  <li>{{ f }}</li>
                }
              </ul>
              <p class="catalog__covers">{{ course.covers }}</p>
              <a
                class="catalog__request"
                routerLink="/contact"
                [queryParams]="{ course: course.id }"
                >Request access</a
              >
            </div>
          </li>
        }
      </ul>

      <h2 class="catalog__heading">Coming soon</h2>
      <p class="catalog__intro">
        Built and in final review. Ask for early access and we will tell you when each one lands.
      </p>
      <ul class="catalog__grid">
        @for (course of comingSoon; track course.id) {
          <li class="catalog__card">
            <div class="catalog__media">
              <sf-loop-video [src]="course.trailer" [label]="course.trailerLabel" ratio="16 / 9" />
              <span class="catalog__status">{{ label[course.status] }}</span>
            </div>
            <div class="catalog__body">
              <p class="catalog__aud">{{ course.audience }}</p>
              <h3>{{ course.title }}</h3>
              <p>{{ course.description }}</p>
              <ul class="catalog__facts" aria-label="Course facts">
                @for (f of course.facts; track f) {
                  <li>{{ f }}</li>
                }
              </ul>
              <p class="catalog__covers">{{ course.covers }}</p>
              <a
                class="catalog__request"
                routerLink="/contact"
                [queryParams]="{ course: course.id }"
                >Ask for early access</a
              >
            </div>
          </li>
        }
      </ul>
      <p class="catalog__note">
        None of these courses is an OSHA Outreach course, and none issues an OSHA 10 or OSHA 30
        card. Learners get a Soteria Forge certificate with a QR code anyone can check.
      </p>
    </section>
  `,
  styles: [
    `
      .catalog {
        max-width: 72rem;
        margin: clamp(1.5rem, 5vw, 3rem) auto;
        padding: 0 1rem;
      }
      .catalog h1 {
        margin: 0.25rem 0 0.75rem;
        font-size: clamp(1.75rem, 5vw, 2.75rem);
        line-height: 1.15;
      }
      .catalog__intro,
      .catalog__note {
        max-width: 46rem;
        color: #5a616c;
      }
      .catalog__heading {
        margin: 2.5rem 0 1rem;
        font-size: clamp(1.25rem, 3vw, 1.6rem);
      }
      .catalog__grid {
        list-style: none;
        margin: 0;
        padding: 0;
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(min(20rem, 100%), 1fr));
        gap: 1.25rem;
      }
      .catalog__card {
        display: flex;
        flex-direction: column;
        overflow: hidden;
        border-radius: 18px;
        background: #fff;
        border: 1px solid #e7e1d6;
        box-shadow: 0 10px 30px rgba(20, 23, 28, 0.06);
      }
      .catalog__media {
        position: relative;
      }
      .catalog__status {
        position: absolute;
        top: 0.6rem;
        left: 0.6rem;
        padding: 0.25rem 0.6rem;
        border-radius: 999px;
        background: rgba(20, 23, 28, 0.8);
        color: #fff;
        font-size: 0.75rem;
        font-weight: 700;
        letter-spacing: 0.06em;
        text-transform: uppercase;
      }
      .catalog__status--now {
        background: #1f7a4d;
      }
      .catalog__body {
        display: flex;
        flex: 1;
        flex-direction: column;
        padding: 1rem 1.1rem 1.1rem;
      }
      .catalog__body h3 {
        margin: 0.2rem 0 0.4rem;
        font-size: 1.15rem;
      }
      .catalog__body > p {
        margin: 0 0 0.6rem;
      }
      .catalog__aud {
        color: #b4471a;
        font-size: 0.8rem;
        font-weight: 700;
        letter-spacing: 0.04em;
        text-transform: uppercase;
      }
      .catalog__facts {
        list-style: none;
        display: flex;
        flex-wrap: wrap;
        gap: 0.4rem;
        margin: 0 0 0.6rem;
        padding: 0;
      }
      .catalog__facts li {
        padding: 0.2rem 0.55rem;
        border-radius: 999px;
        background: #f4efe6;
        font-size: 0.8rem;
      }
      p.catalog__covers {
        color: #5a616c;
        font-size: 0.85rem;
      }
      .catalog__request {
        display: inline-flex;
        align-items: center;
        min-height: 44px;
        margin-top: auto;
        font-weight: 600;
      }
    `,
  ],
})
export class CatalogComponent {
  protected readonly available = CATALOG_COURSES.filter((c) => c.status === 'available');
  protected readonly comingSoon = CATALOG_COURSES.filter((c) => c.status === 'coming-soon');
  protected readonly label = STATUS_LABEL;

  constructor() {
    inject(SeoService).setSeo({
      title: 'Safety Course Catalog | Soteria Forge',
      description:
        'Soteria Forge safety courses: Forge Manufacturing, Forklift Operator, Hazard Communication and Hospitality Safety, with heat illness, workplace violence, warehouse and construction coming soon.',
      path: '/catalog',
      type: 'website',
    });
  }
}
