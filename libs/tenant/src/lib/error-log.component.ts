import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, OnInit, inject, input, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { adminErrorMessage } from './admin-api';
import {
  ERROR_APP_LABELS,
  type ErrorEvent,
  type ErrorLogPage,
  ErrorLogService,
  type ErrorSource,
} from './error-log-api';

const LEDE =
  'Every error your people ran into in Forge, newest first: problems on the Forge ' +
  'server and crashes in the apps. Use it with a support ticket to see what went wrong.';

const PERIODS = [
  { value: 1, label: 'Last 24 hours' },
  { value: 7, label: 'Last 7 days' },
  { value: 30, label: 'Last 30 days' },
  { value: 90, label: 'Last 90 days' },
];

/**
 * The error log. Tenant admins see their own organization's entries; the platform
 * console (`platform`) sees every organization's, filters by one, and can open the
 * technical detail (traceback). Rows are cards so it reads on a folded iPhone Duo.
 */
@Component({
  selector: 'assurance-error-log',
  standalone: true,
  imports: [DatePipe, FormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="elog">
      <h1>Error log</h1>
      <p class="elog__lede">{{ lede() }}</p>

      <details class="elog__help">
        <summary>How to read this page</summary>
        <ol>
          <li>
            Each card is one error. <strong>Forge server</strong> means the server failed while
            answering (the person saw "Something went wrong"). An app name such as
            <strong>Learner portal</strong> means the screen itself crashed on their device.
          </li>
          <li>
            The card shows when it happened, the page, the person who was signed in, and the error's
            name and message. Email addresses and passwords are blanked out.
          </li>
          <li>
            Use <strong>Search</strong> for a word from the message, a page such as
            <em>/lessons</em>, or a request ID from a support ticket.
          </li>
          <li>
            Open a card and use <strong>Copy for support</strong> to paste the details into a
            support ticket, so Soteria Forge can find the exact error.
          </li>
          <li>Entries are kept for 90 days, then deleted.</li>
        </ol>
      </details>

      @if (page(); as p) {
        <div class="elog__summary" aria-label="Totals for the period">
          <span
            ><strong>{{ p.summary.total }}</strong> errors</span
          >
          <span
            ><strong>{{ p.summary.lastDay }}</strong> in the last 24 hours</span
          >
          <span
            ><strong>{{ p.summary.server }}</strong> server</span
          >
          <span
            ><strong>{{ p.summary.app }}</strong> app crashes</span
          >
        </div>
      }

      <form class="elog__filters" (ngSubmit)="load()" role="search">
        <label>
          Period
          <select name="days" [(ngModel)]="days" (ngModelChange)="load()">
            @for (p of periods; track p.value) {
              <option [ngValue]="p.value">{{ p.label }}</option>
            }
          </select>
        </label>
        <label>
          Where
          <select name="source" [(ngModel)]="source" (ngModelChange)="load()">
            <option value="">Everywhere</option>
            <option value="server">Forge server</option>
            <option value="app">App crashes</option>
          </select>
        </label>
        @if (platform()) {
          <label>
            Organization
            <select name="tenant" [(ngModel)]="tenant" (ngModelChange)="load()">
              <option value="">All organizations</option>
              <option value="none">No organization (signed out)</option>
              @for (t of page()?.tenants ?? []; track t.id) {
                <option [value]="t.id">{{ t.number || t.id }} · {{ t.name }}</option>
              }
            </select>
          </label>
        }
        <label class="elog__q">
          Search
          <input name="q" type="search" [(ngModel)]="q" placeholder="Message, page or request ID" />
        </label>
        <button type="submit" class="sf-btn sf-btn--secondary sf-btn--sm">Search</button>
      </form>

      @if (error()) {
        <p class="elog__error" role="alert">{{ error() }}</p>
      } @else if (page(); as p) {
        @if (p.results.length === 0) {
          <p class="elog__empty">No errors in this period. Nice.</p>
        } @else {
          <ul class="elog__list" role="list">
            @for (e of p.results; track e.id) {
              <li class="elog__item" [class.elog__item--open]="openId() === e.id">
                <button
                  type="button"
                  class="elog__row"
                  [attr.aria-expanded]="openId() === e.id"
                  (click)="toggle(e)"
                >
                  <span class="elog__when">{{ e.occurredAt | date: 'MMM d, h:mm:ss a' }}</span>
                  <span class="elog__what">
                    <span class="elog__type">{{ e.errorType }}</span>
                    {{ e.message || 'No message' }}
                  </span>
                  <span class="elog__meta">
                    <span class="elog__badge" [class.elog__badge--server]="e.source === 'server'">
                      {{ appLabel(e.app) }}
                    </span>
                    @if (platform()) {
                      <span
                        >{{ e.tenantNumber || e.tenantId || 'No organization' }}
                        @if (e.tenantName) {
                          · {{ e.tenantName }}
                        }
                      </span>
                    }
                    <span>{{ e.path || 'Unknown page' }}</span>
                    <span>{{ e.member?.name ?? 'Signed out' }}</span>
                  </span>
                </button>
                @if (openId() === e.id) {
                  <dl class="elog__detail">
                    <dt>When</dt>
                    <dd>{{ e.occurredAt | date: 'medium' }}</dd>
                    @if (e.method || e.statusCode) {
                      <dt>Request</dt>
                      <dd>
                        {{ e.method }} {{ e.path }} {{ e.statusCode ? '→ ' + e.statusCode : '' }}
                      </dd>
                    }
                    @if (e.requestId) {
                      <dt>Request ID</dt>
                      <dd class="elog__mono">{{ e.requestId }}</dd>
                    }
                    <dt>Device</dt>
                    <dd>{{ e.userAgent || 'Unknown' }}</dd>
                    <dt>Error ID</dt>
                    <dd class="elog__mono">{{ e.id }}</dd>
                  </dl>
                  <button
                    type="button"
                    class="sf-btn sf-btn--secondary sf-btn--sm"
                    (click)="copy(e)"
                  >
                    {{ copied() === e.id ? 'Copied' : 'Copy for support' }}
                  </button>
                  @if (p.canSeeDetail) {
                    @if (detail() !== null) {
                      <pre class="elog__trace">{{
                        detail() || 'No technical detail was recorded.'
                      }}</pre>
                    } @else {
                      <p>Loading technical detail…</p>
                    }
                  }
                }
              </li>
            }
          </ul>
          @if (p.count > p.results.length + offset) {
            <p class="elog__more">
              Showing {{ offset + 1 }}–{{ offset + p.results.length }} of {{ p.count }}.
              <button type="button" class="sf-btn sf-btn--secondary sf-btn--sm" (click)="next()">
                Older errors
              </button>
            </p>
          }
          @if (offset > 0) {
            <button type="button" class="sf-btn sf-btn--secondary sf-btn--sm" (click)="first()">
              Back to newest
            </button>
          }
        }
      } @else {
        <p>Loading…</p>
      }
    </section>
  `,
  styleUrl: './error-log.component.css',
})
export class ErrorLogComponent implements OnInit {
  private readonly api = inject(ErrorLogService);

  /** Platform console: every organization, a filter by organization, tracebacks. */
  readonly platform = input(false, { transform: (v: boolean | undefined) => v ?? false });
  readonly lede = input(LEDE, { transform: (v: string | undefined) => v || LEDE });

  protected readonly periods = PERIODS;
  protected readonly page = signal<ErrorLogPage | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly openId = signal<string | null>(null);
  protected readonly detail = signal<string | null>(null);
  protected readonly copied = signal<string | null>(null);
  protected days = 7;
  protected source: ErrorSource | '' = '';
  protected tenant = '';
  protected q = '';
  protected offset = 0;

  ngOnInit(): void {
    void this.load();
  }

  protected appLabel(app: string): string {
    return ERROR_APP_LABELS[app] ?? app;
  }

  protected async load(keepOffset = false): Promise<void> {
    if (!keepOffset) this.offset = 0;
    this.error.set(null);
    this.openId.set(null);
    try {
      this.page.set(
        await this.api.list({
          days: this.days,
          source: this.source,
          tenant: this.tenant,
          q: this.q.trim(),
          offset: this.offset,
        }),
      );
    } catch (err) {
      this.error.set(adminErrorMessage(err, "Couldn't load the error log."));
    }
  }

  protected next(): void {
    this.offset += this.page()?.results.length ?? 0;
    void this.load(true);
  }

  protected first(): void {
    void this.load();
  }

  protected async toggle(event: ErrorEvent): Promise<void> {
    if (this.openId() === event.id) {
      this.openId.set(null);
      return;
    }
    this.openId.set(event.id);
    this.detail.set(null);
    if (!this.page()?.canSeeDetail) return;
    try {
      const full = await this.api.get(event.id);
      if (this.openId() === event.id) this.detail.set(full.detail ?? '');
    } catch {
      this.detail.set('Could not load the technical detail.');
    }
  }

  protected async copy(e: ErrorEvent): Promise<void> {
    const text = [
      `Error ID: ${e.id}`,
      `When: ${e.occurredAt}`,
      `Where: ${this.appLabel(e.app)} ${e.method} ${e.path}`.trim(),
      `Error: ${e.errorType}: ${e.message}`,
      e.requestId ? `Request ID: ${e.requestId}` : '',
    ]
      .filter(Boolean)
      .join('\n');
    try {
      await navigator.clipboard.writeText(text);
      this.copied.set(e.id);
    } catch {
      this.copied.set(null);
    }
  }
}
