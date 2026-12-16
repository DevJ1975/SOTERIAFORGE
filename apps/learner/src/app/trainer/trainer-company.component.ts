import { HttpClient, HttpHeaders } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { ASSURANCE_ENV, TenantService } from '@assurance/auth';
import { SfIconComponent } from '@assurance/ui';
import { TranslocoModule, TranslocoService } from '@jsverse/transloco';
import { firstValueFrom } from 'rxjs';

/** What the two public tenant endpoints answer: enough to show "is this you?". */
interface CompanyCard {
  id: string;
  name: string;
  branding?: { logoUrl?: string } & Record<string, unknown>;
}

/**
 * "Which company do you train for?" — the first page on trainer.<root>.
 *
 * The portal address is shared by every company, so the trainer names theirs once:
 * the 6-digit Tenant ID their admin sees on the admin dashboard, or the company's
 * Forge address (granite or granite.soteriaforge.online). We look it up, show the
 * company's logo and name so they can see it's the right one, and remember the pick
 * on this device. Then the normal company sign-in page takes over.
 *
 * Nothing here signs anyone in, and the lookups are the same public ones the sign-in
 * page and the storefront's Student login already use.
 */
@Component({
  selector: 'assurance-trainer-company',
  standalone: true,
  imports: [FormsModule, TranslocoModule, SfIconComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <main class="pick" *transloco="let t; read: 'trainer'">
      <div class="langs" role="group" [attr.aria-label]="t('language')">
        <button type="button" [attr.aria-pressed]="lang() === 'en'" (click)="setLang('en')">
          English
        </button>
        <button type="button" [attr.aria-pressed]="lang() === 'es'" (click)="setLang('es')">
          Español
        </button>
      </div>

      <div class="hero" aria-hidden="true"><sf-icon name="engage" size="lg" /></div>
      <h1>{{ t('portalTitle') }}</h1>
      <p class="lede">{{ t('portalLede') }}</p>

      @if (found(); as company) {
        <section class="card" aria-live="polite">
          @if (company.branding?.logoUrl; as logo) {
            <img [src]="logo" [alt]="t('logoAlt', { name: company.name })" class="logo" />
          } @else {
            <div class="logo logo--blank" aria-hidden="true"><sf-icon name="users-crew" /></div>
          }
          <h2>{{ company.name }}</h2>
          <p>{{ t('isThisYou') }}</p>
          <div class="actions">
            <button type="button" class="primary" (click)="confirm(company)">
              <sf-icon name="check" /> {{ t('yesContinue') }}
            </button>
            <button type="button" (click)="found.set(null)">{{ t('noTryAgain') }}</button>
          </div>
        </section>
      } @else {
        <form (ngSubmit)="lookUp()" class="card">
          <label for="company">{{ t('companyLabel') }}</label>
          <p class="hint" id="company-hint">{{ t('companyHint') }}</p>
          <input
            id="company"
            name="company"
            autocomplete="organization"
            autocapitalize="none"
            spellcheck="false"
            aria-describedby="company-hint"
            [ngModel]="value()"
            (ngModelChange)="value.set($event)"
            [disabled]="busy()"
          />
          @if (error()) {
            <p role="alert" class="error">{{ t(error()) }}</p>
          }
          <button type="submit" class="primary" [disabled]="busy() || !value().trim()">
            <sf-icon name="search" /> {{ busy() ? t('looking') : t('findCompany') }}
          </button>
        </form>
      }

      <p class="learners"><sf-icon name="courses" /> {{ t('learnersGoElsewhere') }}</p>
    </main>
  `,
  styles: [
    `
      .pick {
        max-width: 30rem;
        margin: 0 auto;
        padding: 2rem 1rem 3rem;
        text-align: center;
      }
      .langs {
        display: flex;
        justify-content: flex-end;
        gap: 0.5rem;
      }
      .langs button[aria-pressed='true'] {
        font-weight: 700;
        text-decoration: underline;
      }
      /* sf-icon draws at a fixed size; scale the hero up so the page leads with it. */
      .hero {
        display: flex;
        justify-content: center;
        padding: 1.75rem 0 1rem;
      }
      .hero sf-icon {
        display: inline-block;
        transform: scale(2.5);
      }
      .lede {
        color: var(--sf-ink-2, #444);
      }
      .card {
        display: grid;
        gap: 0.75rem;
        margin-top: 1.5rem;
        padding: 1.25rem;
        border: 1px solid var(--sf-line, #ddd);
        border-radius: 12px;
        text-align: left;
      }
      .card h2,
      .card p {
        margin: 0;
        text-align: center;
      }
      .logo {
        justify-self: center;
        max-width: 10rem;
        max-height: 5rem;
        object-fit: contain;
      }
      .logo--blank sf-icon {
        width: 3.5rem;
        height: 3.5rem;
      }
      input {
        min-height: 48px;
        font-size: 1.125rem;
      }
      button {
        min-height: 48px;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        gap: 0.5rem;
      }
      .primary {
        font-weight: 700;
      }
      .actions {
        display: grid;
        gap: 0.5rem;
      }
      .hint {
        font-size: 0.9rem;
        text-align: left !important;
      }
      .error {
        color: var(--sf-danger, #b00020);
        text-align: left !important;
      }
      .learners {
        margin-top: 2rem;
        font-size: 0.9rem;
        display: inline-flex;
        gap: 0.5rem;
        align-items: center;
      }
    `,
  ],
})
export class TrainerCompanyComponent {
  private readonly http = inject(HttpClient);
  private readonly env = inject(ASSURANCE_ENV);
  private readonly tenant = inject(TenantService);
  private readonly router = inject(Router);
  private readonly i18n = inject(TranslocoService);

  protected readonly value = signal('');
  protected readonly busy = signal(false);
  /** A translation key under `trainer.` (kept as a key so it re-renders on a language switch). */
  protected readonly error = signal('');
  protected readonly found = signal<CompanyCard | null>(null);
  protected readonly lang = signal(this.i18n.getActiveLang());

  protected setLang(lang: 'en' | 'es'): void {
    this.i18n.setActiveLang(lang);
    this.lang.set(lang);
  }

  protected async lookUp(): Promise<void> {
    this.error.set('');
    const raw = this.value().trim();
    const digits = raw.replace(/[\s-]/g, '');
    const base = this.env.apiBaseUrl.replace(/\/+$/, '');
    this.busy.set(true);
    try {
      let card: CompanyCard;
      if (/^\d{6}$/.test(digits)) {
        card = await firstValueFrom(
          this.http.get<CompanyCard>(`${base}/api/tenant/lookup`, { params: { number: digits } }),
        );
      } else {
        const slug = companySlug(raw, this.env.rootDomain);
        if (!slug) {
          this.error.set('notAnAddress');
          return;
        }
        card = await firstValueFrom(
          this.http.get<CompanyCard>(`${base}/api/tenant/branding`, {
            headers: new HttpHeaders({ 'X-Forge-Tenant': slug }),
          }),
        );
      }
      this.found.set(card);
    } catch {
      // One message for "unknown" and "not active", like the API itself.
      this.error.set('notFound');
    } finally {
      this.busy.set(false);
    }
  }

  protected async confirm(company: CompanyCard): Promise<void> {
    this.tenant.chooseCompany(company.id);
    await this.router.navigate(['/login'], { queryParams: { returnUrl: '/engage' } });
  }
}

/**
 * "granite", "Granite.soteriaforge.online" or "https://granite.soteriaforge.online/x"
 * -> "granite". Null when it can't be a Forge company address.
 */
export function companySlug(raw: string, rootDomain: string): string | null {
  let value = raw.trim().toLowerCase();
  value = value
    .replace(/^https?:\/\//, '')
    .split('/')[0]
    .split(':')[0];
  const suffix = `.${rootDomain.toLowerCase()}`;
  if (value.endsWith(suffix)) value = value.slice(0, -suffix.length);
  if (value === 'trainer') return null; // the portal itself, not a company
  return /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(value) ? value : null;
}
