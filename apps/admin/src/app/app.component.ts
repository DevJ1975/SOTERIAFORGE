import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router, RouterOutlet } from '@angular/router';
import { filter, map } from 'rxjs';
import { ASSURANCE_ENV, AuthService, TenantService } from '@assurance/auth';
import { UserMenuComponent } from '@assurance/auth-ui';
import { SfFirstRunTourComponent, SfIntroSplashComponent, sfHelpCenterUrl } from '@assurance/ui';
import { ADMIN_TOUR } from './first-run-tour';

@Component({
  selector: 'assurance-admin-root',
  standalone: true,
  imports: [RouterOutlet, UserMenuComponent, SfIntroSplashComponent, SfFirstRunTourComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <sf-intro-splash />
    <sf-first-run-tour
      #tour
      tourId="admin"
      [steps]="tourSteps"
      [userKey]="auth.principal()?.uid ?? null"
      [enabled]="onHome()"
      [helpHref]="helpHref"
    />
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
      <main id="main-content" tabindex="-1">
        <router-outlet />
      </main>
      <footer class="assurance-shell__footer">
        <span>© {{ year }} Soteria Forge</span>
        @if (auth.principal()) {
          <span class="assurance-shell__help">
            <a [href]="helpHref" target="_blank" rel="noopener">Help center</a>
            @if (onHome()) {
              <button type="button" (click)="tour.start()">Take the tour</button>
            }
          </span>
        }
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
      /* Phones and folded foldables: brand + tenant on one line, account actions below. */
      @media (max-width: 30rem) {
        .assurance-shell__brand {
          height: 26px;
        }
        .assurance-shell__tenant {
          padding-left: var(--sf-space-3);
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
      .assurance-shell__help {
        display: inline-flex;
        gap: 1rem;
      }
      .assurance-shell__help a,
      .assurance-shell__help button {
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
  protected readonly tenant = inject(TenantService);
  protected readonly auth = inject(AuthService);
  protected readonly tourSteps = ADMIN_TOUR;
  /** Public help center on the marketing site (www.<root domain>). */
  protected readonly helpHref = sfHelpCenterUrl(inject(ASSURANCE_ENV).rootDomain);
  /** The tour (and its replay button) belong to the console home, where its targets are. */
  protected readonly onHome = toSignal(
    inject(Router).events.pipe(
      filter((e): e is NavigationEnd => e instanceof NavigationEnd),
      map((e) => e.urlAfterRedirects.split(/[?#]/)[0] === '/'),
    ),
    { initialValue: false },
  );
  protected readonly year = new Date().getFullYear();
}
