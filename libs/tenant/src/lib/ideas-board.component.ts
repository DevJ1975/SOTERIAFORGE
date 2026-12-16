import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { adminErrorMessage } from './admin-api';
import {
  type Idea,
  type IdeaCategory,
  type IdeaSort,
  type IdeaStatusFilter,
  IdeasService,
} from './ideas-api';
import { SAFETY_REMINDER } from './ideas-safety';
import { IdeaStatusComponent } from './ideas-status.component';

type Tab = 'board' | 'mine';

const CATEGORIES: { value: IdeaCategory | ''; label: string }[] = [
  { value: '', label: 'All topics' },
  { value: 'safety', label: 'Safety at my site' },
  { value: 'training', label: 'Training' },
  { value: 'workplace', label: 'Making work better' },
  { value: 'app', label: 'This app' },
];

const STATUSES: { value: IdeaStatusFilter; label: string }[] = [
  { value: 'all', label: 'Any status' },
  { value: 'open', label: 'Still open' },
  { value: 'new', label: 'New' },
  { value: 'under_review', label: 'Under review' },
  { value: 'planned', label: 'Planned' },
  { value: 'done', label: 'Done' },
  { value: 'not_now', label: 'Not now' },
];

const SORTS: { value: IdeaSort; label: string }[] = [
  { value: 'top', label: 'Most votes' },
  { value: 'new', label: 'Newest' },
  { value: 'active', label: 'Recently active' },
];

/**
 * The learner's Ideas board: everyone's ideas at their company (or just their own),
 * with a vote button on each card so voting doesn't need a page change.
 *
 * Cards stack in one column, so the same layout works on a folded iPhone Duo (466 pt)
 * and on a desktop; the filters wrap onto as many rows as they need.
 */
