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
import { Router, RouterLink } from '@angular/router';
import { adminErrorMessage } from './admin-api';
import {
  IDEA_STATUS_HELP,
  type IdeaComment,
  type IdeaDetail,
  type IdeaModeration,
  type IdeaStatus,
  IdeasService,
} from './ideas-api';
import { SAFETY_REMINDER } from './ideas-safety';
import { IdeaStatusComponent } from './ideas-status.component';
import { orDefault } from './support-inputs';

const STATUSES: { value: IdeaStatus; label: string }[] = [
  { value: 'new', label: 'New' },
  { value: 'under_review', label: 'Under review' },
  { value: 'planned', label: 'Planned' },
  { value: 'done', label: 'Done' },
  { value: 'not_now', label: 'Not now' },
];

/**
 * One idea: the post, the company's response, votes and comments.
 *
 * The same page serves three people:
 * - anyone at the company (vote, comment, optionally anonymously);
 * - the author (also edit or withdraw while the idea is still New);
 * - an admin (also the "Manage this idea" panel: status, response, hide, merge, and
 *   hiding single comments). The panel sends one request, so "Planned + here's why"
 *   reaches the author as one email.
 */
@Component({
  selector: 'assurance-idea-detail',
  standalone: true,
  imports: [DatePipe, FormsModule, RouterLink, IdeaStatusComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="idetail">
      <a class="ideas__back" [routerLink]="backLink()">← {{ backLabel() }}</a>
      @if (error()) {
        <p class="ideas__error" role="alert">{{ error() }}</p>
      }
      @if (detail(); as d) {
        @let i = d.suggestion;
        <article class="idetail__post">
          <div class="idetail__head">
            <button
              type="button"
              class="ivote ivote--big"
              [class.ivote--on]="i.voted"
              [attr.aria-pressed]="i.voted"
              [attr.aria-label]="
                (i.voted ? 'Remove your vote, ' : 'Vote for this idea, ') +
                i.voteCount +
                (i.voteCount === 1 ? ' vote' : ' votes')
              "
              [disabled]="!canVote() || busy()"
              (click)="toggleVote()"
            >
              <span aria-hidden="true">▲</span>
              <span class="ivote__n">{{ i.voteCount }}</span>
            </button>
            <div>
              <p class="idetail__num">
                Idea #{{ i.number }} · {{ i.categoryLabel }}
                @if (d.canModerate && i.tenantId) {
                  · {{ i.tenantId }}
                }
              </p>
              @if (editing()) {
                <h1 class="sf-visually-hidden">Edit your idea</h1>
              } @else {
                <h1>{{ i.title }}</h1>
              }
              <p class="idetail__meta">
                <assurance-idea-status [status]="i.status" [label]="i.statusLabel" />
                <span>{{ i.author.name }}</span>
                <span>{{ i.createdAt | date: 'MMM d, y' }}</span>
                @if (i.location) {
                  <span>{{ i.location }}</span>
                }
              </p>
            </div>
          </div>

          <p class="idetail__help">{{ statusHelp() }}</p>
          @if (i.category === 'safety') {
            <p class="icard__safety">{{ safetyReminder }}</p>
          }
          @if (i.hidden) {
            <p class="idetail__notice" role="status">
              An admin took this idea off the board, so only you and the admins can see it.
              @if (i.hiddenReason) {
                Reason: {{ i.hiddenReason }}
              }
            </p>
          }
          @if (i.mergedInto; as m) {
            <p class="idetail__notice" role="status">
              This is the same idea as
              <a [routerLink]="[detailBase(), m.id]">#{{ m.number }}</a
              >, so the two were joined. Votes moved there. Follow #{{ m.number }} for news.
            </p>
          }

          @if (editing()) {
            <form class="inew__form" (ngSubmit)="saveEdit()">
              <label class="inew__field">
                Title
                <input name="title" [(ngModel)]="editTitle" maxlength="150" required />
              </label>
              <label class="inew__field">
                Tell us more
                <textarea
                  name="body"
                  rows="6"
                  maxlength="3000"
                  [(ngModel)]="editBody"
                  required
                ></textarea>
              </label>
              <label class="inew__field">
                <span>Where? <span class="inew__optional">(optional)</span></span>
                <input name="location" [(ngModel)]="editLocation" maxlength="120" />
              </label>
              <div class="inew__actions">
                <button type="submit" class="sf-btn sf-btn--primary" [disabled]="busy()">
                  Save changes
                </button>
                <button type="button" class="sf-btn sf-btn--secondary" (click)="editing.set(false)">
                  Cancel
                </button>
              </div>
            </form>
          } @else {
            <p class="idetail__body">{{ i.body }}</p>
            @if (i.canEdit) {
              <div class="idetail__own">
                <button
                  type="button"
                  class="sf-btn sf-btn--secondary sf-btn--sm"
                  (click)="startEdit()"
                >
                  Edit
                </button>
                <button
                  type="button"
                  class="sf-btn sf-btn--secondary sf-btn--sm"
                  [disabled]="busy()"
                  (click)="withdraw()"
                >
                  {{ confirmWithdraw() ? 'Tap again to delete it' : 'Withdraw' }}
                </button>
                <span class="idetail__own-help"
                  >You can change your idea until your company starts on it.</span
                >
              </div>
            }
          }
          @if (i.mergedFrom?.length) {
            <p class="idetail__merged">Also posted as {{ mergedList() }} (joined here).</p>
          }
        </article>

        @if (i.response) {
          <aside class="idetail__response" aria-label="Response from your company">
            <p class="idetail__response-who">
              Response · {{ i.responseBy }} · {{ i.respondedAt | date: 'MMM d, y' }}
            </p>
            <p>{{ i.response }}</p>
          </aside>
        }

        @if (d.canModerate) {
          <form class="imod" (ngSubmit)="saveModeration()" data-testid="moderate-panel">
            <h2>Manage this idea</h2>
            <label class="inew__field">
              Status
              <select name="mstatus" [(ngModel)]="modStatus">
                @for (s of statuses; track s.value) {
                  <option [value]="s.value">{{ s.label }}</option>
                }
              </select>
            </label>
            <label class="inew__field">
              Response everyone sees
              <textarea
                name="mresponse"
                rows="4"
                maxlength="3000"
                [(ngModel)]="modResponse"
                placeholder="What you'll do and when, or why not now"
              ></textarea>
            </label>
            <p class="imod__hint">
              Saving tells the person who posted it by email. Marking a named idea Done gives them
              XP.
            </p>
            <div class="inew__actions">
              <button type="submit" class="sf-btn sf-btn--primary" [disabled]="busy()">
                Save status and response
              </button>
            </div>

            <details class="imod__more">
              <summary>Join with another idea (duplicate)</summary>
              <label class="inew__field">
                The other idea’s number
                <input
                  name="mmerge"
                  type="number"
                  min="1"
                  inputmode="numeric"
                  [(ngModel)]="mergeInto"
                  placeholder="For example 14"
                />
              </label>
              <button
                type="button"
                class="sf-btn sf-btn--secondary"
                [disabled]="busy() || !mergeInto"
                (click)="merge()"
              >
                Join into #{{ mergeInto || '…' }}
              </button>
            </details>
            <details class="imod__more">
              <summary>
                {{ i.hidden ? 'Put it back on the board' : 'Take it off the board' }}
              </summary>
              @if (!i.hidden) {
                <label class="inew__field">
                  Reason (only the person who posted it sees this)
                  <input name="mreason" [(ngModel)]="hideReason" maxlength="300" />
                </label>
              }
              <button
                type="button"
                class="sf-btn sf-btn--secondary"
                [disabled]="busy()"
                (click)="setHidden(!i.hidden)"
              >
                {{ i.hidden ? 'Show it again' : 'Hide this idea' }}
              </button>
            </details>
          </form>
        }

        <h2 class="idetail__h2">Comments</h2>
        @if (d.comments.length === 0) {
          <p class="idetail__nocomments">No comments yet.</p>
        }
        <ol class="icomments" aria-label="Comments">
          @for (c of d.comments; track c.id) {
            <li
              class="icomment"
              [class.icomment--staff]="c.staff"
              [class.icomment--event]="!c.body"
              [class.icomment--hidden]="c.hidden"
            >
              @if (c.body) {
                <p class="icomment__who">
                  {{ c.author.name }}
                  @if (c.staff) {
                    <span class="icomment__tag">Official</span>
                  }
                  · {{ c.createdAt | date: 'MMM d, h:mm a' }}
                  @if (c.hidden) {
                    · hidden
                  }
                </p>
                <p class="icomment__body">{{ c.body }}</p>
              }
              @if (c.statusChangeLabel) {
                <p class="icomment__status">{{ statusLine(c) }}</p>
              }
              @if (d.canModerate && c.body && !c.staff) {
                <button type="button" class="icomment__hide" (click)="toggleComment(c)">
                  {{ c.hidden ? 'Show comment' : 'Hide comment' }}
                </button>
              }
            </li>
          }
        </ol>

        @if (canComment()) {
          <form class="idetail__comment" (ngSubmit)="addComment()">
            <label for="idea-comment">{{
              d.canModerate ? 'Comment as your company' : 'Add a comment'
            }}</label>
            <textarea
              id="idea-comment"
              name="comment"
              rows="3"
              maxlength="2000"
              [(ngModel)]="comment"
              placeholder="Add a detail, or say why this matters to you"
            ></textarea>
            <div class="inew__actions">
              @if (!d.canModerate) {
                <label class="idetail__anon">
                  <input type="checkbox" name="anon" [(ngModel)]="commentAnonymous" />
                  Comment anonymously
                </label>
              }
              <button
                type="submit"
                class="sf-btn sf-btn--primary"
                [disabled]="busy() || !comment.trim()"
              >
                Post comment
              </button>
            </div>
          </form>
        }
      } @else if (!error()) {
        <p>Loading…</p>
      }
    </section>
  `,
  styleUrl: './ideas.css',
})
export class IdeaDetailComponent {
  private readonly api = inject(IdeasService);
  private readonly router = inject(Router);

  /** The idea's id from the route. */
  readonly id = input.required<string>();
  readonly backLink = input('/ideas', { transform: orDefault('/ideas') });
  readonly backLabel = input('Ideas', { transform: orDefault('Ideas') });
  /** Where idea links point (the merged-into link). */
  readonly detailBase = input('/ideas', { transform: orDefault('/ideas') });

  protected readonly statuses = STATUSES;
  protected readonly safetyReminder = SAFETY_REMINDER;
  protected readonly detail = signal<IdeaDetail | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly busy = signal(false);
  protected readonly editing = signal(false);
  protected readonly confirmWithdraw = signal(false);

  protected comment = '';
  protected commentAnonymous = false;
  protected editTitle = '';
  protected editBody = '';
  protected editLocation = '';
  protected modStatus: IdeaStatus = 'new';
  protected modResponse = '';
  protected mergeInto: number | null = null;
  protected hideReason = '';

  protected readonly statusHelp = computed(() => {
    const d = this.detail();
    return d ? IDEA_STATUS_HELP[d.suggestion.status] : '';
  });
  protected readonly mergedList = computed(() =>
    (this.detail()?.suggestion.mergedFrom ?? []).map((n) => `#${n}`).join(', '),
  );
  protected readonly canVote = computed(() => {
    const i = this.detail()?.suggestion;
    // Admins of other tenants (the console) can't vote; the server says so too.
    return !!i && !i.hidden && !i.mergedInto && i.status !== 'done' && i.status !== 'not_now';
  });
  protected readonly canComment = computed(() => {
    const d = this.detail();
    return !!d && (d.canModerate || (!d.suggestion.hidden && !d.suggestion.mergedInto));
  });

  constructor() {
    effect(() => void this.load(this.id()));
  }

  protected statusLine(c: IdeaComment): string {
    return c.body
      ? `Status changed to “${c.statusChangeLabel}”`
      : `${c.author.name} changed the status to “${c.statusChangeLabel}”`;
  }

  private async load(id: string): Promise<void> {
    this.error.set(null);
    try {
      const d = await this.api.get(id);
      this.detail.set(d);
      this.modStatus = d.suggestion.status;
      this.modResponse = d.suggestion.response ?? '';
    } catch (err) {
      this.error.set(
        adminErrorMessage(err, "Couldn't open this idea. It may have been withdrawn."),
      );
    }
  }

  /** Run a change, show any error, and keep the button disabled while it runs. */
  private async run(task: () => Promise<void>, failMessage: string): Promise<void> {
    if (this.busy()) return;
    this.busy.set(true);
    this.error.set(null);
    try {
      await task();
    } catch (err) {
      this.error.set(adminErrorMessage(err, failMessage));
    } finally {
      this.busy.set(false);
    }
  }

  protected toggleVote(): Promise<void> {
    return this.run(async () => {
      const d = this.detail();
      if (!d) return;
      const res = await this.api.vote(d.suggestion.id, !d.suggestion.voted);
      this.detail.set({
        ...d,
        suggestion: { ...d.suggestion, voted: res.voted, voteCount: res.voteCount },
      });
    }, "Couldn't save your vote. Try again.");
  }

  protected addComment(): Promise<void> {
    return this.run(async () => {
      const d = this.detail();
      const text = this.comment.trim();
      if (!d || !text) return;
      const c = await this.api.comment(d.suggestion.id, text, this.commentAnonymous);
      this.detail.set({
        ...d,
        comments: [...d.comments, c],
        suggestion: { ...d.suggestion, commentCount: d.suggestion.commentCount + 1 },
      });
      this.comment = '';
      this.commentAnonymous = false;
    }, "Couldn't post your comment. Try again.");
  }

  protected startEdit(): void {
    const i = this.detail()?.suggestion;
    if (!i) return;
    this.editTitle = i.title;
    this.editBody = i.body;
    this.editLocation = i.location;
    this.editing.set(true);
  }

  protected saveEdit(): Promise<void> {
    return this.run(async () => {
      const d = this.detail();
      if (!d) return;
      const updated = await this.api.edit(d.suggestion.id, {
        title: this.editTitle,
        body: this.editBody,
        location: this.editLocation,
      });
      this.detail.set({
        ...d,
        suggestion: { ...d.suggestion, ...updated, voted: d.suggestion.voted },
      });
      this.editing.set(false);
    }, "Couldn't save your changes.");
  }

  /** Two taps: the first arms the button, the second deletes (no browser dialogs). */
  protected withdraw(): Promise<void> {
    if (!this.confirmWithdraw()) {
      this.confirmWithdraw.set(true);
      return Promise.resolve();
    }
    return this.run(async () => {
      const d = this.detail();
      if (!d) return;
      await this.api.withdraw(d.suggestion.id);
      await this.router.navigate([this.backLink()]);
    }, "Couldn't withdraw it.");
  }

  private moderate(changes: IdeaModeration, failMessage: string): Promise<void> {
    return this.run(async () => {
      const d = this.detail();
      if (!d) return;
      await this.api.moderate(d.suggestion.id, changes);
      // Reload: a status change adds a note to the comments, a merge moves votes.
      await this.load(d.suggestion.id);
    }, failMessage);
  }

  protected saveModeration(): Promise<void> {
    return this.moderate(
      { status: this.modStatus, response: this.modResponse },
      "Couldn't save. Try again.",
    );
  }

  protected merge(): Promise<void> {
    if (!this.mergeInto) return Promise.resolve();
    return this.moderate({ mergeInto: Number(this.mergeInto) }, "Couldn't join the ideas.");
  }

  protected setHidden(hidden: boolean): Promise<void> {
    return this.moderate(
      { hidden, hiddenReason: hidden ? this.hideReason : '' },
      "Couldn't change that.",
    );
  }

  protected toggleComment(c: IdeaComment): Promise<void> {
    return this.run(async () => {
      const d = this.detail();
      if (!d) return;
      const updated = await this.api.hideComment(d.suggestion.id, c.id, !c.hidden);
      this.detail.set({
        ...d,
        comments: d.comments.map((x) => (x.id === c.id ? updated : x)),
      });
    }, "Couldn't change that comment.");
  }
}
