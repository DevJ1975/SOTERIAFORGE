import { DatePipe, isPlatformBrowser } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  PLATFORM_ID,
  computed,
  inject,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import {
  GamificationAdminApi,
  LearningApi,
  type ApiCohort,
  type ApiCourse,
} from '@assurance/lms-core';
import { toCsv } from '@assurance/shared';
import {
  ReportsApi,
  adminErrorMessage,
  type CertificationStatus,
  type ClientExportKind,
  type ClientReport,
  type ExpiringCertificate,
  type LearnerComplianceStatus,
} from '@assurance/tenant';

export const STATUS_LABELS: Record<LearnerComplianceStatus | CertificationStatus, string> = {
  compliant: 'Compliant',
  at_risk: 'Due soon',
  non_compliant: 'Overdue',
  current: 'Current',
  expiring: 'Expiring',
  expired: 'Expired',
  needs_practice: 'Needs practice',
};

/** The export kind for the formats ticked, or null when none is. */
export function exportKind(pdf: boolean, pptx: boolean): ClientExportKind | null {
  if (pdf && pptx) return 'both';
  if (pdf) return 'pdf';
  if (pptx) return 'pptx';
  return null;
}

/** Keep spreadsheet apps from running a learner's name as a formula. */
export function csvSafe(value: string): string {
  return /^[=+\-@\t\r]/.test(value) ? `'${value}` : value;
}

