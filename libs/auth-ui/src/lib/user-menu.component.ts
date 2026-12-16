import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  inject,
  input,
  signal,
} from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { ButtonModule } from 'primeng/button';
import { TranslocoModule } from '@jsverse/transloco';
import { AuthService } from '@assurance/auth';

/** Role codes the server can put in a token; each has a label in auth.roles. */
const KNOWN_ROLES = new Set([
  'superadmin',
  'tenant_admin',
  'instructor',
  'learner',
  'b2c_customer',
]);

/**
 * Header sign-out control. Shows the signed-in principal (email + role) and a
 * Sign out button that calls `AuthService.signOutUser()` (which also purges
 * shared-device offline data) and navigates to `redirectTo` (default `/login`).
 * Renders nothing when no principal is resolved.
 */
@Component({
  selector: 'assurance-user-menu',
  standalone: true,
  imports: [ButtonModule, RouterLink, TranslocoModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    '(document:click)': 'closeMenuOutside($event)',
    '(document:keydown.escape)': 'closeMenu()',
  },
  template: `
    @if (auth.principal(); as p) {
      @if (variant() === 'compact') {
        <span class="user-menu__inline">
          <a class="sf-btn sf-btn--ghost sf-btn--sm" routerLink="/security">
            {{ 'auth.security' | transloco }}
          </a>
          <button
            type="button"
            class="sf-btn sf-btn--ghost sf-btn--sm"
            [attr.aria-busy]="busy() ? 'true' : null"
            [disabled]="busy()"
            (click)="signOut()"
          >
            {{ 'auth.signOut' | transloco }}
          </button>
        </span>
      } @else {
        <div class="user-menu user-menu__inline">
          <span class="user-menu__id">
            <span class="user-menu__email">{{ p.email }}</span>
            <span class="user-menu__role">{{ roleLabelKey(p.claims.role) | transloco }}</span>
          </span>
          <a class="user-menu__link" routerLink="/security">{{ 'auth.security' | transloco }}</a>
          <p-button
            [label]="'auth.signOut' | transloco"
            severity="secondary"
            size="small"
            [loading]="busy()"
            (onClick)="signOut()"
          />
        </div>
      }
      <!-- Narrow screens (phones, iPhone Duo folded): one Account button instead of two links,
           so the page title keeps its room in the top bar. -->
      <details
        #more
        class="user-menu__more"
        [class.user-menu__more--compact]="variant() === 'compact'"
      >
        <summary class="user-menu__more-btn" aria-label="Account menu">
          <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" focusable="false">
            <circle cx="12" cy="8" r="4" fill="none" stroke="currentColor" stroke-width="2" />
            <path
              d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
            />
          </svg>
        </summary>
        <div class="user-menu__pop">
          <p class="user-menu__pop-id">
            <span class="user-menu__email">{{ p.email }}</span>
            <span class="user-menu__role">{{ roleLabelKey(p.claims.role) | transloco }}</span>
          </p>
          <a class="user-menu__pop-item" routerLink="/security" (click)="more.open = false">{{
            'auth.security' | transloco
          }}</a>
          <button
            type="button"
            class="user-menu__pop-item"
            [attr.aria-busy]="busy() ? 'true' : null"
            [disabled]="busy()"
            (click)="more.open = false; signOut()"
          >
            {{ 'auth.signOut' | transloco }}
          </button>
        </div>
      </details>
    }
  `,
  styles: [
    `
      .user-menu {
        display: inline-flex;
        align-items: center;
        gap: 0.75rem;
        min-width: 0;
        white-space: nowrap;
      }
      .user-menu__link {
        font-size: 0.875rem;
        color: inherit;
      }
      .user-menu__id {
        display: flex;
        flex-direction: column;
        min-width: 0;
        max-width: 16rem;
        line-height: 1.1;
        text-align: right;
      }
      .user-menu__email {
        font-size: 0.8125rem;
        overflow: hidden;
        text-overflow: ellipsis;
      }
      :host {
        display: inline-flex;
        align-items: center;
        position: relative;
        min-width: 0;
      }
      .user-menu__inline {
        display: inline-flex;
        align-items: center;
        gap: 0.25rem;
      }
      .user-menu.user-menu__inline {
        gap: 0.75rem;
      }
      /* Tablets and iPhone Duo unfolded: drop the email + role to keep one line. */
      @media (max-width: 48rem) {
        .user-menu__id {
          display: none;
        }
      }
      /* Touch screens: 44 px tap targets (Apple HIG). */
      @media (pointer: coarse) {
        .user-menu__link {
          display: inline-flex;
          align-items: center;
          min-height: 44px;
          padding: 0 0.25rem;
        }
        .user-menu__inline .sf-btn--sm,
        :host ::ng-deep .user-menu .p-button {
          min-height: 44px;
        }
      }
      .user-menu__more {
        display: none;
        position: relative;
      }
      .user-menu__more-btn {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 44px;
        height: 44px;
        border-radius: 999px;
        cursor: pointer;
        list-style: none;
        color: inherit;
      }
      .user-menu__more-btn::-webkit-details-marker {
        display: none;
      }
      .user-menu__more[open] .user-menu__more-btn,
      .user-menu__more-btn:hover {
        background: color-mix(in srgb, currentColor 12%, transparent);
      }
      .user-menu__pop {
        position: absolute;
        right: 0;
        top: calc(100% + 6px);
        z-index: 60;
        display: flex;
        flex-direction: column;
        min-width: 14rem;
        max-width: calc(100vw - 2rem);
        padding: 0.375rem;
        border: 1px solid var(--sf-line, #e6e1d8);
        border-radius: 0.75rem;
        background: var(--sf-surface, #fff);
        color: var(--sf-ink, #1b1e23);
        box-shadow: 0 12px 32px rgba(14, 17, 23, 0.18);
      }
      .user-menu__pop-id {
        display: flex;
        flex-direction: column;
        margin: 0;
        padding: 0.5rem 0.75rem 0.625rem;
        border-bottom: 1px solid var(--sf-line, #e6e1d8);
        line-height: 1.3;
        white-space: normal;
        overflow-wrap: anywhere;
      }
      .user-menu__pop-item {
        display: flex;
        align-items: center;
        min-height: 44px;
        padding: 0 0.75rem;
        border: 0;
        border-radius: 0.5rem;
        background: none;
        color: inherit;
        font: inherit;
        font-weight: 600;
        text-align: left;
        text-decoration: none;
        cursor: pointer;
      }
      .user-menu__pop-item:hover,
      .user-menu__pop-item:focus-visible {
        background: var(--sf-cream, #f6f2ea);
      }
      /* Learner top bar (compact): the menu takes over at phone width. */
      @media (max-width: 48rem) {
        .user-menu__inline:not(.user-menu) {
          display: none;
        }
        .user-menu__more--compact {
          display: block;
        }
      }
      /* Admin and platform headers (full): at folded-phone width. */
      @media (max-width: 30rem) {
        .user-menu.user-menu__inline {
          display: none;
        }
        .user-menu__more:not(.user-menu__more--compact) {
          display: block;
        }
      }
      .user-menu__role {
        font-size: 0.75rem;
        opacity: 0.8;
      }
    `,
  ],
})
export class UserMenuComponent {
  protected readonly auth = inject(AuthService);
  private readonly router = inject(Router);

