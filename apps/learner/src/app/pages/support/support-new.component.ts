import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import {
  type NewTicket,
  type SupportOption,
  SupportService,
  type TicketCategory,
  adminErrorMessage,
} from '@assurance/tenant';

/** Open a ticket: topic, subject, what happened, and whether it stops their work. */
@Component({
  selector: 'assurance-support-new',
  standalone: true,
  imports: [FormsModule, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="snew">
      <a class="snew__back" routerLink="/support">← Support</a>
      <h1>New ticket</h1>
      <p class="snew__lede">
        Tell us what happened and we'll answer on this ticket. You'll get a ticket number that
        starts with your company's Tenant ID.
      </p>
      <form class="snew__form" (ngSubmit)="send()" #f="ngForm">
        <label for="snew-cat">Topic</label>
        <select id="snew-cat" name="category" [(ngModel)]="draft.category" required>
          @for (c of categories(); track c.value) {
            <option [value]="c.value">{{ c.label }}</option>
          }
        </select>

        <label for="snew-subject">Subject</label>
        <input
          id="snew-subject"
          name="subject"
          [(ngModel)]="draft.subject"
          required
          maxlength="200"
          placeholder="For example: Simulator stays on loading"
        />

        <label for="snew-body">What happened?</label>
        <textarea
          id="snew-body"
          name="body"
          rows="7"
          [(ngModel)]="draft.body"
          required
          maxlength="5000"
          placeholder="What were you doing, what did you expect, and what did you see? Copy any error message."
        ></textarea>

        <label class="snew__check">
          <input
            type="checkbox"
            name="high"
            [ngModel]="draft.priority === 'high'"
            (ngModelChange)="draft.priority = $event ? 'high' : 'normal'"
          />
          It stops my work (or my required training)
        </label>

        @if (error()) {
          <p class="snew__error" role="alert">{{ error() }}</p>
        }
        <button
          type="submit"
          class="sf-btn sf-btn--primary"
          [disabled]="busy() || !draft.subject.trim() || !draft.body.trim()"
        >
          {{ busy() ? 'Sending…' : 'Send ticket' }}
        </button>
      </form>
    </section>
  `,
  styles: [
    `
      .snew {
        max-width: 40rem;
        margin: 1.5rem auto;
        padding: 0 1rem;
      }
      .snew__back {
        display: inline-block;
        min-height: 44px;
        line-height: 44px;
        font-weight: 600;
      }
      .snew__lede {
        color: var(--sf-ink-2);
      }
      .snew__form {
        display: grid;
        gap: var(--sf-space-2);
      }
      .snew__form label {
        font-weight: var(--sf-weight-semibold);
        margin-top: var(--sf-space-2);
      }
      .snew__form input:not([type='checkbox']),
      .snew__form select,
      .snew__form textarea {
        width: 100%;
        box-sizing: border-box;
        min-height: 48px;
        padding: 0.6rem 0.75rem;
        border: 1.5px solid var(--sf-line);
        border-radius: var(--sf-radius-md);
        font: inherit;
        font-size: 16px;
        background: var(--sf-surface);
      }
      .snew__check {
        display: flex;
        gap: 0.6rem;
        align-items: center;
        min-height: 44px;
        font-weight: var(--sf-weight-regular) !important;
      }
      .snew__check input {
        width: 22px;
        height: 22px;
      }
      .snew__form .sf-btn {
        margin-top: var(--sf-space-3);
        justify-self: start;
      }
      .snew__error {
        color: var(--sf-danger);
      }
    `,
  ],
})
export class SupportNewComponent implements OnInit {
  private readonly api = inject(SupportService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);

  protected readonly categories = signal<SupportOption<TicketCategory>[]>([
    { value: 'other', label: 'Something else' },
  ]);
  protected readonly busy = signal(false);
  protected readonly error = signal<string | null>(null);
  protected draft: NewTicket = { subject: '', body: '', category: 'other', priority: 'normal' };

  async ngOnInit(): Promise<void> {
    // "Ask a qualified person" on a lesson opens this form with the lesson named in the
    // subject (?subject=...&category=lesson), so the training team knows what it's about.
    const query = this.route.snapshot.queryParamMap;
    const subject = query.get('subject');
    if (subject) this.draft.subject = subject.slice(0, 200);
    const wanted = query.get('category');
    try {
      const options = await this.api.options();
      this.categories.set(options.categories);
      this.draft.category =
        options.categories.find((c) => c.value === wanted)?.value ??
        options.categories[0]?.value ??
        'other';
    } catch {
      // The fallback "Something else" still lets them send.
    }
  }

  protected async send(): Promise<void> {
    if (this.busy()) return;
    this.busy.set(true);
    this.error.set(null);
    try {
      const ticket = await this.api.open(this.draft);
      await this.router.navigate(['/support', ticket.number]);
    } catch (err) {
      this.error.set(adminErrorMessage(err, "Couldn't send your ticket. Try again."));
    } finally {
      this.busy.set(false);
    }
  }
}
