import {
  ChangeDetectionStrategy,
  Component,
  type Signal,
  computed,
  effect,
  inject,
  PLATFORM_ID,
  signal,
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import { toSignal } from '@angular/core/rxjs-interop';
import { type ActivatedRouteSnapshot, NavigationEnd, Router, RouterOutlet } from '@angular/router';
import { filter, map } from 'rxjs';
import { ASSURANCE_ENV, AuthService, TenantService } from '@assurance/auth';
import { UserMenuComponent } from '@assurance/auth-ui';
import { SfxToggleComponent } from '@assurance/sfx';
import { ReportProblemComponent } from '@assurance/tenant';
import {
  AssuranceOfflineBannerComponent,
  FORGE_LEARNER_NAV,
  SfAppShellComponent,
  SfFirstRunTourComponent,
  SfIntroSplashComponent,
  sfHelpCenterUrl,
} from '@assurance/ui';
import type { ForgeRouteData } from './app.routes';
import { LEARNER_TOUR } from './first-run-tour';
import { CompletionOutbox } from './services/completion-outbox.service';
import { LearnerProfileStore } from './services/learner-profile.store';
import { OfflineCourses } from './offline/offline-courses.service';
import { TRAINER_NAV } from './trainer/trainer-portal';

@Component({
  selector: 'assurance-learner-root',
  standalone: true,
  imports: [
    RouterOutlet,
    SfAppShellComponent,
    AssuranceOfflineBannerComponent,
    SfxToggleComponent,
    ReportProblemComponent,
    UserMenuComponent,
    SfIntroSplashComponent,
    SfFirstRunTourComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <sf-intro-splash />
    <sf-first-run-tour
      #tour
      tourId="learner"
      [steps]="tourSteps"
      [userKey]="shellMode() === 'none' ? null : (auth.principal()?.uid ?? null)"
      [enabled]="onHome()"
      [helpHref]="helpHref"
    />
    <sf-app-shell
      [bare]="shellMode() === 'none'"
      [variant]="shellMode() === 'dark' ? 'dark' : 'light'"
      [crumbs]="routeData().crumbs ?? []"
      [navItems]="navItems"
      [userName]="profile.displayName()"
      [avatarSrc]="profile.liveAvatarSrc()"
      profileLink="/profile"
      [streakDays]="profile.streakDays()"
      (search)="onSearch($event)"
    >
      <!-- Report a problem: on every signed-in page, sends the page, course, lesson and
           slide straight to support (libs/tenant report-problem.component.ts). -->
      @if (auth.principal()) {
        <sf-report-problem sfTopbarEnd app="learner" />
      }
      <assurance-sfx-toggle sfTopbarEnd />
      <assurance-user-menu sfTopbarEnd variant="compact" redirectTo="/login" />

      <!-- Offline connectivity banner (non-blocking, polite live region) -->
      <assurance-offline-banner [pendingCount]="pendingCount()" />

      <router-outlet />

      <footer class="learner-footer" [class.learner-footer--dark]="shellMode() === 'dark'">
        <span>© {{ year }} Soteria Forge</span>
        @if (auth.principal()) {
          <span class="learner-footer__help">
            <a [href]="helpHref" target="_blank" rel="noopener">Help center</a>
            <button type="button" (click)="tour.start()">Take the tour</button>
          </span>
        }
        <span>Powered by Trainovation Technologies, LLC</span>
        <span
          >Made with <span role="img" aria-label="love">❤️</span> in Las Vegas by
          Trainovations</span
        >
      </footer>
    </sf-app-shell>
  `,
  styles: [
    `
      .learner-footer {
        display: flex;
        flex-wrap: wrap;
        gap: var(--sf-space-1) var(--sf-space-4);
        justify-content: space-between;
        margin-top: var(--sf-space-10);
        padding-top: var(--sf-space-4);
        border-top: 1px solid var(--sf-line);
        color: var(--sf-ink-2);
        font-size: var(--sf-text-xs);
      }
      .learner-footer__help {
        display: inline-flex;
        gap: var(--sf-space-3);
      }
      .learner-footer__help a,
      .learner-footer__help button {
        display: inline-flex;
        align-items: center;
        min-height: 44px;
        padding: 0;
        border: 0;
        background: none;
        color: inherit;
        font: inherit;
        text-decoration: underline;
        cursor: pointer;
      }
      .learner-footer--dark {
        border-top-color: var(--sf-dark-line);
        color: var(--sf-dark-text);
      }
    `,
  ],
})
export class AppComponent {
  private readonly router = inject(Router);
  protected readonly auth = inject(AuthService);
  protected readonly tourSteps = LEARNER_TOUR;
  /** Public help center on the marketing site (www.<root domain>). */
  protected readonly helpHref = sfHelpCenterUrl(inject(ASSURANCE_ENV).rootDomain);
  protected readonly profile = inject(LearnerProfileStore);
  protected readonly year = new Date().getFullYear();
  /** On trainer.<root> the rail shows live classes only (trainer/trainer-portal.ts). */
  protected readonly navItems = inject(TenantService).isTrainerPortal
    ? TRAINER_NAV
    : FORGE_LEARNER_NAV;

  /** `data` of the deepest active route (crumbs + shell mode). */
  protected readonly routeData: Signal<ForgeRouteData> = toSignal(
    this.router.events.pipe(
      filter((e): e is NavigationEnd => e instanceof NavigationEnd),
      map(() => this.deepestData()),
    ),
    { initialValue: {} as ForgeRouteData },
  );

  /** The first-login tour starts on Home only, once the page has loaded. */
  protected readonly onHome = toSignal(
    this.router.events.pipe(
      filter((e): e is NavigationEnd => e instanceof NavigationEnd),
      map((e) => e.urlAfterRedirects.split(/[?#]/)[0] === '/'),
    ),
    { initialValue: false },
  );

  /** 'none' (auth pages), 'dark' (Engage) or 'light'. */
  protected readonly shellMode = computed(() => this.routeData().sfShell ?? 'light');

  /**
   * Pending offline work for the offline banner: lessons marked complete while the API
   * was unreachable. Quiz submissions are graded online and never queue.
   */
  protected readonly pendingCount: Signal<number>;

  constructor() {
    // Create the outbox eagerly (browser only) so it sends on reconnect and at start-up
    // from any page. On the server there is no offline work -> constant 0.
    this.pendingCount = isPlatformBrowser(inject(PLATFORM_ID))
      ? inject(CompletionOutbox).pendingCount
      : signal(0).asReadonly();

    // Load the learner's member doc (name + streak for the top bar) once signed
    // in; drop it on sign-out so a shared device never shows the last learner.
    // Assigned courses are saved for offline use in the background (browser only).
    const offline = isPlatformBrowser(inject(PLATFORM_ID)) ? inject(OfflineCourses) : null;
    effect(() => {
      if (this.auth.principal()) {
        void this.profile.load();
        void offline?.autoSave();
      } else {
        this.profile.reset();
      }
    });
  }

  protected onSearch(q: string): void {
    void this.router.navigate(['/courses'], { queryParams: { q } });
  }

  private deepestData(): ForgeRouteData {
    let snap: ActivatedRouteSnapshot | null = this.router.routerState.snapshot.root;
    while (snap?.firstChild) snap = snap.firstChild;
    return (snap?.data ?? {}) as ForgeRouteData;
  }
}
