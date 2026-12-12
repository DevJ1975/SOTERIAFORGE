import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  computed,
  inject,
  output,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import {
  type Blueprint,
  type BlueprintChoice,
  type BlueprintCourse,
  type Track,
  type TrackSummary,
  PENDING_REASON_LABELS,
  WorkforceService,
  adminErrorMessage,
} from '@assurance/tenant';

/**
 * Role blueprints: set up positions from a Training track (Forge Manufacturing).
 *
 * A blueprint lists the courses a job needs, when they are due, how often they repeat
 * and the OSHA rule behind each. Setting one up creates the position in the matrix with
 * those courses; courses the organization doesn't have yet wait as "Coming soon" and
 * join on their own when they arrive. Nothing the admin changed is ever undone.
 */
@Component({
  selector: 'assurance-admin-role-blueprints',
  standalone: true,
  imports: [FormsModule, ButtonModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="rb">
      <p class="rb__help">
        Pick the jobs at your site. Each role blueprint sets up a position with the courses that job
        needs, when they're due and how often they repeat. You can rename the position, add or
        remove courses afterwards in the Matrix tab.
      </p>

      @if (error()) {
        <p class="rb__error" role="alert">{{ error() }}</p>
      }
      @if (done()) {
        <p class="rb__notice" role="status">{{ done() }}</p>
      }

      @if (tracks().length > 1) {
        <div class="rb__tracks" role="radiogroup" aria-label="Training track">
          @for (t of tracks(); track t.key) {
            <button
              type="button"
              role="radio"
              [attr.aria-checked]="track()?.key === t.key"
              [class.active]="track()?.key === t.key"
              (click)="openTrack(t.key)"
            >
              {{ t.title }} track
            </button>
          }
        </div>
      }

      @if (track(); as t) {
        <header class="rb__head">
          <div>
            <h2>{{ t.title }} track</h2>
            <p>{{ t.description }}</p>
          </div>
          @if (t.reviewStatus !== 'approved') {
            <span class="rb__badge rb__badge--review" title="Citations are drafts until reviewed">
              Citations under review
            </span>
          }
        </header>

        @for (group of groups(); track group.kind) {
          <h3 class="rb__group">{{ group.label }}</h3>
          <p class="rb__group-help">{{ group.help }}</p>
          <ul class="rb__list">
            @for (b of group.items; track b.key) {
              @let open = expanded() === b.key;
              <li class="rb__card" [class.picked]="isPicked(b.key)">
                <div class="rb__row">
                  <label class="rb__pick">
                    <input
                      type="checkbox"
                      [checked]="isPicked(b.key)"
                      (change)="togglePick(b)"
                      [attr.aria-label]="'Set up ' + b.name"
                    />
                    <span class="rb__name">
                      {{ b.name }}
                      <small>{{ b.titles }}</small>
                    </span>
                  </label>
                  <span class="rb__status">
                    @if (b.outdated) {
                      <span class="rb__badge rb__badge--new">Update: {{ newCount(b) }} new</span>
                    } @else if (b.applied) {
                      <span class="rb__badge rb__badge--done">Set up</span>
                    } @else if (b.positionId) {
                      <span class="rb__badge">You have "{{ b.positionName }}"</span>
                    }
                    <span class="rb__count"
                      >{{ readyCount(b) }}/{{ b.requirements.length }} ready</span
                    >
                  </span>
                  <button
                    type="button"
                    class="rb__more"
                    [attr.aria-expanded]="open"
                    [attr.aria-controls]="'rb-' + b.key"
                    (click)="expanded.set(open ? null : b.key)"
                  >
                    {{ open ? 'Hide courses' : 'Courses' }}
                  </button>
                </div>

                @if (open) {
                  <div class="rb__courses" [id]="'rb-' + b.key">
                    @if (b.description) {
                      <p class="rb__desc">{{ b.description }}</p>
                    }
                    <ul>
                      @for (c of b.requirements; track c.courseKey) {
                        <li [class.muted]="c.inPosition">
                          <label>
                            <input
                              type="checkbox"
                              [checked]="c.inPosition || isCourseOn(b, c)"
                              [disabled]="c.inPosition"
                              (change)="toggleCourse(b, c)"
                              [attr.aria-label]="'Include ' + c.title"
                            />
                            <span class="rb__ctitle">
                              {{ c.title }}
                              @if (c.isNew) {
                                <span class="rb__badge rb__badge--new">New</span>
                              }
                            </span>
                          </label>
                          <span class="rb__chips">
                            <span class="rb__chip" [class]="'rb__chip rb__chip--' + chipKind(c)">
                              {{ availability(c) }}
                            </span>
                            @if (c.onboarding) {
                              <span class="rb__chip">Onboarding</span>
                            }
                            @if (c.dueWithinDays !== null) {
                              <span class="rb__chip">Due in {{ c.dueWithinDays }}d</span>
                            }
                            @if (c.refresherMonths) {
                              <span class="rb__chip">Every {{ every(c.refresherMonths) }}</span>
                            }
                          </span>
                          @if (c.cite) {
                            <small class="rb__cite">Why: {{ c.cite }}</small>
                          }
                          @if (c.condition) {
                            <small class="rb__cond">{{ c.condition }}</small>
                          }
                          @if (c.note && c.availability !== 'ready') {
                            <small class="rb__cite">{{ c.note }}</small>
                          }
                        </li>
                      }
                    </ul>
                  </div>
                }
              </li>
            }
          </ul>
        }

        <div class="rb__bar">
          <span>{{ pickedCount() }} selected</span>
          <p-button
            [label]="
              pickedCount() === 0
                ? 'Pick positions to set up'
                : pickedCount() === 1
                  ? 'Set up 1 position'
                  : 'Set up ' + pickedCount() + ' positions'
            "
            [disabled]="pickedCount() === 0"
            [loading]="saving()"
            (onClick)="apply()"
          />
        </div>

        @if (t.gaps.length) {
          <h3 class="rb__group">Courses coming soon</h3>
          <p class="rb__group-help">
            Soteria is building these. Positions that need them show them as "Coming soon", and they
            join the position on their own when they're released.
          </p>
          <ul class="rb__gaps">
            @for (g of t.gaps; track g.courseKey) {
              <li>
                <span class="rb__tier">Tier {{ g.tier ?? '-' }}</span>
                <span>
                  <strong>{{ g.title }}</strong>
                  <small>{{ g.cite }}</small>
                  @if (g.positions.length) {
                    <small>For: {{ g.positions.join(', ') }}</small>
                  }
                </span>
              </li>
            }
          </ul>
        }
      } @else if (!error()) {
        <p>Loading Training tracks…</p>
      }
    </section>
  `,
  styles: [
    `
      .rb__help,
      .rb__group-help {
        color: #475569;
        max-width: 60rem;
      }
      .rb__error {
        color: #b91c1c;
      }
      .rb__notice {
        color: #166534;
        background: #dcfce7;
        padding: 0.5rem 0.75rem;
        border-radius: 0.5rem;
      }
      .rb__tracks {
        display: flex;
        gap: 0.5rem;
        flex-wrap: wrap;
      }
      .rb__tracks button {
        border: 1px solid #cbd5e1;
        background: #fff;
        border-radius: 999px;
        padding: 0.35rem 0.9rem;
        cursor: pointer;
      }
      .rb__tracks button.active {
        background: #0f172a;
        color: #fff;
      }
      .rb__head {
        display: flex;
        justify-content: space-between;
        gap: 1rem;
        align-items: flex-start;
        flex-wrap: wrap;
      }
      .rb__head h2 {
        margin: 0.5rem 0 0.25rem;
      }
      .rb__head p {
        margin: 0;
        color: #475569;
      }
      .rb__group {
        margin: 1.5rem 0 0.25rem;
      }
      .rb__list,
      .rb__courses ul,
      .rb__gaps {
        list-style: none;
        margin: 0;
        padding: 0;
      }
      .rb__list {
        display: grid;
        gap: 0.5rem;
      }
      .rb__card {
        border: 1px solid #e2e8f0;
        border-radius: 0.75rem;
        background: #fff;
        padding: 0.6rem 0.8rem;
      }
      .rb__card.picked {
        border-color: #ea580c;
        box-shadow: 0 0 0 1px #ea580c;
      }
      .rb__row {
        display: flex;
        align-items: center;
        gap: 0.75rem;
        flex-wrap: wrap;
      }
      .rb__pick {
        display: flex;
        gap: 0.6rem;
        align-items: flex-start;
        flex: 1 1 16rem;
        cursor: pointer;
      }
      .rb__pick input,
      .rb__courses input {
        width: 1.15rem;
        height: 1.15rem;
        margin-top: 0.15rem;
        flex: none;
      }
      .rb__name {
        font-weight: 600;
      }
      .rb__name small {
        display: block;
        font-weight: 400;
        color: #64748b;
      }
      .rb__status {
        display: flex;
        gap: 0.4rem;
        align-items: center;
        flex-wrap: wrap;
      }
      .rb__count {
        color: #64748b;
        font-size: 0.85rem;
      }
      .rb__more {
        border: 0;
        background: none;
        color: #c2410c;
        cursor: pointer;
        font-weight: 600;
        min-height: 2.75rem;
        padding: 0 0.25rem;
      }
      .rb__badge {
        font-size: 0.75rem;
        border-radius: 999px;
        padding: 0.1rem 0.55rem;
        background: #f1f5f9;
        color: #334155;
        white-space: nowrap;
      }
      .rb__badge--done {
        background: #dcfce7;
        color: #166534;
      }
      .rb__badge--new {
        background: #ffedd5;
        color: #9a3412;
      }
      .rb__badge--review {
        background: #fef9c3;
        color: #854d0e;
      }
      .rb__courses {
        margin-top: 0.5rem;
        border-top: 1px solid #f1f5f9;
        padding-top: 0.5rem;
      }
      .rb__desc {
        margin: 0 0 0.5rem;
        color: #475569;
      }
      .rb__courses li {
        padding: 0.45rem 0;
        border-bottom: 1px dashed #f1f5f9;
      }
      .rb__courses li.muted .rb__ctitle {
        color: #64748b;
      }
      .rb__courses label {
        display: flex;
        gap: 0.6rem;
        align-items: flex-start;
      }
      .rb__chips {
        display: flex;
        gap: 0.3rem;
        flex-wrap: wrap;
        margin: 0.25rem 0 0 1.75rem;
      }
      .rb__chip {
        font-size: 0.72rem;
        background: #f1f5f9;
        border-radius: 0.35rem;
        padding: 0.05rem 0.4rem;
      }
      .rb__chip--ready {
        background: #dcfce7;
        color: #166534;
      }
      .rb__chip--draft {
        background: #e0e7ff;
        color: #3730a3;
      }
      .rb__chip--soon {
        background: #ffedd5;
        color: #9a3412;
      }
      .rb__chip--yours {
        background: #fef9c3;
        color: #854d0e;
      }
      .rb__cite,
      .rb__cond {
        display: block;
        margin-left: 1.75rem;
        color: #64748b;
        font-size: 0.78rem;
      }
      .rb__cond {
        color: #9a3412;
      }
      .rb__bar {
        position: sticky;
        bottom: 0;
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 1rem;
        margin-top: 1rem;
        padding: 0.75rem 0.9rem;
        padding-bottom: max(0.75rem, env(safe-area-inset-bottom));
        background: #0f172a;
        color: #fff;
        border-radius: 0.75rem;
        z-index: 2;
      }
      .rb__gaps li {
        display: flex;
        gap: 0.75rem;
        padding: 0.5rem 0;
        border-bottom: 1px solid #f1f5f9;
      }
      .rb__gaps small {
        display: block;
        color: #64748b;
      }
      .rb__tier {
        flex: none;
        font-size: 0.75rem;
        font-weight: 700;
        background: #0f172a;
        color: #fff;
        border-radius: 0.35rem;
        padding: 0.1rem 0.45rem;
        height: fit-content;
      }
    `,
  ],
})
export class RoleBlueprintsComponent implements OnInit {
  private readonly api = inject(WorkforceService);

  /** Positions were created or changed: the matrix should reload. */
  readonly changed = output<void>();

  protected readonly tracks = signal<TrackSummary[]>([]);
  protected readonly track = signal<Track | null>(null);
  protected readonly expanded = signal<string | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly done = signal<string | null>(null);
  protected readonly saving = signal(false);
  /** Picked blueprints and, for each, the course keys to add. */
  protected readonly picks = signal<Record<string, string[]>>({});

  protected readonly pickedCount = computed(() => Object.keys(this.picks()).length);
  protected readonly groups = computed(() => {
    const all = this.track()?.positions ?? [];
    return [
      {
        kind: 'position',
        label: 'Positions',
        help: 'The job someone is hired into. Everyone holds one.',
        items: all.filter((b) => b.kind === 'position'),
      },
      {
        kind: 'duty',
        label: 'Duty add-ons',
        help: 'Extra duties someone takes on besides their job. Give them to people as a second position.',
        items: all.filter((b) => b.kind === 'duty'),
      },
    ].filter((g) => g.items.length);
  });

  ngOnInit(): void {
    void this.load();
  }

  private async load(): Promise<void> {
    try {
      const tracks = await this.api.tracks();
      this.tracks.set(tracks);
      if (tracks.length) await this.openTrack(tracks[0].key);
    } catch (err) {
      this.error.set(adminErrorMessage(err, 'Could not load the Training tracks'));
    }
  }

  protected async openTrack(key: string): Promise<void> {
    this.error.set(null);
    this.picks.set({});
    try {
      this.track.set(await this.api.track(key));
    } catch (err) {
      this.error.set(adminErrorMessage(err, 'Could not load the track'));
    }
  }

  protected isPicked(key: string): boolean {
    return key in this.picks();
  }

  /** Default selection: what isn't in the position yet; on an update, only new courses. */
  private defaults(b: Blueprint): string[] {
    return b.requirements
      .filter((c) => !c.inPosition && (b.applied ? c.isNew : c.defaultOn))
      .map((c) => c.courseKey);
  }

  protected togglePick(b: Blueprint): void {
    const next = { ...this.picks() };
    if (b.key in next) delete next[b.key];
    else next[b.key] = this.defaults(b);
    this.picks.set(next);
  }

  protected isCourseOn(b: Blueprint, c: BlueprintCourse): boolean {
    const chosen = this.picks()[b.key];
    return chosen ? chosen.includes(c.courseKey) : this.defaults(b).includes(c.courseKey);
  }

  protected toggleCourse(b: Blueprint, c: BlueprintCourse): void {
    const current = this.picks()[b.key] ?? this.defaults(b);
    const next = current.includes(c.courseKey)
      ? current.filter((k) => k !== c.courseKey)
      : [...current, c.courseKey];
    this.picks.set({ ...this.picks(), [b.key]: next });
  }

  protected readyCount(b: Blueprint): number {
    return b.requirements.filter((c) => c.availability === 'ready').length;
  }

  protected newCount(b: Blueprint): number {
    return b.requirements.filter((c) => c.isNew).length;
  }

  protected chipKind(c: BlueprintCourse): string {
    if (c.availability === 'ready') return c.courseStatus === 'published' ? 'ready' : 'draft';
    if (c.availability === 'planned' || c.availability === 'missing') return 'soon';
    return 'yours';
  }

  protected availability(c: BlueprintCourse): string {
    if (c.availability === 'ready') {
      return c.courseStatus === 'published' ? 'Ready' : 'Ready (not published yet)';
    }
    return PENDING_REASON_LABELS[c.availability];
  }

  protected every(months: number): string {
    if (months % 12 === 0) return months === 12 ? 'year' : `${months / 12} years`;
    return `${months} months`;
  }

  protected async apply(): Promise<void> {
    const t = this.track();
    if (!t) return;
    const choices: BlueprintChoice[] = Object.entries(this.picks()).map(([key, courses]) => ({
      key,
      courses,
    }));
    this.saving.set(true);
    this.error.set(null);
    this.done.set(null);
    try {
      const res = await this.api.applyBlueprints(t.key, choices);
      this.track.set(res.module);
      this.picks.set({});
      const r = res.result;
      const made = r.created.length + r.linked.length + r.updated.length;
      this.done.set(
        `${made} ${made === 1 ? 'position' : 'positions'} set up: ` +
          `${r.requirementsAdded} courses required now, ${r.pendingAdded} waiting for a course. ` +
          'Open the Matrix tab to review or change them.',
      );
      this.changed.emit();
    } catch (err) {
      this.error.set(adminErrorMessage(err, 'Could not set up the positions'));
    } finally {
      this.saving.set(false);
    }
  }
}
