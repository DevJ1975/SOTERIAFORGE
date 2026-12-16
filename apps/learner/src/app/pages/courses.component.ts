import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { LearningApi, apiErrorMessage } from '@assurance/lms-core';
import type { ApiCourse, ApiCourseFolder, ApiMyEnrollment } from '@assurance/lms-core';
import { SfIconComponent } from '@assurance/ui';
import { buildFolderViews, filedCourseIds, formatMinutes } from './folders/course-folders';
import { FolderTrailerComponent } from './folders/folder-trailer.component';

interface CourseItem {
  course: ApiCourse;
  enrollment: ApiMyEnrollment | null;
}

function isoDateToLocal(isoString: string): string {
  return isoString.slice(0, 10);
}

@Component({
  selector: 'assurance-learner-courses',
  standalone: true,
  imports: [RouterLink, SfIconComponent, FolderTrailerComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="courses" aria-labelledby="courses-heading">
      <h1 id="courses-heading" class="sf-h1">Courses</h1>
      @if (loading()) {
        <p class="courses__status sf-sub" role="status">Loading courses…</p>
      } @else if (error(); as message) {
        <div class="courses__error" role="alert">
          <p>{{ message }}</p>
          <button type="button" class="sf-btn sf-btn--secondary" (click)="load()">Try again</button>
        </div>
      } @else if (items().length === 0) {
        <p class="courses__status sf-sub">No published courses available yet.</p>
      } @else {
        <!--
          Folders first: related courses (Forge Manufacturing's fourteen lessons, the
          forklift set, HazCom) are one card each, with a short preview, instead of a long
          flat list sorted by title. Courses in no folder follow as before.
        -->
        @if (folders().length) {
          <h2 class="sf-h2 courses__section-h" id="folders-h">Training programs</h2>
          <ul class="courses__list courses__list--folders" aria-labelledby="folders-h">
            @for (v of folders(); track v.folder.id) {
              <li class="courses__item courses__folder sf-card">
                <assurance-folder-trailer
                  [trailerRef]="v.folder.trailerRef"
                  [trailerKind]="v.folder.trailerKind"
                  [posterRef]="v.folder.posterRef"
                  [label]="v.folder.title"
                />
                <p class="courses__eyebrow">
                  <sf-icon name="courses" size="sm" />
                  {{ v.courses.length }} {{ v.courses.length === 1 ? 'course' : 'courses' }}
                  @if (minutes(v.minutes); as time) {
                    <span aria-hidden="true">·</span> about {{ time }}
                  }
                </p>
                <h3 class="sf-h3 courses__title">{{ v.folder.title }}</h3>
                @if (v.folder.summary) {
                  <p class="courses__desc courses__desc--clamped">{{ v.folder.summary }}</p>
                }
                @if (v.assignedOpen[0]; as first) {
                  <div class="courses__assigned">
                    <span class="sf-tag">Assigned</span>
                    @if (first.enrollment?.dueAt) {
                      <span class="courses__due-date sf-sub"
                        >Due: {{ formatDueDate(first.enrollment?.dueAt ?? '') }}</span
                      >
                    }
                  </div>
                }
                @if (v.started) {
                  <p class="courses__progress sf-sub">
                    {{ v.done }} of {{ v.courses.length }} done
                    <progress
                      class="courses__bar"
                      max="100"
                      [value]="v.progressPct"
                      [attr.aria-label]="'Progress for ' + v.folder.title"
                    ></progress>
                  </p>
                }
                <a
                  [routerLink]="['/courses/folders', v.folder.slug]"
                  class="courses__link sf-btn sf-btn--primary"
                  [attr.aria-label]="(v.started ? 'Continue ' : 'Open ') + v.folder.title"
                  >{{ v.started ? 'Continue' : 'Open' }} →</a
                >
              </li>
            }
          </ul>
          @if (looseItems().length) {
            <h2 class="sf-h2 courses__section-h" id="more-h">More courses</h2>
          }
        }
        <ul class="courses__list">
          @for (item of looseItems(); track item.course.id) {
            <li class="courses__item sf-card">
              @if (covers()[item.course.id]; as src) {
                @if (item.course.coverKind === 'video') {
                  <video
                    class="courses__cover"
                    [src]="src"
                    autoplay
                    muted
                    loop
                    playsinline
                    preload="metadata"
                    aria-hidden="true"
                    [muted]="true"
                  ></video>
                } @else {
                  <img class="courses__cover" [src]="src" alt="" />
                }
              }
              <!-- Under the "More courses" heading the titles are one level down. -->
              @if (folders().length) {
                <h3 class="sf-h3 courses__title">{{ item.course.title }}</h3>
              } @else {
                <h2 class="sf-h3 courses__title">{{ item.course.title }}</h2>
              }
              @if (item.course.summary || item.course.description) {
                <p class="courses__desc" [class.courses__desc--clamped]="!item.course.summary">
                  {{ item.course.summary || item.course.description }}
                </p>
              }
              @if (item.enrollment; as enr) {
                @if (enr.assigned) {
                  <div class="courses__assigned">
                    <span class="sf-tag">Assigned</span>
                    @if (enr.dueAt) {
                      <span class="courses__due-date sf-sub"
                        >Due: {{ formatDueDate(enr.dueAt) }}</span
                      >
                    }
                  </div>
                }
                <p class="courses__progress sf-sub">
                  Progress: {{ enr.progressPct }}%
                  <progress
                    class="courses__bar"
                    max="100"
                    [value]="enr.progressPct"
                    [attr.aria-label]="'Progress for ' + item.course.title"
                  ></progress>
                </p>
              }
              <a
                [routerLink]="['/courses', item.course.id]"
                class="courses__link sf-btn sf-btn--primary"
                [attr.aria-label]="(item.enrollment ? 'Continue ' : 'Start ') + item.course.title"
                >{{ item.enrollment ? 'Continue' : 'Start' }} →</a
              >
            </li>
          }
        </ul>
      }
    </section>
  `,
  styles: [
    `
      .courses {
        max-width: 60rem;
        margin: 2rem auto;
        padding: 0 1rem;
      }
      .courses__list {
        list-style: none;
        padding: 0;
        margin: 1rem 0 0;
        display: grid;
        gap: 1rem;
        grid-template-columns: repeat(auto-fill, minmax(18rem, 1fr));
      }
      .courses__item {
        display: flex;
        flex-direction: column;
        gap: 0.5rem;
      }
      .courses__cover {
        display: block;
        width: 100%;
        aspect-ratio: 16 / 9;
        object-fit: cover;
        background: #1e232b;
        border-radius: var(--sf-radius-md, 8px);
      }
      .courses__desc {
        margin: 0;
      }
      .courses__desc--clamped {
        display: -webkit-box;
        -webkit-line-clamp: 3;
        -webkit-box-orient: vertical;
        overflow: hidden;
      }
      .courses__assigned {
        display: flex;
        align-items: center;
        gap: 0.5rem;
        flex-wrap: wrap;
      }
      .courses__progress {
        display: flex;
        align-items: center;
        gap: 0.5rem;
        margin: 0;
      }
      .courses__bar {
        flex: 1;
        height: 0.5rem;
      }
      .courses__link {
        margin-top: auto;
        align-self: flex-start;
        min-height: 44px;
        display: inline-flex;
        align-items: center;
        text-decoration: none;
      }
      .courses__error {
        margin-top: 1rem;
      }
      .courses__section-h {
        margin: 1.75rem 0 0;
      }
      .courses__eyebrow {
        margin: 0.25rem 0 0;
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 0.35rem;
        font-size: 0.8rem;
        font-weight: 600;
        letter-spacing: 0.04em;
        text-transform: uppercase;
        color: var(--sf-ember-dark, #ae3a14);
      }
      .courses__title {
        margin: 0;
      }
    `,
  ],
})
export class CoursesComponent implements OnInit {
  private readonly api = inject(LearningApi);

  protected readonly loading = signal(true);
  protected readonly error = signal<string | null>(null);
  private readonly courses = signal<ApiCourse[]>([]);
  private readonly enrollments = signal<ApiMyEnrollment[]>([]);
  private readonly folderList = signal<ApiCourseFolder[]>([]);
  /** Signed URLs of the course cards' pictures and videos, by course id. */
  protected readonly covers = signal<Record<string, string>>({});

  protected readonly items = computed<CourseItem[]>(() => {
    const byCourse = new Map(this.enrollments().map((e) => [e.courseId, e]));
    return this.courses().map((course) => ({
      course,
      enrollment: byCourse.get(course.id) ?? null,
    }));
  });

  /** The folders with this learner's progress, in the order the tenant set. */
  protected readonly folders = computed(() =>
    buildFolderViews(this.folderList(), this.courses(), this.enrollments()),
  );

  /** Courses in no folder: listed after the folders, as plain cards. */
  protected readonly looseItems = computed(() => {
    const filed = filedCourseIds(this.folders());
    return this.items().filter((i) => !filed.has(i.course.id));
  });

  protected minutes(value: number | null): string {
    return formatMinutes(value);
  }

  protected formatDueDate(iso: string): string {
    return isoDateToLocal(iso);
  }

  ngOnInit(): void {
    void this.load();
  }

  protected async load(): Promise<void> {
    this.loading.set(true);
    this.error.set(null);
    try {
      const [courses, enrollments, folders] = await Promise.all([
        this.api.courses(),
        this.api.myEnrollments(),
        // Folders are a nicety: if they can't load (an older server, or offline with no
        // saved copy) the page falls back to every course as its own card.
        this.api.courseFolders().catch(() => [] as ApiCourseFolder[]),
      ]);
      this.courses.set(courses);
      this.enrollments.set(enrollments);
      this.folderList.set(folders);
      void this.loadCovers(courses);
    } catch (err) {
      this.error.set(apiErrorMessage(err, 'Could not load courses. Please try again.'));
    } finally {
      this.loading.set(false);
    }
  }

  /** A cover that can't be fetched is left off; the card still works. */
  private async loadCovers(courses: ApiCourse[]): Promise<void> {
    const entries = await Promise.all(
      courses
        .filter((c) => c.coverRef?.startsWith('asset:'))
        .map(async (c) => {
          try {
            const { url } = await this.api.assetUrl(c.coverRef.slice('asset:'.length));
            return [c.id, url] as const;
          } catch {
            return null;
          }
        }),
    );
    this.covers.set(Object.fromEntries(entries.filter((e) => e !== null)));
  }
}
