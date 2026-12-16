import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import {
  FloorCheckApi,
  gamificationAdminErrorMessage,
  type FloorCheckRow,
  type FloorCheckStatus,
} from '@assurance/lms-core';

const df = new Intl.DateTimeFormat('en-US', { dateStyle: 'medium', timeStyle: 'short' });

/**
 * Supervisor floor checks. Some courses end with a short check on the job (HazCom: find
 * the SDS, read a real label, walk to the eyewash). The learner can't finish that lesson
 * themselves: a supervisor watches, ticks every item here, and signs it off. The page is
 * built for a phone on the shop floor: one learner at a time, big tick boxes.
 */
@Component({
  selector: 'assurance-admin-floor-checks',
  standalone: true,
  imports: [FormsModule, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="fc">
      <a routerLink="/" class="fc__back">Back to admin</a>
      <h1 class="sf-h1">Floor checks</h1>
      <p class="sf-sub">
        Watch the learner do each item on the job, tick it, and sign off. Your sign-off completes
        the lesson and is kept in the audit log.
      </p>

      @if (notice()) {
        <p class="sf-card fc__notice" role="status">{{ notice() }}</p>
      }

      @if (open(); as row) {
        <form class="sf-card fc__form" (ngSubmit)="signOff(row)">
          <h2 class="sf-h3">{{ row.memberName }}</h2>
          <p class="sf-sub">{{ row.courseTitle }} · {{ row.lessonTitle }}</p>
          @if (row.checklist.length === 0) {
            <p class="fc__error" role="alert">
              This lesson has no checklist yet. Add its items as key points in the lesson editor.
            </p>
          }
          <fieldset class="fc__items">
            <legend class="sf-sub">I saw them do each of these:</legend>
            @for (item of row.checklist; track $index; let i = $index) {
              <label class="fc__item">
                <input
                  type="checkbox"
                  [name]="'item' + i"
                  [ngModel]="checks()[i]"
                  (ngModelChange)="tick(i, $event)"
                />
                <span>
                  <strong>{{ item.title }}</strong>
                  @if (item.body) {
                    <span class="sf-sub"> {{ item.body }}</span>
                  }
                </span>
              </label>
            }
          </fieldset>
          <label class="fc__note">
            <span>Note (optional)</span>
            <textarea name="note" rows="2" maxlength="1000" [(ngModel)]="note"></textarea>
          </label>
          @if (formError()) {
            <p class="fc__error" role="alert">{{ formError() }}</p>
          }
          <div class="fc__actions">
            <button type="button" class="sf-btn sf-btn--ghost" (click)="close()">Cancel</button>
            <button
              type="submit"
              class="sf-btn sf-btn--primary"
              [disabled]="saving() || !allTicked(row)"
            >
              {{ saving() ? 'Signing…' : 'Sign off' }}
            </button>
          </div>
        </form>
      } @else {
        <div class="fc__chips" role="group" aria-label="Show">
          @for (f of filters; track f.id) {
            <button
              type="button"
              class="sf-chip"
              [class.is-on]="status() === f.id"
              [attr.aria-pressed]="status() === f.id"
              (click)="show(f.id)"
            >
              {{ f.label }}
            </button>
          }
        </div>

        @if (error()) {
          <p class="fc__error" role="alert">{{ error() }}</p>
        } @else if (rows(); as list) {
          @if (list.length === 0) {
            <p class="sf-sub">
              {{
                status() === 'pending'
                  ? 'No floor checks waiting. Learners show up here once they enroll in a course with one.'
                  : 'No floor checks signed off yet.'
              }}
            </p>
          } @else {
            <ul class="fc__list">
              @for (r of list; track r.lessonId + r.memberId) {
                <li class="sf-card fc__row">
                  <div>
                    <strong>{{ r.memberName }}</strong>
                    <p class="sf-sub">{{ r.courseTitle }} · {{ r.lessonTitle }}</p>
                    @if (r.signoff; as s) {
                      <p class="sf-sub">
                        Signed off {{ when(s.at) }}{{ s.byName ? ' by ' + s.byName : '' }}
                        @if (s.note) {
                          · “{{ s.note }}”
                        }
                      </p>
                    }
                  </div>
                  @if (!r.signoff) {
                    <button type="button" class="sf-btn sf-btn--primary" (click)="start(r)">
                      Start check
                    </button>
                  }
                </li>
              }
            </ul>
          }
        } @else {
          <p class="sf-sub" role="status">Loading…</p>
        }
      }
    </section>
  `,
  styles: [
    `
      .fc {
        max-width: 48rem;
        margin: 0 auto;
        padding: var(--sf-space-4);
        font-family: var(--sf-font);
        color: var(--sf-ink);
      }
      .fc__back {
        display: inline-flex;
        align-items: center;
        min-height: 44px;
      }
      .fc__chips {
        display: flex;
        flex-wrap: wrap;
        gap: var(--sf-space-2);
        margin: var(--sf-space-4) 0;
      }
      .sf-chip,
      .sf-btn {
        min-height: 44px;
      }
      .sf-chip.is-on {
        background: var(--sf-ember-soft);
        border-color: var(--sf-ember);
        color: var(--sf-ember-on-soft);
      }
      .fc__list {
        display: grid;
        gap: var(--sf-space-3);
        margin: 0;
        padding: 0;
        list-style: none;
      }
      .fc__row {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: var(--sf-space-3);
      }
      .fc__form {
        display: grid;
        gap: var(--sf-space-3);
        margin-top: var(--sf-space-4);
      }
      .fc__items {
        display: grid;
        gap: var(--sf-space-2);
        margin: 0;
        padding: 0;
        border: 0;
      }
      .fc__item {
        display: flex;
        gap: var(--sf-space-3);
        align-items: flex-start;
        min-height: 44px;
        padding: var(--sf-space-2) 0;
        cursor: pointer;
      }
      .fc__item input {
        width: 28px;
        height: 28px;
        flex: none;
        accent-color: var(--sf-ember);
      }
      .fc__note {
        display: grid;
        gap: var(--sf-space-1);
      }
      .fc__note textarea {
        font: inherit;
        padding: var(--sf-space-2);
      }
      .fc__actions {
        display: flex;
        justify-content: flex-end;
        gap: var(--sf-space-2);
      }
      .fc__error {
        color: var(--sf-danger, #b42318);
      }
      .fc__notice {
        border-left: 4px solid var(--sf-success, #12805c);
      }
    `,
  ],
})
export class FloorChecksComponent implements OnInit {
  private readonly api = inject(FloorCheckApi);

  protected readonly filters: { id: FloorCheckStatus; label: string }[] = [
    { id: 'pending', label: 'Waiting' },
    { id: 'done', label: 'Signed off' },
  ];
  protected readonly status = signal<FloorCheckStatus>('pending');
  protected readonly rows = signal<FloorCheckRow[] | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly notice = signal<string | null>(null);

  protected readonly open = signal<FloorCheckRow | null>(null);
  protected readonly checks = signal<boolean[]>([]);
  protected note = '';
  protected readonly saving = signal(false);
  protected readonly formError = signal<string | null>(null);

  ngOnInit(): void {
    void this.load();
  }

  protected async load(): Promise<void> {
    this.rows.set(null);
    this.error.set(null);
    try {
      this.rows.set(await this.api.list(this.status()));
    } catch (e) {
      this.error.set(gamificationAdminErrorMessage(e, 'Could not load floor checks.'));
    }
  }

  protected show(status: FloorCheckStatus): void {
    if (this.status() === status) return;
    this.status.set(status);
    void this.load();
  }

  protected start(row: FloorCheckRow): void {
    this.notice.set(null);
    this.formError.set(null);
    this.note = '';
    this.checks.set(row.checklist.map(() => false));
    this.open.set(row);
  }

  protected close(): void {
    this.open.set(null);
  }

  protected tick(index: number, value: boolean): void {
    this.checks.update((list) => list.map((v, i) => (i === index ? value : v)));
  }

  protected allTicked(row: FloorCheckRow): boolean {
    const checks = this.checks();
    return (
      row.checklist.length > 0 && checks.length === row.checklist.length && checks.every(Boolean)
    );
  }

  protected async signOff(row: FloorCheckRow): Promise<void> {
    if (!this.allTicked(row) || this.saving()) return;
    this.saving.set(true);
    this.formError.set(null);
    try {
      await this.api.signOff(row.lessonId, {
        memberId: row.memberId,
        checks: this.checks(),
        note: this.note.trim(),
      });
      this.open.set(null);
      this.notice.set(`Signed off ${row.memberName}'s floor check.`);
      await this.load();
    } catch (e) {
      this.formError.set(gamificationAdminErrorMessage(e, 'Could not sign off. Try again.'));
    } finally {
      this.saving.set(false);
    }
  }

  protected when(iso: string): string {
    return df.format(new Date(iso));
  }
}
