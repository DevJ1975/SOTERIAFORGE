import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { DatePipe, isPlatformBrowser } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  PLATFORM_ID,
  effect,
  inject,
  input,
  signal,
  untracked,
} from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { STOREFRONT_ENV } from '../../environments/storefront-environment';
import { SeoService } from '../core/seo.service';

/** What `/api/public/certificates/<code>` answers. */
export interface CertificateCheck {
  status: 'current' | 'expired' | 'revoked' | 'renewed';
  code: string;
  recipient: string;
  course: string;
  issuer: string;
  completedOn: string;
  expiresOn: string | null;
  renewedUntil: string | null;
}

/** "abcd efgh-jkmn" -> "ABCD-EFGH-JKMN"; null unless it has the 12 characters of a code. */
export function cleanCode(raw: string): string | null {
  const plain = raw
    .toUpperCase()
    .replace(/[^0-9A-Z]/g, '')
    .replace(/O/g, '0')
    .replace(/[IL]/g, '1');
  return plain.length === 12
    ? [plain.slice(0, 4), plain.slice(4, 8), plain.slice(8)].join('-')
    : null;
}

const HEADLINE: Record<CertificateCheck['status'], string> = {
  current: 'Valid certificate',
  expired: 'Certificate expired',
  revoked: 'Certificate withdrawn',
  renewed: 'Replaced by a newer certificate',
};

/**
 * Public certificate check. A certificate's QR code opens `/verify/<code>`; a supervisor
 * or inspector sees whether it is real and current. Anyone can also type a code here.
 * The check runs in the browser only (no-store answers, never pre-rendered).
 */
@Component({
  selector: 'sf-verify',
  standalone: true,
  imports: [DatePipe, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="band band--dark login-page verify-page">
      <div class="site-wrap verify-wrap">
        <div class="login-card verify-card">
          <p class="eyebrow">Certificate check</p>
          @if (result(); as r) {
            <div class="verify-result verify-result--{{ r.status }}" role="status">
              <span class="verify-result__badge" aria-hidden="true">{{
                r.status === 'current' ? '✓' : '!'
              }}</span>
              <h1 class="verify-result__title">{{ headline[r.status] }}</h1>
            </div>
            <dl class="verify-facts">
              <div>
                <dt>Name</dt>
                <dd>{{ r.recipient }}</dd>
              </div>
              <div>
                <dt>Course</dt>
                <dd>{{ r.course }}</dd>
              </div>
              <div>
                <dt>Issued by</dt>
                <dd>{{ r.issuer }}</dd>
              </div>
              <div>
                <dt>Completed</dt>
                <dd>{{ r.completedOn | date: 'longDate' : 'UTC' }}</dd>
              </div>
              <div>
                <dt>{{ r.status === 'expired' ? 'Expired' : 'Valid until' }}</dt>
                <dd>
                  {{ r.expiresOn ? (r.expiresOn | date: 'longDate' : 'UTC') : 'Does not expire' }}
                </dd>
              </div>
              <div>
                <dt>Certificate code</dt>
                <dd class="verify-facts__code">{{ r.code }}</dd>
              </div>
            </dl>
            <p class="verify-note">
              @switch (r.status) {
                @case ('current') {
                  This certificate is real and current. Check that the name matches the person in
                  front of you.
                }
                @case ('expired') {
                  This certificate was real but is no longer current. The holder needs refresher
                  training before doing this work.
                }
                @case ('revoked') {
                  The issuer withdrew this certificate. Don't rely on it; contact
                  {{ r.issuer }}.
                }
                @case ('renewed') {
                  The holder completed this training again. Their newer certificate is valid
                  {{
                    r.renewedUntil
                      ? 'until ' + (r.renewedUntil | date: 'longDate' : 'UTC')
                      : 'with no expiry'
                  }}. Ask to see it.
                }
              }
            </p>
            <a class="verify-again" routerLink="/verify">Check another code</a>
          } @else {
            <h1 class="section-title section-title--sm">Is this certificate real?</h1>
            <p class="login-card__lede">
              Scan the QR code on a Soteria Forge certificate, or type the code printed under
              “Certificate ID”.
            </p>
            <form (submit)="$event.preventDefault(); submit()">
              <label for="code">Certificate code</label>
              <div class="login-card__field">
                <input
                  id="code"
                  [value]="value()"
                  (input)="value.set($any($event.target).value)"
                  autocomplete="off"
                  autocapitalize="characters"
                  spellcheck="false"
                  placeholder="ABCD-EFGH-JKMN"
                  required
                />
              </div>
              @if (error()) {
                <p class="login-card__error" role="alert">{{ error() }}</p>
              }
              <button
                class="site-btn site-btn--ember site-btn--lg site-btn--block"
                type="submit"
                [disabled]="busy()"
              >
                {{ busy() ? 'Checking…' : 'Check certificate' }}
              </button>
            </form>
          }
        </div>
      </div>
    </section>
  `,
})
export class VerifyComponent {
  /** The `:code` route parameter (component input binding). */
  readonly code = input<string>();

  private readonly env = inject(STOREFRONT_ENV);
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);

  protected readonly headline = HEADLINE;
  protected readonly value = signal('');
  protected readonly error = signal('');
  protected readonly busy = signal(false);
  protected readonly result = signal<CertificateCheck | null>(null);

  constructor() {
    inject(SeoService).setSeo({
      title: 'Check a certificate — Soteria Forge',
      description:
        'Scan or enter a Soteria Forge certificate code to see whether the certificate is real and current.',
      path: '/verify',
      type: 'website',
    });
    // The answer is per-visit (no-store), so it is fetched in the browser only.
    if (isPlatformBrowser(inject(PLATFORM_ID))) {
      effect(() => {
        const code = this.code();
        untracked(() => {
          this.result.set(null);
          this.error.set('');
          this.value.set(code ?? '');
          if (code) void this.lookup(code);
        });
      });
    }
  }

  protected submit(): void {
    const code = cleanCode(this.value());
    if (!code) {
      this.error.set('A certificate code has 12 letters and numbers, like ABCD-EFGH-JKMN.');
      return;
    }
    void this.router.navigate(['/verify', code]);
  }

  async lookup(raw: string): Promise<void> {
    this.error.set('');
    const code = cleanCode(raw);
    if (!code) {
      this.error.set('That doesn’t look like a certificate code. It has 12 letters and numbers.');
      return;
    }
    this.busy.set(true);
    try {
      this.result.set(
        await firstValueFrom(
          this.http.get<CertificateCheck>(
            `${this.env.apiBaseUrl}/api/public/certificates/${encodeURIComponent(code)}`,
          ),
        ),
      );
    } catch (err) {
      const status = err instanceof HttpErrorResponse ? err.status : 0;
      this.error.set(
        status === 404
          ? 'No certificate has that code. Check it and try again. If it still isn’t found, the certificate may not be genuine.'
          : status === 429
            ? 'Too many checks from this network. Wait a few minutes and try again.'
            : 'We couldn’t check right now. Try again in a moment.',
      );
    } finally {
      this.busy.set(false);
    }
  }
}
