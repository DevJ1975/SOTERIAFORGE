import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { CardModule } from 'primeng/card';
import { PLACEHOLDER_COURSES } from '../core/catalog-data';
import { SeoService } from '../core/seo.service';

// The course list is a static placeholder (see core/catalog-data.ts), so the
// whole page renders on the server with no data fetching.

@Component({
  selector: 'assurance-catalog',
  standalone: true,
  imports: [CardModule, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="catalog">
      <h1>Course Catalog</h1>
      <p class="catalog__intro">
        Courses are assigned by your organization. Tell us what your team needs and we will set you
        up.
      </p>
      <div class="catalog__grid">
        @for (course of courses; track course.id) {
          <p-card [header]="course.title">
            <p>{{ course.description }}</p>
            <a class="catalog__request" routerLink="/contact" [queryParams]="{ course: course.id }"
              >Request access</a
            >
          </p-card>
        }
      </div>
    </section>
  `,
  styles: [
    `
      .catalog {
        max-width: 64rem;
        margin: clamp(1.5rem, 5vw, 2rem) auto;
        padding: 0 1rem;
      }
      .catalog h1 {
        font-size: clamp(1.5rem, 5vw, 2.25rem);
        line-height: 1.2;
      }
      .catalog__intro {
        color: var(--text-color-secondary, #6c757d);
      }
      .catalog__grid {
        display: grid;
        grid-template-columns: 1fr;
        gap: 1rem;
      }
      @media (min-width: 30rem) {
        .catalog__grid {
          grid-template-columns: repeat(auto-fill, minmax(min(16rem, 100%), 1fr));
        }
      }
      .catalog__request {
        display: inline-flex;
        align-items: center;
        min-height: 44px;
        margin-top: 1rem;
        font-weight: 600;
      }
    `,
  ],
})
export class CatalogComponent {
  protected readonly courses = PLACEHOLDER_COURSES;

  constructor() {
    inject(SeoService).setSeo({
      title: 'Course Catalog — Soteria Forge',
      description:
        'Browse Soteria Forge safety-training courses: forklift, lockout/tagout, PPE, hazard communication and more. Request access for your team.',
      path: '/catalog',
      type: 'website',
    });
  }
}
