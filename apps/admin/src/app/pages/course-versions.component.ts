import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  signal,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { TRANSLOCO_TRANSPILER, TranslocoService } from '@jsverse/transloco';
import { of } from 'rxjs';
import { AuthoringApi, type ApiCourseVersions, authoringErrorMessage } from '@assurance/lms-core';
import { SfCourseChangelogComponent } from '@assurance/ui';

/*
 * The course editor's "Versions" panel (docs/course-versioning.md):
 *
 * - the version and the full changelog, so an admin can see what changed and when;
 * - how many learners finished each version, which is what an auditor asks for;
 * - after a major (safety or assessment) change, the learners who finished an older
 *   major version, with a button that reopens their course for retraining by a due
 *   date. Reopening archives the finished pass first, so their certificate and records
 *   still show the version they were trained on.
 *
 * Hidden for courses built in the admin app (they have no version).
 */

type Lang = 'en' | 'es';

const TEXT = {
  en: {
    title: 'Versions',
    intro:
      'This course is versioned from its content files. Each finished pass records the version the learner took.',
    finishes: 'Finished, by version',
    before: 'Before versions were recorded',
    learners: (n: number) => (n === 1 ? '1 learner' : `${n} learners`),
    noFinishes: 'Nobody has finished this course yet.',
    retrainTitle: 'Retraining after a safety or assessment change',
    retrainIntro: (v: string) =>
      `These learners finished an older major version than ${v}. Pick who should retake it and when it's due. Their earlier certificate and records stay as they were.`,
    nobodyDue: 'Nobody needs retraining for the current version.',
    selectAll: 'Select all',
    finishedOn: (v: string, d: string) => `Finished version ${v} on ${d}`,
    due: 'Due date',
    reopen: (n: number) => (n === 1 ? 'Reopen for 1 learner' : `Reopen for ${n} learners`),
    reopened: (n: number, s: number) =>
      `Reopened for ${n}.` + (s ? ` ${s} skipped (already reopened or not due).` : ''),
    loadError: 'Could not load the versions.',
    retrainError: 'Could not reopen the course.',
  },
  es: {
    title: 'Versiones',
    intro:
      'Este curso tiene versiones según sus archivos de contenido. Cada curso terminado guarda la versión que tomó el participante.',
    finishes: 'Terminados, por versión',
    before: 'Antes de que se registraran versiones',
    learners: (n: number) => (n === 1 ? '1 participante' : `${n} participantes`),
    noFinishes: 'Nadie ha terminado este curso todavía.',
    retrainTitle: 'Reentrenamiento después de un cambio de seguridad o de evaluación',
    retrainIntro: (v: string) =>
      `Estos participantes terminaron una versión mayor anterior a ${v}. Elige quién debe volver a tomarlo y la fecha límite. Su certificado y registros anteriores se conservan.`,
    nobodyDue: 'Nadie necesita reentrenamiento para la versión actual.',
    selectAll: 'Seleccionar todos',
    finishedOn: (v: string, d: string) => `Terminó la versión ${v} el ${d}`,
    due: 'Fecha límite',
    reopen: (n: number) =>
      n === 1 ? 'Reabrir para 1 participante' : `Reabrir para ${n} participantes`,
    reopened: (n: number, s: number) =>
      `Reabierto para ${n}.` + (s ? ` ${s} omitidos (ya reabiertos o no corresponde).` : ''),
    loadError: 'No se pudieron cargar las versiones.',
    retrainError: 'No se pudo reabrir el curso.',
  },
} as const;

/** Thirty days from today as YYYY-MM-DD: a sensible default due date for a retake. */
function inThirtyDays(): string {
  const day = new Date();
  day.setDate(day.getDate() + 30);
  return day.toISOString().slice(0, 10);
}