  /** Where to navigate after signing out. */
  readonly redirectTo = input<string>('/login');

  /**
   * `full` (default): email + role + PrimeNG button. `compact`: a single
   * Soteria Forge ghost "Sign out" button for the Forge top bar, where the
   * shell already shows the learner's name and avatar.
   */
  readonly variant = input<'full' | 'compact'>('full');

  protected readonly busy = signal(false);

  /**
   * The role comes from the token as a code ("tenant_admin"), which used to be shown
   * as-is and read "Tenant_admin". Each app's i18n file has a plain label for every
   * role under auth.roles; an unknown code falls back to the generic member label so
   * a new role on the server never shows up as a raw key.
   */
  protected roleLabelKey(role: string | undefined): string {
    return role && KNOWN_ROLES.has(role) ? `auth.roles.${role}` : 'auth.roles.learner';
  }
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);

  /** Close the narrow-screen Account menu on a tap anywhere else. */
  protected closeMenuOutside(event: Event): void {
    if (!this.host.nativeElement.contains(event.target as Node)) this.closeMenu();
  }

  protected closeMenu(): void {
    const menu = this.host.nativeElement.querySelector('details');
    if (menu?.open) menu.open = false;
  }

  protected async signOut(): Promise<void> {
    this.busy.set(true);
    try {
      await this.auth.signOutUser();
    } finally {
      this.busy.set(false);
      await this.router.navigateByUrl(this.redirectTo());
    }
  }
}
