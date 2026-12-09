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
import { PRODUCT } from '../core/site-content';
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
    <section class="band band--dark login-page">
      <div class="site-wrap login-split">
        <div class="login-card">
          <p class="eyebrow">Student login</p>
          <h1 class="section-title section-title--sm">Sign in to your training</h1>
          <p class="login-card__lede">
            Your company has its own Soteria Forge site. Enter its address or your 6-digit Tenant ID
            and we'll take you to the sign-in page.
          </p>
          <form (submit)="$event.preventDefault(); go()">
            <label for="company">Company Forge address or Tenant ID</label>
            <div class="login-card__field">
              <input
                id="company"
                [value]="value()"
                (input)="value.set($any($event.target).value)"
                autocomplete="organization"
                autocapitalize="off"
                spellcheck="false"
                placeholder="acme  or  482917"
                required
              />
              <span class="login-card__suffix" aria-hidden="true">.{{ env.rootDomain }}</span>
            </div>
            @if (error()) {
              <p class="login-card__error" role="alert">{{ error() }}</p>
            }
            <button
              class="site-btn site-btn--ember site-btn--lg site-btn--block"
              type="submit"
              [disabled]="busy()"
            >
              {{ busy() ? 'Finding your company…' : 'Continue to sign in' }}
            </button>
          </form>
          <ul class="login-card__help">
            <li>
              <strong>On a shared iPad or phone at work?</strong> Open the Soteria Forge app, enter
              the Tenant ID, then your username and PIN.
            </li>
            <li>
              <strong>Don't know your company's address?</strong> Ask your supervisor or training
              admin. It's on your welcome email too.
            </li>
            <li>
              <strong>Not a learner?</strong>&ngsp;<a routerLink="/demo">Book a demo</a> to get your
              team started.
            </li>
          </ul>
        </div>
        <figure class="login-shot" aria-hidden="true">
          <img [src]="product + '/pin-signin.webp'" alt="" loading="lazy" />
        </figure>
      </div>
    </section>
  `,
})
export class StudentLoginComponent {
  protected readonly env = inject(STOREFRONT_ENV);
  protected readonly product = PRODUCT;
  private readonly http = inject(HttpClient);
  private readonly browser = isPlatformBrowser(inject(PLATFORM_ID));

  protected readonly value = signal('');
  protected readonly error = signal('');
  protected readonly busy = signal(false);

  constructor() {
    inject(SeoService).setSeo({
      title: 'Student login — Soteria Forge',
      description: 'Learners: find your company’s Soteria Forge site and sign in to your training.',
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
