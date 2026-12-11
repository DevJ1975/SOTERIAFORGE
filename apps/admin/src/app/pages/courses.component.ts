import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import { TableModule } from 'primeng/table';
import {
  type ApiCourse,
  type ApiCourseOfflineSummary,
  type ApiOfflineLesson,
  AuthoringApi,
  authoringErrorMessage,
} from '@assurance/lms-core';

/** Plain words for what needs a connection (see backend/apps/learning/offline.py). */
const REASONS: Record<string, string> = {
  vimeo: 'Vimeo video',
  youtube: 'YouTube video',
  link: 'video on another website',
  package: 'SCORM package',
  simulation: 'simulator',
  quiz: 'quiz',
  game: 'game',
  not_published: 'slides not published',
};

function megabytes(bytes: number): string {
  const mb = bytes / 1024 ** 2;
  return mb >= 1024 ? `${(mb / 1024).toFixed(1)} GB` : `${Math.max(1, Math.round(mb))} MB`;
}

@Component({
  selector: 'assurance-admin-courses',
  standalone: true,
  imports: [RouterLink, FormsModule, ButtonModule, InputTextModule, TableModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="courses">
      <h1>Courses</h1>

      <!-- New Course Form -->
      <div class="courses__new-form">
        <h2>New Course</h2>
        <div class="courses__form-row">
          <input
            pInputText
            type="text"
            placeholder="Course title"
            [(ngModel)]="newTitle"
            aria-label="Course title"
          />
          <input
            pInputText
            type="text"
            placeholder="Description (optional)"
            [(ngModel)]="newDescription"
            aria-label="Course description"
          />
          <p-button
            label="Create Course"
            [loading]="creating()"
            [disabled]="!newTitle.trim()"
            (onClick)="createCourse()"
          />
        </div>
        @if (createError()) {
          <p class="courses__error">{{ createError() }}</p>
        }
      </div>

      <!-- Courses Table -->
      @if (loading()) {
        <p>Loading courses…</p>
      } @else if (loadError()) {
        <p class="courses__error">{{ loadError() }}</p>
      } @else {
        <p-table
          [value]="courses()"
          [paginator]="courses().length > 10"
          [rows]="10"
          styleClass="p-datatable-sm"
        >
          <ng-template pTemplate="header">
            <tr>
              <th>Title</th>
              <th>Description</th>
              <th>Status</th>
              <th>Offline</th>
              <th>Actions</th>
            </tr>
          </ng-template>
          <ng-template pTemplate="body" let-c>
            <tr>
              <td>
                <a [routerLink]="['/courses', c.id]">{{ c.title }}</a>
              </td>
              <td>{{ c.description || '—' }}</td>
              <td>{{ c.status }}</td>
              <td class="courses__offline">
                @if (offlineById().get(c.id); as o) {
                  @if (o.offlineReady) {
                    <span class="courses__tag courses__tag--ready">Offline-ready</span>
                  } @else if (o.lessonCount === 0) {
                    <span class="courses__tag">No lessons</span>
                  } @else {
                    <details>
                      <summary class="courses__tag courses__tag--partial">
                        {{ o.fullLessons }} of {{ o.lessonCount }} lessons offline
                      </summary>
                      <ul class="courses__online">
                        @for (l of needsConnection(o); track l.lessonId) {
                          <li>
                            <strong>{{ l.title }}</strong
                            >: {{ reasonText(l) }}
                          </li>
                        }
                      </ul>
                    </details>
                  }
                  @if (o.fileCount) {
                    <span class="courses__size"
                      >{{ o.fileCount }} files, {{ size(o.totalBytes) }}</span
                    >
                  }
                } @else if (offlineLoading()) {
                  <span class="courses__size">Checking…</span>
                } @else {
                  <span class="courses__size">—</span>
                }
              </td>
              <td class="courses__actions">
                <p-button
                  label="Edit"
                  severity="secondary"
                  size="small"
                  [routerLink]="['/courses', c.id]"
                />
                @if (c.status !== 'published') {
                  <p-button
                    label="Publish"
                    severity="success"
                    size="small"
                    [loading]="publishingId() === c.id"
                    (onClick)="publish(c)"
                  />
                } @else {
                  <p-button
                    label="Unpublish"
                    severity="secondary"
                    size="small"
                    [loading]="publishingId() === c.id"
                    (onClick)="unpublish(c)"
                  />
                }
              </td>
            </tr>
          </ng-template>
          <ng-template pTemplate="emptymessage">
            <tr>
              <td colspan="5">No courses found. Create your first course above.</td>
            </tr>
          </ng-template>
        </p-table>
      }
    </section>
  `,
  styles: [
    `
      .courses {
        max-width: 72rem;
        margin: 2rem auto;
        padding: 0 1rem;
      }
      .courses__new-form {
        background: var(--assurance-color-surface, #fff);
        border: 1px solid #e5e7eb;
        border-radius: 0.5rem;
        padding: 1.25rem;
        margin-bottom: 2rem;
      }
      .courses__form-row {
        display: flex;
        flex-wrap: wrap;
        gap: 0.75rem;
        align-items: flex-end;
        margin-top: 0.75rem;
      }
      .courses__error {
        color: #b00020;
        margin-top: 0.5rem;
      }
      .courses__offline {
        min-width: 11rem;
      }
      .courses__tag {
        display: inline-block;
        padding: 0.125rem 0.5rem;
        border-radius: 0.375rem;
        background: #eef0f3;
        font-size: 0.8125rem;
        font-weight: 600;
        cursor: default;
      }
      .courses__tag--ready {
        background: #e3f5ec;
        color: #157a52;
      }
      .courses__tag--partial {
        background: #fff4e0;
        color: #8a5200;
        cursor: pointer;
      }
      .courses__online {
        margin: 0.375rem 0 0;
        padding-left: 1.1rem;
        font-size: 0.8125rem;
      }
      .courses__size {
        display: block;
        margin-top: 0.25rem;
        font-size: 0.75rem;
        color: #5b6472;
      }
      .courses__actions {
        display: flex;
        gap: 0.5rem;
        flex-wrap: wrap;
      }
    `,
  ],
})
export class CoursesComponent implements OnInit {
  private readonly api = inject(AuthoringApi);

  protected readonly courses = signal<ApiCourse[]>([]);
  protected readonly loading = signal(false);
  protected readonly loadError = signal<string | null>(null);
  protected readonly creating = signal(false);
  protected readonly createError = signal<string | null>(null);
  protected readonly publishingId = signal<string | null>(null);

  /** Offline readiness per course (learner devices keep uploaded media, not Vimeo/YouTube). */
  protected readonly offline = signal<ApiCourseOfflineSummary[]>([]);
  protected readonly offlineLoading = signal(false);
  protected readonly offlineById = computed(
    () => new Map(this.offline().map((o) => [o.courseId, o])),
  );

  protected newTitle = '';
  protected newDescription = '';

  ngOnInit(): void {
    void this.loadCourses();
  }

  protected needsConnection(o: ApiCourseOfflineSummary): ApiOfflineLesson[] {
    return o.lessons.filter((l) => l.availability !== 'full');
  }

  protected reasonText(l: ApiOfflineLesson): string {
    const why = l.reasons.map((r) => REASONS[r] ?? r).join(', ');
    return l.availability === 'partial'
      ? `plays offline, but some slides need a connection (${why})`
      : `needs a connection (${why})`;
  }

  protected size(bytes: number): string {
    return megabytes(bytes);
  }

  private async loadOffline(): Promise<void> {
    this.offlineLoading.set(true);
    try {
      this.offline.set(await this.api.coursesOffline());
    } catch {
      this.offline.set([]); // the column shows a dash; the list itself still works
    } finally {
      this.offlineLoading.set(false);
    }
  }

  private async loadCourses(): Promise<void> {
    void this.loadOffline();
    this.loading.set(true);
    this.loadError.set(null);
    try {
      this.courses.set(await this.api.courses());
    } catch (err) {
      this.loadError.set(authoringErrorMessage(err, 'Failed to load courses'));
    } finally {
      this.loading.set(false);
    }
  }

  protected async createCourse(): Promise<void> {
    if (!this.newTitle.trim()) return;
    this.creating.set(true);
    this.createError.set(null);
    try {
      await this.api.createCourse({
        title: this.newTitle.trim(),
        description: this.newDescription.trim() || undefined,
      });
      this.newTitle = '';
      this.newDescription = '';
      await this.loadCourses();
    } catch (err) {
      this.createError.set(authoringErrorMessage(err, 'Failed to create course'));
    } finally {
      this.creating.set(false);
    }
  }

  protected publish(c: ApiCourse): Promise<void> {
    return this.setPublished(c, true);
  }

  protected unpublish(c: ApiCourse): Promise<void> {
    return this.setPublished(c, false);
  }

  private async setPublished(c: ApiCourse, published: boolean): Promise<void> {
    this.publishingId.set(c.id);
    try {
      await (published ? this.api.publish(c.id) : this.api.unpublish(c.id));
      await this.loadCourses();
    } catch (err) {
      this.loadError.set(
        authoringErrorMessage(err, published ? 'Publish failed' : 'Unpublish failed'),
      );
    } finally {
      this.publishingId.set(null);
    }
  }
}