@Component({
  selector: 'assurance-admin-course-versions',
  standalone: true,
  imports: [FormsModule, SfCourseChangelogComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (data(); as d) {
      @if (d.version) {
        <section class="cv" [attr.lang]="lang()" aria-labelledby="cv-title">
          <h2 id="cv-title">{{ t().title }}</h2>
          <p class="cv__hint">{{ t().intro }}</p>

          <sf-course-changelog mode="admin" [version]="d.version" [changelog]="d.changelog" />

          <h3>{{ t().finishes }}</h3>
          @if (d.completions.length) {
            <ul class="cv__counts">
              @for (row of d.completions; track row.version) {
                <li>
                  <span class="cv__v">{{ row.version || t().before }}</span>
                  <span>{{ t().learners(row.learners) }}</span>
                </li>
              }
            </ul>
          } @else {
            <p class="cv__hint">{{ t().noFinishes }}</p>
          }

          <h3>{{ t().retrainTitle }}</h3>
          @if (d.retrainingDue.length) {
            <p class="cv__hint">{{ t().retrainIntro(d.version) }}</p>
            <label class="cv__row cv__row--all">
              <input
                type="checkbox"
                [checked]="allPicked()"
                (change)="pickAll($any($event.target).checked)"
              />
              {{ t().selectAll }}
            </label>
            <ul class="cv__people">
              @for (p of d.retrainingDue; track p.enrollmentId) {
                <li>
                  <label class="cv__row">
                    <input
                      type="checkbox"
                      [checked]="picked().has(p.enrollmentId)"
                      (change)="toggle(p.enrollmentId)"
                    />
                    <span class="cv__name">{{ p.name }}</span>
                    <span class="cv__hint">{{
                      t().finishedOn(p.completedVersion, day(p.completedAt))
                    }}</span>
                  </label>
                </li>
              }
            </ul>
            <div class="cv__actions">
              <label class="cv__due">
                {{ t().due }}
                <input type="date" [(ngModel)]="dueOn" />
              </label>
              <button
                type="button"
                class="cv__button"
                [disabled]="!picked().size || !dueOn || busy()"
                (click)="retrain()"
              >
                {{ t().reopen(picked().size) }}
              </button>
            </div>
          } @else {
            <p class="cv__hint">{{ t().nobodyDue }}</p>
          }
          @if (result(); as r) {
            <p class="cv__ok" role="status">{{ t().reopened(r.reopened, r.skipped) }}</p>
          }
          @if (error(); as e) {
            <p class="cv__error" role="alert">{{ e }}</p>
          }
        </section>
      }
    } @else if (error(); as e) {
      <p class="cv__error" role="alert">{{ e }}</p>
    }
  `,
  styles: [
    `
      .cv {
        display: grid;
        gap: 0.75rem;
        margin-top: 2rem;
        padding: 1rem;
        border: 1px solid var(--sf-border, #e4e7ec);
        border-radius: 0.75rem;
      }
      .cv h2,
      .cv h3 {
        margin: 0;
      }
      .cv h3 {
        margin-top: 0.75rem;
        font-size: 1rem;
      }
      .cv__hint {
        margin: 0;
        color: var(--sf-text-muted, #667085);
        font-size: 0.875rem;
      }
      .cv__counts,
      .cv__people {
        list-style: none;
        margin: 0;
        padding: 0;
        display: grid;
        gap: 0.25rem;
      }
      .cv__counts li {
        display: flex;
        flex-wrap: wrap;
        gap: 0.25rem 1rem;
      }
      .cv__v {
        min-width: 6rem;
        font-weight: 600;
        font-variant-numeric: tabular-nums;
      }
      .cv__row {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 0.25rem 0.75rem;
        min-height: 44px;
      }
      .cv__row input {
        width: 1.25rem;
        height: 1.25rem;
      }
      .cv__name {
        font-weight: 600;
      }
      .cv__actions {
        display: flex;
        flex-wrap: wrap;
        align-items: end;
        gap: 0.75rem;
      }
      .cv__due {
        display: grid;
        gap: 0.25rem;
        font-size: 0.875rem;
      }
      .cv__due input {
        min-height: 44px;
        font-size: 16px;
      }
      .cv__button {
        min-height: 44px;
        padding: 0 1rem;
        border: 0;
        border-radius: 0.5rem;
        background: var(--sf-ember, #dc481b);
        color: #fff;
        font-weight: 600;
        cursor: pointer;
      }
      .cv__button:disabled {
        opacity: 0.5;
        cursor: not-allowed;
      }
      .cv__ok {
        margin: 0;
        color: var(--sf-success, #067647);
      }
      .cv__error {
        margin: 0;
        color: var(--sf-danger, #b42318);
      }
    `,
  ],
})
export class CourseVersionsComponent {
  readonly courseId = input.required<string>();

  private readonly api = inject(AuthoringApi);
  private readonly transloco = inject(TRANSLOCO_TRANSPILER, { optional: true })
    ? inject(TranslocoService)
    : null;
  private readonly active = toSignal(this.transloco?.langChanges$ ?? of(''), {
    initialValue: this.transloco?.getActiveLang() ?? '',
  });
  protected readonly lang = computed<Lang>(() =>
    (this.active() || navigator.language || 'en').toLowerCase().startsWith('es') ? 'es' : 'en',
  );
  protected readonly t = computed(() => TEXT[this.lang()]);

  protected readonly data = signal<ApiCourseVersions | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly busy = signal(false);
  protected readonly picked = signal<ReadonlySet<string>>(new Set());
  protected readonly result = signal<{ reopened: number; skipped: number } | null>(null);
  protected dueOn = inThirtyDays();

  protected readonly allPicked = computed(() => {
    const due = this.data()?.retrainingDue ?? [];
    return due.length > 0 && due.every((p) => this.picked().has(p.enrollmentId));
  });

  constructor() {
    effect(() => {
      void this.load(this.courseId());
    });
  }

  private async load(courseId: string): Promise<void> {
    try {
      this.data.set(await this.api.versions(courseId));
      this.picked.set(new Set());
    } catch (err) {
      this.error.set(authoringErrorMessage(err, this.t().loadError));
    }
  }

  protected toggle(id: string): void {
    const next = new Set(this.picked());
    if (next.has(id)) next.delete(id);
    else next.add(id);
    this.picked.set(next);
  }

  protected pickAll(on: boolean): void {
    this.picked.set(
      on ? new Set((this.data()?.retrainingDue ?? []).map((p) => p.enrollmentId)) : new Set(),
    );
  }

  protected day(iso: string): string {
    return new Date(iso).toLocaleDateString(this.lang() === 'es' ? 'es-MX' : 'en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    });
  }

  protected async retrain(): Promise<void> {
    this.busy.set(true);
    this.error.set(null);
    this.result.set(null);
    try {
      this.result.set(await this.api.retrain(this.courseId(), [...this.picked()], this.dueOn));
      await this.load(this.courseId());
    } catch (err) {
      this.error.set(authoringErrorMessage(err, this.t().retrainError));
    } finally {
      this.busy.set(false);
    }
  }
}
