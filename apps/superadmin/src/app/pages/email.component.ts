import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import { apiErrorMessage } from '../services/api-error';
import {
  type EmailFilters,
  type EmailLog,
  type EmailRow,
  EmailService,
} from '../services/email.service';
import { type TenantRow, TenantsService } from '../services/tenants.service';

/** Plain names for the email kinds the queue records (OutboundEmail.kind). */
export const KIND_LABELS: Record<string, string> = {
  invite: 'Invite',
  seat_invite: 'Course seat invite',
  password_reset: 'Password reset',
  sign_in_code: 'Sign-in code',
  use_password: 'Sign-in help',
  pin_paused: 'PIN locked (admins)',
  purchase_ready: 'Purchase ready',
  certificate: 'Certificate',
  certificate_expiring: 'Certificate expiring',
  certificate_expired: 'Certificate expired',
  certificate_expiry_digest: 'Expiry summary (admins)',
  support_staff: 'Support ticket (staff)',
  support_reply: 'Support ticket (requester)',
  idea_update: 'Ideas board update',
  safety_idea: 'Safety idea (admins)',
  passkey_added: 'Fingerprint/face sign-in added',
  passkey_removed: 'Fingerprint/face sign-in removed',
  test: 'Test email',
  // Training-matrix notices are "training_<kind>"; kindLabel() spells those out.
};

export const STATUS_LABELS: Record<string, string> = {
  queued: 'Queued',
  sent: 'Sent',
  failed: 'Failed',
  suppressed: 'Blocked',
  bounced: 'Bounced',
};

/**
 * Superadmin "Email" page: is email working, and did a given email go out?
 *
 * Top: how sending is set up (provider, From address, hourly/daily limits, paused or
 * not) plus a "Send test email" form. Middle: the log of every email Forge queued,
 * across all organizations, with filters. A queued email can be tried again now.
 * Bottom: the do-not-send list (addresses that bounced), each with "Allow again".
 */