@Component({
  selector: 'assurance-ideas-board',
  standalone: true,
  imports: [DatePipe, FormsModule, RouterLink, IdeaStatusComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="ideas">
      <div class="ideas__bar">
        <h1>Ideas</h1>
        <a class="sf-btn sf-btn--primary" routerLink="/ideas/new" data-testid="post-idea"
          >Post an idea</a
        >
      </div>
      <p class="ideas__lede">
        Ideas from people at your company to make work safer and better. Vote for the ones you want,
        and follow what happens to them.
        <a routerLink="/ideas/guide">How the Ideas board works (with pictures)</a>
      </p>

      <div class="ideas__tabs" role="tablist" aria-label="Which ideas">
        <button
          type="button"
          role="tab"
          [attr.aria-selected]="tab() === 'board'"
          (click)="setTab('board')"
        >
          Everyone’s ideas
        </button>
        <button
          type="button"
          role="tab"
          [attr.aria-selected]="tab() === 'mine'"
          (click)="setTab('mine')"
        >
          My ideas
          @if (updates() > 0) {
            <span class="ideas__badge">{{ updates() }}</span>
          }
        </button>
      </div>

      <!-- On a phone the filters fold away behind this button (CSS shows it at <=30rem
           only), so the first screen shows ideas, not four dropdowns. -->
      <button
        type="button"
        class="ideas__filtertoggle"
        [attr.aria-expanded]="filtersOpen()"
        aria-controls="ideas-filters"
        (click)="filtersOpen.set(!filtersOpen())"
      >
        {{ filtersOpen() ? 'Hide filters' : 'Filter, sort and search' }}
      </button>
      <form
        id="ideas-filters"
        class="ideas__filters"
        [class.ideas__filters--closed]="!filtersOpen()"
        role="search"
        (ngSubmit)="load()"
      >
        <label>
          Topic
          <select name="category" [(ngModel)]="category" (ngModelChange)="load()">
            @for (c of categories; track c.value) {
              <option [value]="c.value">{{ c.label }}</option>
            }
          </select>
        </label>
        <label>
          Status
          <select name="status" [(ngModel)]="status" (ngModelChange)="load()">
            @for (s of statuses; track s.value) {
              <option [value]="s.value">{{ s.label }}</option>
            }
          </select>
        </label>
        <label>
          Sort
          <select name="sort" [(ngModel)]="sort" (ngModelChange)="load()">
            @for (s of sorts; track s.value) {
              <option [value]="s.value">{{ s.label }}</option>
            }
          </select>
        </label>
        <label class="ideas__q">
          Search
          <input name="q" type="search" [(ngModel)]="q" placeholder="Words or #number" />
        </label>
        <button type="submit" class="sf-btn sf-btn--secondary sf-btn--sm">Search</button>
      </form>

      @if (error()) {
        <p class="ideas__error" role="alert">{{ error() }}</p>
      } @else if (ideas(); as list) {
        @if (list.length === 0) {
          <div class="ideas__empty">
            @if (tab() === 'mine') {
              <p><strong>You haven’t posted an idea yet.</strong></p>
              <p>Got one? Small ideas count too.</p>
            } @else {
              <p><strong>No ideas here yet.</strong></p>
              <p>Be the first: tap Post an idea.</p>
            }
          </div>
        } @else {
          <ul class="ideas__list" role="list">
            @for (i of list; track i.id) {
              <li class="icard" [class.icard--muted]="i.hidden || i.mergedInto">
                <button
                  type="button"
                  class="ivote"
                  [class.ivote--on]="i.voted"
                  [attr.aria-pressed]="i.voted"
                  [attr.aria-label]="
                    (i.voted ? 'Remove your vote for ' : 'Vote for ') +
                    i.title +
                    ', ' +
                    i.voteCount +
                    (i.voteCount === 1 ? ' vote' : ' votes')
                  "
                  [disabled]="!canVote(i) || busy() === i.id"
                  (click)="toggleVote(i)"
                >
                  <span aria-hidden="true">▲</span>
                  <span class="ivote__n">{{ i.voteCount }}</span>
                </button>
                <a class="icard__main" [routerLink]="['/ideas', i.id]">
                  <span class="icard__top">
                    <span class="icard__num">#{{ i.number }}</span>
                    <span class="icard__cat" [attr.data-category]="i.category">{{
                      i.categoryLabel
                    }}</span>
                    @if (i.hasUpdate) {
                      <span class="icard__new">Update</span>
                    }
                  </span>
                  <span class="icard__title">{{ i.title }}</span>
                  @if (i.category === 'safety' && tab() === 'board') {
                    <span class="icard__safety">{{ safetyReminder }}</span>
                  }
                  <span class="icard__meta">
                    <assurance-idea-status [status]="i.status" [label]="i.statusLabel" />
                    @if (i.hidden) {
                      <span class="icard__flag">Taken off the board</span>
                    }
                    @if (i.mergedInto; as m) {
                      <span class="icard__flag">Joined with #{{ m.number }}</span>
                    }
                    <span>{{ i.author.name }}</span>
                    <span>{{ i.createdAt | date: 'MMM d' }}</span>
                    <span
                      >{{ i.commentCount }}
                      {{ i.commentCount === 1 ? 'comment' : 'comments' }}</span
                    >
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
  styleUrl: './ideas.css',
})
export class IdeasBoardComponent implements OnInit {
  private readonly api = inject(IdeasService);

  protected readonly categories = CATEGORIES;
  protected readonly statuses = STATUSES;
  protected readonly sorts = SORTS;
  protected readonly safetyReminder = SAFETY_REMINDER;

  protected readonly tab = signal<Tab>('board');
  protected readonly ideas = signal<Idea[] | null>(null);
  protected readonly error = signal<string | null>(null);
  /** Phones only: whether the filter form is unfolded. */
  protected readonly filtersOpen = signal(false);
  /** Id of the idea whose vote is being saved (stops double taps). */
  protected readonly busy = signal<string | null>(null);
  /** How many of my ideas have news (the badge on "My ideas"). */
  protected readonly updates = signal(0);

  protected category: IdeaCategory | '' = '';
  protected status: IdeaStatusFilter = 'all';
  protected sort: IdeaSort = 'top';
  protected q = '';

  ngOnInit(): void {
    void this.load();
    void this.countUpdates();
  }

  protected setTab(tab: Tab): void {
    if (this.tab() === tab) return;
    this.tab.set(tab);
    // My ideas reads best newest first; the board by votes.
    this.sort = tab === 'mine' ? 'new' : 'top';
    void this.load();
  }

  protected canVote(i: Idea): boolean {
    return !i.hidden && !i.mergedInto && i.status !== 'done' && i.status !== 'not_now';
  }

  protected async load(): Promise<void> {
    this.error.set(null);
    try {
      const query = { category: this.category, status: this.status, sort: this.sort, q: this.q };
      const list = await this.api.board(query, this.tab() === 'mine');
      this.ideas.set(list);
      if (this.tab() === 'mine') this.updates.set(list.filter((i) => i.hasUpdate).length);
    } catch (err) {
      this.error.set(adminErrorMessage(err, "Couldn't load the Ideas board."));
    }
  }

  private async countUpdates(): Promise<void> {
    try {
      const mine = await this.api.board({ sort: 'new' }, true);
      this.updates.set(mine.filter((i) => i.hasUpdate).length);
    } catch {
      // The badge is a nicety; the board itself reports load errors.
    }
  }

  protected async toggleVote(idea: Idea): Promise<void> {
    if (this.busy()) return;
    this.busy.set(idea.id);
    try {
      const res = await this.api.vote(idea.id, !idea.voted);
      this.ideas.update((list) =>
        (list ?? []).map((i) =>
          i.id === idea.id ? { ...i, voted: res.voted, voteCount: res.voteCount } : i,
        ),
      );
    } catch (err) {
      this.error.set(adminErrorMessage(err, "Couldn't save your vote. Try again."));
    } finally {
      this.busy.set(null);
    }
  }
}