function isoDay(day: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${day.getFullYear()}-${pad(day.getMonth() + 1)}-${pad(day.getDate())}`;
}

/**
 * The client compliance & competency report for tenant admins: where the company
 * stands on required training right now, and how well people performed in the period.
 * The same report downloads as a PDF, a PowerPoint deck, or both.
 */
@Component({
  selector: 'assurance-admin-client-report',
  standalone: true,
  imports: [FormsModule, RouterLink, DatePipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="cr">
      <a routerLink="/">Back to admin</a>
      <h1>Compliance &amp; competency report</h1>
      <p>
        Compliance is your standing today. Quiz, simulator and knowledge-check results cover the
        period you choose.
      </p>

      <form class="cr__filters" (ngSubmit)="load()">
        <label>
          From
          <input type="date" name="from" [(ngModel)]="from" [max]="to" required />
        </label>
        <label>
          To
          <input type="date" name="to" [(ngModel)]="to" [min]="from" required />
        </label>
        <label>
          Course
          <select name="course" [(ngModel)]="courseId">
            <option value="">All courses</option>
            @for (course of courses(); track course.id) {
              <option [value]="course.id">{{ course.title }}</option>
            }
          </select>
        </label>
        <label>
          Cohort
          <select name="cohort" [(ngModel)]="cohortId">
            <option value="">All cohorts</option>
            @for (cohort of cohorts(); track cohort.id) {
              <option [value]="cohort.id">{{ cohort.name }}</option>
            }
          </select>
        </label>
        <button type="submit" [disabled]="loading()">Run report</button>
      </form>

      <fieldset class="cr__export">
        <legend>Download</legend>
        <label><input type="checkbox" name="pdf" [(ngModel)]="wantPdf" /> PDF</label>
        <label><input type="checkbox" name="pptx" [(ngModel)]="wantPptx" /> PowerPoint</label>
        <button type="button" [disabled]="exporting() || !report() || !kind()" (click)="download()">
          {{ exporting() ? 'Preparing…' : downloadLabel() }}
        </button>
        <button type="button" [disabled]="!report()" (click)="exportRoster()">
          Learner roster CSV
        </button>
        <button
          type="button"
          [disabled]="exporting() || !report()?.summary?.completed"
          (click)="downloadCertificates()"
        >
          Certificates (PDF)
        </button>
        @if (exportError()) {
          <p role="alert" class="cr__error">{{ exportError() }}</p>
        }
      </fieldset>

      @if (error()) {
        <p role="alert" class="cr__error">{{ error() }}</p>
      }
      @if (loading() && !report()) {
        <p role="status">Building the report…</p>
      }

      @if (report(); as r) {
        <p class="cr__meta">
          {{ r.tenant.name }} · {{ r.period.from | date: 'mediumDate' : 'UTC' }} to
          {{ r.period.to | date: 'mediumDate' : 'UTC' }} · generated
          {{ r.generatedAt | date: 'medium' }}
        </p>

        <h2>Summary</h2>
        <dl class="cr__tiles">
          <div>
            <dt>Compliance rate</dt>
            <dd>{{ r.summary.complianceRate }}%</dd>
            <small>assignments not overdue</small>
          </div>
          <div>
            <dt>Completion rate</dt>
            <dd>{{ r.summary.completionRate }}%</dd>
            <small>{{ r.summary.completed }} of {{ r.summary.assigned }}</small>
          </div>
          <div>
            <dt>Overdue</dt>
            <dd [class.cr__bad]="r.summary.overdue > 0">{{ r.summary.overdue }}</dd>
            <small>assignments</small>
          </div>
          <div>
            <dt>Due in {{ r.rules.dueSoonDays }} days</dt>
            <dd>{{ r.summary.dueSoon }}</dd>
            <small>assignments</small>
          </div>
          <div>
            <dt>Compliant learners</dt>
            <dd>{{ r.summary.compliantLearners }} / {{ r.summary.learners }}</dd>
            <small>nothing overdue or due soon</small>
          </div>
          <div>
            <dt>Average quiz score</dt>
            <dd>{{ pct(r.summary.averageQuizScore) }}</dd>
            <small>best attempt per quiz</small>
          </div>
          <div>
            <dt>First-attempt pass</dt>
            <dd>{{ pct(r.summary.firstAttemptPassRate) }}</dd>
            <small>quizzes passed first try</small>
          </div>
          <div>
            <dt>Knowledge checks</dt>
            <dd>{{ pct(r.summary.knowledgeCheckFirstTryPct) }}</dd>
            <small>right first time</small>
          </div>
          @if (r.summary.simulatorAverageScore !== null) {
            <div>
              <dt>Simulator average</dt>
              <dd>{{ r.summary.simulatorAverageScore }}%</dd>
              <small>scenario runs</small>
            </div>
          }
          @if (r.summary.practicalCurrentRate !== null) {
            <div>
              <dt>Practical evaluations</dt>
              <dd>{{ r.summary.practicalCurrentRate }}%</dd>
              <small>current</small>
            </div>
          }
        </dl>

        <h2 id="cr-courses">Compliance by course</h2>
        @if (r.compliance.courses.length) {
          <div class="cr__scroll" tabindex="0" role="region" aria-labelledby="cr-courses">
            <table class="cr__table" aria-labelledby="cr-courses">
              <thead>
                <tr>
                  <th scope="col">Course</th>
                  <th scope="col">Assigned</th>
                  <th scope="col">Completed</th>
                  <th scope="col">On time</th>
                  <th scope="col">Overdue</th>
                  <th scope="col">Due soon</th>
                  <th scope="col">Compliance</th>
                </tr>
              </thead>
              <tbody>
                @for (row of r.compliance.courses; track row.courseId) {
                  <tr>
                    <th scope="row">{{ row.title }}</th>
                    <td>{{ row.assigned }}</td>
                    <td>{{ row.completed }}</td>
                    <td>{{ row.completedOnTime }}</td>
                    <td>{{ row.overdue }}</td>
                    <td>{{ row.dueSoon }}</td>
                    <td>
                      <span class="cr__num">{{ row.complianceRate }}%</span>
                      <span
                        class="cr__bar"
                        aria-hidden="true"
                        [style.width.%]="row.complianceRate * 0.6"
                      ></span>
                    </td>
                  </tr>
                }
              </tbody>
            </table>
          </div>
        } @else {
          <p>No assigned training matches these filters.</p>
        }

        @if (r.compliance.cohorts.length) {
          <h2 id="cr-cohorts">Compliance by cohort</h2>
          <div class="cr__scroll" tabindex="0" role="region" aria-labelledby="cr-cohorts">
            <table class="cr__table" aria-labelledby="cr-cohorts">
              <thead>
                <tr>
                  <th scope="col">Cohort</th>
                  <th scope="col">Learners</th>
                  <th scope="col">Completed</th>
                  <th scope="col">Overdue</th>
                  <th scope="col">Compliance</th>
                </tr>
              </thead>
              <tbody>
                @for (row of r.compliance.cohorts; track row.cohortId) {
                  <tr>
                    <th scope="row">{{ row.name }}</th>
                    <td>{{ row.learners }}</td>
                    <td>{{ row.completed }} of {{ row.assigned }}</td>
                    <td>{{ row.overdue }}</td>
                    <td>{{ row.complianceRate }}%</td>
                  </tr>
                }
              </tbody>
            </table>
          </div>
        }

        @if (r.compliance.workforce; as workforce) {
          <h2 id="cr-positions">Required training by position</h2>
          @if (workforce.positions.length) {
            <div class="cr__scroll" tabindex="0" role="region" aria-labelledby="cr-positions">
              <table class="cr__table" aria-labelledby="cr-positions">
                <thead>
                  <tr>
                    <th scope="col">Position</th>
                    <th scope="col">People</th>
                    <th scope="col">Completed</th>
                    <th scope="col">Overdue</th>
                    <th scope="col">Due soon</th>
                    <th scope="col">Expired</th>
                    <th scope="col">Compliance</th>
                  </tr>
                </thead>
                <tbody>
                  @for (row of workforce.positions; track row.positionId) {
                    <tr>
                      <th scope="row">{{ row.name }}</th>
                      <td>{{ row.learners }}</td>
                      <td>{{ row.completed }} of {{ row.required }}</td>
                      <td>{{ row.overdue }}</td>
                      <td>{{ row.dueSoon }}</td>
                      <td>{{ row.expired }}</td>
                      <td>{{ pct(row.complianceRate) }}</td>
                    </tr>
                  }
                </tbody>
              </table>
            </div>
          } @else {
            <p>No one in this report holds a position with required training yet.</p>
          }
          @if (workforce.supervisors.length) {
            <h2 id="cr-supervisors">Required training by supervisor</h2>
            <div class="cr__scroll" tabindex="0" role="region" aria-labelledby="cr-supervisors">
              <table class="cr__table" aria-labelledby="cr-supervisors">
                <thead>
                  <tr>
                    <th scope="col">Supervisor</th>
                    <th scope="col">Reports</th>
                    <th scope="col">Completed</th>
                    <th scope="col">Overdue</th>
                    <th scope="col">Expired</th>
                    <th scope="col">Compliance</th>
                  </tr>
                </thead>
                <tbody>
                  @for (row of workforce.supervisors; track row.supervisorId) {
                    <tr>
                      <th scope="row">{{ row.name }}</th>
                      <td>{{ row.reports }}</td>
                      <td>{{ row.completed }} of {{ row.required }}</td>
                      <td>{{ row.overdue }}</td>
                      <td>{{ row.expired }}</td>
                      <td>{{ pct(row.complianceRate) }}</td>
                    </tr>
                  }
                </tbody>
              </table>
            </div>
          }
        }

        <h2 id="cr-overdue">Overdue training ({{ r.compliance.overdueTotal }})</h2>
        @if (r.compliance.overdue.length) {
          <div class="cr__scroll" tabindex="0" role="region" aria-labelledby="cr-overdue">
            <table class="cr__table" aria-labelledby="cr-overdue">
              <thead>
                <tr>
                  <th scope="col">Learner</th>
                  <th scope="col">Course</th>
                  <th scope="col">Due</th>
                  <th scope="col">Days overdue</th>
                  <th scope="col">Progress</th>
                </tr>
              </thead>
              <tbody>
                @for (row of r.compliance.overdue; track row.memberId + row.courseTitle) {
                  <tr>
                    <th scope="row">{{ row.memberName }}</th>
                    <td>{{ row.courseTitle }}</td>
                    <td>{{ row.dueAt | date: 'mediumDate' }}</td>
                    <td>{{ row.daysOverdue }}</td>
                    <td>{{ row.progressPct }}%</td>
                  </tr>
                }
              </tbody>
            </table>
          </div>
        } @else {
          <p role="status">Nothing is overdue.</p>
        }

        <h2 id="expiring">Expiring certifications ({{ expiring().length }})</h2>
        <p class="cr__hint">
          Certificates that expire in the next 90 days or have expired. Learners and admins get
          reminders 90, 60 and 30 days before. Set how long certificates last in each course's
          settings.
        </p>
        @if (expiringError()) {
          <p class="cr__error" role="alert">{{ expiringError() }}</p>
        } @else if (expiring().length) {
          <div class="cr__scroll" tabindex="0" role="region" aria-labelledby="expiring">
            <table class="cr__table" aria-labelledby="expiring">
              <thead>
                <tr>
                  <th scope="col">Learner</th>
                  <th scope="col">Course</th>
                  <th scope="col">Expires</th>
                  <th scope="col">Days left</th>
                  <th scope="col">Certificate</th>
                </tr>
              </thead>
              <tbody>
                @for (row of expiring(); track row.code) {
                  <tr>
                    <th scope="row">{{ row.recipient }}</th>
                    <td>{{ row.course }}</td>
                    <td>{{ row.expiresOn | date: 'mediumDate' : 'UTC' }}</td>
                    <td>
                      <span
                        class="cr__chip"
                        [attr.data-status]="row.daysLeft < 0 ? 'expired' : 'expiring'"
                        >{{ row.daysLeft < 0 ? 'Expired' : row.daysLeft }}</span
                      >
                    </td>
                    <td>
                      <a [href]="row.verifyUrl" target="_blank" rel="noopener">{{ row.code }}</a>
                    </td>
                  </tr>
                }
              </tbody>
            </table>
          </div>
        } @else {
          <p role="status">No certificates expire in the next 90 days.</p>
        }

        @if (r.compliance.practical; as practical) {
          <h2 id="cr-practical">Practical evaluations</h2>
          <p>
            {{ practical.current }} current, {{ practical.expiring }} expiring within
            {{ r.rules.expiringDays }} days, {{ practical.expired }} expired,
            {{ practical.needsPractice }} needing practice.
          </p>
          @if (practical.certifications.length) {
            <div class="cr__scroll" tabindex="0" role="region" aria-labelledby="cr-practical">
              <table class="cr__table" aria-labelledby="cr-practical">
                <thead>
                  <tr>
                    <th scope="col">Operator</th>
                    <th scope="col">Equipment</th>
                    <th scope="col">Evaluated</th>
                    <th scope="col">Next due</th>
                    <th scope="col">Status</th>
                  </tr>
                </thead>
                <tbody>
                  @for (row of practical.certifications; track row.memberId + row.truckType) {
                    <tr>
                      <th scope="row">{{ row.memberName }}</th>
                      <td>{{ row.truckType }}</td>
                      <td>{{ row.evaluationDate | date: 'mediumDate' : 'UTC' }}</td>
                      <td>{{ row.nextEvaluationDue | date: 'mediumDate' : 'UTC' }}</td>
                      <td>
                        <span class="cr__chip" [attr.data-status]="row.status">{{
                          status(row.status)
                        }}</span>
                      </td>
                    </tr>
                  }
                </tbody>
              </table>
            </div>
            <h3>Skill pass rates</h3>
            <ul class="cr__skills">
              @for (skill of practical.skills; track skill.skillId) {
                <li>
                  <span>{{ skill.name }}</span>
                  <strong>{{ pct(skill.passRate) }}</strong>
                </li>
              }
            </ul>
          }
        }

        @if (r.compliance.regulations.length) {
          <h2 id="cr-regs">Regulatory coverage</h2>
          <div class="cr__scroll" tabindex="0" role="region" aria-labelledby="cr-regs">
            <table class="cr__table" aria-labelledby="cr-regs">
              <thead>
                <tr>
                  <th scope="col">Citation</th>
                  <th scope="col">Lessons</th>
                  <th scope="col">Learners covered</th>
                  <th scope="col">Coverage</th>
                </tr>
              </thead>
              <tbody>
                @for (row of r.compliance.regulations; track row.citation) {
                  <tr>
                    <th scope="row">{{ row.citation }}</th>
                    <td>{{ row.lessons }}</td>
                    <td>{{ row.covered }} of {{ row.learners }}</td>
                    <td>{{ row.coverageRate }}%</td>
                  </tr>
                }
              </tbody>
            </table>
          </div>
        }

        <h2 id="cr-quizzes">Quiz performance</h2>
        @if (r.competency.quizzes.length) {
          <div class="cr__scroll" tabindex="0" role="region" aria-labelledby="cr-quizzes">
            <table class="cr__table" aria-labelledby="cr-quizzes">
              <thead>
                <tr>
                  <th scope="col">Quiz</th>
                  <th scope="col">Learners</th>
                  <th scope="col">Average best</th>
                  <th scope="col">Pass rate</th>
                  <th scope="col">First try</th>
                  <th scope="col">Tries to pass</th>
                </tr>
              </thead>
              <tbody>
                @for (row of r.competency.quizzes; track row.quizTitle) {
                  <tr>
                    <th scope="row">{{ row.quizTitle }}</th>
                    <td>{{ row.learners }}</td>
                    <td>{{ row.averageBestScore }}%</td>
                    <td>{{ row.passRate }}%</td>
                    <td>{{ row.firstAttemptPassRate }}%</td>
                    <td>{{ row.averageAttemptsToPass ?? '—' }}</td>
                  </tr>
                }
              </tbody>
            </table>
          </div>
        } @else {
          <p>No quiz attempts in this period.</p>
        }

        @if (r.competency.simulations.length) {
          <h2 id="cr-sims">Simulator scenarios</h2>
          <div class="cr__scroll" tabindex="0" role="region" aria-labelledby="cr-sims">
            <table class="cr__table" aria-labelledby="cr-sims">
              <thead>
                <tr>
                  <th scope="col">Scenario</th>
                  <th scope="col">Runs</th>
                  <th scope="col">Learners</th>
                  <th scope="col">Average score</th>
                  <th scope="col">Pass rate</th>
                  <th scope="col">Game versions</th>
                </tr>
              </thead>
              <tbody>
                @for (row of r.competency.simulations; track row.lessonTitle) {
                  <tr>
                    <th scope="row">{{ row.lessonTitle }}</th>
                    <td>{{ row.runs }}</td>
                    <td>{{ row.learners }}</td>
                    <td>{{ row.averageScore }}%</td>
                    <td>{{ row.passRate }}%</td>
                    <td>{{ versions(row.appVersions) }}</td>
                  </tr>
                }
              </tbody>
            </table>
          </div>
        }

        @if (r.competency.weakTopics.length) {
          <h2>Topics to reinforce</h2>
          <ul class="cr__skills">
            @for (row of r.competency.weakTopics; track row.lessonTitle) {
              <li>
                <span>{{ row.lessonTitle }}</span>
                <strong>{{ row.firstTryPct }}% right first time</strong>
              </li>
            }
          </ul>
        }

        <h2 id="cr-trend">Monthly trend</h2>
        <div class="cr__scroll" tabindex="0" role="region" aria-labelledby="cr-trend">
          <table class="cr__table" aria-labelledby="cr-trend">
            <thead>
              <tr>
                <th scope="col">Month</th>
                <th scope="col">Completions</th>
                <th scope="col">Quiz attempts</th>
                <th scope="col">Average attempt score</th>
                <th scope="col">First-attempt pass</th>
              </tr>
            </thead>
            <tbody>
              @for (row of r.trends; track row.month) {
                <tr>
                  <th scope="row">{{ row.month | date: 'MMM y' : 'UTC' }}</th>
                  <td>
                    <span class="cr__num">{{ row.completions }}</span>
                    <span
                      class="cr__bar"
                      aria-hidden="true"
                      [style.width.%]="share(row.completions)"
                    ></span>
                  </td>
                  <td>{{ row.quizAttempts }}</td>
                  <td>{{ pct(row.averageQuizScore) }}</td>
                  <td>{{ pct(row.firstAttemptPassRate) }}</td>
                </tr>
              }
            </tbody>
          </table>
        </div>

        <h2 id="cr-roster">Learner roster</h2>
        <label class="cr__inline">
          Show
          <select
            name="status"
            [ngModel]="statusFilter()"
            (ngModelChange)="statusFilter.set($event)"
          >
            <option value="">Everyone</option>
            <option value="non_compliant">Overdue</option>
            <option value="at_risk">Due soon</option>
            <option value="compliant">Compliant</option>
          </select>
        </label>
        <div class="cr__scroll" tabindex="0" role="region" aria-labelledby="cr-roster">
          <table class="cr__table" aria-labelledby="cr-roster">
            <thead>
              <tr>
                <th scope="col">Learner</th>
                <th scope="col">Status</th>
                <th scope="col">Completed</th>
                <th scope="col">Average quiz</th>
                <th scope="col">Quizzes passed</th>
                <th scope="col">First try</th>
                <th scope="col">Simulator</th>
              </tr>
            </thead>
            <tbody>
              @for (row of roster(); track row.memberId) {
                <tr>
                  <th scope="row">
                    {{ row.memberName }}
                    @if (row.email && row.email !== row.memberName) {
                      <small>{{ row.email }}</small>
                    }
                  </th>
                  <td>
                    <span class="cr__chip" [attr.data-status]="row.status">{{
                      status(row.status)
                    }}</span>
                  </td>
                  <td>{{ row.completed }} of {{ row.assigned }}</td>
                  <td>{{ pct(row.averageQuizScore) }}</td>
                  <td>{{ row.quizzesPassed }} of {{ row.quizzesTaken }}</td>
                  <td>{{ pct(row.firstTryPct) }}</td>
                  <td>{{ pct(row.simulatorAverage) }}</td>
                </tr>
              } @empty {
                <tr>
                  <td colspan="7">No learners match.</td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      }
    </section>
  `,
  styles: [
    `
      .cr__hint {
        color: #475467;
        margin: 0 0 0.75rem;
      }
      .cr {
        max-width: 72rem;
        margin: 2rem auto;
        padding: 0 1rem;
      }
      .cr__filters,
      .cr__export {
        display: flex;
        flex-wrap: wrap;
        gap: 1rem;
        align-items: end;
        margin: 1rem 0;
      }
      .cr__export {
        align-items: center;
        border: 1px solid #e5e7eb;
        border-radius: 0.5rem;
        padding: 0.75rem 1rem;
      }
      .cr__filters label {
        display: grid;
        gap: 0.25rem;
      }
      .cr input,
      .cr select,
      .cr button {
        min-height: 44px;
        font: inherit;
      }
      .cr input[type='checkbox'] {
        min-height: auto;
      }
      .cr__error {
        color: #b00020;
        width: 100%;
      }
      .cr__meta {
        font-size: 0.875rem;
        color: #4b5563;
      }
      .cr__tiles {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(11rem, 1fr));
        gap: 0.75rem;
        margin: 1rem 0 1.5rem;
      }
      .cr__tiles div {
        border: 1px solid #e5e7eb;
        border-radius: 0.5rem;
        padding: 0.75rem;
        background: #fff;
      }
      .cr__tiles dt,
      .cr__tiles small,
      .cr__table small {
        font-size: 0.8125rem;
        color: #4b5563;
      }
      .cr__table small {
        display: block;
        font-weight: 400;
      }
      .cr__tiles dd {
        margin: 0.25rem 0;
        font-size: 1.5rem;
        font-weight: 700;
      }
      .cr__bad {
        color: #b42318;
      }
      .cr__scroll {
        overflow-x: auto;
        -webkit-overflow-scrolling: touch;
        max-width: 100%;
      }
      .cr__table {
        width: 100%;
        border-collapse: collapse;
        margin-bottom: 1.5rem;
        background: #fff;
      }
      .cr__table th,
      .cr__table td {
        text-align: left;
        padding: 0.5rem 0.75rem;
        border-bottom: 1px solid #e5e7eb;
        vertical-align: middle;
      }
      .cr__num {
        display: inline-block;
        min-width: 3.5rem;
      }
      .cr__bar {
        display: inline-block;
        height: 0.625rem;
        border-radius: 999px;
        background: var(--sf-ember, #1f4e79);
        vertical-align: middle;
      }
      .cr__chip {
        padding: 0.125rem 0.625rem;
        border-radius: 999px;
        font-size: 0.8125rem;
        background: #ecfdf3;
        color: #05603a;
      }
      .cr__chip[data-status='non_compliant'],
      .cr__chip[data-status='expired'],
      .cr__chip[data-status='needs_practice'] {
        background: #fef3f2;
        color: #b42318;
      }
      .cr__chip[data-status='at_risk'],
      .cr__chip[data-status='expiring'] {
        background: #fffaeb;
        color: #b54708;
      }
      .cr__skills {
        list-style: none;
        padding: 0;
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr));
        gap: 0.5rem;
        margin-bottom: 1.5rem;
      }
      .cr__skills li {
        display: flex;
        justify-content: space-between;
        gap: 1rem;
        border: 1px solid #e5e7eb;
        border-radius: 0.5rem;
        padding: 0.5rem 0.75rem;
        background: #fff;
      }
      .cr__inline {
        display: inline-flex;
        gap: 0.5rem;
        align-items: center;
        margin-bottom: 0.5rem;
      }
    `,
  ],
})
export class ClientReportComponent implements OnInit {
  private readonly reports = inject(ReportsApi);
  private readonly learning = inject(LearningApi);
  private readonly gamification = inject(GamificationAdminApi);
  private readonly platformId = inject(PLATFORM_ID);