@Component({
  selector: 'assurance-superadmin-email',
  standalone: true,
  imports: [DatePipe, FormsModule, RouterLink, ButtonModule, InputTextModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="email">
      <header>
        <h1>Email</h1>
        <p class="email__lede">
          Every email Forge sends: invites, password resets, sign-in codes, certificates, reminders
          and notices. <a routerLink="/wiki/email">How this page works</a>
        </p>
      </header>

      @if (error()) {
        <p class="email__error" role="alert">{{ error() }}</p>
      }

      @if (log(); as l) {
        <div class="email__card" data-testid="setup">
          <h2>
            Setup
            @if (l.setup.delivers && !l.setup.pausedUntil) {
              <span class="email__pill email__pill--ok">Sending</span>
            } @else if (l.setup.pausedUntil) {
              <span class="email__pill email__pill--warn">Paused</span>
            } @else {
              <span class="email__pill email__pill--bad">Not delivering</span>
            }
          </h2>
          @if (!l.setup.delivers) {
            <p class="email__warn" data-testid="not-delivering">
              Email isn’t set up on the server, so emails are only written to the server log.
              Invites still work: copy the link from Invite people.
            </p>
          }
          @if (l.setup.pausedUntil) {
            <p class="email__warn">
              The mail provider asked us to slow down. Sending starts again at
              {{ l.setup.pausedUntil | date: 'shortTime' }}; nothing is lost.
            </p>
          }
          <dl class="email__facts">
            <dt>Sent through</dt>
            <dd>{{ l.setup.host }}</dd>
            <dt>From</dt>
            <dd>{{ l.setup.fromAddress }}</dd>
            <dt>Replies go to</dt>
            <dd>{{ l.setup.replyTo || 'the From address' }}</dd>
            <dt>Limits</dt>
            <dd>{{ l.setup.perHour }} an hour, {{ l.setup.perDay }} a day</dd>
            <dt>New support tickets go to</dt>
            <dd data-testid="support-notify">
              {{
                l.setup.supportNotify.length
                  ? l.setup.supportNotify.join(', ')
                  : 'nobody (FORGE_SUPPORT_NOTIFY_EMAIL is empty)'
              }}
            </dd>
          </dl>
          <ul class="email__counts">
            <li>
              <strong>{{ l.counts.sentLastHour }}</strong> sent in the last hour
            </li>
            <li>
              <strong>{{ l.counts.sentToday }}</strong> sent in the last 24 hours
            </li>
            <li>
              <strong>{{ l.counts.queued }}</strong> waiting in the queue
            </li>
            <li>
              <strong>{{ l.counts.failedThisWeek }}</strong> failed this week
            </li>
          </ul>

          <form class="email__test" (ngSubmit)="sendTest()" data-testid="test-form">
            <label>
              <span>Send a test email to</span>
              <input
                pInputText
                type="email"
                name="testTo"
                autocomplete="email"
                [(ngModel)]="testTo"
                required
              />
            </label>
            <label>
              <span>Language</span>
              <select name="testLanguage" [(ngModel)]="testLanguage">
                <option value="en">English</option>
                <option value="es">Español</option>
              </select>
            </label>
            <p-button
              type="submit"
              label="Send test email"
              icon="pi pi-send"
              [loading]="testing()"
              [disabled]="!testTo"
            />
          </form>
          @if (testResult(); as t) {
            <p class="email__note" data-testid="test-result">
              Test email to {{ t.to }}: {{ statusLabel(t.status)
              }}{{ t.lastError ? ' (' + t.lastError + ')' : '' }}.
            </p>
          }
        </div>

        <div class="email__card">
          <h2>Sent and queued</h2>
          <form class="email__filters" (ngSubmit)="load()">
            <select
              name="status"
              [(ngModel)]="filters.status"
              (ngModelChange)="load()"
              aria-label="Status"
            >
              <option value="">Any status</option>
              @for (s of statuses; track s) {
                <option [value]="s">{{ statusLabel(s) }}</option>
              }
            </select>
            <select
              name="tenant"
              [(ngModel)]="filters.tenant"
              (ngModelChange)="load()"
              aria-label="Organization"
            >
              <option value="">Every organization</option>
              @for (t of tenants(); track t.id) {
                <option [value]="t.id">{{ t.name }}</option>
              }
            </select>
            <select
              name="kind"
              [(ngModel)]="filters.kind"
              (ngModelChange)="load()"
              aria-label="Kind"
            >
              <option value="">Every kind</option>
              @for (k of l.kinds; track k) {
                <option [value]="k">{{ kindLabel(k) }}</option>
              }
            </select>
            <input
              pInputText
              type="search"
              name="q"
              placeholder="Address contains…"
              [(ngModel)]="filters.q"
              aria-label="Address"
            />
            <p-button type="submit" label="Search" severity="secondary" icon="pi pi-search" />
          </form>

          @if (l.emails.length) {
            <div class="email__table-wrap">
              <table class="email__table" data-testid="log">
                <thead>
                  <tr>
                    <th>When</th>
                    <th>To</th>
                    <th>What</th>
                    <th>Organization</th>
                    <th>Status</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  @for (e of l.emails; track e.id) {
                    <tr>
                      <td>{{ e.sentAt || e.createdAt | date: 'MMM d, h:mm a' }}</td>
                      <td class="email__to">{{ e.to }}</td>
                      <td>
                        {{ kindLabel(e.kind) }}
                        <small>{{ e.subject }}</small>
                      </td>
                      <td>{{ e.tenantName || 'Platform' }}</td>
                      <td>
                        <span class="email__status email__status--{{ e.status }}">{{
                          statusLabel(e.status)
                        }}</span>
                        @if (e.lastError) {
                          <small class="email__err">{{ e.lastError }}</small>
                        }
                        @if (e.attempts > 1) {
                          <small>{{ e.attempts }} tries</small>
                        }
                      </td>
                      <td>
                        @if (e.status === 'queued') {
                          <p-button
                            label="Try now"
                            size="small"
                            severity="secondary"
                            icon="pi pi-refresh"
                            [loading]="retrying() === e.id"
                            (onClick)="retry(e)"
                            data-testid="retry"
                          />
                        }
                      </td>
                    </tr>
                  }
                </tbody>
              </table>
            </div>
            <p class="email__muted">Newest 100 shown. Search by address to find an older one.</p>
          } @else {
            <p class="email__muted">No emails match.</p>
          }
        </div>

        <div class="email__card">
          <h2>Do-not-send list</h2>
          <p class="email__muted">
            Addresses that bounced or complained. Forge skips them so the sending domain stays
            trusted. Allow one again once the person has fixed their mailbox.
          </p>
          @if (l.suppressed.length) {
            <ul class="email__suppressed" data-testid="suppressed">
              @for (s of l.suppressed; track s.email) {
                <li>
                  <span>
                    <strong>{{ s.email }}</strong>
                    <small>{{ s.reason }} · {{ s.created_at | date: 'MMM d' }}</small>
                  </span>
                  <p-button
                    label="Allow again"
                    size="small"
                    severity="secondary"
                    [loading]="unblocking() === s.email"
                    (onClick)="unsuppress(s.email)"
                  />
                </li>
              }
            </ul>
          } @else {
            <p class="email__muted">Nobody is on the list.</p>
          }
        </div>
      } @else if (!error()) {
        <p class="email__muted">Loading…</p>
      }
    </section>
  `,
  styles: [
    `
      .email {
        max-width: 64rem;
        margin: 2rem auto;
        padding: 0 max(1rem, env(safe-area-inset-left, 0px));
        display: flex;
        flex-direction: column;
        gap: 1.25rem;
      }
      .email h1 {
        margin: 0;
      }
      .email h2 {
        margin: 0;
        font-size: 1.15rem;
        display: flex;
        align-items: center;
        gap: 0.6rem;
      }
      .email__lede,
      .email__muted {
        color: var(--sf-muted, #5b6470);
        margin: 0.25rem 0 0;
      }
      .email__card {
        background: var(--sf-surface, #fff);
        border: 1px solid var(--sf-line, #e3e6ea);
        border-radius: 0.75rem;
        padding: 1.25rem;
        display: flex;
        flex-direction: column;
        gap: 1rem;
      }
      .email__pill {
        font-size: 0.75rem;
        font-weight: 600;
        padding: 0.15rem 0.55rem;
        border-radius: 999px;
      }
      .email__pill--ok {
        background: #e5f5ea;
        color: #1d6b37;
      }
      .email__pill--warn {
        background: #fff3dc;
        color: #8a5a00;
      }
      .email__pill--bad {
        background: #fde8e8;
        color: #a12a2a;
      }
      .email__warn {
        margin: 0;
        padding: 0.6rem 0.8rem;
        border-radius: 0.5rem;
        background: #fff7e6;
        border: 1px solid #f0c38e;
      }
      .email__error {
        color: #a12a2a;
        margin: 0;
      }
      .email__facts {
        display: grid;
        grid-template-columns: max-content 1fr;
        gap: 0.35rem 1rem;
        margin: 0;
      }
      .email__facts dt {
        color: var(--sf-muted, #5b6470);
      }
      .email__facts dd {
        margin: 0;
        overflow-wrap: anywhere;
      }
      .email__counts {
        list-style: none;
        margin: 0;
        padding: 0;
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(10rem, 1fr));
        gap: 0.5rem;
      }
      .email__counts li {
        background: var(--sf-subtle, #f5f7f9);
        border-radius: 0.5rem;
        padding: 0.6rem 0.75rem;
        display: flex;
        flex-direction: column;
        font-size: 0.85rem;
      }
      .email__counts strong {
        font-size: 1.4rem;
      }
      .email__test,
      .email__filters {
        display: flex;
        flex-wrap: wrap;
        align-items: end;
        gap: 0.75rem;
      }
      .email__test label {
        display: flex;
        flex-direction: column;
        gap: 0.3rem;
        font-size: 0.85rem;
      }
      .email__test input {
        min-width: 16rem;
      }
      select {
        min-height: 2.5rem;
        border: 1px solid var(--sf-line, #cfd4da);
        border-radius: 0.4rem;
        padding: 0 0.5rem;
        background: #fff;
      }
      .email__note {
        margin: 0;
      }
      .email__table-wrap {
        overflow-x: auto;
      }
      .email__table {
        width: 100%;
        border-collapse: collapse;
        font-size: 0.9rem;
      }
      .email__table th,
      .email__table td {
        text-align: left;
        padding: 0.5rem;
        border-bottom: 1px solid var(--sf-line, #e3e6ea);
        vertical-align: top;
      }
      .email__table small {
        display: block;
        color: var(--sf-muted, #5b6470);
      }
      .email__to {
        overflow-wrap: anywhere;
      }
      .email__status {
        font-weight: 600;
      }
      .email__status--sent {
        color: #1d6b37;
      }
      .email__status--queued {
        color: #8a5a00;
      }
      .email__status--failed,
      .email__status--bounced,
      .email__status--suppressed {
        color: #a12a2a;
      }
      .email__table small.email__err {
        color: #a12a2a;
      }
      .email__suppressed {
        list-style: none;
        margin: 0;
        padding: 0;
        display: flex;
        flex-direction: column;
        gap: 0.5rem;
      }
      .email__suppressed li {
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 1rem;
      }
      .email__suppressed small {
        display: block;
        color: var(--sf-muted, #5b6470);
      }
    `,
  ],
})
export class EmailComponent implements OnInit {
  private readonly api = inject(EmailService);
  private readonly tenantsApi = inject(TenantsService);

  protected readonly log = signal<EmailLog | null>(null);
  protected readonly tenants = signal<TenantRow[]>([]);
  protected readonly error = signal('');
  protected readonly testing = signal(false);
  protected readonly testResult = signal<EmailRow | null>(null);
  protected readonly retrying = signal<string | null>(null);
  protected readonly unblocking = signal<string | null>(null);

  protected readonly statuses = Object.keys(STATUS_LABELS);
  protected filters: EmailFilters = { status: '', tenant: '', kind: '', q: '' };
  protected testTo = '';
  protected testLanguage: 'en' | 'es' = 'en';

  async ngOnInit(): Promise<void> {
    // The organization filter is a nice-to-have: the log still loads if this fails.
    this.tenantsApi
      .list()
      .then((rows) => this.tenants.set(rows))
      .catch(() => undefined);
    await this.load();
  }

  protected async load(): Promise<void> {
    try {
      this.log.set(await this.api.log(this.filters));
      this.error.set('');
    } catch (err) {
      this.error.set(apiErrorMessage(err, 'Couldn’t load the email log'));
    }
  }

  protected async sendTest(): Promise<void> {
    if (!this.testTo) return;
    this.testing.set(true);
    this.testResult.set(null);
    try {
      this.testResult.set(await this.api.sendTest(this.testTo.trim(), this.testLanguage));
      await this.load();
    } catch (err) {
      this.error.set(apiErrorMessage(err, 'Couldn’t send the test email'));
    } finally {
      this.testing.set(false);
    }
  }

  protected async retry(row: EmailRow): Promise<void> {
    this.retrying.set(row.id);
    try {
      await this.api.retry(row.id);
      await this.load();
    } catch (err) {
      this.error.set(apiErrorMessage(err, 'Couldn’t retry that email'));
    } finally {
      this.retrying.set(null);
    }
  }

  protected async unsuppress(address: string): Promise<void> {
    this.unblocking.set(address);
    try {
      await this.api.unsuppress(address);
      await this.load();
    } catch (err) {
      this.error.set(apiErrorMessage(err, 'Couldn’t take that address off the list'));
    } finally {
      this.unblocking.set(null);
    }
  }

  protected kindLabel(kind: string): string {
    return KIND_LABELS[kind] ?? kind.replace(/_/g, ' ');
  }

  protected statusLabel(status: string): string {
    return STATUS_LABELS[status] ?? status;
  }
}
