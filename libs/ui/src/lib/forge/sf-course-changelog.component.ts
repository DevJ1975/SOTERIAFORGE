import { ChangeDetectionStrategy, Component, computed, inject, input } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { TRANSLOCO_TRANSPILER, TranslocoService } from '@jsverse/transloco';
import { of } from 'rxjs';

/*
 * A course's version and "What's changed", for the learner's course page and the admin
 * course editor. The changelog comes from the content's own CHANGELOG.md
 * (backend/apps/learning/versioning.py); docs/course-versioning.md explains the numbers.
 *
 * The labels around it are English or Spanish, following the app's language. The change
 * notes themselves are written by trainers in English, so they are shown as written.
 */

/** One version as the API sends it (ApiCourseRelease in @assurance/shared). */
export interface SfCourseRelease {
  version: string;
  date: string;
  kind: 'major' | 'minor' | 'patch';
  changes: { section: 'Added' | 'Changed' | 'Fixed' | 'Removed'; items: string[] }[];
}

type Lang = 'en' | 'es';

const TEXT = {
  en: {
    version: 'Version',
    updated: 'Updated',
    whatsNew: "What's new",
    seeChanges: 'See what changed',
    whatsChanged: "What's changed",
    sinceYours: (v: string) => `You finished version ${v}. Here's what changed since then.`,
    draft: 'Draft: waiting for trainer sign-off',
    retrain:
      'Safety or assessment change: learners who finished an older version may need to retrain',
    first: 'First release',
    none: 'No changes recorded yet.',
    sections: { Added: 'New', Changed: 'Changed', Fixed: 'Fixed', Removed: 'Removed' },
    kinds: { major: 'Major', minor: 'Minor', patch: 'Patch' },
  },
  es: {
    version: 'Versión',
    updated: 'Actualizado',
    whatsNew: 'Novedades',
    seeChanges: 'Ver qué cambió',
    whatsChanged: 'Qué cambió',
    sinceYours: (v: string) => `Terminaste la versión ${v}. Esto es lo que cambió desde entonces.`,
    draft: 'Borrador: pendiente de aprobación del instructor',
    retrain:
      'Cambio de seguridad o de evaluación: quienes terminaron una versión anterior pueden necesitar reentrenamiento',
    first: 'Primera versión',
    none: 'Todavía no hay cambios registrados.',
    sections: { Added: 'Nuevo', Changed: 'Cambió', Fixed: 'Corregido', Removed: 'Eliminado' },
    kinds: { major: 'Mayor', minor: 'Menor', patch: 'Corrección' },
  },
} as const;

/** (major, minor, patch), or null for a blank or odd version. */
export function parseVersion(version: string): [number, number, number] | null {
  const m = /^(\d+)\.(\d+)\.(\d+)$/.exec(version.trim());
  return m ? [Number(m[1]), Number(m[2]), Number(m[3])] : null;
}

/** Whether version `a` is older than `b`. Unknown versions are never "older". */
export function isOlder(a: string, b: string): boolean {
  const x = parseVersion(a);
  const y = parseVersion(b);
  if (!x || !y) return false;
  for (let i = 0; i < 3; i++) {
    if (x[i] !== y[i]) return x[i] < y[i];
  }
  return false;
}

/**
 * The releases a learner should read: everything newer than the version they finished,
 * or just the newest one when they haven't finished (or finished the current version).
 */
export function releasesToShow(
  changelog: readonly SfCourseRelease[],
  completedVersion = '',
): SfCourseRelease[] {
  if (!changelog.length) return [];
  const current = changelog[0].version;
  if (completedVersion && isOlder(completedVersion, current)) {
    return changelog.filter((r) => isOlder(completedVersion, r.version));
  }
  return [changelog[0]];
}