  protected readonly courses = signal<ApiCourse[]>([]);
  protected readonly cohorts = signal<ApiCohort[]>([]);
  from = isoDay(new Date(Date.now() - 365 * 86_400_000));
  to = isoDay(new Date());
  courseId = '';
  cohortId = '';
  wantPdf = true;
  wantPptx = false;

  readonly report = signal<ClientReport | null>(null);
  readonly loading = signal(false);
  readonly exporting = signal(false);
  readonly error = signal('');
  readonly exportError = signal('');
  readonly statusFilter = signal<LearnerComplianceStatus | ''>('');
  readonly expiring = signal<ExpiringCertificate[]>([]);
  readonly expiringError = signal('');
  private request = 0;

  protected readonly roster = computed(() => {
    const rows = this.report()?.competency.learners ?? [];
    const status = this.statusFilter();
    return status ? rows.filter((row) => row.status === status) : rows;
  });
  private readonly maxCompletions = computed(() =>
    Math.max(0, ...(this.report()?.trends ?? []).map((m) => m.completions)),
  );

  ngOnInit(): void {
    void this.loadFilters();
    void this.load();
    void this.loadExpiring();
  }

  /** Certificates expiring in the next 90 days (or expired); independent of the period. */
  protected async loadExpiring(): Promise<void> {
    if (!isPlatformBrowser(this.platformId)) return;
    try {
      this.expiring.set(await this.reports.expiringCertificates(90));
      this.expiringError.set('');
    } catch (err) {
      this.expiringError.set(adminErrorMessage(err, 'Could not load expiring certifications.'));
    }
  }

