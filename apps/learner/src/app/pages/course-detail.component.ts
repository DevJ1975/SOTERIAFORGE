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
import { AuthService, TenantService } from '@assurance/auth';
import { TutorChatComponent } from '@assurance/ai-tutor';
import {
  LearningApi,
  apiErrorMessage,
  type ApiCourseOutline,
  type ApiLessonSummary,
  type ContentType,
} from '@assurance/lms-core';
import {
  SfCourseChangelogComponent,
  SfIconComponent,
  SfProgressRingComponent,
} from '@assurance/ui';
import { OfflineCourses } from '../offline/offline-courses.service';
import { formatBytes, offlineLessonTag } from '../offline/offline-labels';

const CONTENT_TYPE_LABELS: Record<ContentType, string> = {
  video: 'Video',
  scorm: 'SCORM',
  cmi5: 'cmi5',
  quiz: 'Quiz',
  game: 'Game',
  unity: 'Simulation',
  slides: 'Slides',
};

/** Course outline: progress, modules (with labels such as "Week 5") and their lessons. */
@Component({
  selector: 'assurance-learner-course-detail',
  standalone: true,
  imports: [
    RouterLink,
    SfCourseChangelogComponent,
    SfIconComponent,
    SfProgressRingComponent,
    TutorChatComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="cd" aria-labelledby="cd-heading">
      <nav aria-label="Course navigation">
        <!-- Opened from a course folder (?folder=<slug>): go back to that folder. -->
        @if (folder(); as slug) {
          <a class="sf-btn sf-btn--ghost cd__back" [routerLink]="['/courses/folders', slug]">
            &larr; Back to the folder
          </a>
        } @else {
          <a class="sf-btn sf-btn--ghost cd__back" routerLink="/courses">
            &larr; Back to courses
          </a>
        }
      </nav>

      @if (loading()) {
        <p class="sf-sub" role="status">Loading course…</p>
      } @else if (error(); as message) {
        <div class="sf-card cd__error" role="alert">
          <h1 class="sf-h2" id="cd-heading">We could not open this course</h1>
          <p>{{ message }}</p>
          <button type="button" class="sf-btn sf-btn--secondary" (click)="load()">Try again</button>
        </div>
      } @else if (course(); as c) {
        <header class="sf-card cd__head">
          <sf-progress-ring
            [value]="progressPct()"
            [caption]="progressPct() + '%'"
            [label]="c.title + ' progress'"
            [size]="112"
          />
          <div class="cd__head-body">
            <h1 class="sf-h1" id="cd-heading">{{ c.title }}</h1>
            @if (c.description) {
              <p class="cd__desc">{{ c.description }}</p>
            }
            <p class="sf-sub cd__stats">
              <span>Progress: {{ progressPct() }}% complete</span>
              @if (totalMinutes() > 0) {
                <span>Total: {{ totalMinutes() }} min</span>
              }
              <span>{{ lessonCount() }} {{ lessonCount() === 1 ? 'lesson' : 'lessons' }}</span>
            </p>
          </div>
        </header>

        @if (c.version) {
          <!-- Version and "What's new": the newest notes, or everything since the
               version this learner finished (docs/course-versioning.md). -->
          <div class="sf-card cd__version">
            <sf-course-changelog
              [version]="c.version"
              [changelog]="c.changelog"
              [completedVersion]="c.enrollment?.completedVersion ?? ''"
            />
          </div>
        }

        <section
          class="sf-card cd__offline"
          [class.cd__offline--ready]="offline().phase === 'saved'"
          aria-labelledby="cd-offline-h"
        >
          <div class="cd__offline-body">
            <h2 class="cd__offline-title" id="cd-offline-h">
              @if (offline().phase === 'saved') {
                <sf-icon name="check" size="sm" />
              }
              {{ offlineTitle() }}
            </h2>
            <p class="sf-sub cd__offline-text" role="status" aria-live="polite">
              {{ offlineText() }}
            </p>
            @if (offline().phase === 'downloading') {
              <div
                class="cd__bar"
                role="progressbar"
                aria-label="Saving for offline"
                aria-valuemin="0"
                aria-valuemax="100"
                [attr.aria-valuenow]="offlinePct()"
              >
                <span [style.width.%]="offlinePct()"></span>
              </div>
            }
          </div>
          <div class="cd__offline-actions">
            @if (canRetry()) {
              <button
                type="button"
                class="sf-btn sf-btn--secondary sf-btn--sm"
                (click)="saveOffline()"
              >
                {{ offline().phase === 'idle' ? 'Save for offline' : 'Try again' }}
              </button>
            }
            @if (isSaved()) {
              <button
                type="button"
                class="sf-btn sf-btn--ghost sf-btn--sm"
                (click)="removeOffline()"
              >
                Remove from this device
              </button>
            }
          </div>
        </section>

        @if (c.modules.length === 0) {
          <p class="sf-sub">No lessons have been added to this course yet.</p>
        }

        @for (mod of c.modules; track mod.id) {
          <section class="cd__module" [attr.aria-labelledby]="'cd-mod-' + mod.id">
            <h2 class="sf-h3" [id]="'cd-mod-' + mod.id">
              @if (mod.label) {
                <span class="sf-tag sf-tag--navy cd__label">{{ mod.label }}</span>
              }
              {{ mod.title }}
            </h2>
            <ul class="cd__lessons">
              @for (lesson of mod.lessons; track lesson.id) {
                @if (lesson.role === 'test_out') {
                  <!-- The optional test-out: shown apart from the lessons so nobody
                       mistakes it for a required step, and so the rules (bar, one try)
                       are read before starting rather than discovered after. -->
                  <li>
                    <a
                      class="sf-card cd__lesson cd__testout"
                      [class.cd__lesson--done]="lesson.completed"
                      [routerLink]="['/courses', c.id, 'lessons', lesson.id]"
                    >
                      <span class="cd__check" aria-hidden="true">
                        @if (lesson.completed) {
                          <sf-icon name="check" size="sm" />
                        }
                      </span>
                      <span class="cd__lesson-body">
                        <span class="cd__meta">
                          <span class="sf-tag sf-tag--navy">Optional</span>
                        </span>
                        <span class="cd__lesson-title">{{ lesson.title }}</span>
                        <span class="sf-sub cd__testout-rules">
                          Already know this topic? Answer the questions (about
                          {{ lesson.estimatedMinutes ?? 10 }} min). Score 90% or better and the
                          lesson is marked done. You get one try; if you miss, just take the lesson.
                        </span>
                      </span>
                      <span class="cd__status">
                        {{ lesson.completed ? 'Passed' : 'Not taken' }}
                      </span>
                    </a>
                  </li>
                } @else {
                  <li>
                    <a
                      class="sf-card cd__lesson"
                      [class.cd__lesson--done]="lesson.completed"
                      [routerLink]="['/courses', c.id, 'lessons', lesson.id]"
                    >
                      <span class="cd__check" aria-hidden="true">
                        @if (lesson.completed) {
                          <sf-icon name="check" size="sm" />
                        }
                      </span>
                      <span class="cd__lesson-body">
                        <span class="cd__lesson-title">{{ lesson.title }}</span>
                        <span class="cd__meta">
                          <span class="sf-tag">{{ typeLabel(lesson) }}</span>
                          @if (lesson.estimatedMinutes !== null) {
                            <span class="sf-sub">{{ lesson.estimatedMinutes }} min</span>
                          }
                          @if (lesson.hasQuiz) {
                            <span class="sf-tag sf-tag--ember">Knowledge check</span>
                          }
                          @if (lessonOfflineTag(lesson.id); as tag) {
                            <span class="sf-tag cd__needs-net">{{ tag }}</span>
                          }
                          @for (tag of lesson.frameworkTags; track tag) {
                            <span class="sf-tag sf-tag--navy">{{ tag }}</span>
                          }
                        </span>
                      </span>
                      <span class="cd__status">
                        {{
                          lesson.testedOut
                            ? 'Tested out'
                            : lesson.completed
                              ? 'Completed'
                              : 'Not completed'
                        }}
                      </span>
                    </a>
                  </li>
                }
              }
            </ul>
          </section>
        }

        @if (tenantId() && uid()) {
          <details class="sf-card cd__tutor">
            <summary class="cd__tutor-summary">Ask Otis, the AI Tutor</summary>
            <div class="cd__tutor-chat" role="region" aria-label="AI Tutor chat">
              <assurance-tutor-chat [tenantId]="tenantId()!" [uid]="uid()!" [courseId]="c.id" />
            </div>
          </details>
        }
      }
    </section>
  `,
  styles: [
    `
      .cd {
        max-width: 60rem;
        margin: var(--sf-space-6, 1.5rem) auto;
        padding: 0 1rem;
        display: grid;
        gap: var(--sf-space-5, 1.25rem);
      }
      .cd__back {
        min-height: 44px;
        text-decoration: none;
      }
      .cd__head {
        display: flex;
        align-items: center;
        gap: var(--sf-space-5, 1.25rem);
      }
      .cd__head-body {
        min-width: 0;
        flex: 1;
      }
      .cd__desc {
        margin: var(--sf-space-2, 0.5rem) 0 0;
      }
      .cd__stats {
        display: flex;
        flex-wrap: wrap;
        gap: var(--sf-space-1, 0.25rem) var(--sf-space-4, 1rem);
        margin: var(--sf-space-3, 0.75rem) 0 0;
      }
      .cd__version {
        padding: var(--sf-space-4, 1rem);
      }
      .cd__module {
        display: grid;
        gap: var(--sf-space-3, 0.75rem);
      }
      .cd__label {
        margin-right: var(--sf-space-2, 0.5rem);
      }
      .cd__testout {
        border: 1px dashed var(--sf-navy, #1d3557);
        background: color-mix(in srgb, var(--sf-navy, #1d3557) 4%, transparent);
      }
      .cd__testout-rules {
        display: block;
        margin-top: 0.2rem;
      }
      .cd__lessons {
        list-style: none;
        margin: 0;
        padding: 0;
        display: grid;
        gap: var(--sf-space-2, 0.5rem);
      }
      .cd__lesson {
        display: flex;
        align-items: center;
        gap: var(--sf-space-3, 0.75rem);
        min-height: 44px;
        padding: var(--sf-space-3, 0.75rem) var(--sf-space-4, 1rem);
        color: inherit;
        text-decoration: none;
      }
      .cd__lesson:hover {
        border-color: var(--sf-ember, #dc481b);
      }
      .cd__lesson:focus-visible {
        outline: 3px solid var(--sf-ember, #dc481b);
        outline-offset: 2px;
      }
      .cd__check {
        flex: none;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 28px;
        height: 28px;
        border: 2px solid currentColor;
        border-radius: 50%;
      }
      .cd__lesson--done .cd__check {
        background: var(--sf-success-soft, #e3f5ec);
        color: #157a52;
      }
      .cd__lesson-body {
        flex: 1;
        min-width: 0;
        display: grid;
        gap: 4px;
      }
      .cd__lesson-title {
        font-weight: 600;
      }
      .cd__meta {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 6px;
      }
      .cd__status {
        flex: none;
        font-size: 0.8125rem;
      }
      .cd__offline {
        display: flex;
        align-items: center;
        flex-wrap: wrap;
        gap: var(--sf-space-3, 0.75rem) var(--sf-space-4, 1rem);
      }
      .cd__offline--ready {
        border-color: #9fd8bf;
      }
      .cd__offline-body {
        flex: 1 1 16rem;
        min-width: 0;
        display: grid;
        gap: var(--sf-space-1, 0.25rem);
      }
      .cd__offline-title {
        display: flex;
        align-items: center;
        gap: 6px;
        margin: 0;
        font-size: 1rem;
        font-weight: 700;
      }
      .cd__offline--ready .cd__offline-title {
        color: #157a52;
      }
      .cd__offline-text {
        margin: 0;
      }
      .cd__bar {
        height: 8px;
        border-radius: 999px;
        background: var(--sf-muted-bg, #eef0f3);
        overflow: hidden;
      }
      .cd__bar > span {
        display: block;
        height: 100%;
        background: var(--sf-ember, #dc481b);
        transition: width 0.3s ease;
      }
      .cd__offline-actions {
        display: flex;
        flex-wrap: wrap;
        gap: var(--sf-space-2, 0.5rem);
      }
      .cd__offline-actions .sf-btn {
        min-height: 44px;
      }
      .cd__needs-net {
        white-space: normal;
        height: auto;
        min-height: 26px;
        background: #fff4e0;
        color: #8a5200;
      }
      .cd__tutor-summary {
        cursor: pointer;
        min-height: 44px;
        display: flex;
        align-items: center;
        font-weight: 600;
      }
      .cd__tutor-chat {
        height: 24rem;
      }
      @media (max-width: 30rem) {
        .cd__head {
          flex-direction: column;
          align-items: flex-start;
        }
        .cd__lesson {
          flex-wrap: wrap;
        }
      }
    `,
  ],
})
export class CourseDetailComponent implements OnInit {
  /** Route param, bound via withComponentInputBinding. */
  readonly id = input.required<string>();
  /** Query param set by the folder page, so "Back" returns there instead of the catalog. */
  readonly folder = input<string>();

  private readonly api = inject(LearningApi);
  private readonly auth = inject(AuthService);
  private readonly tenantSvc = inject(TenantService);

  protected readonly loading = signal(true);
  protected readonly error = signal<string | null>(null);
  protected readonly course = signal<ApiCourseOutline | null>(null);

  protected readonly tenantId = computed(() => this.tenantSvc.tenantId() ?? null);
  protected readonly uid = computed(() => this.auth.principal()?.uid ?? null);

  protected readonly progressPct = computed(() =>
    Math.round(this.course()?.enrollment?.progressPct ?? 0),
  );
  protected readonly totalMinutes = computed(() =>
    (this.course()?.modules ?? []).reduce(
      // The optional test-out isn't part of the time the course takes.
      (sum, m) =>
        sum +
        m.lessons
          .filter((l) => l.role !== 'test_out')
          .reduce((s, l) => s + (l.estimatedMinutes ?? 0), 0),
      0,
    ),
  );
  protected readonly lessonCount = computed(() =>
    (this.course()?.modules ?? []).reduce(
      (sum, m) => sum + m.lessons.filter((l) => l.role !== 'test_out').length,
      0,
    ),
  );

  ngOnInit(): void {
    void this.load();
  }

  private readonly offlineSvc = inject(OfflineCourses);
  /** This course's offline state (saved files, download progress, the API's report). */
  protected readonly offline = computed(() => {
    const id = this.id();
    return this.offlineSvc.states()[id] ?? this.offlineSvc.state(id);
  });
  private readonly offlineLessons = computed(
    () => new Map((this.offline().report?.lessons ?? []).map((l) => [l.lessonId, l])),
  );
  protected readonly offlinePct = computed(() => {
    const s = this.offline();
    return s.totalBytes > 0 ? Math.min(100, Math.round((s.doneBytes / s.totalBytes) * 100)) : 0;
  });
  protected readonly isSaved = computed(() => !!this.offlineSvc.saved()[this.id()]);
  protected readonly canRetry = computed(() =>
    ['idle', 'error', 'no-space', 'waiting'].includes(this.offline().phase),
  );
  private readonly needsConnection = computed(
    () => (this.offline().report?.lessons ?? []).filter((l) => l.availability !== 'full').length,
  );

  protected readonly offlineTitle = computed(() => {
    switch (this.offline().phase) {
      case 'saved':
        return this.needsConnection() ? 'Saved for offline' : 'Ready offline';
      case 'checking':
        return 'Checking offline content…';
      case 'downloading':
        return 'Saving for offline…';
      case 'waiting':
        return 'Offline save paused';
      case 'no-space':
        return 'Not enough space';
      case 'error':
        return 'Offline save incomplete';
      default:
        return 'Offline';
    }
  });

  protected readonly offlineText = computed(() => {
    const s = this.offline();
    const n = this.needsConnection();
    const needs = n ? ` ${n} ${n === 1 ? 'lesson needs' : 'lessons need'} a connection.` : '';
    switch (s.phase) {
      case 'saved':
        return s.totalFiles
          ? `${s.totalFiles} ${s.totalFiles === 1 ? 'file' : 'files'} (${formatBytes(s.totalBytes)}) on this device. Videos and slides play with no signal.${needs}`
          : `This course has no videos or pictures to download.${needs}`;
      case 'checking':
        return 'Looking for videos and pictures to keep on this device.';
      case 'downloading':
        return `${s.doneFiles} of ${s.totalFiles} files · ${formatBytes(s.doneBytes)} of ${formatBytes(s.totalBytes)}`;
      case 'waiting':
        return "No connection. Saving continues when you're back online.";
      case 'no-space':
      case 'error':
        return s.message ?? 'Something went wrong.';
      default:
        return 'Save this course to watch its videos without a connection.';
    }
  });

  protected lessonOfflineTag(lessonId: string): string | null {
    return offlineLessonTag(this.offlineLessons().get(lessonId));
  }

  protected saveOffline(): void {
    this.offlineSvc.prepare(this.id());
  }

  protected removeOffline(): void {
    void this.offlineSvc.remove(this.id());
  }

  protected typeLabel(lesson: ApiLessonSummary): string {
    return CONTENT_TYPE_LABELS[lesson.contentType] ?? lesson.contentType;
  }

  protected async load(): Promise<void> {
    this.loading.set(true);
    this.error.set(null);
    try {
      const courseId = this.id();
      let outline = await this.api.course(courseId);
      if (!outline.enrollment && outline.status === 'published') {
        // Idempotent; then refresh so the outline carries the enrollment.
        await this.api.enroll(courseId);
        outline = await this.api.course(courseId);
      }
      this.course.set(outline);
      // Opening a course saves it for offline use (files already kept are skipped).
      void this.offlineSvc.load().then(() => this.offlineSvc.prepare(courseId));
    } catch (err) {
      this.course.set(null);
      this.error.set(apiErrorMessage(err, 'The course could not be loaded. Please try again.'));
    } finally {
      this.loading.set(false);
    }
  }
}
