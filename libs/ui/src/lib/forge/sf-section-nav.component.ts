import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  afterNextRender,
  inject,
  input,
} from '@angular/core';
import { NavigationEnd, Router, RouterLink, RouterLinkActive } from '@angular/router';
import { filter } from 'rxjs';

/** One destination in an `<sf-section-nav>` strip. */
export interface SfSectionLink {
  label: string;
  link: string;
  /** Match the URL exactly (use for the home link). */
  exact?: boolean;
}

/**
 * Section menu for the admin and platform consoles: one row of links under the header.
 * On a wide screen every section shows; on a phone (iPhone Duo folded) the row scrolls
 * sideways with a finger and the current section is scrolled into view after each
 * navigation. Every link is a 44 px tap target.
 */
@Component({
  selector: 'sf-section-nav',
  standalone: true,
  imports: [RouterLink, RouterLinkActive],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <nav class="sf-section-nav" [attr.aria-label]="label()">
      <ul class="sf-section-nav__list" role="list">
        @for (item of items(); track item.link) {
          <li>
            <a
              class="sf-section-nav__link"
              [routerLink]="item.link"
              routerLinkActive="sf-section-nav__link--active"
              #rla="routerLinkActive"
              [routerLinkActiveOptions]="{ exact: item.exact ?? false }"
              [attr.aria-current]="rla.isActive ? 'page' : null"
              >{{ item.label }}</a
            >
          </li>
        }
      </ul>
    </nav>
  `,
  styles: [
    `
      :host {
        display: block;
        position: sticky;
        top: 0;
        z-index: 30;
        background: var(--sf-surface, #fff);
        border-bottom: 1px solid var(--sf-line, #e6e1d8);
      }
      .sf-section-nav__list {
        display: flex;
        gap: 0.25rem;
        margin: 0;
        padding: 0.25rem max(var(--sf-space-4, 1rem), env(safe-area-inset-right, 0px)) 0.25rem
          max(var(--sf-space-4, 1rem), env(safe-area-inset-left, 0px));
        list-style: none;
        overflow-x: auto;
        overscroll-behavior-x: contain;
        scroll-snap-type: x proximity;
        scroll-padding-inline: 2rem;
        scrollbar-width: none;
        -webkit-overflow-scrolling: touch;
      }
      .sf-section-nav__list::-webkit-scrollbar {
        display: none;
      }
      .sf-section-nav__list li {
        flex: none;
        scroll-snap-align: start;
      }
      .sf-section-nav__link {
        display: inline-flex;
        align-items: center;
        min-height: 44px;
        padding: 0 0.75rem;
        border-radius: var(--sf-radius-md, 0.5rem);
        color: var(--sf-ink-2, #3a3f47);
        font-size: 0.9375rem;
        font-weight: 600;
        text-decoration: none;
        white-space: nowrap;
      }
      .sf-section-nav__link:hover {
        background: var(--sf-cream, #f6f2ea);
      }
      .sf-section-nav__link:focus-visible {
        outline: var(--sf-focus-ring, 3px solid #dc481b73);
        outline-offset: -3px;
      }
      .sf-section-nav__link--active {
        color: var(--sf-ink, #1b1e23);
        box-shadow: inset 0 -3px 0 var(--sf-ember, #dc481b);
        border-radius: 0;
      }
      /* Wide screens: wrap instead of scrolling so nothing is hidden off the edge. */
      @media (min-width: 64.0625rem) {
        .sf-section-nav__list {
          flex-wrap: wrap;
          overflow-x: visible;
        }
      }
    `,
  ],
})
export class SfSectionNavComponent {
  readonly items = input.required<readonly SfSectionLink[]>();
  /** Accessible name of the navigation landmark. */
  readonly label = input('Sections');

  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);

  constructor() {
    const router = inject(Router);
    const sub = router.events
      .pipe(filter((e) => e instanceof NavigationEnd))
      .subscribe(() => setTimeout(() => this.revealCurrent()));
    inject(DestroyRef).onDestroy(() => sub.unsubscribe());
    afterNextRender(() => this.revealCurrent());
  }

  /** Scroll the strip (only the strip, never the page) so the current section is visible. */
  private revealCurrent(): void {
    const list = this.host.nativeElement.querySelector<HTMLElement>('.sf-section-nav__list');
    const active = list?.querySelector<HTMLElement>('[aria-current="page"]');
    if (!list || !active || list.scrollWidth <= list.clientWidth) return;
    const left = active.offsetLeft - (list.clientWidth - active.offsetWidth) / 2;
    list.scrollTo({ left: Math.max(0, left), behavior: 'auto' });
  }
}
