import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  computed,
  inject,
  input,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { LearningApi, apiErrorMessage } from '@assurance/lms-core';
import type { ApiCourse, ApiCourseFolder, ApiMyEnrollment } from '@assurance/lms-core';
import { SfIconComponent } from '@assurance/ui';
import { buildFolderViews, formatMinutes, introLines, type FolderCourse } from './course-folders';
import { FolderTrailerComponent } from './folder-trailer.component';

/**
 * One folder (`/courses/folders/:slug`): its preview, a "before you start" note, and its
 * courses in teaching order with the learner's progress.
 *
 * Design choices, from the adult-learning review that came with this page:
 * - One obvious next step. The big button always opens the first course that isn't
 *   finished, so nobody has to work out where they left off.
 * - Order is recommended, never enforced. Adults skip what they already know; every
 *   course stays open and the "Up next" marker does the guiding. (A hard lock would also
 *   strand people whose employer assigned one lesson out of order.)
 * - Time on every row, because shift workers fit training into breaks.
 * - Assigned work is called out with its due date, since that is what people are
 *   accountable for.
 */
@Component({
  selector: 'assurance-learner-course-folder',
  standalone: true,
  imports: [RouterLink, SfIconComponent, FolderTrailerComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="cf" aria-labelledby="cf-heading">
      <nav aria-label="Folder navigation">
        <a class="sf-btn sf-btn--ghost cf__back" routerLink="/courses">&larr; All courses</a>
      </nav>

      @if (loading()) {
        <p class="sf-sub" role="status">Loading…</p>
      } @else if (error(); as message) {
        <div class="sf-card" role="alert">
          <h1 class="sf-h2" id="cf-heading">We could not open this folder</h1>
          <p>{{ message }}</p>
          <button type="button" class="sf-btn sf-btn--secondary" (click)="load()">Try again</button>
        </div>
      } @else if (view(); as v) {
        <header class="cf__hero sf-card">
          <assurance-folder-trailer
            class="cf__trailer"
            [trailerRef]="v.folder.trailerRef"
            [trailerKind]="v.folder.trailerKind"
            [posterRef]="v.folder.posterRef"
            [label]="v.folder.title"
            [large]="true"
          />
          <div class="cf__hero-body">
            <p class="cf__eyebrow"><sf-icon name="courses" size="sm" /> Training program</p>
            <h1 class="sf-h1" id="cf-heading">{{ v.folder.title }}</h1>
            @if (v.folder.summary) {
              <p class="cf__summary">{{ v.folder.summary }}</p>
            }
            <p class="sf-sub cf__stats">
              <span>{{ v.done }} of {{ v.courses.length }} done</span>
              @if (minutesLabel(v.minutes); as time) {
                <span>About {{ time }} in all</span>
              }
            </p>
            <div
              class="cf__bar"
              role="progressbar"
              [attr.aria-label]="v.folder.title + ' progress'"
              aria-valuemin="0"
              aria-valuemax="100"
              [attr.aria-valuenow]="v.progressPct"
            >
              <span [style.width.%]="v.progressPct"></span>
            </div>
            @if (v.next; as next) {
              <a
                class="sf-btn sf-btn--primary cf__cta"
                [routerLink]="['/courses', next.course.id]"
                [queryParams]="{ folder: v.folder.slug }"
              >
                {{ v.started ? 'Continue' : 'Start' }}: {{ next.shortTitle }} &rarr;
              </a>
            } @else {
              <p class="cf__all-done" role="status">
                <sf-icon name="check" size="sm" /> You've finished everything in this folder.
              </p>
            }
          </div>
        </header>

        @if (v.folder.intro) {
          <aside class="cf__intro sf-card" aria-labelledby="cf-intro-h">
            <h2 class="sf-h3" id="cf-intro-h">Before you start</h2>
            <!-- One point per line reads faster than a paragraph on a phone. -->
            @let lines = introLines(v.folder.intro);
            @if (lines.length > 1) {
              <ul>
                @for (line of lines; track $index) {
                  <li>{{ line }}</li>
                }
              </ul>
            } @else {
              <p>{{ lines[0] }}</p>
            }
          </aside>
        }

        <h2 class="sf-h2 cf__list-h" id="cf-list-h">
          {{ v.courses.length }} {{ v.courses.length === 1 ? 'course' : 'courses' }}, in order
        </h2>
        <ol class="cf__list" aria-labelledby="cf-list-h">
          @for (item of v.courses; track item.course.id) {
            <li
              class="cf__item sf-card"
              [class.cf__item--next]="item === v.next"
              [class.cf__item--done]="item.state === 'done'"
            >
              <span class="cf__num" aria-hidden="true">
                @if (item.state === 'done') {
                  <sf-icon name="check" size="sm" />
                } @else {
                  {{ item.position }}
                }
              </span>
              <div class="cf__body">
                <div class="cf__tags">
                  @if (item === v.next) {
                    <span class="sf-tag sf-tag--ember">Up next</span>
                  }
                  @if (item.note) {
                    <span class="sf-tag sf-tag--navy">{{ item.note }}</span>
                  }
                  @if (item.enrollment?.assigned && item.state !== 'done') {
                    <span class="sf-tag">Assigned</span>
                  }
                  @if (item.course.status === 'draft') {
                    <!-- Only authors see drafts; say so, so nobody mistakes it for live. -->
                    <span class="sf-tag">Draft</span>
                  }
                </div>
                <h3 class="cf__title">{{ item.shortTitle }}</h3>
                @if (item.course.summary) {
                  <p class="cf__desc">{{ item.course.summary }}</p>
                }
                <p class="sf-sub cf__meta">
                  <span>{{ stateLabel(item) }}</span>
                  @if (minutesLabel(item.minutes); as time) {
                    <span><sf-icon name="clock" size="sm" /> {{ time }}</span>
                  }
                  @if (item.enrollment?.dueAt && item.state !== 'done') {
                    <span>Due {{ item.enrollment?.dueAt?.slice(0, 10) }}</span>
                  }
                </p>
              </div>
              <a
                class="sf-btn cf__go"
                [class.sf-btn--primary]="item === v.next"
                [class.sf-btn--secondary]="item !== v.next"
                [routerLink]="['/courses', item.course.id]"
                [queryParams]="{ folder: v.folder.slug }"
                [attr.aria-label]="actionLabel(item) + ' ' + item.course.title"
                >{{ actionLabel(item) }}</a
              >
            </li>
          }
        </ol>
      } @else {
        <div class="sf-card">
          <h1 class="sf-h2" id="cf-heading">This folder is empty</h1>
          <p class="sf-sub">There's nothing in it you can open yet.</p>
        </div>
      }
    </section>
  `,
  styles: [
    `
      .cf {
        max-width: 60rem;
        margin: 2rem auto;
        padding: 0 1rem;
        display: grid;
        gap: 1rem;
        container-type: inline-size;
      }
      .cf__back {
        justify-self: start;
      }
      .cf__hero {
        display: grid;
        gap: 1rem;
        grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr);
        align-items: center;
      }
      .cf__eyebrow {
        margin: 0;
        display: flex;
        gap: 0.35rem;
        align-items: center;
        font-size: 0.8rem;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: var(--sf-ember-dark, #ae3a14);
        font-weight: 600;
      }
      .cf__summary {
        margin: 0.25rem 0 0;
      }
      .cf__stats {
        display: flex;
        flex-wrap: wrap;
        gap: 0.25rem 1rem;
        margin: 0.5rem 0 0.35rem;
      }
      .cf__bar {
        height: 0.5rem;
        border-radius: 999px;
        background: var(--sf-line, #e6e1d8);
        overflow: hidden;
      }
      .cf__bar span {
        display: block;
        height: 100%;
        background: var(--sf-ember, #dc481b);
      }
      .cf__cta {
        margin-top: 0.85rem;
        min-height: 44px;
        display: inline-flex;
        align-items: center;
        text-decoration: none;
        max-width: 100%;
        white-space: normal;
        text-align: left;
      }
      .cf__all-done {
        display: flex;
        gap: 0.4rem;
        align-items: center;
        margin: 0.85rem 0 0;
        font-weight: 600;
      }
      .cf__intro h2 {
        margin: 0 0 0.35rem;
      }
      .cf__intro p,
      .cf__intro ul {
        margin: 0;
      }
      .cf__intro ul {
        padding-left: 1.2rem;
        display: grid;
        gap: 0.35rem;
      }
      .cf__intro {
        border-left: 4px solid var(--sf-ember, #dc481b);
      }
      .cf__list-h {
        margin: 0.5rem 0 0;
      }
      .cf__list {
        list-style: none;
        padding: 0;
        margin: 0;
        display: grid;
        gap: 0.75rem;
      }
      .cf__item {
        display: grid;
        grid-template-columns: 2.5rem minmax(0, 1fr) auto;
        gap: 0.75rem 1rem;
        align-items: center;
      }
      .cf__item--next {
        outline: 2px solid var(--sf-ember, #dc481b);
      }
      .cf__item--done .cf__title {
        color: var(--sf-ink-2, #4a4f57);
      }
      .cf__num {
        width: 2.5rem;
        height: 2.5rem;
        border-radius: 999px;
        display: grid;
        place-items: center;
        font-weight: 700;
        background: var(--sf-ember-soft, #fff1eb);
        color: var(--sf-ember-on-soft, #b33a12);
      }
      .cf__item--done .cf__num {
        background: #e6f4ea;
        color: #1e6b37;
      }
      .cf__tags {
        display: flex;
        flex-wrap: wrap;
        gap: 0.35rem;
      }
      .cf__tags:empty {
        display: none;
      }
      .cf__title {
        margin: 0.25rem 0 0;
        font-size: 1.05rem;
        line-height: 1.3;
      }
      .cf__desc {
        margin: 0.25rem 0 0;
        display: -webkit-box;
        -webkit-line-clamp: 2;
        -webkit-box-orient: vertical;
        overflow: hidden;
      }
      .cf__meta {
        margin: 0.35rem 0 0;
        display: flex;
        flex-wrap: wrap;
        gap: 0.2rem 1rem;
        align-items: center;
      }
      .cf__meta span {
        display: inline-flex;
        gap: 0.25rem;
        align-items: center;
      }
      .cf__go {
        min-height: 44px;
        display: inline-flex;
        align-items: center;
        text-decoration: none;
      }
      /* Folded iPhone Duo (466pt) and other narrow screens: preview on top, and each
         row's button drops under its text at full width so it is easy to hit. */
      @container (max-width: 40rem) {
        .cf__hero {
          grid-template-columns: 1fr;
        }
        .cf__item {
          grid-template-columns: 2.5rem minmax(0, 1fr);
        }
        .cf__go {
          grid-column: 1 / -1;
          justify-content: center;
        }
        .cf__cta {
          display: flex;
          justify-content: center;
          text-align: center;
        }
      }
    `,
  ],
})
export class CourseFolderComponent implements OnInit {
  private readonly api = inject(LearningApi);

  /** Route param (withComponentInputBinding). */
  readonly slug = input.required<string>();

  protected readonly loading = signal(true);
  protected readonly error = signal<string | null>(null);
  private readonly folders = signal<ApiCourseFolder[]>([]);
  private readonly courses = signal<ApiCourse[]>([]);
  private readonly enrollments = signal<ApiMyEnrollment[]>([]);

  protected readonly view = computed(
    () =>
      buildFolderViews(this.folders(), this.courses(), this.enrollments()).find(
        (v) => v.folder.slug === this.slug(),
      ) ?? null,
  );

  /** Exposed to the template so the intro can render as bullets. */
  protected readonly introLines = introLines;

  ngOnInit(): void {
    void this.load();
  }

  protected async load(): Promise<void> {
    this.loading.set(true);
    this.error.set(null);
    try {
      const [folders, courses, enrollments] = await Promise.all([
        this.api.courseFolders(),
        this.api.courses(),
        this.api.myEnrollments(),
      ]);
      this.folders.set(folders);
      this.courses.set(courses);
      this.enrollments.set(enrollments);
    } catch (err) {
      this.error.set(apiErrorMessage(err, 'Could not load this folder. Please try again.'));
    } finally {
      this.loading.set(false);
    }
  }

  protected minutesLabel(minutes: number | null): string {
    return formatMinutes(minutes);
  }

  protected stateLabel(item: FolderCourse): string {
    if (item.state === 'done') return 'Done';
    if (item.state === 'in-progress') return `${item.enrollment?.progressPct ?? 0}% done`;
    return 'Not started';
  }

  protected actionLabel(item: FolderCourse): string {
    if (item.state === 'done') return 'Review';
    return item.state === 'in-progress' ? 'Continue' : 'Start';
  }
}
