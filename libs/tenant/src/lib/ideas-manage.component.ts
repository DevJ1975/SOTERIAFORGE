import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, OnInit, inject, input, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { adminErrorMessage } from './admin-api';
import {
  type IdeaCategory,
  type IdeaSort,
  type IdeaStatus,
  type IdeaStatusFilter,
  IdeasService,
  type IdeasManageList,
} from './ideas-api';
import { IdeaStatusComponent } from './ideas-status.component';
import { orDefault } from './support-inputs';

type View = 'board' | 'hidden';

const LEDE =
  'Ideas from your people. Open one to set its status, write a response everyone sees, join duplicates or take it off the board.';

const STATUS_FILTERS: { value: IdeaStatusFilter; label: string }[] = [
  { value: 'new', label: 'New (needs a look)' },
  { value: 'open', label: 'Still open' },
  { value: 'under_review', label: 'Under review' },
  { value: 'planned', label: 'Planned' },
  { value: 'done', label: 'Done' },
  { value: 'not_now', label: 'Not now' },
  { value: 'all', label: 'All' },
];

const CATEGORIES: { value: IdeaCategory | ''; label: string }[] = [
  { value: '', label: 'All topics' },
  { value: 'safety', label: 'Safety at my site' },
  { value: 'training', label: 'Training' },
  { value: 'workplace', label: 'Making work better' },
  { value: 'app', label: 'This app' },
];

/**
 * The admins' list of ideas, New first by default so nothing waits unseen. Tenant
 * admins see their company; the Soteria Forge console (superadmin) sees every
 * company and opens on "This app" feedback (`defaultCategory="app"`).
 *
 * Rows are cards (same as the support inbox) so it reads the same folded and open.
 */
@Component({
  selector: 'assurance-ideas-manage',
  standalone: true,
  imports: [DatePipe, FormsModule, RouterLink, IdeaStatusComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="ideas">
      <div class="ideas__bar">
        <h1>{{ heading() }}</h1>
        <a class="ideas__guide" [routerLink]="guideLink()">How to run the Ideas board</a>
      </div>
      <p class="ideas__lede">{{ lede() }}</p>

      <div class="ideas__tabs" role="tablist" aria-label="Which ideas">
        <button
          type="button"
          role="tab"
          [attr.aria-selected]="view() === 'board'"
          (click)="setView('board')"
        >
          On the board
        </button>
        <button
          type="button"
          role="tab"
          [attr.aria-selected]="view() === 'hidden'"
          (click)="setView('hidden')"
        >
          Hidden or joined
          @if (list()?.hiddenCount) {
            <span class="ideas__count">{{ list()?.hiddenCount }}</span>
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
          Status
          <select name="status" [(ngModel)]="status" (ngModelChange)="load()">
            @for (f of statusFilters; track f.value) {
              <option [value]="f.value">{{ f.label }}{{ countFor(f.value) }}</option>
            }
          </select>
        </label>
        <label>
          Topic
          <select name="category" [(ngModel)]="category" (ngModelChange)="load()">
            @for (c of categories; track c.value) {
              <option [value]="c.value">{{ c.label }}</option>
            }
          </select>
        </label>
        <label>
          Sort
          <select name="sort" [(ngModel)]="sort" (ngModelChange)="load()">
            <option value="top">Most votes</option>
            <option value="new">Newest</option>
            <option value="active">Recently active</option>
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
      } @else if (list(); as box) {
        @if (box.suggestions.length === 0) {
          <p class="ideas__empty">No ideas here.</p>
        } @else {
          <ul class="ideas__list" role="list">
            @for (i of box.suggestions; track i.id) {
              <li class="icard">
                <span class="ivote ivote--static" [attr.aria-label]="i.voteCount + ' votes'">
                  <span aria-hidden="true">▲</span>
                  <span class="ivote__n">{{ i.voteCount }}</span>
                </span>
                <a class="icard__main" [routerLink]="[ideaBase(), i.id]">
                  <span class="icard__top">
                    <span class="icard__num">#{{ i.number }}</span>
                    <span class="icard__cat" [attr.data-category]="i.category">{{
                      i.categoryLabel
                    }}</span>
                    @if (showTenant() && i.tenantId) {
                      <span class="icard__tenant">{{ i.tenantId }}</span>
                    }
                  </span>
                  <span class="icard__title">{{ i.title }}</span>
                  <span class="icard__meta">
                    <assurance-idea-status [status]="i.status" [label]="i.statusLabel" />
                    @if (i.hidden) {
                      <span class="icard__flag">Hidden</span>
                    }
                    @if (i.mergedInto; as m) {
                      <span class="icard__flag">Joined with #{{ m.number }}</span>
                    }
                    @if (!i.response && i.status !== 'new') {
                      <span class="icard__flag">No response yet</span>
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
export class IdeasManageComponent implements OnInit {
  private readonly api = inject(IdeasService);

  readonly heading = input('Ideas board', { transform: orDefault('Ideas board') });
  readonly lede = input(LEDE, { transform: orDefault(LEDE) });
  readonly ideaBase = input('/ideas', { transform: orDefault('/ideas') });
  readonly guideLink = input('/ideas/guide', { transform: orDefault('/ideas/guide') });
  /** The console sees several companies: show which one each idea is from. */
  readonly showTenant = input(false, { transform: (v: boolean | undefined) => v ?? false });
  /** The console opens on "This app" feedback. */
  readonly defaultCategory = input<IdeaCategory | '', IdeaCategory | '' | undefined>('', {
    transform: (v) => v ?? '',
  });

  protected readonly statusFilters = STATUS_FILTERS;
  protected readonly categories = CATEGORIES;
  protected readonly view = signal<View>('board');
  protected readonly list = signal<IdeasManageList | null>(null);
  protected readonly error = signal<string | null>(null);
  /** Phones only: whether the filter form is unfolded. */
  protected readonly filtersOpen = signal(false);
  protected status: IdeaStatusFilter = 'new';
  protected category: IdeaCategory | '' = '';
  protected sort: IdeaSort = 'top';
  protected q = '';

  ngOnInit(): void {
    this.category = this.defaultCategory();
    // App feedback is read as a running list, not a queue to empty.
    if (this.category === 'app') this.status = 'open';
    void this.load();
  }

  protected setView(view: View): void {
    if (this.view() === view) return;
    this.view.set(view);
    this.status = view === 'hidden' ? 'all' : 'new';
    void this.load();
  }

  protected countFor(filter: IdeaStatusFilter): string {
    const counts = this.list()?.counts;
    if (!counts || filter === 'all' || this.view() === 'hidden') return '';
    const n =
      filter === 'open'
        ? counts.new + counts.under_review + counts.planned
        : (counts[filter as IdeaStatus] ?? 0);
    return ` (${n})`;
  }

  protected async load(): Promise<void> {
    this.error.set(null);
    try {
      this.list.set(
        await this.api.manage({
          view: this.view(),
          status: this.status,
          category: this.category,
          sort: this.sort,
          q: this.q,
        }),
      );
    } catch (err) {
      this.error.set(adminErrorMessage(err, "Couldn't load ideas."));
    }
  }
}
