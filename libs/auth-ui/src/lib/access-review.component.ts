import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, OnInit, inject, input, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { HttpClient } from '@angular/common/http';
import { firstValueFrom } from 'rxjs';
import { ButtonModule } from 'primeng/button';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';

/** One row of `GET /api/access-review` (backend/apps/accounts/access_review.py). */
export interface AccessReviewRow {
  id: string;
  tenant: string | null;
  email: string;
  username: string;
  name: string;
  role: string;
  status: string;
  mfa: boolean;
  lastSignIn: string | null;
  created: string;
}

interface AccessReview {
  members: AccessReviewRow[];
  lastReview: { at: string; by: string | null; notes: string; members: number } | null;
}

/** Sign-ins older than this are flagged for the reviewer. */
const STALE_DAYS = 90;

/**
 * Quarterly user access review (SOC 2 CC6.2/CC6.3): staff and admin accounts with
 * their last sign-in and two-step status. The reviewer removes what shouldn't be
 * there (on the Members page) and records a sign-off, which lands in the audit log.
 */
/** English labels for role codes; this page isn't translated yet. */
const ROLE_LABELS: Record<string, string> = {
  superadmin: 'Soteria Forge staff',
  tenant_admin: 'Company admin',
  instructor: 'Instructor',
  learner: 'Learner',
  b2c_customer: 'Learner',
};

