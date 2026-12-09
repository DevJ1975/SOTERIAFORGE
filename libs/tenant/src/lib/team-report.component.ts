import { ChangeDetectionStrategy, Component, ViewEncapsulation, input } from '@angular/core';
import { DatePipe } from '@angular/common';
import { TRAINING_STATE_LABELS, type TeamReport, type TrainingState } from './workforce-api';

/**
 * A supervisor's team training list, laid out to print on paper (one employee per
 * block, no page break inside a block). Used by the admin and learner apps.
 */
@Component({
  selector: 'assurance-team-report',
  standalone: true,
  imports: [DatePipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  // Not encapsulated: the print rules below must reach the whole page.
  encapsulation: ViewEncapsulation.None,
  template: `
    @let r = report();
    <article class="team-report">
      <header class="team-report__head">
        <h2>Training to do: {{ r.supervisorName }}'s team</h2>
        <p>{{ r.organization }} · printed {{ r.generatedOn | date: 'mediumDate' }}</p>
      </header>
      @if (r.members.length === 0) {
        <p>Nobody on this team has training to do.</p>
      }
      @for (m of r.members; track m.memberId) {
        <section class="team-report__member">
          <h3>
            {{ m.name }}
            @if (m.username) {
              <small>({{ m.username }})</small>
            }
          </h3>
          <p class="team-report__positions">{{ m.positions.join(', ') }}</p>
          <table>
            <thead>
              <tr>
                <th>Course</th>
                <th>Status</th>
                <th>Due</th>
                <th>Progress</th>
                <th class="team-report__sign">Done (initials)</th>
              </tr>
            </thead>
            <tbody>
              @for (i of m.items; track i.courseTitle) {
                <tr [class]="'state-' + i.state">
                  <td>
                    {{ i.courseTitle }}
                    @if (i.onboarding) {
                      <em> · onboarding</em>
                    }
                  </td>
                  <td>{{ label(i.state) }}</td>
                  <td>
                    @if (i.state === 'scheduled') {
                      opens {{ i.availableOn | date: 'mediumDate' }}
                    } @else if (i.state === 'expiring' || i.state === 'expired') {
                      {{ i.expiresOn | date: 'mediumDate' }}
                    } @else {
                      {{ i.dueOn ? (i.dueOn | date: 'mediumDate') : '—' }}
                    }
                  </td>
                  <td>{{ i.progressPct }}%</td>
                  <td class="team-report__sign"></td>
                </tr>
              }
            </tbody>
          </table>
        </section>
      }
    </article>
  `,
  styles: [
    `
      .team-report table {
        width: 100%;
        border-collapse: collapse;
        margin-bottom: 0.5rem;
      }
      .team-report th,
      .team-report td {
        border: 1px solid #d1d5db;
        padding: 0.35rem 0.5rem;
        text-align: left;
        font-size: 0.9rem;
      }
      .team-report__member {
        break-inside: avoid;
        margin-bottom: 1.25rem;
      }
      .team-report__member h3 {
        margin: 0;
      }
      .team-report__positions {
        margin: 0.15rem 0 0.4rem;
        color: #4b5563;
      }
      .team-report__sign {
        width: 7rem;
      }
      .team-report .state-overdue td,
      .team-report .state-expired td {
        font-weight: 600;
        color: #b00020;
      }
      .team-report .state-due_soon td,
      .team-report .state-expiring td {
        color: #92400e;
      }
      /* Printing shows only the report, whatever app shell is around it. */
      @media print {
        body * {
          visibility: hidden;
        }
        .team-report,
        .team-report * {
          visibility: visible;
        }
        .team-report {
          position: absolute;
          inset: 0 auto auto 0;
          width: 100%;
        }
      }
    `,
  ],
})
export class TeamReportComponent {
  readonly report = input.required<TeamReport>();

  protected label(state: TrainingState): string {
    return TRAINING_STATE_LABELS[state];
  }
}
