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
  type Announcement,
  type AnnouncementInput,
} from '@assurance/lms-core';

const AUDIENCES: Record<Announcement['audience'], string> = {
  everyone: 'Everyone',
  learners: 'Learners',
  staff: 'Admins and instructors',
};

/** The first field error of a DRF 400 (`{link: ['…']}` or `{detail: '…'}`), or null. */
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
 * Send a message to the people in this company. It shows in the app's Messages (and
 * the web app's) and, with "Send as a notification" on, pops up on phones and iPads
 * that have the Forge app. Tenant admins only; the server keeps a daily limit so
 * people don't learn to ignore the notifications.
 */
@Component({
  selector: 'assurance-admin-announcements',
  standalone: true,
  imports: [FormsModule, RouterLink, DatePipe, ButtonModule, InputTextModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="ann">
      <a routerLink="/">Back to admin</a>
      <h1>Announcements</h1>
      <p>
        Tell your people about a shutdown, a new course or a schedule change. It shows in Messages
        in the Forge app and, if you tick the box, pops up as a notification on their phone or iPad.
      </p>

      @if (error()) {
        <p role="alert" class="ann__error">{{ error() }}</p>
      }
      @if (notice()) {
        <p role="status">{{ notice() }}</p>
      }

      <form (ngSubmit)="send()" class="ann__form">
        <label class="ann__field">
          <span>Title</span>
          <input pInputText name="title" maxlength="120" required [(ngModel)]="form.title" />
        </label>
        <label class="ann__field">
          <span>Message</span>
          <textarea
            name="body"
            rows="4"
            maxlength="1000"
            required
            [(ngModel)]="form.body"
          ></textarea>
          <small>{{ form.body.length }} / 1000</small>
        </label>
        <label class="ann__field">
          <span>Link (optional, must start with https://)</span>
          <input
            pInputText
            name="link"
            type="url"
            inputmode="url"
            maxlength="500"
            [(ngModel)]="form.link"
            placeholder="https://"
          />
        </label>
        <label class="ann__field">
          <span>Who gets it</span>
          <select name="audience" [(ngModel)]="form.audience">
            <option value="everyone">Everyone</option>
            <option value="learners">Learners only</option>
            <option value="staff">Admins and instructors only</option>
          </select>
        </label>
        <label class="ann__check">
          <input type="checkbox" name="push" [(ngModel)]="form.push" />
          <span>Send as a notification too (people with the Forge app)</span>
        </label>
        <p-button
          type="submit"
          label="Send"
          [loading]="busy()"
          [disabled]="busy() || !form.title.trim() || !form.body.trim()"
        />
      </form>

      <h2>Sent</h2>
      @if (rows(); as list) {
        @if (list.length === 0) {
          <p>Nothing sent yet.</p>
        }
        <ul class="ann__list">
          @for (row of list; track row.id) {
            <li [class.ann__removed]="row.removed">
              <strong>{{ row.title }}</strong>
              @if (row.fromForge) {
                <span class="ann__tag">From Soteria Forge</span>
              }
              <p>{{ row.body }}</p>
              <small>
                {{ row.createdAt | date: 'medium' }} · {{ audience(row) }}
                @if (row.sentPush) {
                  · notified {{ row.pushedTo }} {{ row.pushedTo === 1 ? 'person' : 'people' }}
                }
                @if (row.removed) {
                  · removed
                }
              </small>
              @if (!row.removed && !row.fromForge) {
                <p-button
                  type="button"
                  label="Remove"
                  severity="danger"
                  [text]="true"
                  [disabled]="busy()"
                  (onClick)="remove(row)"
                />
              }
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
      .ann {
        max-width: 44rem;
        margin: 2rem auto;
        padding: 0 1rem;
      }
      .ann__form {
        display: grid;
        gap: 12px;
        justify-items: start;
      }
      .ann__field {
        display: grid;
        gap: 4px;
        width: 100%;
      }
      .ann__field input,
      .ann__field textarea,
      .ann__field select {
        width: 100%;
        font: inherit;
      }
      .ann__check {
        display: flex;
        gap: 10px;
      }
      .ann__error {
        color: var(--assurance-color-danger, #b42318);
      }
      .ann__list {
        list-style: none;
        padding: 0;
        display: grid;
        gap: 12px;
      }
      .ann__list li {
        border: 1px solid var(--assurance-color-border, #d0d5dd);
        border-radius: 8px;
        padding: 10px 14px;
        overflow-wrap: anywhere;
      }
      .ann__removed {
        opacity: 0.6;
      }
      .ann__tag {
        margin-left: 8px;
        font-size: 0.75rem;
        padding: 2px 6px;
        border-radius: 4px;
        background: var(--assurance-color-surface-2, #f2f4f7);
      }
    `,
  ],
})
export class AnnouncementsComponent implements OnInit {
  private readonly api = inject(AnnouncementsApi);
  protected readonly rows = signal<Announcement[] | null>(null);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected form = blank();

  async ngOnInit(): Promise<void> {
    await this.load();
  }

  protected audience(row: Announcement): string {
    return AUDIENCES[row.audience] ?? row.audience;
  }

  private async load(): Promise<void> {
    try {
      this.rows.set(await this.api.manage());
    } catch (error) {
      this.error.set(apiErrorMessage(error, 'Announcements are unavailable right now.'));
    }
  }

  protected async send(): Promise<void> {
    if (this.busy()) return;
    // A push can't be called back once it's on people's phones: one last look first.
    const who = AUDIENCES[this.form.audience].toLowerCase();
    const how = this.form.push ? 'as a notification and in Messages' : 'in Messages';
    if (!window.confirm(`Send "${this.form.title.trim()}" to ${who} ${how}?`)) return;
    this.busy.set(true);
    this.error.set('');
    this.notice.set('');
    try {
      const sent = await this.api.send({
        ...this.form,
        title: this.form.title.trim(),
        body: this.form.body.trim(),
        link: this.form.link.trim(),
      });
      this.notice.set(
        sent.sentPush
          ? `Sent. ${sent.pushedTo} ${sent.pushedTo === 1 ? 'person was' : 'people were'} notified; everyone sees it in Messages.`
          : 'Sent. Everyone sees it in Messages.',
      );
      this.form = blank();
      await this.load();
    } catch (error) {
      this.error.set(fieldError(error) ?? apiErrorMessage(error, 'The announcement was not sent.'));
    } finally {
      this.busy.set(false);
    }
  }

  protected async remove(row: Announcement): Promise<void> {
    if (this.busy()) return;
    if (!window.confirm(`Remove "${row.title}" from everyone's Messages?`)) return;
    this.busy.set(true);
    this.error.set('');
    this.notice.set('');
    try {
      await this.api.remove(row.id);
      // A notification already delivered stays on the phone; say so rather than
      // let the admin think it was recalled.
      this.notice.set('Removed from Messages. Notifications already delivered stay on phones.');
      await this.load();
    } catch (error) {
      this.error.set(apiErrorMessage(error, 'The announcement was not removed.'));
    } finally {
      this.busy.set(false);
    }
  }
}
