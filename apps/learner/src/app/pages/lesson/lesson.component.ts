import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  NgZone,
  computed,
  effect,
  ElementRef,
  Injector,
  afterNextRender,
  inject,
  input,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { OtisComponent, TutorChatComponent } from '@assurance/ai-tutor';
import { AuthService, TenantService } from '@assurance/auth';
import {
  LearningApi,
  apiErrorMessage,
  type ApiCompletion,
  type ApiCourseOutline,
  type ApiLesson,
  type ApiLessonSummary,
} from '@assurance/lms-core';
import { ReportProblemService } from '@assurance/tenant';
import { SfIconComponent } from '@assurance/ui';
import { AwardOverlayComponent } from './award-overlay.component';
import { KnowledgeCheckComponent } from './knowledge-check.component';
import { CompletionOutbox } from '../../services/completion-outbox.service';
import { SeatTimer } from '../../services/seat-timer';
import { ManagedCmi5PlayerComponent, ManagedScormPlayerComponent } from '@assurance/standards';
import { GameLessonComponent } from './game-lesson.component';
import { SlidesLessonComponent } from './slides-lesson.component';

const VIDEO_FILE = /\.(mp4|webm|ogg|m4v)(\?|#|$)/i;
const HTTP_URL = /^https?:\/\//i;
const ASSET_REF = /^asset:([0-9a-f-]{36})$/i;
const GAME_ID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** Lesson screen: label, framework tags, content, key points and the knowledge check. */
@Component({
  selector: 'assurance-lesson',
  standalone: true,
  imports: [
    RouterLink,
    SfIconComponent,
    KnowledgeCheckComponent,
    ManagedScormPlayerComponent,
    ManagedCmi5PlayerComponent,
    AwardOverlayComponent,
    TutorChatComponent,
    OtisComponent,
    SlidesLessonComponent,
    GameLessonComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <!-- data-report-*: what the Report a problem button sends about this spot
         (libs/tenant report-context.ts). The server looks up the course from the
         lesson, with its content version. -->
    <article
      class="ls"
      aria-labelledby="ls-title"
      data-report-ctx
      [attr.data-report-course-id]="courseId()"
      [attr.data-report-lesson-id]="lessonId()"
      [attr.data-report-page-title]="lesson()?.title ?? null"
    >
      <a class="sf-btn sf-btn--ghost sf-btn--sm ls__back" [routerLink]="['/courses', courseId()]">
        Back to course
      </a>

      <div class="ls__status" role="status" aria-live="polite">
        @if (loading()) {
          <p class="sf-sub">Loading lesson…</p>
        }
      </div>

      @if (loading()) {
        <!-- status above announces loading -->
      } @else if (error()) {
        <div class="sf-card" role="alert">
          <p class="ls__error">{{ error() }}</p>
          <button type="button" class="sf-btn sf-btn--secondary" (click)="load()">Retry</button>
        </div>
      } @else if (lesson(); as l) {
        <header class="ls__head">
          <p class="sf-tag sf-tag--ember ls__label">{{ label() }}</p>
          <h1 class="sf-h1" id="ls-title" tabindex="-1">{{ l.title }}</h1>
          <div class="ls__meta">
            @for (t of l.frameworkTags; track t) {
              <span class="sf-chip">{{ t }}</span>
            }
            @if (l.estimatedMinutes) {
              <span class="sf-sub ls__time">
                <sf-icon name="clock" size="sm" /> About {{ l.estimatedMinutes }} min
              </span>
            }
          </div>
        </header>

        <section class="sf-card" aria-label="Lesson content">
          @if (l.standardsManaged) {
            <assurance-managed-scorm-player [lessonId]="l.id" (completed)="onCompleted($event)" />
          } @else {
            @switch (view()) {
              @case ('quiz') {
                <p class="sf-sub">Complete the quiz below to finish this lesson.</p>
              }
              @case ('video') {
                @if (videoSrc(); as src) {
                  @if (isVideoFile()) {
                    <video class="ls__video" controls preload="metadata" [src]="src">
                      Your browser cannot play this video.
                      <a [href]="src" target="_blank" rel="noopener noreferrer">Open the video</a>
                    </video>
                  } @else {
                    <a
                      class="sf-btn sf-btn--secondary"
                      [href]="src"
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      Open video
                    </a>
                  }
                } @else if (assetPending()) {
                  <p class="sf-sub">Loading video…</p>
                } @else if (assetError()) {
                  <p class="ls__error" role="alert">{{ assetError() }}</p>
                  <button type="button" class="sf-btn sf-btn--secondary" (click)="resolveAsset()">
                    Retry
                  </button>
                } @else {
                  <p class="sf-sub" role="note">No video is available for this lesson yet.</p>
                }
              }
              @case ('slides') {
                <assurance-slides-lesson
                  [lessonId]="l.id"
                  [questions]="l.quiz?.questions ?? []"
                  [startAt]="startSlide()"
                  (finished)="markComplete()"
                />
              }
              @case ('game') {
                <assurance-game-lesson
                  [lessonId]="l.id"
                  [gameId]="gameId()"
                  (completed)="onCompleted($event)"
                />
              }
              @case ('cmi5') {
                <assurance-managed-cmi5-player
                  [lessonId]="l.id"
                  (completed)="onCompleted($event)"
                />
              }
              @case ('unity') {
                <assurance-managed-cmi5-player
                  [lessonId]="l.id"
                  [challenge]="challenge()"
                  [needs3d]="true"
                  (completed)="onCompleted($event)"
                />
                @for (alt of l.alternatives; track alt.id) {
                  <p class="sf-sub lesson__alternative">
                    Can't use the simulator?
                    <a [routerLink]="['/courses', l.courseId, 'lessons', alt.id]">{{
                      alt.title
                    }}</a>
                    covers the same skills and counts for this lesson.
                  </p>
                }
              }
              @case ('signoff') {
                <!-- A supervisor's floor check. The key points below are the checklist;
                     only the supervisor's sign-off (admin app, Floor checks) completes it. -->
                @if (signoff(); as s) {
                  <p class="ls__signed" role="status">
                    <sf-icon name="check" size="sm" /> Signed off {{ signedOn(s.at) }} by
                    {{ s.byName || 'your supervisor' }}.
                  </p>
                  @if (s.note) {
                    <p class="sf-sub">“{{ s.note }}”</p>
                  }
                } @else if (l.progress?.completedAt) {
                  <p class="ls__signed" role="status">This floor check is complete.</p>
                } @else {
                  <p class="sf-sub">
                    This one happens on the job, not on screen. Ask your supervisor for your floor
                    check. They'll watch you do each item under Key points, then sign it off. Your
                    course finishes when they do.
                  </p>
                }
              }
              @default {
                @if (externalLink(); as href) {
                  <a
                    class="sf-btn sf-btn--secondary"
                    [href]="href"
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    Open {{ typeName() }} content
                  </a>
                  <p class="sf-sub ls__note" role="note">
                    {{ typeName() }} content opens in a new tab. It is not shown inside this app
                    yet; come back and mark the lesson complete when you finish.
                  </p>
                } @else {
                  <p class="sf-sub" role="note">
                    This {{ typeName() }} lesson cannot be opened in this app yet.
                  </p>
                }
              }
            }
          }
        </section>

        <!-- OSHA expects online training to give access to a qualified person for
             questions (e.g. HazCom letters of interpretation). This opens a ticket to the
             learner's own training team, with the lesson named in the subject. -->
        <p class="ls__ask">
          Question about this lesson?
          <a
            routerLink="/support/new"
            [queryParams]="{ subject: 'Question about: ' + l.title, category: 'lesson' }"
            >Ask a qualified person</a
          >
          at your company.
        </p>
        <!-- Something wrong with the content itself (a wrong answer, a video that won't
             play)? The same sheet as the flag in the top bar, which sends the exact
             lesson and slide to Soteria Forge support. -->
        <p class="ls__ask">
          Something wrong on this page?
          <button type="button" class="ls__report" (click)="reportProblem.open()">
            Report a problem
          </button>
        </p>

        @if (l.keyPoints.length > 0) {
          <section class="sf-card" aria-labelledby="ls-kp">
            <h2 class="sf-h3" id="ls-kp">Key points</h2>
            <ul class="ls__points">
              @for (k of l.keyPoints; track $index) {
                <li>
                  <strong>{{ k.title }}</strong>
                  @if (k.body) {
                    <span> {{ k.body }}</span>
                  }
                </li>
              }
            </ul>
          </section>
        }

        @if (tenantId() && uid()) {
          <!-- Otis stands by on every lesson. The chat is created on first open, then kept
               (hidden, not destroyed) so the conversation survives closing the panel. -->
          <div class="ls__otis">
            @if (tutorOpened()) {
              <section
                id="ls-otis-panel"
                class="ls__otis-panel"
                role="region"
                aria-label="Ask Otis about this lesson"
                [hidden]="!tutorVisible()"
              >
                <assurance-tutor-chat
                  [tenantId]="tenantId()!"
                  [uid]="uid()!"
                  [courseId]="courseId()"
                  [moduleId]="l.moduleId"
                />
              </section>
            }
            <button
              type="button"
              class="ls__otis-launch"
              aria-controls="ls-otis-panel"
              [attr.aria-expanded]="tutorVisible()"
              (click)="toggleTutor()"
            >
              <assurance-otis [size]="52" [mood]="tutorVisible() ? 'happy' : 'idle'" />
              <span>{{ tutorVisible() ? 'Close Otis' : 'Ask Otis' }}</span>
            </button>
          </div>
        }

        @if (l.quiz; as quiz) {
          <section class="sf-card">
            <assurance-knowledge-check
              [lessonId]="l.id"
              [courseId]="courseId()"
              [quiz]="quiz"
              (completed)="onCompleted($event)"
            />
          </section>
        } @else if (savedOffline()) {
          <p class="ls__offline" role="status">
            Saved on this device. Your completion will be sent when you're back online.
          </p>
        } @else if (
          !l.standardsManaged &&
          !launched() &&
          !gameId() &&
          (view() !== 'slides' || completeError()) &&
          !completion() &&
          !l.progress?.completedAt
        ) {
          <div class="ls__actions">
            @if (completeError()) {
              <p class="ls__error" role="alert">{{ completeError() }}</p>
            }
            <button
              type="button"
              class="sf-btn sf-btn--primary"
              [disabled]="completing()"
              [attr.aria-busy]="completing()"
              (click)="markComplete()"
            >
              {{ completing() ? 'Saving…' : 'Mark as complete' }}
            </button>
          </div>
        }

        @if (completion()?.award; as award) {
          @if (!awardSeen()) {
            <assurance-award-overlay
              [award]="award"
              [courseCompleted]="!!completion()?.completed"
              (closed)="awardSeen.set(true)"
            />
          }
        }

        <div class="ls__live" role="status" aria-live="polite">
          @if (completion(); as c) {
            <div class="sf-feedback">
              <strong>Lesson complete.</strong> Course progress: {{ c.progressPct }}%.
              @if (c.completed) {
                You finished the course.
              }
            </div>
          } @else if (l.progress?.completedAt) {
            <div class="sf-feedback">You completed this lesson earlier.</div>
          }
        </div>

        <nav class="ls__nav" aria-label="Lesson navigation">
          @if (prev(); as p) {
            <a
              class="sf-btn sf-btn--secondary"
              [routerLink]="['/courses', l.courseId, 'lessons', p.id]"
            >
              Previous: {{ p.title }}
            </a>
          }
          @if (next(); as n) {
            <a
              class="sf-btn"
              [class.sf-btn--primary]="done()"
              [class.sf-btn--secondary]="!done()"
              [routerLink]="['/courses', l.courseId, 'lessons', n.id]"
            >
              Next: {{ n.title }}
              <sf-icon name="arrow-right" size="sm" />
            </a>
          } @else if (done()) {
            <a class="sf-btn sf-btn--primary" [routerLink]="['/courses', l.courseId]">
              Back to course
            </a>
          }
        </nav>
      }
    </article>
  `,
  styles: [
    `
      .ls {
        display: flex;
        flex-direction: column;
        gap: var(--sf-space-5);
        max-width: 52rem;
      }
      .ls__back {
        align-self: flex-start;
        min-height: 44px;
      }
      .ls__head {
        display: flex;
        flex-direction: column;
        gap: var(--sf-space-2);
      }
      .ls__label {
        align-self: flex-start;
        margin: 0;
      }
      .ls__meta {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: var(--sf-space-2);
      }
      .ls__time {
        display: inline-flex;
        align-items: center;
        gap: var(--sf-space-1);
      }
      .ls__video {
        width: 100%;
        max-height: 28rem;
        border-radius: var(--sf-radius-md);
        background: #000;
      }
      .ls__ask {
        margin: 0;
        color: var(--sf-ink-2, inherit);
      }
      .ls__report {
        min-height: 44px;
        padding: 0;
        border: 0;
        background: none;
        color: var(--sf-link, var(--sf-ember, inherit));
        font: inherit;
        text-decoration: underline;
        cursor: pointer;
      }
      .ls__signed {
        display: flex;
        align-items: center;
        gap: var(--sf-space-2);
        font-weight: 600;
      }
      .ls__note {
        margin: var(--sf-space-3) 0 0;
      }
      .ls__points {
        margin: var(--sf-space-3) 0 0;
        padding-left: var(--sf-space-5);
        display: flex;
        flex-direction: column;
        gap: var(--sf-space-2);
      }
      .ls__actions,
      .ls__nav {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: var(--sf-space-3);
      }
      .ls__nav .sf-btn,
      .ls__actions .sf-btn {
        min-height: 44px;
      }
      /* Lesson titles can be long: let the label wrap instead of overflowing a fixed height. */
      .ls__nav .sf-btn {
        height: auto;
        padding-block: var(--sf-space-2);
        white-space: normal;
        text-align: left;
      }
      #ls-title:focus-visible {
        outline: 3px solid rgba(220, 72, 27, 0.45);
        outline-offset: 4px;
      }
      /* Sits above the phone tab bar and the home indicator (iPhone Duo folded). */
      .ls__otis {
        position: fixed;
        right: max(1rem, env(safe-area-inset-right, 0px));
        bottom: calc(1rem + var(--sf-shell-bottom-inset, env(safe-area-inset-bottom, 0px)));
        z-index: 40;
        display: flex;
        flex-direction: column;
        align-items: flex-end;
        gap: 0.75rem;
      }
      .ls__otis-panel {
        width: min(26rem, calc(100vw - 2rem));
        height: min(38rem, calc(100dvh - 8rem - var(--sf-shell-bottom-inset, 0px)));
        overflow: hidden;
        border-radius: 1rem;
        background: var(--sf-surface, #fff);
        box-shadow: 0 18px 48px rgba(14, 17, 23, 0.28);
      }
      .ls__otis-panel[hidden] {
        display: none;
      }
      .ls__otis-launch {
        display: inline-flex;
        align-items: center;
        gap: 0.5rem;
        min-height: 44px;
        padding: 0.25rem 1rem 0.25rem 0.375rem;
        border: 2px solid #22c9e0;
        border-radius: 999px;
        background: #0e1117;
        color: #f4f5f7;
        font: inherit;
        font-weight: var(--sf-weight-semibold, 600);
        cursor: pointer;
        box-shadow: 0 8px 24px rgba(14, 17, 23, 0.3);
      }
      .ls__otis-launch:focus-visible {
        outline: 3px solid #22c9e0;
        outline-offset: 3px;
      }
      .ls__error {
        color: var(--sf-danger);
        font-weight: var(--sf-weight-semibold);
        margin: 0 0 var(--sf-space-3);
      }
      .ls__offline {
        color: var(--sf-ink-2);
        margin: 0;
      }
    `,
  ],
})
export class LessonComponent {
  private readonly scormPlayer = viewChild(ManagedScormPlayerComponent);

  canLeave(): boolean {
    return (
      !this.scormPlayer()?.hasUnsavedChanges() ||
      window.confirm('SCORM progress has not been saved. Leave and lose unsaved changes?')
    );
  }
  private readonly api = inject(LearningApi);
  private readonly outbox = inject(CompletionOutbox);
  private readonly auth = inject(AuthService);
  private readonly tenantSvc = inject(TenantService);
  protected readonly tenantId = computed(() => this.tenantSvc.tenantId() ?? null);
  protected readonly uid = computed(() => this.auth.principal()?.uid ?? null);
  /** The coach chat is created the first time Otis is opened, then kept. */
  protected readonly tutorOpened = signal(false);
  protected readonly tutorVisible = signal(false);
  protected toggleTutor(): void {
    this.tutorOpened.set(true);
    this.tutorVisible.update((open) => !open);
  }
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly injector = inject(Injector);
  private hasShownLesson = false;

  /** Route params (withComponentInputBinding). */
  readonly courseId = input.required<string>();
  readonly lessonId = input.required<string>();
  /**
   * `?slide=7` opens a slide lesson on slide 7 (1-based). The "go to the spot" link in
   * a problem report uses it, so support lands on the exact slide that was reported.
   */
  readonly slide = input<string | undefined>(undefined);
  protected readonly startSlide = computed(() => {
    const n = Number.parseInt(this.slide() ?? '', 10);
    return Number.isFinite(n) && n > 0 ? n - 1 : 0;
  });
  protected readonly reportProblem = inject(ReportProblemService);
  /** `?challenge=daily` from the Arcade: play today's shared daily-challenge run. */
  readonly challenge = input<'daily' | undefined, string | undefined>(undefined, {
    transform: (value) => (value === 'daily' ? 'daily' : undefined),
  });

  readonly lesson = signal<ApiLesson | null>(null);
  readonly outline = signal<ApiCourseOutline | null>(null);
  readonly loading = signal(true);
  readonly error = signal<string | null>(null);
  readonly completion = signal<ApiCompletion | null>(null);
  readonly completing = signal(false);
  /** The award overlay shows once per completion; closing it keeps it closed. */
  readonly awardSeen = signal(false);
  readonly completeError = signal<string | null>(null);
  /** "Mark as complete" was queued offline and is waiting to be sent. */
  readonly savedOffline = signal(false);
  /** Signed URL for an uploaded (`asset:<id>`) video; it expires, so it is never cached. */
  readonly assetSrc = signal('');
  readonly assetPending = signal(false);
  readonly assetError = signal<string | null>(null);

  private loadSeq = 0;
  /** Seat time: visible minutes on this lesson, reported to the server. */
  // Its 30-second timer runs outside Angular's zone so it never keeps the app "unstable".
  private readonly seatTimer = inject(NgZone).runOutsideAngular(
    () => new SeatTimer(this.api, inject(DestroyRef)),
  );

  constructor() {
    effect(() => {
      this.lessonId();
      this.courseId();
      void this.load();
    });
  }

  async load(): Promise<void> {
    const seq = ++this.loadSeq;
    const lessonId = this.lessonId();
    this.seatTimer.stop(); // report the previous lesson's time before switching
    this.loading.set(true);
    this.error.set(null);
    this.lesson.set(null);
    this.completion.set(null);
    this.awardSeen.set(false);
    this.completeError.set(null);
    // untracked: the effect that calls load() must not rerun when the outbox changes.
    this.savedOffline.set(untracked(() => this.outbox.isQueued(lessonId)));
    this.assetSrc.set('');
    this.assetError.set(null);
    // Fetch lesson and outline together; the outline powers the label, Previous/Next and the
    // enrollment check. A missing outline never blocks the lesson itself.
    const [lessonRes, outlineRes] = await Promise.allSettled([
      this.api.lesson(lessonId),
      this.api.course(this.courseId()),
    ]);
    if (seq !== this.loadSeq) return;
    if (lessonRes.status === 'rejected') {
      this.outline.set(outlineRes.status === 'fulfilled' ? outlineRes.value : null);
      this.error.set(
        typeof navigator !== 'undefined' && navigator.onLine === false
          ? "You're offline and this lesson isn't saved on this device. It needs a connection."
          : apiErrorMessage(lessonRes.reason, 'Could not load this lesson. Please try again.'),
      );
      this.loading.set(false);
      return;
    }
    let outline = outlineRes.status === 'fulfilled' ? outlineRes.value : null;
    // The server rejects progress calls without an enrollment (403), and a deep link can arrive
    // before the learner ever opened the course. Enrolling is idempotent.
    if (outline && outline.enrollment === null && outline.status === 'published') {
      try {
        await this.api.enroll(this.courseId());
        if (seq !== this.loadSeq) return;
        outline = await this.api.course(this.courseId());
      } catch (e) {
        if (seq !== this.loadSeq) return;
        this.completeError.set(
          apiErrorMessage(e, 'Could not enroll you in this course. Progress may not be saved.'),
        );
      }
    }
    if (seq !== this.loadSeq) return;
    this.outline.set(outline);
    this.lesson.set(lessonRes.value);
    this.loading.set(false);
    // Only enrolled learners get credit; staff previewing a course don't.
    if (outline?.enrollment) this.seatTimer.start(lessonId);
    else this.seatTimer.stop();
    void this.resolveAsset();
    if (this.hasShownLesson) {
      // Navigating between lessons destroys the clicked link; restore focus to the new title.
      afterNextRender(
        () => this.host.nativeElement.querySelector<HTMLElement>('#ls-title')?.focus(),
        {
          injector: this.injector,
        },
      );
    }
    this.hasShownLesson = true;
  }

  /** Flat, ordered lessons of the course. */
  private readonly flat = computed<ApiLessonSummary[]>(() =>
    (this.outline()?.modules ?? []).flatMap((m) => m.lessons),
  );

  private readonly index = computed(() => this.flat().findIndex((x) => x.id === this.lessonId()));

  readonly prev = computed(() => {
    const i = this.index();
    return i > 0 ? this.flat()[i - 1] : null;
  });

  readonly next = computed(() => {
    const i = this.index();
    return i >= 0 && i < this.flat().length - 1 ? this.flat()[i + 1] : null;
  });

  readonly done = computed(() => !!this.completion() || !!this.lesson()?.progress?.completedAt);

  readonly label = computed(() => {
    const l = this.lesson();
    if (!l) return '';
    const mod = (l.moduleLabel || l.moduleTitle || '').toUpperCase();
    const outlineMod = this.outline()?.modules.find((m) => m.id === l.moduleId);
    const pos = outlineMod ? outlineMod.lessons.findIndex((x) => x.id === l.id) + 1 : 0;
    return outlineMod && pos > 0
      ? `${mod} · LESSON ${pos} OF ${outlineMod.lessons.length}`
      : mod || 'LESSON';
  });

  /** cmi5 and Unity lessons complete only through what the content reports; a floor
   * check only through the supervisor's sign-off. Neither gets a "Mark complete" button. */
  readonly launched = computed(() => {
    const t = this.lesson()?.contentType;
    return t === 'cmi5' || t === 'unity' || t === 'signoff';
  });

  /** The supervisor's sign-off on a floor check, as the server stored it. */
  readonly signoff = computed(() => {
    const s = this.lesson()?.progress?.runtime?.['signoff'];
    return s && typeof s === 'object' && 'at' in s
      ? (s as { at: string; byName?: string; note?: string })
      : null;
  });

  signedOn(iso: string): string {
    return new Intl.DateTimeFormat('en-US', { dateStyle: 'medium' }).format(new Date(iso));
  }

  /** The id of the activity a `game` lesson plays here; empty when it only links out. */
  readonly gameId = computed(() => {
    const l = this.lesson();
    return l?.contentType === 'game' && GAME_ID.test(l.assetRef) ? l.assetRef : '';
  });

  /** Which player the lesson gets. A game lesson with no activity falls back to its link. */
  readonly view = computed(() => {
    const t = this.lesson()?.contentType;
    return t === 'game' && !this.gameId() ? 'other' : t;
  });

  readonly typeName = computed(() => {
    const t = this.lesson()?.contentType;
    return t === 'scorm' ? 'SCORM' : t === 'cmi5' ? 'cmi5' : t === 'unity' ? 'Unity' : (t ?? '');
  });

  readonly videoSrc = computed(() => {
    const l = this.lesson();
    if (!l) return '';
    if (HTTP_URL.test(l.externalUrl)) return l.externalUrl;
    if (this.assetSrc()) return this.assetSrc();
    return HTTP_URL.test(l.assetRef) || l.assetRef.startsWith('/') ? l.assetRef : '';
  });

  readonly isVideoFile = computed(() => {
    const l = this.lesson();
    const src = this.videoSrc();
    return !!l && !!src && (src === l.assetRef || src === this.assetSrc() || VIDEO_FILE.test(src));
  });

  /** Video lessons whose file was uploaded to Forge storage get a fresh signed URL. */
  async resolveAsset(): Promise<void> {
    const l = this.lesson();
    const id =
      l?.contentType === 'video' && !HTTP_URL.test(l.externalUrl)
        ? ASSET_REF.exec(l.assetRef)?.[1]
        : undefined;
    if (!l || !id) return;
    const seq = this.loadSeq;
    this.assetPending.set(true);
    this.assetError.set(null);
    try {
      const { url } = await this.api.assetUrl(id);
      if (seq === this.loadSeq) this.assetSrc.set(url);
    } catch (e) {
      if (seq === this.loadSeq) {
        this.assetError.set(apiErrorMessage(e, 'Could not load the video. Please try again.'));
      }
    } finally {
      if (seq === this.loadSeq) this.assetPending.set(false);
    }
  }

  readonly externalLink = computed(() => {
    const url = this.lesson()?.externalUrl ?? '';
    return HTTP_URL.test(url) ? url : '';
  });

  onCompleted(c: ApiCompletion): void {
    this.completion.set(c);
  }

  async markComplete(): Promise<void> {
    const l = this.lesson();
    if (!l || this.completing()) return;
    this.completing.set(true);
    this.completeError.set(null);
    try {
      const result = await this.outbox.complete(l.id);
      if (result === 'queued') this.savedOffline.set(true);
      else this.completion.set(result);
    } catch (e) {
      this.completeError.set(apiErrorMessage(e, 'Could not save your progress. Please try again.'));
    } finally {
      this.completing.set(false);
    }
  }
}
