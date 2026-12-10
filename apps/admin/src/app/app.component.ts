import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { AuthService, TenantService } from '@assurance/auth';
import { UserMenuComponent } from '@assurance/auth-ui';
import { SfIntroSplashComponent, SfSectionNavComponent, type SfSectionLink } from '@assurance/ui';

/** Admin console sections, in the order of the dashboard tiles. */
export const ADMIN_SECTIONS: readonly SfSectionLink[] = [
  { label: 'Home', link: '/', exact: true },
  { label: 'Members', link: '/members' },
  { label: 'Courses', link: '/courses' },
  { label: 'Quizzes', link: '/quizzes' },
  { label: 'Games', link: '/games' },
  { label: 'Practical', link: '/practical' },
  { label: 'Training matrix', link: '/training-matrix' },
  { label: 'Cohorts', link: '/cohorts' },
  { label: 'Badges', link: '/badges' },
  { label: 'Arcade', link: '/arcade' },
  { label: 'Knowledge', link: '/knowledge' },
  { label: 'Coach review', link: '/coach-review' },
  { label: 'Analytics', link: '/analytics' },
  { label: 'Client report', link: '/client-report' },
  { label: 'SCORM', link: '/standards' },
  { label: 'Reports', link: '/reports' },
  { label: 'Branding', link: '/branding' },
  { label: 'Audit log', link: '/audit' },
  { label: 'Access review', link: '/access-review' },
];

@Component({
  selector: 'assurance-admin-root',
  standalone: true,
  imports: [RouterOutlet, UserMenuComponent, SfIntroSplashComponent, SfSectionNavComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <sf-intro-splash />
    <a href="#main-content" class="assurance-shell__skip">Skip to main content</a>
    <div class="assurance-shell">
      <header class="assurance-shell__header" role="banner">
        <img
          class="assurance-shell__brand"
          src="assets/forge/logo/forge-lockup-horizontal-on-dark.svg"
          alt="Soteria Forge"
          height="32"
        />
        @if (tenant.tenantId(); as tid) {
          <span class="assurance-shell__tenant">Admin · {{ tid }}</span>
        }
        <span class="assurance-shell__spacer"></span>
        <assurance-user-menu redirectTo="/login" />
      </header>
      @if (auth.principal()) {
        <sf-section-nav [items]="sections" label="Admin sections" />
      }
      <main id="main-content" tabindex="-1">
        <router-outlet />
      </main>
      <footer class="assurance-shell__footer">
        <span>© {{ year }} Soteria Forge</span>
        <span>Powered by Trainovation Technologies, LLC</span>
        <span
          >Made with <span role="img" aria-label="love">❤️</span> in Las Vegas by
          Trainovations</span
        >
      </footer>
    </div>
  `,
  styles: [
    `
      .assurance-shell__header {
        display: flex;
        align-items: center;
        flex-wrap: wrap;
        justify-content: space-between;
        gap: var(--sf-space-2) var(--sf-space-4);
        min-height: var(--sf-topbar-height);
        padding: var(--sf-space-2) max(var(--sf-space-5), env(safe-area-inset-right, 0px))
          var(--sf-space-2) max(var(--sf-space-5), env(safe-area-inset-left, 0px));
        background: var(--sf-charcoal);
        color: var(--sf-surface);
      }
      .assurance-shell__brand {
        display: block;
        height: 32px;
        width: auto;
      }
      .assurance-shell__tenant {
        padding-left: var(--sf-space-4);
        border-left: 1px solid var(--sf-charcoal-3);
        color: var(--sf-dark-text);
        font-size: var(--sf-text-sm);
        font-weight: var(--sf-weight-semibold);
        text-transform: capitalize;
        white-space: nowrap;
      }
      .assurance-shell__spacer {
        flex: 1 1 auto;
      }
      /* Phones and iPhone Duo folded: brand, console name and the Account menu on one line. */
      @media (max-width: 30rem) {
        .assurance-shell__header {
          flex-wrap: nowrap;
          gap: var(--sf-space-3);
          padding-left: max(var(--sf-space-4), env(safe-area-inset-left, 0px));
          padding-right: max(var(--sf-space-3), env(safe-area-inset-right, 0px));
        }
        .assurance-shell__brand {
          height: 26px;
        }
        .assurance-shell__tenant {
          padding-left: var(--sf-space-3);
          min-width: 0;
          overflow: hidden;
          text-overflow: ellipsis;
        }
      }
      .assurance-shell__skip {
        position: absolute;
        left: -999px;
        top: 0;
        background: var(--sf-surface);
        color: var(--sf-ink);
        padding: var(--sf-space-2) var(--sf-space-4);
        z-index: 100;
      }
      .assurance-shell__skip:focus {
        left: 0;
      }
      .assurance-shell__footer {
        display: flex;
        flex-wrap: wrap;
        gap: 0.25rem 1rem;
        justify-content: space-between;
        padding: 1rem 1.25rem;
        margin-top: 2rem;
        border-top: 1px solid var(--sf-line);
        color: var(--sf-muted);
        font-size: 0.8125rem;
      }
    `,
  ],
})
export class AppComponent {
  protected readonly auth = inject(AuthService);
  protected readonly sections = ADMIN_SECTIONS;
  protected readonly tenant = inject(TenantService);
  protected readonly year = new Date().getFullYear();
}