@Component({
  selector: 'assurance-access-review',
  standalone: true,
  imports: [DatePipe, FormsModule, ButtonModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="review" aria-labelledby="review-title">
      <h1 id="review-title">Access review</h1>
      <p>
        Check that everyone below still needs their role. Deactivate or change anyone who doesn't,
        then sign off. Do this at least once a quarter.
      </p>
      @if (lastReview(); as last) {
        <p class="review__last">
          Last signed off {{ last.at | date: 'mediumDate' }} by {{ last.by ?? 'unknown' }} ({{
            last.members
          }}
          accounts){{ last.notes ? ': ' + last.notes : '' }}
        </p>
      } @else if (!loading()) {
        <p class="review__last">No review has been signed off yet.</p>
      }

      <div class="review__table-wrap">
        <table class="review__table">
          <caption class="review__sr">
            Staff and admin accounts
          </caption>
          <thead>
            <tr>
              @if (platform()) {
                <th scope="col">Tenant</th>
              }
              <th scope="col">Account</th>
              <th scope="col">Role</th>
              <th scope="col">Status</th>
              <th scope="col">Two-step</th>
              <th scope="col">Last sign-in</th>
            </tr>
          </thead>
          <tbody>
            @for (m of members(); track m.id) {
              <tr>
                @if (platform()) {
                  <td>{{ m.tenant ?? 'platform' }}</td>
                }
                <td>
                  {{ m.name || m.email || m.username }}
                  @if (m.name && m.email) {
                    <br /><small>{{ m.email }}</small>
                  }
                </td>
                <td>{{ roleLabel(m.role) }}</td>
                <td>{{ m.status }}</td>
                <td [class.review__flag]="!m.mfa">{{ m.mfa ? 'On' : 'Off' }}</td>
                <td [class.review__flag]="isStale(m)">
                  {{ m.lastSignIn ? (m.lastSignIn | date: 'mediumDate') : 'Never' }}
                </td>
              </tr>
            } @empty {
              <tr>
                <td [attr.colspan]="platform() ? 6 : 5">
                  {{ loading() ? 'Loading…' : 'No staff or admin accounts.' }}
                </td>
              </tr>
            }
          </tbody>
        </table>
      </div>

      <form class="review__form" (ngSubmit)="signOff()" novalidate>
        <label for="review-notes">Notes (what you changed, or "no changes")</label>
        <textarea id="review-notes" name="notes" rows="3" [(ngModel)]="notes"></textarea>
        <div class="review__buttons">
          <p-button type="submit" label="Sign off review" [loading]="busy()" />
          <p-button type="button" label="Export CSV" severity="secondary" (onClick)="exportCsv()" />
        </div>
      </form>

      <div aria-live="polite">
        @if (message(); as msg) {
          <p role="status">{{ msg }}</p>
        }
        @if (error(); as err) {
          <p class="review__error" role="alert">{{ err }}</p>
        }
      </div>
    </section>
  `,
  styles: [
    `
      /* Admin and platform consoles give routed pages no padding; the learner shell does.
         Keep these pages off the screen edge (iPhone Duo folded) without doubling up. */
      :host {
        display: block;
        max-width: 72rem;
        margin: 2rem auto;
        padding: 0 max(1rem, env(safe-area-inset-right, 0px)) 0
          max(1rem, env(safe-area-inset-left, 0px));
      }
      :host-context(.sf-shell__main) {
        max-width: none;
        margin: 0;
        padding: 0;
      }
      .review {
        display: flex;
        flex-direction: column;
        gap: 1rem;
      }
      .review__table-wrap {
        overflow-x: auto;
      }
      .review__table {
        width: 100%;
        border-collapse: collapse;
        font-size: 0.875rem;
      }
      .review__table th,
      .review__table td {
        text-align: left;
        padding: 0.4rem 0.6rem;
        border-bottom: 1px solid var(--sf-border, #ddd);
      }
      .review__flag {
        color: var(--sf-danger, #b00020);
        font-weight: 600;
      }
      .review__form {
        display: flex;
        flex-direction: column;
        gap: 0.5rem;
        max-width: 36rem;
      }
      .review__buttons {
        display: flex;
        gap: 0.5rem;
      }
      .review__error {
        color: var(--sf-danger, #b00020);
      }
      .review__sr {
        position: absolute;
        width: 1px;
        height: 1px;
        overflow: hidden;
        clip: rect(0 0 0 0);
      }
    `,
  ],
})
export class AccessReviewComponent implements OnInit {
  /**
   * Plain names for the role codes the API sends. This page is a sign-off record a
   * company shows an auditor, so "Company admin" reads better than "tenant_admin".
   * An unknown code is shown as it came so nothing is hidden from the reviewer.
   */
  protected roleLabel(role: string): string {
    return ROLE_LABELS[role] ?? role;
  }

  private readonly http = inject(HttpClient);
  private readonly env = inject(ASSURANCE_ENV);

  /** Superadmin console: show the tenant column. */
  readonly platform = input(false);

  protected notes = '';
  protected readonly members = signal<AccessReviewRow[]>([]);
  protected readonly lastReview = signal<AccessReview['lastReview']>(null);
  protected readonly loading = signal(true);
  protected readonly busy = signal(false);
  protected readonly message = signal<string | null>(null);
  protected readonly error = signal<string | null>(null);

  async ngOnInit(): Promise<void> {
    try {
      this.show(await firstValueFrom(this.http.get<AccessReview>(this.url('/api/access-review'))));
    } catch {
      this.error.set("Couldn't load the access list.");
    } finally {
      this.loading.set(false);
    }
  }

  protected isStale(m: AccessReviewRow): boolean {
    if (!m.lastSignIn) return true;
    return Date.now() - Date.parse(m.lastSignIn) > STALE_DAYS * 86_400_000;
  }

  protected async signOff(): Promise<void> {
    this.busy.set(true);
    this.error.set(null);
    this.message.set(null);
    try {
      this.show(
        await firstValueFrom(
          this.http.post<AccessReview>(this.url('/api/access-review/sign-off'), {
            notes: this.notes,
          }),
        ),
      );
      this.notes = '';
      this.message.set('Review signed off and recorded in the audit log.');
    } catch {
      this.error.set("Couldn't record the sign-off. Try again.");
    } finally {
      this.busy.set(false);
    }
  }

  protected async exportCsv(): Promise<void> {
    try {
      const blob = await firstValueFrom(
        this.http.get(this.url('/api/access-review/export'), { responseType: 'blob' }),
      );
      const link = document.createElement('a');
      link.href = URL.createObjectURL(blob);
      link.download = `access-review-${new Date().toISOString().slice(0, 10)}.csv`;
      link.click();
      URL.revokeObjectURL(link.href);
    } catch {
      this.error.set("Couldn't export the access list.");
    }
  }

  private show(review: AccessReview): void {
    this.members.set(review.members);
    this.lastReview.set(review.lastReview);
  }

  private url(path: string): string {
    return forgeApiUrl(this.env.apiBaseUrl ?? '', path);
  }
}