  protected kind(): ClientExportKind | null {
    return exportKind(this.wantPdf, this.wantPptx);
  }

  protected downloadLabel(): string {
    switch (this.kind()) {
      case 'both':
        return 'Download PDF and PowerPoint';
      case 'pptx':
        return 'Download PowerPoint';
      case 'pdf':
        return 'Download PDF';
      default:
        return 'Choose a format';
    }
  }

  private scope() {
    return {
      from: this.from || null,
      to: this.to || null,
      courseId: this.courseId || null,
      cohortId: this.cohortId || null,
    };
  }

  /** Filters are a convenience: the report still loads if either list fails. */
  private async loadFilters(): Promise<void> {
    const [courses, cohorts] = await Promise.allSettled([
      this.learning.courses(),
      this.gamification.cohorts(),
    ]);
    if (courses.status === 'fulfilled') this.courses.set(courses.value);
    if (cohorts.status === 'fulfilled') this.cohorts.set(cohorts.value);
  }

  async load(): Promise<void> {
    const request = ++this.request;
    this.loading.set(true);
    this.error.set('');
    try {
      const report = await this.reports.client(this.scope());
      if (request === this.request) this.report.set(report);
    } catch (err) {
      if (request !== this.request) return;
      this.report.set(null);
      this.error.set(adminErrorMessage(err, 'Could not build the report.'));
    } finally {
      if (request === this.request) this.loading.set(false);
    }
  }

