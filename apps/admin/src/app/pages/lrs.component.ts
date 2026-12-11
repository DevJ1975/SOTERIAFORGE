import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import { apiErrorMessage } from '@assurance/lms-core';
import { StandardsApi, type LrsInput, type LrsSettings } from '@assurance/standards';

/** The first field error of a DRF 400 (`{endpoint: ['…']}`), or null. */
function fieldError(error: unknown): string | null {
  if (!(error instanceof HttpErrorResponse) || error.status !== 400) return null;
  const body: unknown = error.error;
  if (!body || typeof body !== 'object') return null;
  for (const value of Object.values(body)) {
    const first: unknown = Array.isArray(value) ? value[0] : value;
    if (typeof first === 'string') return first;
  }
  return null;
}

/**
 * Send this organization's training records to its own Learning Record Store over xAPI
 * (docs/scorm-cmi5.md, "Your own LRS"). Tenant admins only. The secret is write-only.
 */
@Component({
  selector: 'assurance-admin-lrs',
  standalone: true,
  imports: [FormsModule, RouterLink, DatePipe, ButtonModule, InputTextModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="lrs">
      <a routerLink="/">Back to admin</a>
      <h1>Send training records to your LMS (xAPI)</h1>
      <p>
        If your company keeps training records in its own learning system, connect its Learning
        Record Store (LRS) here. Forge then sends each learner's progress to it as xAPI 1.0.3
        statements, a few minutes after it happens. Your LMS team can give you the three values
        below.
      </p>

      @if (error()) {
        <p role="alert" class="lrs__error">{{ error() }}</p>
      }
      @if (notice()) {
        <p role="status">{{ notice() }}</p>
      }

      @if (settings(); as s) {
        @if (s.connected) {
          <div
            class="lrs__state"
            [class.lrs__state--ok]="s.lastCheck.ok === true"
            [class.lrs__state--bad]="s.lastCheck.ok === false"
            role="status"
          >
            <strong>{{ s.enabled ? 'Connected' : 'Paused' }}</strong>
            @if (s.lastCheck.message) {
              <span> · {{ s.lastCheck.message }}</span>
            }
            @if (s.lastCheck.checkedAt) {
              <small>Checked {{ s.lastCheck.checkedAt | date: 'medium' }}</small>
            }
          </div>
        }

        <form (ngSubmit)="save()" class="lrs__form">
          <label class="lrs__field">
            <span>LRS address (its xAPI endpoint)</span>
            <input
              pInputText
              name="endpoint"
              type="url"
              inputmode="url"
              autocomplete="off"
              maxlength="500"
              required
              [(ngModel)]="form.endpoint"
              placeholder="https://lrs.example.com/data/xAPI"
            />
          </label>
          <label class="lrs__field">
            <span>Key (user name)</span>
            <input
              pInputText
              name="key"
              autocomplete="off"
              maxlength="300"
              required
              [(ngModel)]="form.key"
            />
          </label>
          <label class="lrs__field">
            <span>Secret (password)</span>
            <input
              pInputText
              name="secret"
              type="password"
              autocomplete="new-password"
              maxlength="1000"
              [(ngModel)]="form.secret"
              [placeholder]="s.hasSecret ? 'Saved. Leave blank to keep it.' : ''"
            />
          </label>
          <fieldset class="lrs__fieldset">
            <legend>How learners are named in the records</legend>
            <label class="lrs__check">
              <input type="radio" name="identifyBy" value="account" [(ngModel)]="form.identifyBy" />
              <span>
                Forge account number only. No personal details leave Forge; your LMS team matches
                numbers to people from your member list.
              </span>
            </label>
            <label class="lrs__check">
              <input type="radio" name="identifyBy" value="email" [(ngModel)]="form.identifyBy" />
              <span>
                Work email, so your LMS matches its own people. Staff who sign in with a PIN and
                have no email are still sent by account number.
              </span>
            </label>
          </fieldset>
          <label class="lrs__check">
            <input type="checkbox" name="enabled" [(ngModel)]="form.enabled" />
            <span>Send records now. Untick to pause without losing the settings.</span>
          </label>
          <p-button
            type="submit"
            [label]="s.connected ? 'Save and test' : 'Connect and test'"
            [loading]="busy()"
            [disabled]="busy() || !form.endpoint.trim() || !form.key.trim()"
          />
          @if (s.connected) {
            <p-button
              type="button"
              label="Test again"
              severity="secondary"
              [disabled]="busy()"
              (onClick)="check()"
            />
            <p-button
              type="button"
              label="Disconnect"
              severity="danger"
              [text]="true"
              [disabled]="busy()"
              (onClick)="disconnect()"
            />
          }
        </form>
        <p class="lrs__note">
          The secret is stored encrypted and is never shown again. Changing the address needs the
          secret typed again. The test only reads from your LRS; it writes nothing.
        </p>

        <h2>What Forge sends</h2>
        <ul>
          @for (event of s.events; track event) {
            <li>{{ event }}</li>
          }
        </ul>
        <p class="lrs__note">
          Names are never sent. Only records made while connected are sent; earlier history stays in
          Forge's own reports.
        </p>

        @if (s.connected) {
          <h2>Delivery</h2>
          <dl class="lrs__stats">
            <div>
              <dt>Sent</dt>
              <dd>{{ s.delivery.delivered }}</dd>
            </div>
            <div>
              <dt>Waiting</dt>
              <dd>{{ s.delivery.pending }}</dd>
            </div>
            <div>
              <dt>Failing</dt>
              <dd>{{ s.delivery.failing }}</dd>
            </div>
          </dl>
          @if (s.delivery.lastDeliveredAt) {
            <p>Last sent {{ s.delivery.lastDeliveredAt | date: 'medium' }}.</p>
          }
          @if (s.delivery.failing) {
            <p role="alert" class="lrs__error">
              Latest error: {{ s.delivery.lastError }}. Fix the connection, then send again.
            </p>
            <p-button
              type="button"
              label="Send failed records again"
              severity="secondary"
              [disabled]="busy()"
              (onClick)="retry()"
            />
          }
        }
      } @else if (!error()) {
        <p role="status">Loading…</p>
      }
    </section>
  `,
  styles: [
    `
      .lrs {
        max-width: 44rem;
        margin: 2rem auto;
        padding: 0 1rem;
      }
      .lrs__form {
        display: grid;
        gap: 12px;
        justify-items: start;
      }
      .lrs__field {
        display: grid;
        gap: 4px;
        width: 100%;
      }
      .lrs__field input {
        width: 100%;
      }
      .lrs__fieldset {
        border: 1px solid var(--assurance-color-border, #d0d5dd);
        border-radius: 8px;
        padding: 8px 14px;
        display: grid;
        gap: 8px;
      }
      .lrs__check {
        display: flex;
        gap: 10px;
        align-items: flex-start;
      }
      .lrs__state {
        border: 1px solid var(--assurance-color-border, #d0d5dd);
        border-left-width: 6px;
        border-radius: 8px;
        padding: 10px 14px;
        margin-bottom: 16px;
        overflow-wrap: anywhere;
      }
      .lrs__state small {
        display: block;
      }
      .lrs__state--ok {
        border-left-color: var(--assurance-color-success, #067647);
      }
      .lrs__state--bad {
        border-left-color: var(--assurance-color-danger, #b42318);
      }
      .lrs__error {
        color: var(--assurance-color-danger, #b42318);
        overflow-wrap: anywhere;
      }
      .lrs__note {
        font-size: 0.875rem;
      }
      .lrs__stats {
        display: flex;
        gap: 24px;
        margin: 0;
      }
      .lrs__stats dd {
        margin: 0;
        font-size: 1.5rem;
        font-weight: 600;
      }
    `,
  ],
})
export class LrsComponent implements OnInit {
  private readonly api = inject(StandardsApi);
  protected readonly settings = signal<LrsSettings | null>(null);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected form: LrsInput = {
    endpoint: '',
    key: '',
    secret: '',
    enabled: true,
    identifyBy: 'account',
  };

  async ngOnInit(): Promise<void> {
    try {
      this.show(await this.api.lrs());
    } catch (error) {
      this.error.set(apiErrorMessage(error, 'The LRS settings are unavailable right now.'));
    }
  }

  private show(settings: LrsSettings): void {
    this.settings.set(settings);
    this.form = {
      endpoint: settings.endpoint,
      key: settings.key,
      secret: '',
      enabled: settings.connected ? settings.enabled : true,
      identifyBy: settings.identifyBy,
    };
  }

  private async run(
    action: () => Promise<LrsSettings | void>,
    done: (s: LrsSettings | null) => string,
    failed: string,
  ): Promise<void> {
    if (this.busy()) return;
    this.busy.set(true);
    this.error.set('');
    this.notice.set('');
    try {
      const result = await action();
      const settings = result ?? (await this.api.lrs());
      this.show(settings);
      this.notice.set(done(settings));
    } catch (error) {
      this.error.set(fieldError(error) ?? apiErrorMessage(error, failed));
    } finally {
      this.busy.set(false);
    }
  }

  protected save(): Promise<void> {
    const input: LrsInput = {
      endpoint: this.form.endpoint.trim(),
      key: this.form.key.trim(),
      secret: this.form.secret,
      enabled: this.form.enabled,
      identifyBy: this.form.identifyBy,
    };
    return this.run(
      () => this.api.saveLrs(input),
      (s) =>
        !s?.enabled
          ? 'Saved. Sending is paused.'
          : s.lastCheck.ok
            ? 'Saved and connected.'
            : 'Saved, but the test failed. See the message above.',
      'The LRS settings could not be saved.',
    );
  }

  protected check(): Promise<void> {
    return this.run(
      () => this.api.checkLrs(),
      (s) => (s?.lastCheck.ok ? 'The LRS answered.' : 'The test failed. See the message above.'),
      'The test could not run.',
    );
  }

  protected retry(): Promise<void> {
    return this.run(
      () => this.api.retryLrs(),
      () => 'Failed records will be sent again in the next few minutes.',
      'Could not queue the records again.',
    );
  }

  protected disconnect(): Promise<void> {
    if (!window.confirm('Disconnect this LRS? Forge stops sending records to it.')) {
      return Promise.resolve();
    }
    return this.run(
      () => this.api.disconnectLrs(),
      () => 'Disconnected.',
      'Could not disconnect.',
    );
  }
}
