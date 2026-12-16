import { DatePipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { adminErrorMessage } from './admin-api';
import {
  type SupportMessage,
  SupportService,
  type SupportThread,
  TICKET_STATUS_HELP,
  type TicketStatus,
} from './support-api';
import { TicketStatusComponent } from './support-status.component';
import { orDefault } from './support-inputs';

const STAFF_STATUSES: { value: TicketStatus; label: string }[] = [
  { value: 'waiting', label: 'Waiting on learner' },
  { value: 'in_progress', label: 'Working on it' },
  { value: 'resolved', label: 'Resolved' },
  { value: 'open', label: 'Open' },
  { value: 'closed', label: 'Closed' },
];

/**
 * One ticket: its number, status, the conversation and a reply box. The same view
 * serves the learner (who can reply or close) and support staff (who also set the
 * status). Staff replies are on the right in ember, the learner's on the left.
 */
@Component({
  selector: 'assurance-support-thread',
  standalone: true,
  imports: [DatePipe, FormsModule, RouterLink, TicketStatusComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="sthread">
      <a class="sthread__back" [routerLink]="backLink()">← {{ backLabel() }}</a>
      @if (error()) {
        <p class="sthread__error" role="alert">{{ error() }}</p>
      }
      @if (thread(); as t) {
        <header class="sthread__head">
          <p class="sthread__number" data-testid="ticket-number">Ticket {{ t.ticket.number }}</p>
          <h1>{{ t.ticket.subject }}</h1>
          <p class="sthread__meta">
            <assurance-ticket-status [status]="t.ticket.status" [label]="t.ticket.statusLabel" />
            <span>{{ t.ticket.categoryLabel }}</span>
            @if (t.ticket.priority === 'high') {
              <span class="sthread__urgent">Stops work</span>
            }
            <span>Opened {{ t.ticket.createdAt | date: 'MMM d, y, h:mm a' }}</span>
          </p>
          @if (t.asStaff && t.ticket.requester; as r) {
            <p class="sthread__who">
              From <strong>{{ r.name }}</strong>
              @if (r.email) {
                · <a [href]="'mailto:' + r.email">{{ r.email }}</a>
              }
              @if (!r.email && r.username) {
                · username {{ r.username }} (no email: they see replies in the portal)
              }
              @if (t.ticket.tenantId) {
                · {{ t.ticket.tenantId }}
              }
            </p>
            @if (t.ticket.device) {
              <p class="sthread__device">Device: {{ t.ticket.device }}</p>
            }
          } @else {
            <p class="sthread__help">{{ statusHelp() }}</p>
          }
          <!-- A Report a problem ticket: where it came from. Staff get every captured
               fact and a link straight back to that page and slide. -->
          @if (t.ticket.report; as rep) {
            <div class="sthread__report" data-testid="problem-report">
              <p>
                <strong>{{ rep.reasonLabel }}</strong>
                @if (rep.where.length) {
                  · {{ rep.where.join(' · ') }}
                }
              </p>
              @if (t.asStaff) {
                @if (rep.details?.length) {
                  <ul>
                    @for (line of rep.details; track $index) {
                      <li>{{ line }}</li>
                    }
                  </ul>
                }
                @if (rep.spotUrl) {
                  <a
                    class="sf-btn sf-btn--secondary"
                    [href]="rep.spotUrl"
                    target="_blank"
                    rel="noopener"
                    data-testid="go-to-spot"
                    >Go to the spot</a
                  >
                }
              }
            </div>
          }
        </header>

        <ol class="sthread__msgs" aria-label="Conversation">
          @for (m of t.messages; track m.id) {
            <li class="smsg" [class.smsg--staff]="m.staff" [class.smsg--event]="!m.body">
              @if (m.body) {
                <p class="smsg__who">
                  {{ m.authorName }} · {{ m.createdAt | date: 'MMM d, h:mm a' }}
                </p>
                <p class="smsg__body">{{ m.body }}</p>
              }
              @if (m.statusChangeLabel) {
                <p class="smsg__status">
                  {{ statusLine(m) }}
                </p>
              }
            </li>
          }
        </ol>

        <form class="sthread__reply" (ngSubmit)="send()">
          <label for="sthread-reply">{{
            t.asStaff ? 'Reply to the learner' : 'Add a reply'
          }}</label>
          <textarea
            id="sthread-reply"
            name="body"
            rows="4"
            maxlength="5000"
            [(ngModel)]="body"
            [placeholder]="
              t.asStaff
                ? 'What to try, or what you need from them'
                : 'Answer a question, add a detail, or tell us it is fixed'
            "
          ></textarea>
          <div class="sthread__actions">
            @if (t.asStaff) {
              <label class="sthread__status">
                Then set status
                <select name="status" [(ngModel)]="staffStatus">
                  @for (s of staffStatuses; track s.value) {
                    <option [value]="s.value">{{ s.label }}</option>
                  }
                </select>
              </label>
              <button type="submit" class="sf-btn sf-btn--primary" [disabled]="busy()">
                {{ busy() ? 'Saving…' : body.trim() ? 'Send reply' : 'Change status' }}
              </button>
            } @else {
              <button
                type="submit"
                class="sf-btn sf-btn--primary"
                [disabled]="busy() || !body.trim()"
              >
                {{ busy() ? 'Sending…' : 'Send reply' }}
              </button>
              @if (t.ticket.status !== 'closed') {
                <button
                  type="button"
                  class="sf-btn sf-btn--secondary"
                  [disabled]="busy()"
                  (click)="close()"
                >
                  My problem is fixed, close it
                </button>
              }
            }
          </div>
        </form>
      } @else if (!error()) {
        <p>Loading…</p>
      }
    </section>
  `,
  styleUrl: './support-thread.component.css',
})
export class SupportThreadComponent {
  private readonly api = inject(SupportService);

  /** The ticket number from the route. */
  readonly number = input.required<string>();
  readonly backLink = input('/support', { transform: orDefault('/support') });
  readonly backLabel = input('All tickets', { transform: orDefault('All tickets') });

  protected readonly thread = signal<SupportThread | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly busy = signal(false);
  protected body = '';
  protected staffStatus: TicketStatus = 'waiting';
  protected readonly staffStatuses = STAFF_STATUSES;

  protected readonly statusHelp = computed(() => {
    const t = this.thread();
    return t ? TICKET_STATUS_HELP[t.ticket.status] : '';
  });

  constructor() {
    effect(() => void this.load(this.number()));
  }

  protected statusLine(m: SupportMessage): string {
    return m.body
      ? `Status changed to “${m.statusChangeLabel}”`
      : `${m.authorName} changed the status to “${m.statusChangeLabel}”`;
  }

  private async load(number: string): Promise<void> {
    this.error.set(null);
    try {
      const t = await this.api.thread(number);
      this.thread.set(t);
      if (t.asStaff) this.staffStatus = t.ticket.status === 'resolved' ? 'resolved' : 'waiting';
    } catch (err) {
      this.error.set(adminErrorMessage(err, "Couldn't load this ticket. Check the number."));
    }
  }

  protected async send(): Promise<void> {
    const t = this.thread();
    if (!t || this.busy()) return;
    const text = this.body.trim();
    if (!t.asStaff && !text) return;
    await this.post(text, t.asStaff ? this.staffStatus : undefined);
  }

  protected async close(): Promise<void> {
    await this.post(this.body.trim(), 'closed');
  }

  private async post(text: string, status?: TicketStatus): Promise<void> {
    const t = this.thread();
    if (!t) return;
    this.busy.set(true);
    this.error.set(null);
    try {
      const res = await this.api.reply(t.ticket.number, text, status);
      this.thread.set({
        ...t,
        ticket: { ...t.ticket, ...res.ticket },
        messages: res.message ? [...t.messages, res.message] : t.messages,
      });
      this.body = '';
    } catch (err) {
      this.error.set(adminErrorMessage(err, "Couldn't send that. Try again."));
    } finally {
      this.busy.set(false);
    }
  }
}
