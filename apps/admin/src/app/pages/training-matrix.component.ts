import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  PLATFORM_ID,
  computed,
  inject,
  signal,
} from '@angular/core';
import { DatePipe, isPlatformBrowser } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { RoleBlueprintsComponent } from './role-blueprints.component';
import {
  type Compliance,
  type Employee,
  type EmployeeDetail,
  type Matrix,
  type MatrixSettings,
  type NoticeRoute,
  type PendingRequirement,
  type PositionHolding,
  type Requirement,
  type RequirementRules,
  type TeamReport,
  type TrainingState,
  PENDING_REASON_LABELS,
  TRAINING_STATE_LABELS,
  TeamReportComponent,
  WorkforceService,
  adminErrorMessage,
} from '@assurance/tenant';

type Tab = 'matrix' | 'blueprints' | 'employees' | 'compliance' | 'print' | 'settings';

const ROUTE_OPTIONS: { label: string; value: NoticeRoute }[] = [
  { label: 'Automatic (employee, or supervisor if no email)', value: 'auto' },
  { label: 'Employee', value: 'employee' },
  { label: 'Supervisor only (no company email)', value: 'supervisor' },
  { label: 'Employee and supervisor', value: 'both' },
];

function today(): string {
  return new Date().toISOString().slice(0, 10);
}

/**
 * Training matrix: which courses each position requires, who holds which position,
 * and who is behind. Ticking a cell or giving someone a position enrolls them right
 * away (or on the scheduled date); the server owns every rule (apps/workforce).
 */
