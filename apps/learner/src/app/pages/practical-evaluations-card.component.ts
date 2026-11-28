import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import {
  PRACTICAL_RESULT_LABELS,
  PracticalApi,
  type PracticalEvaluation,
  type PracticalSkillResult,
} from '@assurance/lms-core';

const df = new Intl.DateTimeFormat('en-US', { dateStyle: 'long', timeZone: 'UTC' });

const MARKS: Record<PracticalSkillResult, string> = {
  pass: '✓',
  needs_practice: '!',
  not_observed: '–',
};

/**
 * The learner's own practical (on-the-truck) evaluations, recorded by their employer's
 * trainer or evaluator. Read-only: the record belongs to the employer, and a correction
 * arrives as a new record.
 */
@Component({
  selector: 'assurance-practical-evaluations-card',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="sf-card pe" aria-labelledby="pe-title">
      <h2 class="sf-h3" id="pe-title">Practical evaluation</h2>
      <p class="sf-sub pe__note">
        Your employer's trainer watches you operate a real truck and records the result here. Your
        employer certifies operators; Soteria Forge keeps the record.
      </p>

      @if (error()) {
        <p role="alert">{{ error() }}</p>
      } @else if (evaluations(); as list) {
        @if (list.length === 0) {
          <p class="sf-sub">No practical evaluation recorded yet.</p>
        } @else {
          <ul class="pe__list">
            @for (e of list; track e.id) {
              <li class="pe__item" [class.is-old]="!!e.supersededById">
                <div class="pe__head">
                  <span
                    class="sf-pill pe__result"
                    [class.is-pass]="e.result === 'pass'"
                    [class.is-practice]="e.result !== 'pass'"
                    >{{ e.result === 'pass' ? '✓ Pass' : 'Needs practice' }}</span
                  >
                  <span class="pe__date">{{ date(e.evaluationDate) }}</span>
                  @if (e.supersededById) {
                    <span class="sf-sub">Corrected by a later record</span>
                  }
                </div>
                <dl class="pe__facts">
                  <div>
                    <dt>Evaluator</dt>
                    <dd>{{ e.evaluator.displayName || e.evaluator.email }}</dd>
                  </div>
                  <div>
                    <dt>Truck</dt>
                    <dd>
                      {{ e.truckTypeLabel }}
                      @if (e.truckModel) {
                        · {{ e.truckModel }}
                      }
                    </dd>
                  </div>
                  @if (e.site) {
                    <div>
                      <dt>Site</dt>
                      <dd>{{ e.site }}</dd>
                    </div>
                  }
                  <div>
                    <dt>Next evaluation due</dt>
                    <dd>{{ date(e.nextEvaluationDue) }}</dd>
                  </div>
                </dl>
                <details class="pe__details">
                  <summary>Skill results</summary>
                  <ol class="pe__skills">
                    @for (s of e.skills; track s.id) {
                      <li class="pe__skill" [attr.data-result]="s.result">
                        <span class="pe__mark" aria-hidden="true">{{ marks[s.result] }}</span>
                        <span class="pe__skill-name">{{ s.name }}</span>
                        <span class="pe__skill-result">{{ labels[s.result] }}</span>
                        @if (s.note) {
                          <span class="sf-sub pe__skill-note">{{ s.note }}</span>
                        }
                      </li>
                    }
                  </ol>
                  @if (e.notes) {
                    <p class="sf-sub">{{ e.notes }}</p>
                  }
                </details>
              </li>
            }
          </ul>
        }
      } @else {
        <p class="sf-sub" role="status">Loading your evaluations…</p>
      }
    </section>
  `,
  styles: [
    `
      .pe {
        margin-top: var(--sf-space-6);
      }
      .pe__note {
        margin: var(--sf-space-2) 0 var(--sf-space-4);
      }
      .pe__list,
      .pe__skills {
        display: grid;
        gap: var(--sf-space-3);
        margin: 0;
        padding: 0;
        list-style: none;
      }
      .pe__item {
        padding-top: var(--sf-space-3);
        border-top: 1px solid var(--sf-line);
      }
      .pe__item:first-child {
        border-top: 0;
        padding-top: 0;
      }
      .pe__item.is-old {
        opacity: 0.75;
      }
      .pe__head {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: var(--sf-space-2) var(--sf-space-3);
      }
      .pe__date {
        font-weight: var(--sf-weight-bold);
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
        grid-template-columns: repeat(auto-fit, minmax(10rem, 1fr));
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
      .pe__details summary {
        display: flex;
        align-items: center;
        min-height: 44px;
        cursor: pointer;
        font-weight: var(--sf-weight-semibold);
      }
      .pe__skill {
        display: grid;
        grid-template-columns: 1.5rem minmax(0, 1fr) auto;
        gap: 0 var(--sf-space-2);
        align-items: baseline;
      }
      .pe__mark {
        font-weight: var(--sf-weight-black);
        text-align: center;
      }
      .pe__skill[data-result='pass'] .pe__mark {
        color: var(--sf-success-ink);
      }
      .pe__skill[data-result='needs_practice'] .pe__mark {
        color: var(--sf-ember-on-soft);
      }
      .pe__skill-result {
        font-size: var(--sf-text-sm);
      }
      .pe__skill-note {
        grid-column: 2 / -1;
      }
    `,
  ],
})
export class PracticalEvaluationsCardComponent implements OnInit {
  private readonly api = inject(PracticalApi);

  protected readonly labels = PRACTICAL_RESULT_LABELS;
  protected readonly marks = MARKS;
  protected readonly evaluations = signal<PracticalEvaluation[] | null>(null);
  protected readonly error = signal('');

  ngOnInit(): void {
    void this.load();
  }

  protected date(iso: string): string {
    return df.format(new Date(`${iso}T00:00:00Z`));
  }

  private async load(): Promise<void> {
    try {
      this.evaluations.set(await this.api.evaluations());
    } catch {
      this.error.set('Your practical evaluations could not be loaded.');
    }
  }
}
