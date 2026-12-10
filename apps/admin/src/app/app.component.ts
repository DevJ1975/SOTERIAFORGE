import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { TenantService } from '@assurance/auth';
import { LegalLinksComponent, UserMenuComponent } from '@assurance/auth-ui';
import { SfIntroSplashComponent } from '@assurance/ui';

@Component({
  selector: 'assurance-admin-root',
  standalone: true,
  imports: [RouterOutlet, UserMenuComponent, LegalLinksComponent, SfIntroSplashComponent],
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
        <sf-legal-links />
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
  protected readonly year = new Date().getFullYear();
}
