import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import type { AuEvent, AuSession } from './standards-api';

/** One mistake or milestone the content reported, ready to show. */
export interface DebriefLine {
  text: string;
  /** Seconds into the run, when the content said. */
  seconds: number | null;
  points: number | null;
  skill: string;
  critical: boolean;
}

/**
 * What happened in a cmi5 / Unity run, shown once the run is judged or over: the
 * verdict, why, a timeline of what the content reported, and the skills it touched.
 *
 * Built only from the session the API returns (`events`, `verdict`), so it works for
 * any content: a game that reports nothing gets the verdict alone. For a simulator
 * lesson the verdict is the server's replay, not the game's claim.
 *
 * Selector: `assurance-au-debrief`
 */
@Component({
  selector: 'assurance-au-debrief',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="sf-card au-debrief" aria-labelledby="au-debrief-title">
      <h3
        id="au-debrief-title"
        class="au-debrief__title"
        [class.au-debrief__title--pass]="passed()"
      >
        {{ headline() }}
      </h3>
      @if (session().score !== null) {
        <p class="au-debrief__score">Score {{ session().score }} / 100</p>
      }
      @if (reasons().length) {
        <ul class="au-debrief__reasons">
          @for (reason of reasons(); track reason) {
            <li>{{ reason }}</li>
          }
        </ul>
      }
      @if (lines().length) {
        <h4 class="au-debrief__sub">What happened</h4>
        <ol class="au-debrief__timeline">
          @for (line of lines(); track $index) {
            <li [class.au-debrief__critical]="line.critical">
              @if (line.seconds !== null) {
                <span class="au-debrief__time">{{ clock(line.seconds) }}</span>
              }
              <span>{{ line.text }}</span>
              @if (line.points) {
                <span class="au-debrief__points">&minus;{{ line.points }}</span>
              }
              @if (line.critical) {
                <span class="au-debrief__tag">Critical</span>
              }
            </li>
          }
        </ol>
      } @else if (session().verdict) {
        <p class="au-debrief__clean">No mistakes were recorded in this run.</p>
      }
      @if (session().arcade; as a) {
        <p class="au-debrief__arcade" role="status">
          @if (a.ranked) {
            <span class="au-debrief__tag au-debrief__tag--arcade">Arcade</span>
            {{ a.improved ? 'New season best: ' : 'Season best stays at ' }}{{ a.score }}
            @if (a.clean) {
              · clean run, +{{ a.cleanBonus }} bonus
            }
            ·
            {{
              a.attemptsLeft === 0
                ? 'ranked runs used; more runs are practice'
                : a.attemptsLeft + ' ranked ' + (a.attemptsLeft === 1 ? 'run' : 'runs') + ' left'
            }}
          } @else {
            <span class="au-debrief__tag au-debrief__tag--arcade">Practice</span>
            {{ arcadeReason(a.reason) }}
          }
        </p>
        @if (a.badges?.length) {
          <p class="au-debrief__arcade" role="status">
            <span class="au-debrief__tag au-debrief__tag--badge">
              {{ a.badges!.length === 1 ? 'Badge earned' : 'Badges earned' }}
            </span>
            {{ badgeNames(a.badges!) }}
          </p>
        }
      }
      @if (skills().length) {
        <h4 class="au-debrief__sub">Skills to work on</h4>
        <ul class="au-debrief__skills">
          @for (skill of skills(); track skill) {
            <li class="sf-tag">{{ skill }}</li>
          }
        </ul>
      }
    </section>
  `,
  styles: [
    `
      .au-debrief {
        margin-top: var(--sf-space-4);
      }
      .au-debrief__title {
        margin: 0;
        color: var(--sf-danger);
      }
      .au-debrief__arcade {
        margin: var(--sf-space-3) 0 0;
      }
      .au-debrief__tag--arcade,
      .au-debrief__tag--badge {
        margin-right: var(--sf-space-2);
      }
      .au-debrief__title--pass {
        color: var(--sf-success-ink);
      }
      .au-debrief__score {
        margin: var(--sf-space-2) 0 0;
        font-weight: var(--sf-weight-bold);
      }
      .au-debrief__reasons {
        margin: var(--sf-space-3) 0 0;
        padding-left: var(--sf-space-4);
        color: var(--sf-ink-2);
      }
      .au-debrief__sub {
        margin: var(--sf-space-4) 0 var(--sf-space-2);
        font-size: var(--sf-text-sm);
        color: var(--sf-muted);
      }
      .au-debrief__timeline {
        margin: 0;
        padding: 0;
        list-style: none;
        display: grid;
        gap: var(--sf-space-2);
      }
      .au-debrief__timeline li {
        display: flex;
        flex-wrap: wrap;
        gap: var(--sf-space-2);
        align-items: baseline;
        padding: var(--sf-space-2) var(--sf-space-3);
        border: 1px solid var(--sf-line);
        border-radius: var(--sf-radius-md);
      }
      .au-debrief__critical {
        border-color: var(--sf-danger) !important;
        background: var(--sf-danger-soft);
      }
      .au-debrief__time {
        font-variant-numeric: tabular-nums;
        color: var(--sf-muted);
      }
      .au-debrief__points {
        margin-left: auto;
        font-weight: var(--sf-weight-semibold);
        color: var(--sf-danger);
      }
      .au-debrief__tag {
        font-size: var(--sf-text-xs);
        font-weight: var(--sf-weight-bold);
        color: var(--sf-danger);
        text-transform: uppercase;
      }
      .au-debrief__skills {
        margin: 0;
        padding: 0;
        list-style: none;
        display: flex;
        flex-wrap: wrap;
        gap: var(--sf-space-2);
      }
      .au-debrief__clean {
        margin: var(--sf-space-3) 0 0;
        color: var(--sf-success-ink);
      }
    `,
  ],
})
export class AuDebriefComponent {
  readonly session = input.required<AuSession>();

  protected badgeNames(badges: { name: string }[]): string {
    return badges.map((b) => b.name).join(' · ');
  }

  /** Plain words for why a run didn't count on the arcade boards. */
  protected arcadeReason(reason: string | undefined): string {
    switch (reason) {
      case 'practice run':
        return 'Your ranked runs for this season are used; this one was practice.';
      case 'practice game':
        return 'This round is practice only and is not ranked.';
      case "scenario differs from the library's":
        return "Your organization changed this simulator, so it isn't ranked.";
      case undefined:
        return 'Not ranked.';
      default:
        return "This run couldn't be ranked. Your lesson result still stands.";
    }
  }

  protected readonly passed = computed(() => {
    const s = this.session();
    return s.verdict ? s.verdict.passed === true : s.success === true || s.completed;
  });

  protected readonly headline = computed(() => {
    const s = this.session();
    if (s.verdict) return s.verdict.passed ? 'Run passed' : 'Run not passed';
    if (s.success === true) return 'Passed';
    if (s.success === false) return 'Not passed yet';
    return s.completed ? 'Lesson complete' : 'Run finished';
  });

  protected readonly lines = computed(() => this.session().events.map(debriefLine));

  /** Why the server judged the run as it did, in words. */
  protected readonly reasons = computed(() => {
    const v = this.session().verdict;
    if (!v || v.passed) return [];
    const out: string[] = [];
    if (v.critical) {
      const hit = this.lines().find((l) => l.critical);
      out.push(`A critical error ends the run: ${hit ? hit.text : words(v.critical)}.`);
    }
    if (v.struckOut) out.push('Too many violations in one run.');
    // A run that struck out or hit a critical error ends early by design; "too fast" is
    // only worth saying when nothing else explains the result (a log that can't be real).
    if (v.tooFast && !v.struckOut && !v.critical) {
      out.push('The run ended sooner than it could have been played.');
    }
    if (v.missedRequired?.length) {
      out.push(`Not reached: ${v.missedRequired.map(words).join(', ')}.`);
    }
    return out;
  });

  /** Skills behind the reported mistakes, once each, in the order they came up. */
  protected readonly skills = computed(() => [
    ...new Set(
      this.lines()
        .filter((l) => l.skill && l.points !== 0)
        .map((l) => l.skill),
    ),
  ]);

  protected clock(seconds: number): string {
    const s = Math.max(0, Math.floor(seconds));
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
  }
}

/** An event's own text plus the details a game put in its result extension, if any. */
export function debriefLine(event: AuEvent): DebriefLine {
  const detail = Object.values(event.extensions ?? {}).find(
    (v): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v),
  );
  const num = (k: string): number | null =>
    detail && typeof detail[k] === 'number' ? (detail[k] as number) : null;
  return {
    text: event.display || words(event.verb),
    seconds: num('t'),
    points: num('points'),
    skill: detail && typeof detail['skill'] === 'string' ? (detail['skill'] as string) : '',
    critical: detail?.['critical'] === true,
  };
}

/** `deliver-1` -> `deliver 1`: ids are written for machines, shown to people. */
function words(id: string): string {
  return id.replace(/[-_]+/g, ' ').trim();
}
