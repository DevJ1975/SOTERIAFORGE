import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import {
  AnnouncementsApi,
  apiErrorMessage,
  type AnnouncementInput,
  type PlatformSend,
} from '@assurance/lms-core';
import { TenantsService, type TenantRow } from '../services/tenants.service';

/** The first field error of a DRF 400, or null. */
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

function blank(): AnnouncementInput {
  return { title: '', body: '', link: '', audience: 'everyone', push: true };
}

/**
 * Soteria Forge to its customers: one message copied into every active company (or the
 * ones ticked), shown in each person's Messages as "From Soteria Forge" and, with push
 * on, as a notification. Used for app updates, planned downtime and new courses.
 */
@Component({
  selector: 'assurance-superadmin-announcements',
  standalone: true,
  imports: [FormsModule, RouterLink, DatePipe, ButtonModule, InputTextModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="pa">
      <a routerLink="/">Back to console</a>
      <h1>Announcements to companies</h1>
      <p>
        Send one message to every company, or only the ones you tick. People see it in Messages in
        the Forge app marked "From Soteria Forge". Use the notification sparingly: it reaches every
        phone and iPad with the app.
      </p>

      @if (error()) {
        <p role="alert" class="pa__error">{{ error() }}</p>
      }
      @if (notice()) {
        <p role="status">{{ notice() }}</p>
      }

      <form (ngSubmit)="send()" class="pa__form">
        <label class="pa__field">
          <span>Title</span>
          <input pInputText name="title" maxlength="120" required [(ngModel)]="form.title" />
        </label>
        <label class="pa__field">
          <span>Message</span>
          <textarea
            name="body"
            rows="4"
            maxlength="1000"
            required
            [(ngModel)]="form.body"
          ></textarea>
        </label>
        <label class="pa__field">
          <span>Link (optional, https://)</span>
          <input pInputText name="link" type="url" maxlength="500" [(ngModel)]="form.link" />
        </label>
        <label class="pa__field">
          <span>Who in each company</span>
          <select name="audience" [(ngModel)]="form.audience">
            <option value="everyone">Everyone</option>
            <option value="learners">Learners only</option>
            <option value="staff">Admins and instructors only</option>
          </select>
        </label>
        <fieldset class="pa__companies">
          <legend>Companies</legend>
          <label class="pa__check">
            <input type="radio" name="scope" [value]="'all'" [(ngModel)]="scope" />
            <span>Every active company</span>
          </label>
          <label class="pa__check">
            <input type="radio" name="scope" [value]="'some'" [(ngModel)]="scope" />
            <span>Only the ones I tick</span>
          </label>
          @if (scope === 'some') {
            @for (tenant of tenants(); track tenant.id) {
              <label class="pa__check pa__tenant">
                <input
                  type="checkbox"
                  [name]="'t-' + tenant.id"
                  [checked]="picked.has(tenant.id)"
                  (change)="toggle(tenant.id)"
                />
                <span>{{ tenant.name }} ({{ tenant.id }})</span>
              </label>
            }
          }
        </fieldset>
        <label class="pa__check">
          <input type="checkbox" name="push" [(ngModel)]="form.push" />
          <span>Send as a notification too</span>
        </label>
        <p-button
          type="submit"
          label="Send"
          [loading]="busy()"
          [disabled]="
            busy() ||
            !form.title.trim() ||
            !form.body.trim() ||
            (scope === 'some' && picked.size === 0)
          "
        />
      </form>

      <h2>Sent from Forge</h2>
      @if (sends(); as list) {
        @if (list.length === 0) {
          <p>Nothing sent yet.</p>
        }
        <ul class="pa__list">
          @for (row of list; track row.batch) {
            <li>
              <strong>{{ row.title }}</strong>
              <p>{{ row.body }}</p>
              <small>
                {{ row.createdAt | date: 'medium' }} · {{ row.companies }}
                {{ row.companies === 1 ? 'company' : 'companies' }}
                @if (row.sentPush) {
                  · notified {{ row.pushedTo }}
                }
              </small>
            </li>
          }
        </ul>
      } @else if (!error()) {
        <p role="status">Loading…</p>
      }
    </section>
  `,
  styles: [
    `
      .pa {
        max-width: 44rem;
        margin: 2rem auto;
        padding: 0 1rem;
      }
      .pa__form {
        display: grid;
        gap: 12px;
        justify-items: start;
      }
      .pa__field {
        display: grid;
        gap: 4px;
        width: 100%;
      }
      .pa__field input,
      .pa__field textarea,
      .pa__field select {
        width: 100%;
        font: inherit;
      }
      .pa__companies {
        border: 1px solid var(--assurance-color-border, #d0d5dd);
        border-radius: 8px;
        padding: 8px 14px;
        display: grid;
        gap: 6px;
        width: 100%;
      }
      .pa__check {
        display: flex;
        gap: 10px;
      }
      .pa__tenant {
        margin-left: 24px;
      }
      .pa__error {
        color: var(--assurance-color-danger, #b42318);
      }
      .pa__list {
        list-style: none;
        padding: 0;
        display: grid;
        gap: 12px;
      }
      .pa__list li {
        border: 1px solid var(--assurance-color-border, #d0d5dd);
        border-radius: 8px;
        padding: 10px 14px;
        overflow-wrap: anywhere;
      }
    `,
  ],
})
export class PlatformAnnouncementsComponent implements OnInit {
  private readonly api = inject(AnnouncementsApi);
  private readonly tenantsApi = inject(TenantsService);
  protected readonly sends = signal<PlatformSend[] | null>(null);
  protected readonly tenants = signal<TenantRow[]>([]);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected form = blank();
  protected scope: 'all' | 'some' = 'all';
  protected picked = new Set<string>();

  async ngOnInit(): Promise<void> {
    try {
      const [sends, tenants] = await Promise.all([
        this.api.platformSends(),
        this.tenantsApi.list(),
      ]);
      this.sends.set(sends);
      // Only active companies can receive one; the server skips the rest anyway.
      this.tenants.set(tenants.filter((t) => t.status === 'active'));
    } catch (error) {
      this.error.set(apiErrorMessage(error, 'Announcements are unavailable right now.'));
    }
  }

  protected toggle(id: string): void {
    const next = new Set(this.picked);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    this.picked = next;
  }

  protected async send(): Promise<void> {
    if (this.busy()) return;
    // This reaches customers' phones across companies: one last look first.
    const where =
      this.scope === 'some'
        ? `${this.picked.size} ${this.picked.size === 1 ? 'company' : 'companies'}`
        : 'every active company';
    const how = this.form.push ? ' with a notification' : '';
    if (!window.confirm(`Send "${this.form.title.trim()}" to ${where}${how}?`)) return;
    this.busy.set(true);
    this.error.set('');
    this.notice.set('');
    try {
      const result = await this.api.sendToCompanies({
        ...this.form,
        title: this.form.title.trim(),
        body: this.form.body.trim(),
        link: this.form.link.trim(),
        tenants: this.scope === 'some' ? [...this.picked] : [],
      });
      this.notice.set(
        `Sent to ${result.companies} ${result.companies === 1 ? 'company' : 'companies'}` +
          (this.form.push ? `; ${result.pushedTo} people notified.` : '.'),
      );
      this.form = blank();
      this.picked = new Set();
      this.sends.set(await this.api.platformSends());
    } catch (error) {
      this.error.set(fieldError(error) ?? apiErrorMessage(error, 'The announcement was not sent.'));
    } finally {
      this.busy.set(false);
    }
  }
}
