import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, OnInit, inject, input, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { HttpClient, HttpParams } from '@angular/common/http';
import { firstValueFrom } from 'rxjs';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';

/** One row of `GET /api/audit` (backend/apps/audit/views.py). */
export interface AuditRow {
  id: number;
  at: string;
  action: string;
  tenant: string | null;
  actor: string | null;
  actorLabel: string | null;
  targetType: string;
  targetId: string;
  details: Record<string, unknown>;
  ip: string | null;
  userAgent: string;
  requestId: string;
}

interface AuditPage {
  next: string | null;
  previous: string | null;
  results: AuditRow[];
}

/**
 * The audit trail for admins (SOC 2 CC7.2): filter by action and date, page
 * through it, and export the filtered set as CSV for an evidence request. Tenant
 * admins see their tenant; on the superadmin console (`platform`) it can be
 * narrowed to platform-level events.
 */
@Component({
  selector: 'assurance-audit-log',
  standalone: true,
  imports: [DatePipe, FormsModule, ButtonModule, InputTextModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="audit" aria-labelledby="audit-title">
      <h1 id="audit-title">Audit log</h1>
      <p class="audit__intro">
        Every sign-in, permission change and sensitive action, newest first. Entries can't be edited
        or deleted.
      </p>

      <form class="audit__filters" (ngSubmit)="search()" novalidate>
        <div class="audit__field">
          <label for="audit-action">Action</label>
          <input
            pInputText
            id="audit-action"
            name="action"
            placeholder="e.g. auth. or member.role.set"
            [(ngModel)]="action"
          />
        </div>
        <div class="audit__field">
          <label for="audit-since">From</label>
          <input pInputText id="audit-since" name="since" type="date" [(ngModel)]="since" />
        </div>
        <div class="audit__field">
          <label for="audit-until">To</label>
          <input pInputText id="audit-until" name="until" type="date" [(ngModel)]="until" />
        </div>
        @if (platform()) {
          <label class="audit__check">
            <input type="checkbox" name="platformOnly" [(ngModel)]="platformOnly" />
            Platform events only
          </label>
        }
        <div class="audit__buttons">
          <p-button type="submit" label="Search" [loading]="loading()" />
          <p-button
            type="button"
            label="Export CSV"
            severity="secondary"
            [loading]="exporting()"
            (onClick)="exportCsv()"
          />
        </div>
      </form>

      <div aria-live="polite" class="audit__status">
        @if (error()) {
          <p class="audit__error" role="alert">{{ error() }}</p>
        }
      </div>

      <div class="audit__table-wrap">
        <table class="audit__table">
          <caption class="audit__sr">
            Audit entries
          </caption>
          <thead>
            <tr>
              <th scope="col">When</th>
              <th scope="col">Action</th>
              <th scope="col">Who</th>
              <th scope="col">Target</th>
              @if (platform()) {
                <th scope="col">Tenant</th>
              }
              <th scope="col">From</th>
              <th scope="col">Details</th>
            </tr>
          </thead>
          <tbody>
            @for (row of rows(); track row.id) {
              <tr>
                <td>{{ row.at | date: 'medium' }}</td>
                <td>
                  <code>{{ row.action }}</code>
                </td>
                <td>{{ row.actorLabel ?? 'system' }}</td>
                <td>{{ row.targetType }} {{ row.targetId }}</td>
                @if (platform()) {
                  <td>{{ row.tenant ?? 'platform' }}</td>
                }
                <td [title]="row.userAgent">{{ row.ip ?? '' }}</td>
                <td>
                  <code class="audit__details">{{ detailText(row) }}</code>
                </td>
              </tr>
            } @empty {
              <tr>
                <td [attr.colspan]="platform() ? 7 : 6">
                  {{ loading() ? 'Loading…' : 'No entries match.' }}
                </td>
              </tr>
            }
          </tbody>
        </table>
      </div>

      @if (next()) {
        <p-button label="Load more" severity="secondary" [loading]="loading()" (onClick)="more()" />
      }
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
      .audit {
        display: flex;
        flex-direction: column;
        gap: 1rem;
      }
      .audit__intro {
        margin: 0;
      }
      .audit__filters {
        display: flex;
        flex-wrap: wrap;
        align-items: flex-end;
        gap: 0.75rem;
      }
      .audit__field {
        display: flex;
        flex-direction: column;
        gap: 0.25rem;
      }
      .audit__field label {
        font-size: 0.875rem;
        font-weight: 500;
      }
      .audit__check {
        display: flex;
        align-items: center;
        gap: 0.4rem;
        min-height: 44px;
      }
      .audit__buttons {
        display: flex;
        gap: 0.5rem;
      }
      .audit__table-wrap {
        overflow-x: auto;
      }
      .audit__table {
        width: 100%;
        border-collapse: collapse;
        font-size: 0.875rem;
      }
      .audit__table th,
      .audit__table td {
        text-align: left;
        padding: 0.4rem 0.6rem;
        border-bottom: 1px solid var(--sf-border, #ddd);
        vertical-align: top;
      }
      .audit__details {
        white-space: pre-wrap;
        word-break: break-word;
      }
      .audit__error {
        color: var(--sf-danger, #b00020);
      }
      .audit__sr {
        position: absolute;
        width: 1px;
        height: 1px;
        overflow: hidden;
        clip: rect(0 0 0 0);
      }
    `,
  ],
})
export class AuditLogComponent implements OnInit {
  private readonly http = inject(HttpClient);
  private readonly env = inject(ASSURANCE_ENV);

  /** Superadmin console: show the tenant column and the platform-only filter. */
  readonly platform = input(false);

  protected action = '';
  protected since = '';
  protected until = '';
  protected platformOnly = false;

  protected readonly rows = signal<AuditRow[]>([]);
  protected readonly next = signal<string | null>(null);
  protected readonly loading = signal(false);
  protected readonly exporting = signal(false);
  protected readonly error = signal<string | null>(null);

  ngOnInit(): void {
    void this.search();
  }

  protected async search(): Promise<void> {
    await this.load(this.url('/api/audit'), this.params(), false);
  }

  protected async more(): Promise<void> {
    const next = this.next();
    if (next) await this.load(next, new HttpParams(), true);
  }

  protected async exportCsv(): Promise<void> {
    this.exporting.set(true);
    this.error.set(null);
    try {
      const blob = await firstValueFrom(
        this.http.get(this.url('/api/audit/export'), {
          params: this.params(),
          responseType: 'blob',
        }),
      );
      const link = document.createElement('a');
      link.href = URL.createObjectURL(blob);
      link.download = `audit-${new Date().toISOString().slice(0, 10)}.csv`;
      link.click();
      URL.revokeObjectURL(link.href);
    } catch {
      this.error.set("Couldn't export the audit log. Try again.");
    } finally {
      this.exporting.set(false);
    }
  }

  protected detailText(row: AuditRow): string {
    const keys = Object.keys(row.details ?? {});
    return keys.length ? JSON.stringify(row.details) : '';
  }

  private async load(url: string, params: HttpParams, append: boolean): Promise<void> {
    this.loading.set(true);
    this.error.set(null);
    try {
      const page = await firstValueFrom(this.http.get<AuditPage>(url, { params }));
      this.rows.set(append ? [...this.rows(), ...page.results] : page.results);
      this.next.set(page.next);
    } catch {
      this.error.set("Couldn't load the audit log.");
    } finally {
      this.loading.set(false);
    }
  }

  private params(): HttpParams {
    let params = new HttpParams();
    if (this.action.trim()) params = params.set('action', this.action.trim());
    if (this.since) params = params.set('since', this.since);
    if (this.until) params = params.set('until', this.until);
    if (this.platform() && this.platformOnly) params = params.set('scope', 'platform');
    return params;
  }

  private url(path: string): string {
    return forgeApiUrl(this.env.apiBaseUrl ?? '', path);
  }
}
