import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { AuthService } from '@assurance/auth';
import {
  PRACTICAL_RESULT_LABELS,
  PracticalApi,
  gamificationAdminErrorMessage,
  practicalOverall,
  type PracticalChecklist,
  type PracticalEvaluation,
  type PracticalResult,
  type PracticalSkillResult,
  type TruckType,
} from '@assurance/lms-core';
import { type ApiMember, MemberAdminService } from '@assurance/tenant';

/** Today in the device's own time zone, as YYYY-MM-DD (what a date input holds). */
export function localToday(now: Date = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

const df = new Intl.DateTimeFormat('en-US', { dateStyle: 'medium', timeZone: 'UTC' });

interface SkillMark {
  id: string;
  name: string;
  result: PracticalSkillResult | null;
  note: string;
}

interface EvaluationForm {
  operatorId: string;
  truckType: TruckType | '';
  truckModel: string;
  site: string;
  trainingDate: string;
  evaluationDate: string;
  notes: string;
  supersedesId: string | null;
}

const emptyForm = (): EvaluationForm => ({
  operatorId: '',
  truckType: '',
  truckModel: '',
  site: '',
  trainingDate: '',
  evaluationDate: localToday(),
  notes: '',
  supersedesId: null,
});

type ResultFilter = PracticalResult | '';

/**
 * Practical evaluations (29 CFR 1910.178(l)): an instructor or tenant admin records, on a
 * phone beside the truck, what they saw an operator do on each of the nine skills. The
 * server computes the overall result and the next due date; records never change, and a
 * correction is a new record that supersedes the old one.
 */
@Component({
  selector: 'assurance-admin-practical',
  standalone: true,
  imports: [FormsModule, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="pe">
      <a routerLink="/" class="pe__back">Back to admin</a>
      <h1 class="sf-h1">Practical evaluations</h1>
      <p class="sf-sub">
        Record your organization's workplace evaluation of a forklift operator on a real truck (29
        CFR 1910.178(l)). Soteria Forge keeps the record; your organization certifies its operators.
      </p>

      @if (notice()) {
        <p class="sf-card pe__notice" role="status">{{ notice() }}</p>
      }

      @if (mode() === 'list') {
        <div class="pe__bar">
          <div class="pe__chips" role="group" aria-label="Filter by result">
            @for (f of filters; track f.id) {
              <button
                type="button"
                class="sf-chip"
                [class.is-on]="filter() === f.id"
                [attr.aria-pressed]="filter() === f.id"
                (click)="setFilter(f.id)"
              >
                {{ f.label }}
              </button>
            }
          </div>
          <button type="button" class="sf-btn sf-btn--primary" (click)="startNew()">
            New evaluation
          </button>
        </div>

        @if (listError()) {
          <p class="pe__error" role="alert">{{ listError() }}</p>
        } @else if (evaluations(); as list) {
          @if (list.length === 0) {
            <p class="sf-sub">No evaluations recorded yet.</p>
          } @else {
            <ul class="pe__list">
              @for (e of list; track e.id) {
                <li class="sf-card pe__row">
                  <div class="pe__row-head">
                    <strong>{{ e.operator.displayName || e.operator.email }}</strong>
                    <span
                      class="sf-pill pe__result"
                      [class.is-pass]="e.result === 'pass'"
                      [class.is-practice]="e.result !== 'pass'"
                      >{{ e.result === 'pass' ? '✓ Pass' : 'Needs practice' }}</span
                    >
                  </div>
                  <dl class="pe__facts">
                    <div>
                      <dt>Evaluated</dt>
                      <dd>{{ date(e.evaluationDate) }}</dd>
                    </div>
                    <div>
                      <dt>Next due</dt>
                      <dd>{{ date(e.nextEvaluationDue) }}</dd>
                    </div>
                    <div>
                      <dt>Truck</dt>
                      <dd>{{ e.truckTypeLabel }}</dd>
                    </div>
                    <div>
                      <dt>Evaluator</dt>
                      <dd>{{ e.evaluator.displayName || e.evaluator.email }}</dd>
                    </div>
                  </dl>
                  @if (e.supersededById) {
                    <p class="sf-sub">Corrected by a later record.</p>
                  } @else {
                    @if (e.supersedesId) {
                      <p class="sf-sub">Correction of an earlier record.</p>
                    }
                    <button
                      type="button"
                      class="sf-btn sf-btn--secondary sf-btn--sm pe__fix"
                      [attr.aria-label]="
                        'Record a correction for ' + (e.operator.displayName || e.operator.email)
                      "
                      (click)="startCorrection(e)"
                    >
                      Record a correction
                    </button>
                  }
                </li>
              }
            </ul>
          }
        } @else {
          <p class="sf-sub" role="status">Loading evaluations…</p>
        }
      } @else {
        <form class="pe__form" (ngSubmit)="review()" novalidate>
          <h2 class="sf-h2">{{ form.supersedesId ? 'Correction' : 'New evaluation' }}</h2>
          @if (form.supersedesId) {
            <p class="sf-sub">
              This new record supersedes the earlier one. The earlier record is kept unchanged.
            </p>
          }

          <label class="pe__field"
            >Operator
            <select
              class="sf-input"
              name="operator"
              [(ngModel)]="form.operatorId"
              [disabled]="!!form.supersedesId"
              required
            >
              <option value="">Choose the operator</option>
              @for (m of operators(); track m.id) {
                <option [value]="m.id">{{ m.displayName || m.email }}</option>
              }
            </select>
          </label>
          @if (membersError()) {
            <p class="pe__error" role="alert">{{ membersError() }}</p>
          }

          <label class="pe__field"
            >Truck type
            <select class="sf-input" name="truckType" [(ngModel)]="form.truckType" required>
              <option value="">Choose the truck type</option>
              @for (t of checklist()?.truckTypes ?? []; track t.id) {
                <option [value]="t.id">{{ t.label }}</option>
              }
            </select>
          </label>
          <label class="pe__field"
            >Truck make and model
            <input class="sf-input" name="truckModel" [(ngModel)]="form.truckModel" maxlength="200"
          /></label>
          <label class="pe__field"
            >Site <input class="sf-input" name="site" [(ngModel)]="form.site" maxlength="200"
          /></label>
          <div class="pe__dates">
            <label class="pe__field"
              >Training date
              <input
                class="sf-input"
                type="date"
                name="trainingDate"
                [(ngModel)]="form.trainingDate"
                [max]="form.evaluationDate"
                required
            /></label>
            <label class="pe__field"
              >Evaluation date
              <input
                class="sf-input"
                type="date"
                name="evaluationDate"
                [(ngModel)]="form.evaluationDate"
                [max]="today"
                required
            /></label>
          </div>

          <h3 class="sf-h3">Skills observed on the truck</h3>
          <ol class="pe__skills">
            @for (s of marks(); track s.id) {
              <li class="sf-card pe__skill">
                <fieldset>
                  <legend>
                    <span class="pe__num">{{ s.id }}</span> {{ s.name }}
                  </legend>
                  <div class="pe__choices">
                    @for (r of results; track r) {
                      <label
                        class="pe__choice"
                        [class.is-on]="s.result === r"
                        [attr.data-result]="r"
                      >
                        <input
                          type="radio"
                          [name]="'skill-' + s.id"
                          [value]="r"
                          [checked]="s.result === r"
                          (change)="mark(s.id, r)"
                        />
                        {{ labels[r] }}
                      </label>
                    }
                  </div>
                  <label class="pe__note"
                    >Note (optional)
                    <input
                      class="sf-input"
                      [name]="'note-' + s.id"
                      maxlength="500"
                      [ngModel]="s.note"
                      (ngModelChange)="setNote(s.id, $event)"
                  /></label>
                </fieldset>
              </li>
            }
          </ol>

          <label class="pe__field"
            >Evaluator notes (optional)
            <textarea
              class="sf-input pe__textarea"
              name="notes"
              [(ngModel)]="form.notes"
              maxlength="4000"
              rows="3"
            ></textarea>
          </label>

          <p class="sf-card pe__preview" aria-live="polite">
            <strong>Overall: {{ preview() === 'pass' ? '✓ Pass' : 'Needs practice' }}</strong>
            <span class="sf-sub">{{ markedLine() }}</span>
          </p>

          @if (formError()) {
            <p class="pe__error" role="alert">{{ formError() }}</p>
          }

          @if (confirming()) {
            <div class="sf-card pe__confirm" role="alertdialog" aria-labelledby="pe-confirm">
              <p id="pe-confirm">
                Record this evaluation for <strong>{{ operatorName() }}</strong> as
                <strong>{{ preview() === 'pass' ? 'Pass' : 'Needs practice' }}</strong
                >? Records can't be edited; a mistake is fixed with a correction.
              </p>
              <div class="pe__actions">
                <button
                  type="button"
                  class="sf-btn sf-btn--primary"
                  [disabled]="saving()"
                  (click)="submit()"
                >
                  Confirm and record
                </button>
                <button
                  type="button"
                  class="sf-btn sf-btn--secondary"
                  [disabled]="saving()"
                  (click)="confirming.set(false)"
                >
                  Back
                </button>
              </div>
            </div>
          } @else {
            <div class="pe__actions">
              <button type="submit" class="sf-btn sf-btn--primary">Review and record</button>
              <button type="button" class="sf-btn sf-btn--secondary" (click)="cancel()">
                Cancel
              </button>
            </div>
          }
        </form>
      }
    </section>
  `,
  styles: [
    `
      .pe {
        max-width: 48rem;
        margin: 0 auto;
        padding: var(--sf-space-4);
        font-family: var(--sf-font);
        color: var(--sf-ink);
      }
      .pe__back {
        display: inline-flex;
        align-items: center;
        min-height: 44px;
      }
      .pe__bar {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: var(--sf-space-3);
        margin: var(--sf-space-4) 0;
      }
      .pe__chips {
        display: flex;
        flex-wrap: wrap;
        gap: var(--sf-space-2);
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
      .pe__list,
      .pe__skills {
        display: grid;
        gap: var(--sf-space-3);
        margin: 0;
        padding: 0;
        list-style: none;
      }
      .pe__row-head {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: var(--sf-space-2);
      }
      .pe__result.is-pass {
        background: var(--sf-success-soft);
        color: var(--sf-success-ink);
      }
      .pe__result.is-practice {
        background: var(--sf-ember-soft);
        color: var(--sf-ember-on-soft);
      }
      .pe__facts {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(9rem, 1fr));
        gap: var(--sf-space-2) var(--sf-space-4);
        margin: var(--sf-space-3) 0;
      }
      .pe__facts dt {
        font-size: var(--sf-text-xs);
        color: var(--sf-muted);
      }
      .pe__facts dd {
        margin: 0;
        font-weight: var(--sf-weight-semibold);
      }
      .pe__form {
        display: grid;
        gap: var(--sf-space-4);
      }
      .pe__field,
      .pe__note {
        display: grid;
        gap: var(--sf-space-1);
        font-weight: var(--sf-weight-semibold);
      }
      .pe__field .sf-input,
      .pe__note .sf-input {
        min-height: 44px;
        width: 100%;
      }
      .pe__textarea {
        min-height: 88px;
      }
      .pe__dates {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(12rem, 1fr));
        gap: var(--sf-space-4);
      }
      .pe__skill fieldset {
        border: 0;
        margin: 0;
        padding: 0;
        display: grid;
        gap: var(--sf-space-3);
      }
      .pe__skill legend {
        font-weight: var(--sf-weight-bold);
        font-size: var(--sf-text-md);
        padding: 0;
      }
      .pe__num {
        color: var(--sf-muted);
        margin-right: var(--sf-space-1);
      }
      .pe__choices {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: var(--sf-space-2);
      }
      .pe__choice {
        display: flex;
        align-items: center;
        justify-content: center;
        gap: var(--sf-space-2);
        min-height: 52px;
        padding: var(--sf-space-2);
        border: 1px solid var(--sf-line);
        border-radius: var(--sf-radius-md);
        background: var(--sf-surface);
        text-align: center;
        font-weight: var(--sf-weight-semibold);
        cursor: pointer;
      }
      .pe__choice input {
        width: 20px;
        height: 20px;
        margin: 0;
        accent-color: var(--sf-ember);
      }
      .pe__choice:focus-within {
        outline: 2px solid var(--sf-ember);
        outline-offset: 2px;
      }
      .pe__choice.is-on[data-result='pass'] {
        background: var(--sf-success-soft);
        border-color: var(--sf-success);
        color: var(--sf-success-ink);
      }
      .pe__choice.is-on[data-result='needs_practice'] {
        background: var(--sf-ember-soft);
        border-color: var(--sf-ember);
        color: var(--sf-ember-on-soft);
      }
      .pe__choice.is-on[data-result='not_observed'] {
        background: var(--sf-muted-bg);
        border-color: var(--sf-ink-2);
      }
      .pe__preview {
        display: flex;
        flex-wrap: wrap;
        gap: var(--sf-space-2) var(--sf-space-4);
        align-items: baseline;
        margin: 0;
      }
      .pe__actions {
        display: flex;
        flex-wrap: wrap;
        gap: var(--sf-space-3);
      }
      .pe__actions .sf-btn {
        flex: 1 1 12rem;
      }
      .pe__fix {
        margin-top: var(--sf-space-2);
      }
      .pe__error {
        color: var(--sf-danger);
      }
      .pe__notice {
        border-color: var(--sf-success);
      }
      @media (max-width: 30rem) {
        .pe__choices {
          grid-template-columns: minmax(0, 1fr);
        }
      }
    `,
  ],
})
export class PracticalComponent implements OnInit {
  private readonly api = inject(PracticalApi);
  private readonly members = inject(MemberAdminService);
  private readonly auth = inject(AuthService);

  protected readonly labels = PRACTICAL_RESULT_LABELS;
  protected readonly results: PracticalSkillResult[] = ['pass', 'needs_practice', 'not_observed'];
  protected readonly filters: { id: ResultFilter; label: string }[] = [
    { id: '', label: 'All' },
    { id: 'pass', label: 'Pass' },
    { id: 'needs_practice', label: 'Needs practice' },
  ];
  protected readonly today = localToday();

  protected readonly mode = signal<'list' | 'new'>('list');
  protected readonly filter = signal<ResultFilter>('');
  protected readonly evaluations = signal<PracticalEvaluation[] | null>(null);
  protected readonly listError = signal('');
  protected readonly checklist = signal<PracticalChecklist | null>(null);
  protected readonly memberList = signal<ApiMember[]>([]);
  protected readonly membersError = signal('');
  protected readonly marks = signal<SkillMark[]>([]);
  protected readonly formError = signal('');
  protected readonly confirming = signal(false);
  protected readonly saving = signal(false);
  protected readonly notice = signal('');
  protected form: EvaluationForm = emptyForm();

  /** Active members of the tenant other than the evaluator. */
  protected readonly operators = computed(() => {
    const me = this.auth.uid();
    return this.memberList().filter(
      (m) => m.status === 'active' && m.role !== 'superadmin' && m.id !== me,
    );
  });

  protected readonly preview = computed(() => practicalOverall(this.marks().map((m) => m.result)));
  protected readonly markedLine = computed(() => {
    const marks = this.marks();
    const done = marks.filter((m) => m.result !== null).length;
    const notPassed = marks.filter((m) => m.result !== null && m.result !== 'pass').length;
    if (done < marks.length) return `${done} of ${marks.length} skills marked`;
    return notPassed === 0
      ? 'All skills passed'
      : `${notPassed} ${notPassed === 1 ? 'skill' : 'skills'} not passed`;
  });

  ngOnInit(): void {
    void this.load();
    void this.loadChecklist();
    void this.loadMembers();
  }

  protected date(iso: string): string {
    return df.format(new Date(`${iso}T00:00:00Z`));
  }

  protected setFilter(id: ResultFilter): void {
    if (id === this.filter()) return;
    this.filter.set(id);
    void this.load();
  }

  protected startNew(): void {
    this.form = emptyForm();
    this.resetMarks();
    this.formError.set('');
    this.notice.set('');
    this.confirming.set(false);
    this.mode.set('new');
  }

  protected startCorrection(original: PracticalEvaluation): void {
    this.startNew();
    this.form = {
      ...emptyForm(),
      operatorId: original.operator.id,
      truckType: original.truckType,
      truckModel: original.truckModel,
      site: original.site,
      trainingDate: original.trainingDate,
      supersedesId: original.id,
    };
    // The operator may no longer be listed (deactivated); keep them selectable.
    if (!this.memberList().some((m) => m.id === original.operator.id)) {
      this.memberList.update((list) => [
        ...list,
        {
          id: original.operator.id,
          uid: original.operator.id,
          tenantId: null,
          email: original.operator.email,
          displayName: original.operator.displayName,
          role: 'learner',
          status: 'active',
        },
      ]);
    }
  }

  protected cancel(): void {
    this.confirming.set(false);
    this.mode.set('list');
  }

  protected mark(id: string, result: PracticalSkillResult): void {
    this.marks.update((list) => list.map((m) => (m.id === id ? { ...m, result } : m)));
    this.confirming.set(false);
  }

  protected setNote(id: string, note: string): void {
    this.marks.update((list) => list.map((m) => (m.id === id ? { ...m, note } : m)));
  }

  protected operatorName(): string {
    const m = this.memberList().find((x) => x.id === this.form.operatorId);
    return m ? m.displayName || m.email : '';
  }

  /** Checks the form, then asks for confirmation before anything is sent. */
  protected review(): void {
    const problem = this.problem();
    this.formError.set(problem);
    this.confirming.set(!problem);
  }

  protected async submit(): Promise<void> {
    const problem = this.problem();
    if (problem) {
      this.formError.set(problem);
      this.confirming.set(false);
      return;
    }
    this.saving.set(true);
    try {
      const saved = await this.api.record({
        operatorId: this.form.operatorId,
        truckType: this.form.truckType as TruckType,
        truckModel: this.form.truckModel.trim(),
        site: this.form.site.trim(),
        trainingDate: this.form.trainingDate,
        evaluationDate: this.form.evaluationDate,
        notes: this.form.notes.trim(),
        supersedesId: this.form.supersedesId,
        skills: this.marks().map((m) => ({
          id: m.id,
          result: m.result as PracticalSkillResult,
          note: m.note.trim(),
        })),
      });
      const who = saved.operator.displayName || saved.operator.email;
      this.notice.set(
        `Recorded ${who}: ${saved.result === 'pass' ? 'Pass' : 'Needs practice'}. Next evaluation due ${this.date(saved.nextEvaluationDue)}.`,
      );
      this.confirming.set(false);
      this.mode.set('list');
      void this.load();
    } catch (err) {
      this.formError.set(gamificationAdminErrorMessage(err, 'The evaluation could not be saved.'));
      this.confirming.set(false);
    } finally {
      this.saving.set(false);
    }
  }

  private problem(): string {
    const f = this.form;
    if (!f.operatorId) return 'Choose the operator.';
    if (!f.truckType) return 'Choose the truck type.';
    if (!f.trainingDate) return 'Enter the training date.';
    if (!f.evaluationDate) return 'Enter the evaluation date.';
    if (f.trainingDate > f.evaluationDate) return "Training can't be after the evaluation.";
    if (f.evaluationDate > this.today) return "The evaluation can't be in the future.";
    const unmarked = this.marks().filter((m) => m.result === null);
    if (unmarked.length) {
      return `Mark every skill (${unmarked.map((m) => m.id).join(', ')} not marked).`;
    }
    return '';
  }

  private resetMarks(): void {
    this.marks.set((this.checklist()?.skills ?? []).map((s) => ({ ...s, result: null, note: '' })));
  }

  private async load(): Promise<void> {
    const wanted = this.filter();
    this.evaluations.set(null);
    this.listError.set('');
    try {
      const list = await this.api.evaluations(wanted ? { result: wanted } : {});
      if (wanted === this.filter()) this.evaluations.set(list);
    } catch (err) {
      if (wanted === this.filter()) {
        this.listError.set(gamificationAdminErrorMessage(err, 'Evaluations could not be loaded.'));
      }
    }
  }

  private async loadChecklist(): Promise<void> {
    try {
      this.checklist.set(await this.api.checklist());
      if (this.marks().length === 0) this.resetMarks();
    } catch (err) {
      this.listError.set(gamificationAdminErrorMessage(err, 'The checklist could not be loaded.'));
    }
  }

  private async loadMembers(): Promise<void> {
    try {
      this.memberList.set(await this.members.listMembers());
    } catch (err) {
      this.membersError.set(gamificationAdminErrorMessage(err, 'Members could not be loaded.'));
    }
  }
}