@Component({
  selector: 'sf-course-changelog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (version()) {
      <section class="sf-cl" [attr.lang]="lang()" [attr.aria-labelledby]="headingId()">
        <div class="sf-cl__head">
          <h2 class="sf-cl__title" [id]="headingId()">
            {{ mode() === 'admin' ? t().whatsChanged : t().whatsNew }}
          </h2>
          <span class="sf-cl__chip">{{ t().version }} {{ version() }}</span>
          @if (newestDate()) {
            <span class="sf-cl__date">{{ t().updated }} {{ newestDate() }}</span>
          }
        </div>
        @if (isDraft()) {
          <p class="sf-cl__note sf-cl__note--draft">{{ t().draft }}</p>
        }

        @if (mode() === 'learner') {
          @if (sinceNote(); as note) {
            <p class="sf-cl__note">{{ note }}</p>
          }
          <details class="sf-cl__details" [open]="!!sinceNote()">
            <summary>{{ t().seeChanges }}</summary>
            @for (release of shown(); track release.version) {
              <div class="sf-cl__release">
                @if (shown().length > 1) {
                  <h3 class="sf-cl__rel-title">
                    {{ t().version }} {{ release.version }} · {{ formatDate(release.date) }}
                  </h3>
                }
                @for (group of release.changes; track group.section) {
                  <p class="sf-cl__section">{{ t().sections[group.section] }}</p>
                  <ul class="sf-cl__list">
                    @for (item of group.items; track $index) {
                      <li>{{ item }}</li>
                    }
                  </ul>
                }
              </div>
            }
          </details>
        } @else {
          @for (release of changelog(); track release.version; let last = $last) {
            <article class="sf-cl__release sf-cl__release--admin">
              <h3 class="sf-cl__rel-title">
                {{ release.version }}
                <span class="sf-cl__date">{{ formatDate(release.date) }}</span>
                <span class="sf-cl__kind sf-cl__kind--{{ release.kind }}">
                  {{ last ? t().first : t().kinds[release.kind] }}
                </span>
              </h3>
              @if (!last && release.kind === 'major' && (parse(release.version)?.[0] ?? 0) >= 1) {
                <p class="sf-cl__note sf-cl__note--retrain">{{ t().retrain }}</p>
              }
              @for (group of release.changes; track group.section) {
                <p class="sf-cl__section">{{ t().sections[group.section] }}</p>
                <ul class="sf-cl__list">
                  @for (item of group.items; track $index) {
                    <li>{{ item }}</li>
                  }
                </ul>
              }
            </article>
          } @empty {
            <p class="sf-cl__note">{{ t().none }}</p>
          }
        }
      </section>
    }
  `,
  styles: [
    `
      .sf-cl {
        display: grid;
        gap: 0.5rem;
      }
      .sf-cl__head {
        display: flex;
        flex-wrap: wrap;
        align-items: baseline;
        gap: 0.5rem 0.75rem;
      }
      .sf-cl__title {
        margin: 0;
        font-size: 1.0625rem;
        font-weight: 700;
      }
      .sf-cl__chip {
        display: inline-block;
        padding: 0.125rem 0.5rem;
        border-radius: 999px;
        background: var(--sf-surface-2, #eef1f6);
        font-size: 0.8125rem;
        font-weight: 600;
        font-variant-numeric: tabular-nums;
      }
      .sf-cl__date {
        color: var(--sf-text-muted, #667085);
        font-size: 0.8125rem;
        font-weight: 400;
      }
      .sf-cl__note {
        margin: 0;
        font-size: 0.875rem;
      }
      .sf-cl__note--draft {
        color: var(--sf-text-muted, #667085);
      }
      .sf-cl__note--retrain {
        padding: 0.375rem 0.625rem;
        border-left: 3px solid var(--sf-warning, #b54708);
        background: var(--sf-warning-bg, #fffaeb);
      }
      .sf-cl__details summary {
        cursor: pointer;
        font-weight: 600;
        min-height: 44px;
        display: flex;
        align-items: center;
      }
      .sf-cl__release {
        display: grid;
        gap: 0.25rem;
      }
      .sf-cl__release + .sf-cl__release {
        margin-top: 0.75rem;
      }
      .sf-cl__release--admin {
        padding-top: 0.75rem;
        border-top: 1px solid var(--sf-border, #e4e7ec);
      }
      .sf-cl__rel-title {
        display: flex;
        flex-wrap: wrap;
        align-items: baseline;
        gap: 0.25rem 0.625rem;
        margin: 0;
        font-size: 0.9375rem;
        font-weight: 700;
        font-variant-numeric: tabular-nums;
      }
      .sf-cl__kind {
        font-size: 0.75rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        color: var(--sf-text-muted, #667085);
      }
      .sf-cl__kind--major {
        color: var(--sf-warning, #b54708);
      }
      .sf-cl__section {
        margin: 0.25rem 0 0;
        font-size: 0.8125rem;
        font-weight: 700;
        color: var(--sf-text-muted, #667085);
      }
      .sf-cl__list {
        margin: 0;
        padding-left: 1.25rem;
        display: grid;
        gap: 0.25rem;
        font-size: 0.9375rem;
        line-height: 1.45;
        /* Long safety notes wrap on the folded iPhone Duo (466 pt) rather than scroll. */
        overflow-wrap: anywhere;
      }
    `,
  ],
})
export class SfCourseChangelogComponent {
  /** The course's current version ("" hides the whole block: an unversioned course). */
  readonly version = input('');
  /** Newest first, as the API sends it. */
  readonly changelog = input<readonly SfCourseRelease[]>([]);
  /** "learner": the newest notes, folded away. "admin": the whole history. */
  readonly mode = input<'learner' | 'admin'>('learner');
  /** The version the learner finished, if they have; shows everything since. */
  readonly completedVersion = input('');

  private static nextId = 0;
  protected readonly headingId = computed(() => `sf-cl-${this.id}`);
  private readonly id = SfCourseChangelogComponent.nextId++;

  // The app's language when Transloco is set up, else the device's. TranslocoService is
  // provided in root but can't be built without the app's Transloco setup (tests, an
  // app that hasn't adopted it), so look for that setup first.
  private readonly transloco = inject(TRANSLOCO_TRANSPILER, { optional: true })
    ? inject(TranslocoService)
    : null;
  private readonly active = toSignal(this.transloco?.langChanges$ ?? of(''), {
    initialValue: this.transloco?.getActiveLang() ?? '',
  });
  protected readonly lang = computed<Lang>(() => {
    const chosen =
      this.active() || (typeof navigator !== 'undefined' ? navigator.language : 'en') || 'en';
    return chosen.toLowerCase().startsWith('es') ? 'es' : 'en';
  });
  protected readonly t = computed(() => TEXT[this.lang()]);

  protected readonly isDraft = computed(() => parseVersion(this.version())?.[0] === 0);
  protected readonly shown = computed(() =>
    releasesToShow(this.changelog(), this.completedVersion()),
  );
  protected readonly sinceNote = computed(() => {
    const done = this.completedVersion();
    return done && isOlder(done, this.version()) ? this.t().sinceYours(done) : '';
  });
  protected readonly newestDate = computed(() => {
    const newest = this.changelog()[0];
    return newest ? this.formatDate(newest.date) : '';
  });

  protected parse = parseVersion;

  /** "Dec 15, 2026" / "15 dic 2026", read as a calendar day (no time zone shift). */
  protected formatDate(day: string): string {
    const [y, m, d] = day.split('-').map(Number);
    if (!y || !m || !d) return day;
    return new Intl.DateTimeFormat(this.lang() === 'es' ? 'es-MX' : 'en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      timeZone: 'UTC',
    }).format(new Date(Date.UTC(y, m - 1, d)));
  }
}
