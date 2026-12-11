import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, OnInit, inject, input, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { adminErrorMessage } from './admin-api';
import { type InboxFilter, SupportService, type SupportInbox } from './support-api';
import { TicketStatusComponent } from './support-status.component';
import { orDefault } from './support-inputs';

const INBOX_LEDE =
  'Questions and problems from your learners. Reply here; they see it in their portal.';

const FILTERS: { value: InboxFilter; label: string }[] = [
  { value: 'active', label: 'Needs attention' },
  { value: 'open', label: 'Open' },
  { value: 'in_progress', label: 'Working on it' },
  { value: 'waiting', label: 'Waiting on learner' },
  { value: 'resolved', label: 'Resolved' },
  { value: 'closed', label: 'Closed' },
  { value: 'all', label: 'All' },
];

/**
 * Tickets to answer, newest activity first and "stops work" tickets on top. Tenant
 * admins see their tenant's; the Soteria Forge desk (superadmin) sees every tenant's.
 * Rows are cards, so it reads the same on a folded iPhone Duo and a desktop.
 */
@Component({
  selector: 'assurance-support-inbox',
  standalone: true,
  imports: [DatePipe, FormsModule, RouterLink, TicketStatusComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="sinbox">
      <div class="sinbox__bar">
        <h1>Support tickets</h1>
        <a class="sinbox__guide" [routerLink]="guideLink()">How to answer tickets</a>
      </div>
      <p class="sinbox__lede">{{ lede() }}</p>
      <form class="sinbox__filters" (ngSubmit)="load()" role="search">
        <label>
          Show
          <select name="status" [(ngModel)]="status" (ngModelChange)="load()">
            @for (f of filters; track f.value) {
              <option [value]="f.value">{{ f.label }}{{ countFor(f.value) }}</option>
            }
          </select>
        </label>
        <label class="sinbox__q">
          Search
          <input
            name="q"
            type="search"
            [(ngModel)]="q"
            placeholder="Ticket number, subject or name"
          />
        </label>
        <button type="submit" class="sf-btn sf-btn--secondary sf-btn--sm">Search</button>
      </form>
      @if (error()) {
        <p class="sinbox__error" role="alert">{{ error() }}</p>
      } @else if (inbox(); as box) {
        @if (box.tickets.length === 0) {
          <p class="sinbox__empty">No tickets here. Nice.</p>
        } @else {
          <ul class="sinbox__list" role="list">
            @for (t of box.tickets; track t.id) {
              <li>
                <a class="sinbox__row" [routerLink]="[ticketBase(), t.number]">
                  <span class="sinbox__num">{{ t.number }}</span>
                  <span class="sinbox__subject">
                    @if (t.priority === 'high') {
                      <span class="sinbox__urgent">Stops work ·</span>
                    }
                    {{ t.subject }}
                  </span>
                  <span class="sinbox__meta">
                    <assurance-ticket-status [status]="t.status" [label]="t.statusLabel" />
                    <span>{{ t.requester?.name }}</span>
                    @if (showTenant()) {
                      <span>{{ t.tenantId }}</span>
                    }
                    <span>{{ t.lastActivityAt | date: 'MMM d, h:mm a' }}</span>
                    <span>{{ t.messageCount }} msg</span>
                  </span>
                </a>
              </li>
            }
          </ul>
        }
      } @else {
        <p>Loading…</p>
      }
    </section>
  `,
  styleUrl: './support-inbox.component.css',
})
export class SupportInboxComponent implements OnInit {
  private readonly api = inject(SupportService);

  readonly ticketBase = input('/support', { transform: orDefault('/support') });
  readonly guideLink = input('/support/guide', { transform: orDefault('/support/guide') });
  /** The platform desk sees several tenants: show which one each ticket is from. */
  readonly showTenant = input(false, { transform: (v: boolean | undefined) => v ?? false });
  readonly lede = input(INBOX_LEDE, { transform: orDefault(INBOX_LEDE) });

  protected readonly filters = FILTERS;
  protected readonly inbox = signal<SupportInbox | null>(null);
  protected readonly error = signal<string | null>(null);
  protected status: InboxFilter = 'active';
  protected q = '';

  ngOnInit(): void {
    void this.load();
  }

  protected countFor(filter: InboxFilter): string {
    const counts = this.inbox()?.counts;
    if (!counts || filter === 'all') return '';
    const n =
      filter === 'active'
        ? counts.open + counts.in_progress + counts.waiting
        : (counts[filter] ?? 0);
    return ` (${n})`;
  }

  protected async load(): Promise<void> {
    this.error.set(null);
    try {
      this.inbox.set(await this.api.inbox(this.status, this.q));
    } catch (err) {
      this.error.set(adminErrorMessage(err, "Couldn't load tickets."));
    }
  }
}
