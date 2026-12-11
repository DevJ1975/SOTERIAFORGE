import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  PLATFORM_ID,
  inject,
  signal,
} from '@angular/core';
import { DatePipe, isPlatformBrowser } from '@angular/common';
import {
  type BadgeState,
  type MyCertificate,
  CompletionService,
  adminErrorMessage,
} from '@assurance/tenant';

const STATUS_LABELS: Record<BadgeState, string> = {
  current: 'Current',
  expiring: 'Expiring soon',
  expired: 'Expired',
  revoked: 'Revoked',
  renewed: 'Renewed',
};

/**
 * My certificates (the History tab): every course the learner finished, with the
 * certificate PDF, the wallet card PDF, the digital badge, the public check link and
 * an optional "Add to LinkedIn" button. Nothing is posted anywhere for them: LinkedIn
 * opens its own form, filled in, for the learner to save.
 */
@Component({
  selector: 'assurance-certificates',
  standalone: true,
  imports: [DatePipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="certs">
      <header class="certs__head">
        <p class="certs__kicker">History</p>
        <h1>My certificates</h1>
        <p class="certs__lede">
          Every course you finish earns a certificate, a wallet card and a digital badge. Anyone can
          check them with the code or QR code.
        </p>
      </header>

      @if (loading()) {
        <p>Loading…</p>
      } @else if (error()) {
        <p class="certs__error" role="alert">{{ error() }}</p>
      } @else if (rows().length === 0) {
        <p class="certs__empty">No certificates yet. Finish a course and it will show up here.</p>
      } @else {
        <ul class="certs__list" role="list">
          @for (row of rows(); track row.code) {
            <li class="cert" [class.cert--faded]="faded(row)">
              <img
                class="cert__badge"
                [src]="badgeSrc(row)"
                width="96"
                height="106"
                [alt]="row.course + ' badge, ' + label(row)"
                loading="lazy"
              />
              <div class="cert__body">
                <h2 class="cert__title">{{ row.course }}</h2>
                <p class="cert__meta">
                  <span class="cert__pill" [attr.data-state]="row.badgeState">{{
                    label(row)
                  }}</span>
                  Completed {{ row.completedOn | date: 'MMM d, y' }}
                  @if (row.expiresOn) {
                    · valid until {{ row.expiresOn | date: 'MMM d, y' }}
                  }
                </p>
                <p class="cert__code">
                  Code <strong>{{ row.code }}</strong>
                </p>
                <div class="cert__actions">
                  <button
                    type="button"
                    class="cert__btn cert__btn--primary"
                    [disabled]="busy() === row.code + ':cert'"
                    (click)="download(row, 'cert')"
                  >
                    {{ busy() === row.code + ':cert' ? 'Preparing…' : 'Certificate (PDF)' }}
                  </button>
                  <button
                    type="button"
                    class="cert__btn"
                    [disabled]="busy() === row.code + ':card'"
                    (click)="download(row, 'card')"
                  >
                    {{ busy() === row.code + ':card' ? 'Preparing…' : 'Wallet card (PDF)' }}
                  </button>
                  <a class="cert__btn" [href]="badgeSrc(row) + '?download=1'" download>Badge</a>
                  <a class="cert__btn" [href]="row.verifyUrl" target="_blank" rel="noopener">
                    Check page
                  </a>
                  @if (row.linkedinUrl && row.status === 'current') {
                    <a
                      class="cert__btn cert__btn--linkedin"
                      [href]="row.linkedinUrl"
                      target="_blank"
                      rel="noopener noreferrer"
                      [attr.aria-label]="'Add ' + row.course + ' to your LinkedIn profile'"
                    >
                      Add to LinkedIn
                    </a>
                  }
                </div>
              </div>
            </li>
          }
        </ul>
        <p class="certs__note">
          The wallet card prints at credit-card size (3.375 × 2.125 in): page 1 is the front, page 2
          the back. It is a Soteria Forge completion card, not a DOL or OSHA card.
          @if (anyLinkedIn()) {
            "Add to LinkedIn" opens LinkedIn's own form, filled in. You choose whether to save it;
            nothing is posted for you.
          }
        </p>
      }
    </section>
  `,
  styles: [
    `
      :host {
        display: block;
      }
      .certs {
        max-width: 60rem;
        margin: 1.5rem auto;
        padding: 0 1rem 2rem;
      }
      .certs__kicker {
        margin: 0;
        font-size: 0.75rem;
        font-weight: 800;
        letter-spacing: 0.18em;
        text-transform: uppercase;
        color: var(--sf-ember-dark, #ae3a14);
      }
      .certs__head h1 {
        margin: 0.25rem 0 0.5rem;
      }
      .certs__lede,
      .certs__note,
      .certs__empty {
        color: var(--sf-ink-2, #4b5563);
        max-width: 44rem;
      }
      .certs__note {
        font-size: 0.875rem;
        margin-top: 1.5rem;
      }
      .certs__error {
        color: var(--sf-danger, #c0392b);
      }
      .certs__list {
        list-style: none;
        margin: 1.25rem 0 0;
        padding: 0;
        display: grid;
        gap: 1rem;
      }
      .cert {
        display: flex;
        gap: 1.25rem;
        align-items: flex-start;
        background: #fff;
        border: 1px solid var(--sf-line, #e6e1d8);
        border-radius: 1rem;
        padding: 1.25rem;
      }
      .cert--faded .cert__title {
        color: var(--sf-ink-2, #4b5563);
      }
      .cert__badge {
        flex: none;
        width: 96px;
        height: auto;
      }
      .cert__body {
        flex: 1 1 auto;
        min-width: 0;
      }
      .cert__title {
        margin: 0;
        font-size: 1.15rem;
        overflow-wrap: anywhere;
      }
      .cert__meta,
      .cert__code {
        margin: 0.35rem 0 0;
        color: var(--sf-ink-2, #4b5563);
        font-size: 0.9rem;
      }
      .cert__code strong {
        color: var(--sf-charcoal, #1b1e23);
        letter-spacing: 0.04em;
      }
      .cert__pill {
        display: inline-block;
        margin-right: 0.4rem;
        padding: 0.1rem 0.55rem;
        border-radius: 999px;
        font-size: 0.75rem;
        font-weight: 700;
        background: #e7f5ee;
        color: #14724c;
      }
      .cert__pill[data-state='expiring'] {
        background: #fdf0e1;
        color: #8a4b0f;
      }
      .cert__pill[data-state='expired'],
      .cert__pill[data-state='revoked'],
      .cert__pill[data-state='renewed'] {
        background: #eef0f2;
        color: #4b5563;
      }
      .cert__actions {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem;
        margin-top: 0.85rem;
      }
      .cert__btn {
        display: inline-flex;
        align-items: center;
        min-height: 44px;
        padding: 0 0.9rem;
        border-radius: 0.6rem;
        border: 1px solid var(--sf-line, #e6e1d8);
        background: var(--sf-cream, #f6f3ec);
        color: var(--sf-charcoal, #1b1e23);
        font: inherit;
        font-weight: 600;
        font-size: 0.9rem;
        text-decoration: none;
        cursor: pointer;
      }
      .cert__btn--primary {
        background: var(--sf-ember, #dc481b);
        border-color: var(--sf-ember, #dc481b);
        color: #fff;
      }
      .cert__btn--linkedin {
        background: #0a66c2;
        border-color: #0a66c2;
        color: #fff;
      }
      .cert__btn:focus-visible {
        outline: 3px solid var(--sf-flame, #f69a3c);
        outline-offset: 2px;
      }
      /* iPhone Duo folded (and other narrow phones): badge above, buttons full width. */
      @media (max-width: 30rem) {
        .cert {
          flex-direction: column;
          align-items: stretch;
        }
        .cert__badge {
          width: 72px;
        }
        .cert__actions {
          display: grid;
          grid-template-columns: 1fr 1fr;
        }
        .cert__btn {
          justify-content: center;
          text-align: center;
        }
        .cert__btn--primary,
        .cert__btn--linkedin {
          grid-column: 1 / -1;
        }
      }
      @media print {
        .cert__actions {
          display: none;
        }
      }
    `,
  ],
})
export class CertificatesComponent implements OnInit {
  private readonly api = inject(CompletionService);
  private readonly browser = isPlatformBrowser(inject(PLATFORM_ID));

  protected readonly rows = signal<MyCertificate[]>([]);
  protected readonly loading = signal(true);
  protected readonly error = signal<string | null>(null);
  protected readonly busy = signal<string | null>(null);

  async ngOnInit(): Promise<void> {
    if (!this.browser) return;
    try {
      this.rows.set(await this.api.mine());
    } catch (err) {
      this.error.set(adminErrorMessage(err, 'Could not load your certificates.'));
    } finally {
      this.loading.set(false);
    }
  }

  protected label(row: MyCertificate): string {
    return STATUS_LABELS[row.badgeState] ?? row.badgeState;
  }

  protected faded(row: MyCertificate): boolean {
    return row.badgeState !== 'current' && row.badgeState !== 'expiring';
  }

  protected anyLinkedIn(): boolean {
    return this.rows().some((row) => !!row.linkedinUrl);
  }

  protected badgeSrc(row: MyCertificate): string {
    return this.api.apiUrl(row.badgeUrl);
  }

  protected async download(row: MyCertificate, kind: 'cert' | 'card'): Promise<void> {
    this.busy.set(`${row.code}:${kind}`);
    this.error.set(null);
    try {
      const path = kind === 'cert' ? row.certificateUrl : row.cardUrl;
      const file = await this.api.file(
        path,
        kind === 'cert' ? 'certificate.pdf' : 'completion-card.pdf',
      );
      const url = URL.createObjectURL(file.blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = file.filename;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (err) {
      this.error.set(adminErrorMessage(err, 'Could not prepare the download.'));
    } finally {
      this.busy.set(null);
    }
  }
}
