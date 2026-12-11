import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { GamificationApi, LearningApi, type ApiBadge } from '@assurance/lms-core';
import { streakStrip } from '@assurance/gamification';
import { LearnerProfileStore } from '../services/learner-profile.store';
import { HomeBadgesCardComponent } from './home/badges-card.component';
import { HomeContinueCardComponent } from './home/continue-card.component';
import { HomePulseCardComponent } from './home/pulse-card.component';
import { SeatInvitesCardComponent } from './home/seat-invites-card.component';
import {
  type ContinueLearning,
  type PulseToday,
  buildContinueLearning,
  greetingFor,
  pickContinueEnrollment,
  badgeStatesFromApi,
  resolveBadgeStates,
} from './home/home.models';
import {
  HOME_LOADING_CONTINUE,
  HOME_NO_COURSE_YET,
  HOME_PLACEHOLDER_BADGES,
} from './home/home.placeholders';

const longDate = new Intl.DateTimeFormat('en-US', {
  weekday: 'long',
  month: 'long',
  day: 'numeric',
});

/**
 * Learner Home (Soteria Forge, forge_home.jpg).
 *
 * Real data only: name, streak, 14-day strip and earned badges come from the
 * member doc via LearnerProfileStore; the Continue card comes from the learning API
 * (an empty state when there is nothing to resume). The design's live-session, week
 * and coach cards return once their data sources exist (see ./home/home.placeholders.ts):
 * until then they would show the mock-up's made-up schedule to real learners.
 */
@Component({
  selector: 'assurance-dashboard',
  standalone: true,
  imports: [
    HomeContinueCardComponent,
    HomePulseCardComponent,
    HomeBadgesCardComponent,
    SeatInvitesCardComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="home__greet">
      <h1 class="sf-h1" id="home-h">{{ greeting() }}</h1>
      <p class="sf-sub sf-sub--on-canvas home__date">{{ dateLine() }}</p>
    </div>

    <assurance-seat-invites-card class="home__invites" />

    <div class="home__row home__row--top">
      <assurance-home-continue-card [data]="continueLearning()" />
      <assurance-home-pulse-card [streakDays]="streakDays()" [days]="strip()" [data]="pulse()" />
    </div>

    <div class="home__row home__row--mid">
      <assurance-home-badges-card [badges]="badges()" />
    </div>
  `,
  styles: [
    `
      :host {
        display: block;
        max-width: 90rem;
        /* Columns follow the room Home actually gets, not the screen: beside the side rail on
           an iPhone Duo turned sideways (folded or open) two columns squeezed the Resume
           button onto three lines. */
        container-type: inline-size;
      }
      .home__greet {
        margin-bottom: 28px;
      }
      .home__invites:not(:empty) {
        margin-bottom: var(--sf-space-6);
      }
      .home__date {
        margin: 6px 0 0;
      }
      .home__row {
        display: grid;
        gap: var(--sf-space-6);
        margin-bottom: var(--sf-space-6);
      }
      .home__row--top {
        grid-template-columns: minmax(0, 1.6fr) minmax(0, 1fr);
      }
      .home__row--mid {
        grid-template-columns: minmax(0, 1fr);
      }
      @container (max-width: 52rem) {
        .home__row--top {
          grid-template-columns: minmax(0, 1fr);
        }
      }
      @media (max-width: 40rem) {
        .home__row {
          gap: var(--sf-space-4);
          margin-bottom: var(--sf-space-4);
        }
        .home__greet .sf-h1 {
          font-size: 24px;
        }
      }
    `,
  ],
})
export class DashboardComponent implements OnInit {
  private readonly profile = inject(LearnerProfileStore);
  private readonly api = inject(LearningApi);
  private readonly gamification = inject(GamificationApi);

  protected readonly now = new Date();

  protected readonly continueLearning = signal<ContinueLearning>(HOME_LOADING_CONTINUE);
  private readonly hasRealLesson = signal(false);
  protected readonly pulse = computed<PulseToday>(() => ({
    message: this.hasRealLesson()
      ? 'Your next lesson is ready'
      : 'Enroll in a course to get started',
  }));

  // Real member data.
  protected readonly greeting = computed(() => {
    const first = this.profile.firstName();
    return `${greetingFor(this.now)}${first ? ', ' + first : ''}.`;
  });
  // Pulse: the server's streak and real 14-day activity (zero and empty until it loads).
  protected readonly streakDays = computed(() => this.profile.scoreCard()?.streakDays ?? 0);
  protected readonly strip = computed(
    () => this.profile.scoreCard()?.strip ?? streakStrip(0, undefined, this.now.toISOString(), 14),
  );
  // The member's badge catalog from the API; until it loads (or if it fails) none show as earned.
  private readonly apiBadges = signal<ApiBadge[] | null>(null);
  protected readonly badges = computed(() => {
    const rows = this.apiBadges();
    if (rows) return badgeStatesFromApi(rows);
    // Until the catalog loads (or if it fails): every badge locked, none "in progress".
    return resolveBadgeStates(
      HOME_PLACEHOLDER_BADGES.map((b) => ({ ...b, placeholderState: 'locked' as const })),
      [],
    );
  });

  protected readonly dateLine = computed(() => longDate.format(this.now));

  ngOnInit(): void {
    void this.profile.load();
    void this.loadContinue();
    void this.loadBadges();
  }

  private async loadBadges(): Promise<void> {
    try {
      this.apiBadges.set(await this.gamification.badges());
    } catch {
      // Keep the empty catalog so Home never breaks.
    }
  }

  /** Real Continue card; an empty state when nothing is under way or on any failure. */
  private async loadContinue(): Promise<void> {
    try {
      const pick = pickContinueEnrollment(await this.api.myEnrollments());
      if (pick) {
        this.continueLearning.set(buildContinueLearning(pick));
        this.hasRealLesson.set(true);
        return;
      }
    } catch {
      // Fall through to the empty state so Home never breaks.
    }
    this.continueLearning.set(HOME_NO_COURSE_YET);
  }
}
