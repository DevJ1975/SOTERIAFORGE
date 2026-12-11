import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  SupportService,
  type SupportTicket,
  TicketStatusComponent,
  adminErrorMessage,
} from '@assurance/tenant';

/** The learner's Support page: their tickets, newest activity first, and a way to open one. */
@Component({
  selector: 'assurance-support',
  standalone: true,
  imports: [DatePipe, RouterLink, TicketStatusComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="support">
      <div class="support__bar">
        <h1>Support</h1>
        <a class="sf-btn sf-btn--primary" routerLink="/support/new">New ticket</a>
      </div>
      <p class="support__lede">
        Stuck on something? Open a ticket and the support team will answer here.
        <a routerLink="/support/guide">How support works (with pictures)</a>
      </p>
      @if (error()) {
        <p class="support__error" role="alert">{{ error() }}</p>
      } @else if (tickets(); as list) {
        @if (list.length === 0) {
          <div class="support__empty">
            <p><strong>No tickets yet.</strong></p>
            <p>When you open one, it shows up here with its number and status.</p>
          </div>
        } @else {
          <ul class="support__list" role="list">
            @for (t of list; track t.id) {
              <li>
                <a class="support__row" [routerLink]="['/support', t.number]">
                  <span class="support__top">
                    <span class="support__num">{{ t.number }}</span>
                    @if (t.unread) {
                      <span class="support__new">New reply</span>
                    }
                  </span>
                  <span class="support__subject">{{ t.subject }}</span>
                  <span class="support__meta">
                    <assurance-ticket-status [status]="t.status" [label]="t.statusLabel" />
                    <span>Updated {{ t.lastActivityAt | date: 'MMM d, h:mm a' }}</span>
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
  styleUrl: './support.component.css',
})
export class SupportComponent implements OnInit {
  private readonly api = inject(SupportService);
  protected readonly tickets = signal<SupportTicket[] | null>(null);
  protected readonly error = signal<string | null>(null);

  async ngOnInit(): Promise<void> {
    try {
      this.tickets.set(await this.api.myTickets());
    } catch (err) {
      this.error.set(adminErrorMessage(err, "Couldn't load your tickets."));
    }
  }
}
