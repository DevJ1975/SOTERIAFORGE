import { DatePipe } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  computed,
  inject,
  input,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import { AnnouncementsApi, type ApiSentAnnouncement } from './announcements-api';

/**
 * Send an announcement to the app: a push notification to everyone it is for who has
 * the iPhone or iPad app, kept under the app's Updates screen for everyone else.
 * On the admin console it goes to this organization's members; on the superadmin
 * console (`platform`) to every member of every organization.
 */
@Component({
  selector: 'assurance-announcements',
  standalone: true,
  imports: [DatePipe, FormsModule, ButtonModule, InputTextModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="announce" aria-labelledby="announce-title">
      <h1 id="announce-title">Announcements</h1>
      <p class="announce__intro">{{ intro() }}</p>

      <form class="announce__form" (ngSubmit)="send()" novalidate>
        <label class="announce__field">
          <span>Title</span>
          <input
            pInputText
            name="title"
            maxlength="120"
            required
            [(ngModel)]="title"
            placeholder="Safety stand-down Friday"
          />
        </label>
        <label class="announce__field">
          <span>Message</span>
          <textarea
            name="body"
            rows="4"
            maxlength="500"
            required
            [(ngModel)]="body"
            placeholder="Every shift meets at dock 3 at 7am."
          ></textarea>
          <small>{{ body.length }}/500. The notification shows the first line or two.</small>
        </label>
        <label class="announce__field">
          <span>Link (optional)</span>
          <input
            pInputText
            name="url"
            type="url"
            maxlength="300"
            [(ngModel)]="url"
            placeholder="https://"
          />
        </label>

        @if (confirming()) {
          <p role="alert" class="announce__confirm">
            This sends a notification to {{ audienceLabel() }} now. It can't be taken back.
          </p>
          <p-button type="submit" label="Send now" [loading]="sending()" />
          <p-button
            type="button"
            label="Cancel"
            severity="secondary"
            [text]="true"
            (onClick)="confirming.set(false)"
          />
        } @else {
          <p-button type="submit" label="Send…" [disabled]="!title.trim() || !body.trim()" />
        }
        @if (error()) {
          <p role="alert" class="announce__error">{{ error() }}</p>
        }
        @if (sentNote()) {
          <p role="status" class="announce__sent">{{ sentNote() }}</p>
        }
      </form>

      <h2>Sent</h2>
      @if (history(); as rows) {
        @if (rows.length === 0) {
          <p>Nothing sent yet.</p>
        } @else {
          <ul class="announce__list">
            @for (a of rows; track a.id) {
              <li>
                <strong>{{ a.title }}</strong>
                <span class="announce__meta">
                  {{ a.createdAt | date: 'medium' }} · {{ a.sentBy || 'Unknown' }} · for
                  {{ a.audience }} people, pushed to {{ a.pushed }}
                </span>
                <p>{{ a.body }}</p>
                @if (a.url) {
                  <a [href]="a.url" target="_blank" rel="noopener">{{ a.url }}</a>
                }
              </li>
            }
          </ul>
        }
      } @else if (!loadError()) {
        <p role="status">Loading…</p>
      }
      @if (loadError()) {
        <p role="alert" class="announce__error">{{ loadError() }}</p>
      }
    </section>
  `,
  styles: [
    `
      .announce {
        max-width: 44rem;
      }
      .announce__form {
        display: grid;
        gap: 12px;
        margin-bottom: 24px;
      }
      .announce__field {
        display: grid;
        gap: 4px;
      }
      textarea {
        font: inherit;
        padding: 8px;
        border: 1px solid var(--assurance-color-border, #d0d5dd);
        border-radius: 6px;
      }
      .announce__error {
        color: var(--assurance-color-danger, #b42318);
      }
      .announce__confirm {
        font-weight: 600;
      }
      .announce__list {
        list-style: none;
        padding: 0;
        display: grid;
        gap: 16px;
      }
      .announce__meta {
        display: block;
        font-size: 0.875rem;
        color: var(--assurance-color-muted, #667085);
      }
    `,
  ],
})
export class AnnouncementsComponent implements OnInit {
  private readonly api = inject(AnnouncementsApi);
  /** Superadmin console: from Soteria Forge to everyone. */
  readonly platform = input(false);

  protected title = '';
  protected body = '';
  protected url = '';
  protected readonly confirming = signal(false);
  protected readonly sending = signal(false);
  protected readonly error = signal('');
  protected readonly sentNote = signal('');
  protected readonly history = signal<ApiSentAnnouncement[] | null>(null);
  protected readonly loadError = signal('');

  protected readonly intro = computed(() =>
    this.platform()
      ? 'News from Soteria Forge to every member of every organization: a notification on the iPhone and iPad app, and a card under Updates.'
      : 'News for everyone in your organization: a notification on the iPhone and iPad app, and a card under Updates for people who don’t have it.',
  );
  protected readonly audienceLabel = computed(() =>
    this.platform() ? 'every member of every organization' : 'everyone in your organization',
  );

  async ngOnInit(): Promise<void> {
    await this.load();
  }

  private async load(): Promise<void> {
    try {
      this.history.set(await this.api.list(this.platform()));
      this.loadError.set('');
    } catch {
      this.loadError.set('Announcements are unavailable right now.');
    }
  }

  protected async send(): Promise<void> {
    if (!this.title.trim() || !this.body.trim()) return;
    if (!this.confirming()) {
      this.confirming.set(true);
      this.sentNote.set('');
      return;
    }
    this.sending.set(true);
    this.error.set('');
    try {
      const sent = await this.api.send(
        { title: this.title.trim(), body: this.body.trim(), url: this.url.trim() },
        this.platform(),
      );
      this.sentNote.set(
        `Sent. ${sent.pushed} of ${sent.audience} people have the app and get a notification; everyone sees it under Updates.`,
      );
      this.title = '';
      this.body = '';
      this.url = '';
      this.confirming.set(false);
      await this.load();
    } catch (err) {
      this.error.set(messageFor(err));
    } finally {
      this.sending.set(false);
    }
  }
}

function messageFor(err: unknown): string {
  if (err instanceof HttpErrorResponse) {
    if (err.status === 429) return 'That’s the limit for today (20). Try again tomorrow.';
    if (err.status === 400) {
      const first = Object.values(err.error ?? {})[0];
      const text = Array.isArray(first) ? first[0] : first;
      if (typeof text === 'string') return text;
    }
    if (err.status === 403) return 'Only admins can send announcements.';
  }
  return 'The announcement could not be sent. Try again.';
}
