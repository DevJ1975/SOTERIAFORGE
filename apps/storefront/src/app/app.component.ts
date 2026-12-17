import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  NgZone,
  PLATFORM_ID,
  afterNextRender,
  inject,
  signal,
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import { NavigationEnd, Router, RouterLink, RouterOutlet } from '@angular/router';
import { filter } from 'rxjs';
import { SfIntroSplashComponent } from '@assurance/ui';
import { OtisWidgetComponent } from './components/otis-widget.component';

@Component({
  selector: 'assurance-storefront-root',
  standalone: true,
  imports: [RouterOutlet, RouterLink, OtisWidgetComponent, SfIntroSplashComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <!-- First visit only: returning visitors and crawlers never see it. -->
    <sf-intro-splash frequency="once" />
    <a href="#main-content" class="skip-link">Skip to main content</a>
    <header
      class="store-header"
      role="banner"
      [class.is-solid]="solid() || menuOpen()"
      [class.is-open]="menuOpen()"
    >
      <div class="store-header__inner">
        <a routerLink="/" class="store-header__brand" (click)="closeMenu()"
          ><img
            src="assets/forge/logo/forge-lockup-horizontal-on-dark.svg"
            alt="Soteria Forge"
            height="32"
        /></a>
        <nav id="store-nav" class="store-header__nav" aria-label="Primary">
          <a routerLink="/" fragment="library" (click)="closeMenu()">Courses</a>
          <a routerLink="/" fragment="immersive" (click)="closeMenu()">Immersive</a>
          <a routerLink="/" fragment="immersive-live" (click)="closeMenu()">Live classes</a>
          <a routerLink="/" fragment="prove-it" (click)="closeMenu()">Compliance</a>
          <a routerLink="/" fragment="services" (click)="closeMenu()">Services</a>
          <a
            routerLink="/"
            fragment="coming-next"
            class="store-header__menu-only"
            (click)="closeMenu()"
            >What's next</a
          >
          <a routerLink="/" fragment="tour" class="store-header__menu-only" (click)="closeMenu()"
            >Tour</a
          >
          <a routerLink="/catalog" (click)="closeMenu()">Catalog</a>
          <a routerLink="/contact" class="store-header__menu-only" (click)="closeMenu()"
            >Talk to us</a
          >
        </nav>
        <div class="store-header__actions">
          <a
            routerLink="/login"
            class="site-btn site-btn--outline-light site-btn--sm store-header__student"
            (click)="closeMenu()"
          >
            <span aria-hidden="true" class="store-header__person"></span>Student login
          </a>
          <a
            routerLink="/demo"
            class="site-btn site-btn--ember site-btn--sm store-header__demo"
            (click)="closeMenu()"
            >Book a demo</a
          >
          <button
            type="button"
            class="store-header__toggle"
            [attr.aria-expanded]="menuOpen()"
            aria-controls="store-nav"
            aria-label="Toggle navigation menu"
            (click)="toggleMenu()"
          >
            <span aria-hidden="true">{{ menuOpen() ? '✕' : '☰' }}</span>
          </button>
        </div>
      </div>
    </header>
    <main id="main-content" tabindex="-1">
      <router-outlet />
    </main>
    <footer class="store-footer">
      <div class="site-wrap store-footer__grid">
        <div class="store-footer__brand">
          <img
            src="assets/forge/logo/forge-lockup-horizontal-on-dark.svg"
            alt="Soteria Forge"
            height="30"
          />
          <p>Safety training your crew will actually finish.</p>
          <a routerLink="/demo" class="site-btn site-btn--ember site-btn--sm">Book a demo</a>
        </div>
        <nav aria-label="Product" class="store-footer__col">
          <h2>Product</h2>
          <a routerLink="/" fragment="library">Course library</a>
          <a routerLink="/" fragment="manufacturing">Forge Manufacturing</a>
          <a routerLink="/" fragment="hazcom">Hazard Communication</a>
          <a routerLink="/" fragment="learn-by-seeing">Built for every reader</a>
          <a routerLink="/" fragment="immersive">Forklift simulator</a>
          <a routerLink="/" fragment="fire-trainer">Fire extinguisher trainer</a>
          <a routerLink="/" fragment="immersive-live">Forge Immersive</a>
          <a routerLink="/" fragment="prove-it">Training matrix and reports</a>
          <a routerLink="/" fragment="rewards">Arcade and badges</a>
          <a routerLink="/" fragment="mobile">iPhone and iPad app</a>
          <a routerLink="/" fragment="security">Security</a>
          <a routerLink="/" fragment="coming-next">Coming next</a>
        </nav>
        <nav aria-label="Get started" class="store-footer__col">
          <h2>Get started</h2>
          <a routerLink="/demo">Book a demo</a>
          <a routerLink="/" fragment="tour">Watch the tour</a>
          <a routerLink="/catalog">Course catalog</a>
          <a routerLink="/contact">Talk to us</a>
          <a routerLink="/support">Help and FAQ</a>
          <a routerLink="/login">Student login</a>
        </nav>
      </div>
      <div class="site-wrap store-footer__base">
        <span>© {{ year }} Soteria Forge</span>
        <span>Powered by Trainovation Technologies, LLC</span>
        <span
          >Made with <span role="img" aria-label="love">❤️</span> in Las Vegas by
          Trainovations</span
        >
        <a routerLink="/privacy">Privacy</a>
        <a routerLink="/terms">Terms</a>
      </div>
      <p class="site-wrap store-footer__note">
        Photography on this site is AI-generated for Soteria Forge. Product screens are real.
      </p>
    </footer>
    <sf-otis-widget />
  `,
})
export class AppComponent {
  protected readonly year = new Date().getFullYear();

  /** Mobile nav menu visibility (only meaningful at narrow viewports). */
  protected readonly menuOpen = signal(false);
  /** Header turns solid once the page scrolls (or off the home page). */
  protected readonly solid = signal(false);

  constructor() {
    if (!isPlatformBrowser(inject(PLATFORM_ID))) return;
    const zone = inject(NgZone);
    const router = inject(Router);
    const destroy = inject(DestroyRef);
    let home = true;
    const check = () => {
      const s = !home || globalThis.scrollY > 24;
      if (s !== this.solid()) zone.run(() => this.solid.set(s));
    };
    const sub = router.events
      .pipe(filter((e): e is NavigationEnd => e instanceof NavigationEnd))
      .subscribe((e) => {
        home = e.urlAfterRedirects.split(/[?#]/)[0] === '/';
        check();
      });
    afterNextRender(() => {
      zone.runOutsideAngular(() => globalThis.addEventListener('scroll', check, { passive: true }));
      check();
    });
    destroy.onDestroy(() => {
      sub.unsubscribe();
      globalThis.removeEventListener('scroll', check);
    });
  }

  protected toggleMenu(): void {
    this.menuOpen.update((v) => !v);
  }

  protected closeMenu(): void {
    this.menuOpen.set(false);
  }
}