  async download(): Promise<void> {
    const kind = this.kind();
    if (!kind) return;
    this.exporting.set(true);
    this.exportError.set('');
    try {
      const file = await this.reports.clientExport(kind, this.scope());
      this.save(file.blob, file.filename);
    } catch (err) {
      this.exportError.set(adminErrorMessage(err, 'Could not prepare the download.'));
    } finally {
      this.exporting.set(false);
    }
  }

  /** Every certificate earned in the period (and course), one page each. */
  async downloadCertificates(): Promise<void> {
    this.exporting.set(true);
    this.exportError.set('');
    try {
      const file = await this.reports.certificates(this.scope());
      this.save(file.blob, file.filename);
    } catch (err) {
      this.exportError.set(adminErrorMessage(err, 'Could not prepare the certificates.'));
    } finally {
      this.exporting.set(false);
    }
  }

  exportRoster(): void {
    const report = this.report();
    if (!report) return;
    const columns = [
      'memberName',
      'email',
      'status',
      'assigned',
      'completed',
      'overdue',
      'dueSoon',
      'averageQuizScore',
      'quizzesPassed',
      'quizzesTaken',
      'firstTryPct',
      'simulatorAverage',
    ];
    const csv = toCsv(
      report.competency.learners.map((row) => ({
        ...row,
        memberName: csvSafe(row.memberName),
        email: csvSafe(row.email),
        status: STATUS_LABELS[row.status],
        averageQuizScore: row.averageQuizScore ?? '',
        firstTryPct: row.firstTryPct ?? '',
        simulatorAverage: row.simulatorAverage ?? '',
      })),
      columns,
    );
    this.save(
      new Blob([csv], { type: 'text/csv;charset=utf-8;' }),
      `${report.tenant.id}-learner-roster-${report.period.to}.csv`,
    );
  }

  private save(blob: Blob, filename: string): void {
    if (!isPlatformBrowser(this.platformId)) return;
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    link.click();
    URL.revokeObjectURL(url);
  }

  /** "1.4.0 (12), 1.3.0 (3)": which game versions the runs were played on. */
  protected versions(rows: { version: string; runs: number }[] | undefined): string {
    if (!rows?.length) return '—';
    return rows.map((v) => `${v.version ? 'v' + v.version : 'unknown'} (${v.runs})`).join(', ');
  }

  protected pct(value: number | null): string {
    return value === null ? '—' : `${value}%`;
  }

  protected share(value: number): number {
    const max = this.maxCompletions();
    return max > 0 ? Math.round((value / max) * 60) : 0;
  }

  protected status(value: LearnerComplianceStatus | CertificationStatus): string {
    return STATUS_LABELS[value];
  }
}
