import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  PLATFORM_ID,
  afterNextRender,
  inject,
  signal,
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import { RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { STOREFRONT_ENV } from '../../environments/storefront-environment';
import { SITE } from '../core/site-content';
import { SeoService } from '../core/seo.service';

const LAST_KEY = 'sf-last-company';

/** "acme", "acme.soteriaforge.online" or "https://acme.soteriaforge.online/x" -> "acme". */
export function companySlug(raw: string, rootDomain: string): string | null {
  let value = raw.trim().toLowerCase();
  value = value
    .replace(/^https?:\/\//, '')
    .split('/')[0]
    .split(':')[0];
  const suffix = `.${rootDomain.toLowerCase()}`;
  if (value.endsWith(suffix)) value = value.slice(0, -suffix.length);
  return /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(value) ? value : null;
}

/**
 * Student login: learners sign in on their company's own Forge site
 * (`<company>.<root>`). They type the company's Forge address or its 6-digit Tenant ID
 * (looked up with the public `/api/tenant/lookup`), and we send them to its sign-in page.
 */
@Component({
  selector: 'sf-student-login',
  standalone: true,
  imports: [RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="login-page" aria-labelledby="login-title">
      <div class="login-page__bg" aria-hidden="true">
        <img [src]="site + '/forklift-operator.webp'" alt="" />
      </div>
      <div class="login-panel">
        <img class="login-panel__mark" src="assets/forge/logo/forge-shield.svg" alt="" />
        <h1 id="login-title" class="login-panel__title">Student login</h1>
        <p class="login-panel__lede">
          Enter your company's Forge address or 6&#8209;digit Tenant ID.
        </p>
        <form (submit)="$event.preventDefault(); go()" novalidate>
          <label class="sr-only" for="company">Company Forge address or Tenant ID</label>
          <div class="login-panel__field" [class.is-invalid]="!!error()">
            <input
              id="company"
              [value]="value()"
              (input)="value.set($any($event.target).value); error.set('')"
              autocomplete="organization"
              autocapitalize="off"
              spellcheck="false"
              placeholder="acme or 482917"
              [attr.aria-describedby]="error() ? 'company-error' : null"
              required
            />
            <span class="login-panel__suffix" aria-hidden="true">.{{ env.rootDomain }}</span>
          </div>
          @if (error()) {
            <p id="company-error" class="login-panel__error" role="alert">{{ error() }}</p>
          }
          <button
            class="site-btn site-btn--ember site-btn--lg site-btn--block"
            type="submit"
            [disabled]="busy()"
          >
            {{ busy() ? 'Finding your company…' : 'Continue' }}
          </button>
        </form>
        <p class="login-panel__hint">
          You'll sign in on your company's own Forge site with your email, or your username and PIN.
        </p>
        <div class="login-panel__more">
          <a routerLink="/support" fragment="faq">Can't find your company?</a>
          <a routerLink="/support">Get help</a>
        </div>
      </div>
      <p class="login-page__foot">Not a learner yet? <a routerLink="/demo">Book a demo</a></p>
    </section>
  `,
})
export class StudentLoginComponent {
  protected readonly env = inject(STOREFRONT_ENV);
  protected readonly site = SITE;
  private readonly http = inject(HttpClient);
  private readonly browser = isPlatformBrowser(inject(PLATFORM_ID));

  protected readonly value = signal('');
  protected readonly error = signal('');
  protected readonly busy = signal(false);

  constructor() {
    inject(SeoService).setSeo({
      title: 'Student login — Soteria Forge',
      description:
        'Student login for Soteria Forge. Enter your company’s Forge address or 6-digit Tenant ID to sign in to your safety training, courses and certificates.',
      path: '/login',
      type: 'website',
    });
    afterNextRender(() => {
      try {
        const last = globalThis.localStorage?.getItem(LAST_KEY);
        if (last) this.value.set(last);
      } catch {
        /* ignore */
      }
    });
  }

  protected async go(): Promise<void> {
    this.error.set('');
    const raw = this.value().trim();
    if (!raw) {
      this.error.set('Enter your company’s Forge address or Tenant ID.');
      return;
    }
    let slug: string | null;
    if (/^\d[\d\s-]{4,}\d$/.test(raw)) {
      this.busy.set(true);
      try {
        const res = await firstValueFrom(
          this.http.get<{ id?: string }>(`${this.env.apiBaseUrl}/api/tenant/lookup`, {
            params: { number: raw.replace(/\D/g, '') },
          }),
        );
        slug = res.id ?? null;
      } catch {
        slug = null;
        this.error.set('We couldn’t find a company with that Tenant ID. Check it and try again.');
      } finally {
        this.busy.set(false);
      }
      if (!slug) return;
    } else {
      slug = companySlug(raw, this.env.rootDomain);
      if (!slug) {
        this.error.set(
          'That doesn’t look like a Forge address. Try just the first part, like “acme”.',
        );
        return;
      }
    }
    try {
      globalThis.localStorage?.setItem(LAST_KEY, raw);
    } catch {
      /* ignore */
    }
    if (this.browser) globalThis.location.assign(`https://${slug}.${this.env.rootDomain}/login`);
  }
}