@Component({
  selector: 'assurance-admin-training-matrix',
  standalone: true,
  imports: [
    DatePipe,
    FormsModule,
    ButtonModule,
    InputTextModule,
    SelectModule,
    TeamReportComponent,
    RoleBlueprintsComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="tm">
      <h1>Training matrix</h1>
      <nav class="tm__tabs" role="tablist">
        @for (t of tabs; track t.key) {
          <button
            role="tab"
            type="button"
            [attr.aria-selected]="tab() === t.key"
            [class.active]="tab() === t.key"
            (click)="open(t.key)"
          >
            {{ t.label }}
          </button>
        }
      </nav>

      @if (error()) {
        <p class="tm__error" role="alert">{{ error() }}</p>
      }
      @if (notice()) {
        <p class="tm__notice" role="status">{{ notice() }}</p>
      }

      <!-- Positions x courses -->
      @if (tab() === 'matrix') {
        <p class="tm__help">
          Tick a box to make a course required for a position. Everyone in that position gets it
          right away, and new hires get it when you give them the position.
        </p>
        <p class="tm__help">
          New here?
          <button type="button" class="tm__link" (click)="open('blueprints')">
            Start from a role blueprint
          </button>
          to set up common jobs (Machine Operator, Forklift Operator, Maintenance Technician...)
          with their courses already picked.
        </p>
        <div class="tm__add">
          <input
            pInputText
            [(ngModel)]="newPosition"
            placeholder="New position, e.g. Forklift Operator"
            aria-label="New position name"
          />
          <p-button
            label="Add position"
            [disabled]="!newPosition.trim()"
            (onClick)="addPosition()"
          />
        </div>
        @if (matrix(); as m) {
          @if (m.courses.length === 0) {
            <p>Publish a course first; only published courses can be required.</p>
          }
          <div class="tm__scroll">
            <table class="tm__grid">
              <thead>
                <tr>
                  <th class="tm__corner">Position</th>
                  @for (c of gridCourses(); track c.id) {
                    <th class="tm__course">
                      <span [attr.title]="c.title">
                        {{ shortTitle(c.title) }}
                        @if (c.status && c.status !== 'published') {
                          <em>(not published)</em>
                        }
                      </span>
                    </th>
                  }
                </tr>
              </thead>
              <tbody>
                @for (p of m.positions; track p.id) {
                  <tr [class.inactive]="!p.active">
                    <th class="tm__pos">
                      {{ p.name }}
                      @if (p.kind === 'duty') {
                        <span class="tm__tag">Add-on</span>
                      }
                      <small>{{ p.holders }} {{ p.holders === 1 ? 'person' : 'people' }}</small>
                    </th>
                    @for (c of gridCourses(); track c.id) {
                      @let r = req(p.id, c.id);
                      <td>
                        <button
                          type="button"
                          class="tm__cell"
                          [class.on]="!!r"
                          [class.selected]="
                            editing()?.positionId === p.id && editing()?.courseId === c.id
                          "
                          [attr.aria-label]="
                            (r ? 'Required: ' : 'Not required: ') + p.name + ', ' + c.title
                          "
                          (click)="editCell(p.id, c.id)"
                        >
                          @if (r) {
                            ✓
                            @if (r.onboarding) {
                              <small>onboarding</small>
                            }
                            @if (r.dueWithinDays !== null) {
                              <small>{{ r.dueWithinDays }}d</small>
                            }
                            @if (r.refresherMonths) {
                              <small>↻{{ r.refresherMonths }}m</small>
                            }
                          }
                        </button>
                      </td>
                    }
                  </tr>
                } @empty {
                  <tr>
                    <td [attr.colspan]="m.courses.length + 1">Add your first position above.</td>
                  </tr>
                }
              </tbody>
            </table>
          </div>

          @if (m.pending.length) {
            <h2 class="tm__sub">Waiting for a course</h2>
            <p class="tm__help">
              These come from role blueprints. "Coming soon" courses join the position on their own
              when Soteria releases them. For your own or outside training, link one of your
              courses.
            </p>
            <ul class="tm__pending">
              @for (pd of m.pending; track pd.id) {
                <li>
                  <div>
                    <strong>{{ positionName(pd.positionId) }}</strong> · {{ pd.title }}
                    <span class="tm__tag tm__tag--{{ pd.reason }}">{{ reasonLabel(pd) }}</span>
                    @if (pd.cite) {
                      <small>Why: {{ pd.cite }}</small>
                    }
                  </div>
                  <div class="tm__pending-actions">
                    @if (pd.reason === 'tenant' || pd.reason === 'external') {
                      <p-select
                        [options]="courseOptions()"
                        [(ngModel)]="linkChoice[pd.id]"
                        optionLabel="label"
                        optionValue="value"
                        [filter]="true"
                        placeholder="Pick your course"
                        [attr.aria-label]="'Course for ' + pd.title"
                      />
                      <p-button
                        size="small"
                        label="Link"
                        [disabled]="!linkChoice[pd.id]"
                        (onClick)="linkPending(pd)"
                      />
                    }
                    <p-button
                      size="small"
                      severity="secondary"
                      [text]="true"
                      label="Remove"
                      (onClick)="removePending(pd)"
                    />
                  </div>
                </li>
              }
            </ul>
          }

          @if (editing(); as e) {
            <div class="tm__panel">
              <h2>{{ positionName(e.positionId) }} · {{ courseTitle(e.courseId) }}</h2>
              @if (req(e.positionId, e.courseId)?.cite; as cite) {
                <p class="tm__help">Why it's required: {{ cite }}</p>
              }
              <label class="tm__check">
                <input type="checkbox" [(ngModel)]="rules.onboarding" /> Onboarding course
              </label>
              <label>
                Unlocks
                <input
                  pInputText
                  type="number"
                  min="0"
                  [(ngModel)]="rules.startOffsetDays"
                  class="tm__num"
                />
                days after the employee starts the position
              </label>
              <label>
                Due within
                <input
                  pInputText
                  type="number"
                  min="0"
                  [(ngModel)]="rules.dueWithinDays"
                  class="tm__num"
                  placeholder="no due date"
                />
                days of unlocking
              </label>
              <label>
                Refresher every
                <input
                  pInputText
                  type="number"
                  min="1"
                  [(ngModel)]="rules.refresherMonths"
                  class="tm__num"
                  placeholder="never"
                />
                months
              </label>
              <div class="tm__actions">
                <p-button
                  [label]="isRequired(e) ? 'Save' : 'Make required'"
                  [loading]="saving()"
                  (onClick)="saveCell()"
                />
                @if (isRequired(e)) {
                  <p-button
                    label="Not required"
                    severity="danger"
                    [outlined]="true"
                    (onClick)="removeCell()"
                  />
                }
                <p-button
                  label="Close"
                  severity="secondary"
                  [text]="true"
                  (onClick)="editing.set(null)"
                />
              </div>
              <p class="tm__help">
                Removing a requirement withdraws the course from anyone who hasn't started it;
                started or finished courses are kept.
              </p>
            </div>
          }

          <h2 class="tm__sub">Positions</h2>
          <ul class="tm__positions">
            @for (p of m.positions; track p.id) {
              <li>
                <span [class.inactive]="!p.active">{{ p.name }}</span>
                <p-button
                  size="small"
                  severity="secondary"
                  [text]="true"
                  [label]="p.active ? 'Make inactive' : 'Make active'"
                  (onClick)="toggleActive(p.id, !p.active)"
                />
                @if (p.holders === 0) {
                  <p-button
                    size="small"
                    severity="danger"
                    [text]="true"
                    label="Delete"
                    (onClick)="deletePosition(p.id)"
                  />
                }
              </li>
            }
          </ul>
        }
      }

      @if (tab() === 'blueprints') {
        <assurance-admin-role-blueprints (changed)="loadMatrix()" />
      }

      <!-- Employees -->
      @if (tab() === 'employees') {
        <p class="tm__help">
          Give an employee their positions and start date. Their required courses, including
          onboarding, load at once; a future start date schedules them.
        </p>
        <table class="tm__list">
          <thead>
            <tr>
              <th>Name</th>
              <th>Positions</th>
              <th>Supervisor</th>
              <th>Notices go to</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            @for (e of employees(); track e.id) {
              <tr>
                <td>
                  {{ e.name }}
                  @if (!e.email) {
                    <small>(no email)</small>
                  }
                </td>
                <td>{{ positionNames(e) }}</td>
                <td>{{ employeeName(e.supervisorId) }}</td>
                <td>{{ routeLabel(e) }}</td>
                <td><p-button size="small" label="Edit" (onClick)="editEmployee(e.id)" /></td>
              </tr>
            }
          </tbody>
        </table>

        @if (detail(); as d) {
          <div class="tm__panel">
            <h2>{{ d.employee.name }}</h2>
            <div class="tm__form">
              <label>
                Supervisor
                <p-select
                  [options]="supervisorOptions()"
                  [(ngModel)]="form.supervisorId"
                  optionLabel="label"
                  optionValue="value"
                  [filter]="true"
                  placeholder="No supervisor"
                  [showClear]="true"
                  aria-label="Supervisor"
                />
              </label>
              <label>
                Hire date
                <input pInputText type="date" [(ngModel)]="form.hireDate" />
              </label>
              <label>
                Training notices go to
                <p-select
                  [options]="routeOptions"
                  [(ngModel)]="form.notifyRoute"
                  optionLabel="label"
                  optionValue="value"
                  aria-label="Notices go to"
                />
              </label>
            </div>
            <h3>Positions</h3>
            @for (h of form.positions; track h.positionId; let i = $index) {
              <div class="tm__holding">
                <strong>{{ positionName(h.positionId) }}</strong>
                <label>starts <input pInputText type="date" [(ngModel)]="h.startsOn" /></label>
                <p-button
                  size="small"
                  severity="danger"
                  [text]="true"
                  label="Remove"
                  (onClick)="form.positions.splice(i, 1)"
                />
              </div>
            }
            <div class="tm__holding">
              <p-select
                [options]="positionOptions()"
                [(ngModel)]="addPositionId"
                optionLabel="label"
                optionValue="value"
                placeholder="Add a position"
                aria-label="Add a position"
              />
              <input pInputText type="date" [(ngModel)]="addStartsOn" aria-label="Start date" />
              <p-button
                size="small"
                label="Add"
                [disabled]="!addPositionId"
                (onClick)="addHolding()"
              />
            </div>
            <div class="tm__actions">
              <p-button
                label="Save and load training"
                [loading]="saving()"
                (onClick)="saveEmployee()"
              />
              <p-button
                label="Close"
                severity="secondary"
                [text]="true"
                (onClick)="detail.set(null)"
              />
            </div>

            <h3>Required training</h3>
            <table class="tm__list">
              <thead>
                <tr>
                  <th>Course</th>
                  <th>Position</th>
                  <th>Opens</th>
                  <th>Due</th>
                  <th>Status</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                @for (t of d.training; track t.courseId + t.positionId) {
                  <tr>
                    <td>
                      {{ t.courseTitle }}
                      @if (t.onboarding) {
                        <small>onboarding</small>
                      }
                    </td>
                    <td>{{ t.positionName }}</td>
                    <td>{{ t.availableOn | date: 'mediumDate' }}</td>
                    <td>{{ t.dueOn ? (t.dueOn | date: 'mediumDate') : '—' }}</td>
                    <td>
                      <span class="tm__state" [class]="'tm__state s-' + t.state">{{
                        label(t.state)
                      }}</span>
                      @if (t.cycle > 1) {
                        <small> refresher</small>
                      }
                    </td>
                    <td>
                      @if (
                        t.state === 'completed' || t.state === 'expiring' || t.state === 'expired'
                      ) {
                        <p-button
                          size="small"
                          severity="secondary"
                          [text]="true"
                          label="Start retake"
                          (onClick)="retake(d.employee.id, t.courseId)"
                        />
                      }
                    </td>
                  </tr>
                } @empty {
                  <tr>
                    <td colspan="6">No required training yet.</td>
                  </tr>
                }
              </tbody>
            </table>
          </div>
        }
      }

      <!-- Compliance -->
      @if (tab() === 'compliance') {
        <div class="tm__add">
          <p-select
            [options]="positionOptions()"
            [(ngModel)]="compliancePosition"
            (ngModelChange)="loadCompliance()"
            optionLabel="label"
            optionValue="value"
            placeholder="All positions"
            [showClear]="true"
            aria-label="Filter by position"
          />
          @for (s of totalsList(); track s.state) {
            <span class="tm__state" [class]="'tm__state s-' + s.state"
              >{{ label(s.state) }}: {{ s.count }}</span
            >
          }
        </div>
        @if (compliance(); as c) {
          <div class="tm__scroll">
            <table class="tm__grid">
              <thead>
                <tr>
                  <th class="tm__corner">Employee</th>
                  @for (course of c.courses; track course.id) {
                    <th class="tm__course">
                      <span>{{ course.title }}</span>
                    </th>
                  }
                </tr>
              </thead>
              <tbody>
                @for (row of c.rows; track row.memberId) {
                  <tr>
                    <th class="tm__pos">
                      {{ row.name }} <small>{{ row.positions.join(', ') }}</small>
                    </th>
                    @for (course of c.courses; track course.id) {
                      @let cell = cellFor(row.cells, course.id);
                      <td>
                        @if (cell) {
                          <span
                            class="tm__state"
                            [class]="'tm__state s-' + cell.state"
                            [title]="cell.dueOn ? 'Due ' + cell.dueOn : ''"
                          >
                            {{ label(cell.state) }}
                          </span>
                        }
                      </td>
                    }
                  </tr>
                } @empty {
                  <tr>
                    <td>No one holds a position with required training yet.</td>
                  </tr>
                }
              </tbody>
            </table>
          </div>
        }
      }

      <!-- Supervisor print-outs -->
      @if (tab() === 'print') {
        <p class="tm__help">
          Print a supervisor's list of their employees' training that is due, overdue or coming up.
          Supervisors can also print their own list from "My team" in the learner portal.
        </p>
        <div class="tm__add">
          <p-select
            [options]="supervisorOptions()"
            [(ngModel)]="printSupervisor"
            (ngModelChange)="loadReport()"
            optionLabel="label"
            optionValue="value"
            [filter]="true"
            placeholder="Pick a supervisor"
            aria-label="Supervisor"
          />
          <p-button label="Print" icon="pi pi-print" [disabled]="!report()" (onClick)="print()" />
        </div>
        @if (report(); as r) {
          <assurance-team-report [report]="r" />
        }
      }

      <!-- Reminder settings -->
      @if (tab() === 'settings') {
        @if (settings(); as s) {
          <div class="tm__panel">
            <label class="tm__check">
              <input type="checkbox" [(ngModel)]="s.notifyEmployee" /> Email employees their
              reminders
            </label>
            <label>
              Copy the supervisor
              <p-select
                [options]="supervisorPolicy"
                [(ngModel)]="s.notifySupervisor"
                optionLabel="label"
                optionValue="value"
                aria-label="Copy the supervisor"
              />
            </label>
            <label>
              Remind
              <input
                pInputText
                [(ngModel)]="remindDays"
                class="tm__num tm__num--wide"
                aria-label="Days before due"
              />
              days before the due date (comma separated)
            </label>
            <label class="tm__check">
              <input type="checkbox" [(ngModel)]="s.adminDigest" /> Send admins a Monday digest of
              overdue training
            </label>
            <p class="tm__help">
              Employees without a company email always have their notices sent to their supervisor.
              You can also route one employee's notices to their supervisor on the Employees tab.
            </p>
            <p-button label="Save settings" [loading]="saving()" (onClick)="saveSettings(s)" />
          </div>
        }
      }
    </section>
  `,
  styles: [
    `
      .tm__link {
        border: 0;
        background: none;
        padding: 0;
        color: #c2410c;
        font-weight: 600;
        text-decoration: underline;
        cursor: pointer;
      }
      .tm__tag {
        display: inline-block;
        font-size: 0.7rem;
        font-weight: 600;
        border-radius: 999px;
        padding: 0.05rem 0.45rem;
        margin-left: 0.3rem;
        background: #e0f2fe;
        color: #075985;
        vertical-align: middle;
      }
      .tm__tag--planned,
      .tm__tag--missing {
        background: #ffedd5;
        color: #9a3412;
      }
      .tm__tag--tenant,
      .tm__tag--external {
        background: #fef9c3;
        color: #854d0e;
      }
      .tm__pending {
        list-style: none;
        padding: 0;
        margin: 0 0 1rem;
      }
      .tm__pending li {
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 0.5rem;
        padding: 0.5rem 0;
        border-bottom: 1px solid #f1f5f9;
      }
      .tm__pending small {
        display: block;
        color: #64748b;
      }
      .tm__pending-actions {
        display: flex;
        gap: 0.4rem;
        align-items: center;
        flex-wrap: wrap;
      }
      .tm {
        max-width: 90rem;
        margin: 2rem auto;
        padding: 0 1rem;
      }
      .tm__tabs {
        display: flex;
        gap: 0.25rem;
        border-bottom: 1px solid #e5e7eb;
        margin-bottom: 1rem;
        flex-wrap: wrap;
      }
      .tm__tabs button {
        background: none;
        border: 0;
        padding: 0.6rem 1rem;
        cursor: pointer;
        font: inherit;
        border-bottom: 3px solid transparent;
      }
      .tm__tabs button.active {
        border-bottom-color: var(--p-primary-color, #2563eb);
        font-weight: 600;
      }
      .tm__help {
        color: #4b5563;
        max-width: 60rem;
      }
      .tm__error {
        color: #b00020;
      }
      .tm__notice {
        color: #065f46;
        background: #ecfdf5;
        padding: 0.5rem 0.75rem;
        border-radius: 0.25rem;
      }
      .tm__add {
        display: flex;
        gap: 0.75rem;
        align-items: center;
        flex-wrap: wrap;
        margin: 0.75rem 0;
      }
      .tm__scroll {
        overflow: auto;
        max-height: 70vh;
        border: 1px solid #e5e7eb;
        border-radius: 0.5rem;
      }
      .tm__grid {
        border-collapse: separate;
        border-spacing: 0;
      }
      .tm__grid th,
      .tm__grid td {
        border-bottom: 1px solid #f1f5f9;
        border-right: 1px solid #f1f5f9;
        padding: 0.25rem;
        text-align: center;
      }
      .tm__corner,
      .tm__pos {
        position: sticky;
        left: 0;
        background: #fff;
        text-align: left !important;
        min-width: 13rem;
        z-index: 1;
        padding: 0.5rem !important;
      }
      .tm__pos small {
        display: block;
        color: #6b7280;
        font-weight: 400;
      }
      .tm__course {
        position: sticky;
        top: 0;
        background: #fff;
        height: 9rem;
        vertical-align: bottom;
        white-space: nowrap;
      }
      .tm__course span {
        display: inline-block;
        writing-mode: vertical-rl;
        transform: rotate(180deg);
        max-height: 8.5rem;
        overflow: hidden;
        text-overflow: ellipsis;
        font-weight: 500;
      }
      .tm__corner {
        top: 0;
        z-index: 2;
      }
      .tm__cell {
        width: 4.25rem;
        min-height: 2.5rem;
        border: 1px dashed #d1d5db;
        border-radius: 0.375rem;
        background: #fff;
        cursor: pointer;
        font: inherit;
        color: #065f46;
      }
      .tm__cell.on {
        background: #d1fae5;
        border-style: solid;
        border-color: #34d399;
        font-weight: 700;
      }
      .tm__cell.selected {
        outline: 2px solid var(--p-primary-color, #2563eb);
      }
      .tm__cell small {
        display: block;
        font-size: 0.65rem;
        font-weight: 500;
      }
      tr.inactive .tm__pos,
      .inactive {
        color: #9ca3af;
        text-decoration: line-through;
      }
      .tm__panel {
        border: 1px solid #e5e7eb;
        border-radius: 0.5rem;
        padding: 1rem 1.25rem;
        margin: 1rem 0;
        display: grid;
        gap: 0.75rem;
        background: #fff;
      }
      .tm__panel h2 {
        margin: 0;
        font-size: 1.15rem;
      }
      .tm__panel label {
        display: flex;
        gap: 0.5rem;
        align-items: center;
        flex-wrap: wrap;
      }
      .tm__num {
        width: 6rem;
      }
      .tm__num--wide {
        width: 9rem;
      }
      .tm__actions {
        display: flex;
        gap: 0.5rem;
      }
      .tm__form {
        display: flex;
        gap: 1.25rem;
        flex-wrap: wrap;
      }
      .tm__holding {
        display: flex;
        gap: 0.75rem;
        align-items: center;
        flex-wrap: wrap;
      }
      .tm__list {
        width: 100%;
        border-collapse: collapse;
      }
      .tm__list th,
      .tm__list td {
        border-bottom: 1px solid #e5e7eb;
        padding: 0.4rem;
        text-align: left;
      }
      .tm__positions {
        list-style: none;
        padding: 0;
        display: grid;
        gap: 0.25rem;
      }
      .tm__positions li {
        display: flex;
        align-items: center;
        gap: 0.5rem;
      }
      .tm__sub {
        font-size: 1.1rem;
        margin-top: 1.5rem;
      }
      .tm__state {
        display: inline-block;
        padding: 0.1rem 0.45rem;
        border-radius: 999px;
        font-size: 0.75rem;
        white-space: nowrap;
        background: #f3f4f6;
      }
      .s-overdue,
      .s-expired {
        background: #fee2e2;
        color: #991b1b;
        font-weight: 600;
      }
      .s-due_soon,
      .s-expiring {
        background: #fef3c7;
        color: #92400e;
      }
      .s-completed {
        background: #d1fae5;
        color: #065f46;
      }
      .s-in_progress {
        background: #dbeafe;
        color: #1e40af;
      }
      .s-scheduled {
        background: #ede9fe;
        color: #5b21b6;
      }
    `,
  ],
})
export class TrainingMatrixComponent implements OnInit {
  private readonly api = inject(WorkforceService);
  private readonly platformId = inject(PLATFORM_ID);

  protected readonly tabs: { key: Tab; label: string }[] = [
    { key: 'matrix', label: 'Matrix' },
    { key: 'blueprints', label: 'Role blueprints' },
    { key: 'employees', label: 'Employees' },
    { key: 'compliance', label: 'Who is behind' },
    { key: 'print', label: 'Supervisor print-outs' },
    { key: 'settings', label: 'Reminders' },
  ];
  protected readonly routeOptions = ROUTE_OPTIONS;
  protected readonly supervisorPolicy = [
    { label: 'Only when training is overdue or expired', value: 'overdue' },
    { label: 'On every reminder', value: 'always' },
    { label: 'Never (except staff without email)', value: 'never' },
  ];

  protected readonly tab = signal<Tab>('matrix');
  protected readonly error = signal<string | null>(null);
  protected readonly notice = signal<string | null>(null);
  protected readonly saving = signal(false);

  protected readonly matrix = signal<Matrix | null>(null);
  protected readonly editing = signal<{ positionId: string; courseId: string } | null>(null);
  protected rules: RequirementRules = this.blankRules();
  protected newPosition = '';

  protected readonly employees = signal<Employee[]>([]);
  protected readonly detail = signal<EmployeeDetail | null>(null);
  protected form: {
    supervisorId: string | null;
    hireDate: string | null;
    notifyRoute: NoticeRoute;
    positions: PositionHolding[];
  } = { supervisorId: null, hireDate: null, notifyRoute: 'auto', positions: [] };
  protected addPositionId: string | null = null;
  protected addStartsOn = today();

  protected readonly compliance = signal<Compliance | null>(null);
  protected compliancePosition: string | null = null;

  protected readonly report = signal<TeamReport | null>(null);
  protected printSupervisor: string | null = null;

  protected readonly settings = signal<MatrixSettings | null>(null);
  protected remindDays = '7, 1';

  protected readonly positionOptions = computed(() =>
    (this.matrix()?.positions ?? [])
      .filter((p) => p.active)
      .map((p) => ({ label: p.name, value: p.id })),
  );
  /** Grid columns in natural order of their short titles (Lesson 2 before Lesson 10). */
  protected readonly gridCourses = computed(() =>
    [...(this.matrix()?.courses ?? [])].sort((a, b) =>
      this.shortTitle(a.title).localeCompare(this.shortTitle(b.title), undefined, {
        numeric: true,
      }),
    ),
  );
  protected readonly courseOptions = computed(() =>
    (this.matrix()?.courses ?? []).map((c) => ({ label: c.title, value: c.id })),
  );
  /** The course picked to link to each pending requirement. */
  protected linkChoice: Record<string, string | null> = {};
  protected readonly supervisorOptions = computed(() =>
    this.employees()
      .filter((e) => e.status !== 'deactivated')
      .map((e) => ({ label: e.name, value: e.id })),
  );
  protected readonly totalsList = computed(() => {
    const totals = this.compliance()?.totals ?? {};
    return (Object.keys(totals) as TrainingState[]).map((state) => ({
      state,
      count: totals[state] ?? 0,
    }));
  });

  ngOnInit(): void {
    void this.loadMatrix();
    void this.loadEmployees();
  }

  protected open(tab: Tab): void {
    this.tab.set(tab);
    this.notice.set(null);
    this.error.set(null);
    if (tab === 'compliance') void this.loadCompliance();
    if (tab === 'settings' && !this.settings()) void this.loadSettings();
  }

  protected label(state: TrainingState): string {
    return TRAINING_STATE_LABELS[state];
  }

  // --- matrix -------------------------------------------------------------

  private blankRules(): RequirementRules {
    return {
      onboarding: false,
      startOffsetDays: 0,
      dueWithinDays: 30,
      refresherMonths: null,
    };
  }

  protected async loadMatrix(): Promise<void> {
    await this.guard(
      async () => this.matrix.set(await this.api.matrix()),
      'Could not load the matrix',
    );
  }

  /** "Forge Manufacturing · Lesson 7: Lockout/Tagout" -> "Lesson 7: Lockout/Tagout". */
  protected shortTitle(title: string): string {
    const at = title.indexOf(' · ');
    return at > 0 ? title.slice(at + 3) : title;
  }

  protected reasonLabel(p: PendingRequirement): string {
    return PENDING_REASON_LABELS[p.reason];
  }

  protected async linkPending(p: PendingRequirement): Promise<void> {
    const courseId = this.linkChoice[p.id];
    if (!courseId) return;
    await this.guard(async () => {
      await this.api.linkPending(p.id, courseId);
      delete this.linkChoice[p.id];
      this.notice.set(`${p.title} is now required for ${this.positionName(p.positionId)}.`);
      await this.loadMatrix();
    }, 'Could not link the course');
  }

  protected async removePending(p: PendingRequirement): Promise<void> {
    await this.guard(async () => {
      await this.api.removePending(p.id);
      await this.loadMatrix();
    }, 'Could not remove it');
  }

  protected req(positionId: string, courseId: string): Requirement | undefined {
    return this.matrix()?.requirements.find(
      (r) => r.positionId === positionId && r.courseId === courseId,
    );
  }

  protected isRequired(cell: { positionId: string; courseId: string }): boolean {
    return !!this.req(cell.positionId, cell.courseId);
  }

  protected positionName(id: string): string {
    return this.matrix()?.positions.find((p) => p.id === id)?.name ?? 'Unknown position';
  }

  protected courseTitle(id: string): string {
    return this.matrix()?.courses.find((c) => c.id === id)?.title ?? '';
  }

  protected editCell(positionId: string, courseId: string): void {
    const existing = this.req(positionId, courseId);
    this.rules = existing
      ? {
          onboarding: existing.onboarding,
          startOffsetDays: existing.startOffsetDays,
          dueWithinDays: existing.dueWithinDays,
          refresherMonths: existing.refresherMonths,
        }
      : this.blankRules();
    this.editing.set({ positionId, courseId });
  }

  private num(value: unknown, fallback: number | null): number | null {
    if (value === null || value === undefined || value === '') return fallback;
    const n = Number(value);
    return Number.isFinite(n) ? Math.max(0, Math.round(n)) : fallback;
  }

  protected async saveCell(): Promise<void> {
    const cell = this.editing();
    if (!cell) return;
    const rules: RequirementRules = {
      onboarding: !!this.rules.onboarding,
      startOffsetDays: this.num(this.rules.startOffsetDays, 0) ?? 0,
      dueWithinDays: this.num(this.rules.dueWithinDays, null),
      refresherMonths: this.num(this.rules.refresherMonths, null) || null,
    };
    await this.guard(async () => {
      await this.api.setRequirement(cell.positionId, cell.courseId, rules);
      await this.loadMatrix();
      this.notice.set('Saved. Everyone in this position has been updated.');
    }, 'Could not save the requirement');
  }

  protected async removeCell(): Promise<void> {
    const cell = this.editing();
    if (!cell) return;
    await this.guard(async () => {
      await this.api.removeRequirement(cell.positionId, cell.courseId);
      this.editing.set(null);
      await this.loadMatrix();
      this.notice.set('Requirement removed.');
    }, 'Could not remove the requirement');
  }

  protected async addPosition(): Promise<void> {
    const name = this.newPosition.trim();
    if (!name) return;
    await this.guard(async () => {
      await this.api.createPosition(name);
      this.newPosition = '';
      await this.loadMatrix();
    }, 'Could not add the position');
  }

  protected async toggleActive(id: string, active: boolean): Promise<void> {
    await this.guard(async () => {
      await this.api.updatePosition(id, { active });
      await this.loadMatrix();
    }, 'Could not update the position');
  }

  protected async deletePosition(id: string): Promise<void> {
    await this.guard(async () => {
      await this.api.deletePosition(id);
      await this.loadMatrix();
    }, 'Could not delete the position');
  }

  // --- employees ------------------------------------------------------------

  private async loadEmployees(): Promise<void> {
    await this.guard(
      async () => this.employees.set(await this.api.employees()),
      'Could not load employees',
    );
  }

  protected positionNames(e: Employee): string {
    return e.positions.map((h) => this.positionName(h.positionId)).join(', ') || '—';
  }

  protected employeeName(id: string | null): string {
    if (!id) return '—';
    return this.employees().find((e) => e.id === id)?.name ?? '—';
  }

  protected routeLabel(e: Employee): string {
    if (e.notifyRoute === 'auto') return e.email ? 'Employee' : 'Supervisor (no email)';
    return ROUTE_OPTIONS.find((o) => o.value === e.notifyRoute)?.label ?? e.notifyRoute;
  }

  protected async editEmployee(id: string): Promise<void> {
    await this.guard(async () => {
      const d = await this.api.employee(id);
      this.form = {
        supervisorId: d.employee.supervisorId,
        hireDate: d.employee.hireDate,
        notifyRoute: d.employee.notifyRoute,
        positions: d.employee.positions.map((h) => ({ ...h })),
      };
      this.addPositionId = null;
      this.addStartsOn = d.employee.hireDate ?? today();
      this.detail.set(d);
    }, 'Could not load the employee');
  }

  protected addHolding(): void {
    if (!this.addPositionId) return;
    if (!this.form.positions.some((h) => h.positionId === this.addPositionId)) {
      this.form.positions.push({
        positionId: this.addPositionId,
        startsOn: this.addStartsOn || today(),
      });
    }
    this.addPositionId = null;
  }

  protected async saveEmployee(): Promise<void> {
    const d = this.detail();
    if (!d) return;
    await this.guard(async () => {
      const result = await this.api.updateEmployee(d.employee.id, {
        supervisorId: this.form.supervisorId ?? null,
        hireDate: this.form.hireDate || null,
        notifyRoute: this.form.notifyRoute,
        positions: this.form.positions,
      });
      this.detail.set(result);
      const s = result.sync;
      if (s) {
        this.notice.set(
          `Saved. ${s.enrolled} course(s) loaded now, ${s.scheduled} scheduled, ${s.withdrawn} withdrawn.` +
            (s.reopened ? ` ${s.reopened} reopened for a refresher.` : ''),
        );
      }
      await Promise.all([this.loadEmployees(), this.loadMatrix()]);
    }, 'Could not save the employee');
  }

  protected async retake(memberId: string, courseId: string): Promise<void> {
    await this.guard(async () => {
      this.detail.set(await this.api.startRetake(memberId, courseId));
      this.notice.set('Retake started. Their finished pass is kept in their history.');
    }, 'Could not start the retake');
  }

  // --- compliance and print-outs ------------------------------------------

  protected async loadCompliance(): Promise<void> {
    await this.guard(
      async () =>
        this.compliance.set(await this.api.compliance(this.compliancePosition ?? undefined)),
      'Could not load compliance',
    );
  }

  protected cellFor(cells: Compliance['rows'][number]['cells'], courseId: string) {
    return cells.find((c) => c.courseId === courseId);
  }

  protected async loadReport(): Promise<void> {
    this.report.set(null);
    if (!this.printSupervisor) return;
    const id = this.printSupervisor;
    await this.guard(
      async () => this.report.set(await this.api.teamReport(id)),
      'Could not load the list',
    );
  }

  protected print(): void {
    if (isPlatformBrowser(this.platformId)) window.print();
  }

  // --- settings -------------------------------------------------------------

  private async loadSettings(): Promise<void> {
    await this.guard(async () => {
      const s = await this.api.settings();
      this.remindDays = s.remindDaysBefore.join(', ');
      this.settings.set(s);
    }, 'Could not load reminder settings');
  }

  protected async saveSettings(s: MatrixSettings): Promise<void> {
    const days = this.remindDays
      .split(',')
      .map((d) => Number(d.trim()))
      .filter((d) => Number.isInteger(d) && d > 0 && d <= 90);
    await this.guard(async () => {
      const saved = await this.api.saveSettings({ ...s, remindDaysBefore: days });
      this.remindDays = saved.remindDaysBefore.join(', ');
      this.settings.set(saved);
      this.notice.set('Reminder settings saved.');
    }, 'Could not save settings');
  }

  private async guard(work: () => Promise<void>, fallback: string): Promise<void> {
    this.saving.set(true);
    this.error.set(null);
    try {
      await work();
    } catch (err) {
      this.error.set(adminErrorMessage(err, fallback));
    } finally {
      this.saving.set(false);
    }
  }
}
