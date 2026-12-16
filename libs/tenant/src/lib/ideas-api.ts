import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';
import { firstValueFrom } from 'rxjs';

/*
 * The Ideas board (backend/apps/suggestions). People post ideas for their own company,
 * vote and comment; the company's admins set a status, answer, merge duplicates and
 * hide posts. Ideas are addressed by id (a UUID); `number` is the short "#12" people
 * use when they talk about one.
 *
 * Anonymous posts: the server never sends who wrote them, to anyone. `mine` is true
 * only for the author's own posts, so the author can still find them.
 */

export type IdeaCategory = 'safety' | 'training' | 'workplace' | 'app';
export type IdeaStatus = 'new' | 'under_review' | 'planned' | 'done' | 'not_now';
export type IdeaSort = 'top' | 'new' | 'active';
/** A status, `open` (not Done or Not now) or `all`. */
export type IdeaStatusFilter = IdeaStatus | 'open' | 'all';

export interface IdeaAuthor {
  anonymous: boolean;
  /** "Anonymous" for an anonymous post. */
  name: string;
}

export interface Idea {
  id: string;
  number: number;
  title: string;
  body: string;
  category: IdeaCategory;
  categoryLabel: string;
  location: string;
  status: IdeaStatus;
  statusLabel: string;
  author: IdeaAuthor;
  mine: boolean;
  voteCount: number;
  commentCount: number;
  voted: boolean;
  response: string | null;
  responseBy: string | null;
  respondedAt: string | null;
  hidden: boolean;
  /** Only sent to the author and admins. */
  hiddenReason: string | null;
  mergedInto: { id: string; number: number } | null;
  createdAt: string;
  lastActivityAt: string;
  /** The author's own list: an admin changed it since they last opened it. */
  hasUpdate: boolean;
  /** The author may still edit or withdraw it (it is New). */
  canEdit: boolean;
  /** Admin views only. */
  tenantId?: string;
  /** Detail view only: numbers of ideas merged into this one. */
  mergedFrom?: number[];
}

export interface IdeaComment {
  id: string;
  author: IdeaAuthor;
  mine: boolean;
  /** Written by an admin: an official answer. */
  staff: boolean;
  body: string;
  statusChange: IdeaStatus | null;
  statusChangeLabel: string | null;
  /** Only admins receive hidden comments. */
  hidden: boolean;
  createdAt: string;
}

export interface IdeaDetail {
  suggestion: Idea;
  comments: IdeaComment[];
  canModerate: boolean;
}

export interface IdeaOption<T extends string = string> {
  value: T;
  label: string;
}

export interface IdeaOptions {
  categories: IdeaOption<IdeaCategory>[];
  statuses: IdeaOption<IdeaStatus>[];
  canModerate: boolean;
  /** XP the author of a named idea earns when it is marked Done. */
  doneXp: number;
}

export interface NewIdea {
  title: string;
  body: string;
  category: IdeaCategory;
  location: string;
  anonymous: boolean;
}

export interface IdeaQuery {
  status?: IdeaStatusFilter;
  category?: IdeaCategory | '';
  sort?: IdeaSort;
  q?: string;
}

export interface IdeaModeration {
  status?: IdeaStatus;
  response?: string;
  hidden?: boolean;
  hiddenReason?: string;
  /** Number of the idea this one duplicates. */
  mergeInto?: number;
}

export interface IdeasManageList {
  suggestions: Idea[];
  counts: Record<IdeaStatus, number>;
  hiddenCount: number;
}

/** What each status means, in the words a worker would use. */
export const IDEA_STATUS_HELP: Record<IdeaStatus, string> = {
  new: 'Posted. Your company has not looked at it yet.',
  under_review: 'Your company is looking into it.',
  planned: 'Your company plans to do it.',
  done: 'Done. Thank you for the idea!',
  not_now: 'Not now. Read the response to see why.',
};

/** One line under each category on the "Post an idea" form. */
export const IDEA_CATEGORY_HELP: Record<IdeaCategory, string> = {
  safety: 'Something at your site that could be safer.',
  training: 'A course, lesson or topic you wish you had.',
  workplace: 'A better way to do the job, tools, layout or process.',
  app: 'Something about this app. Soteria Forge reads these too.',
};

@Injectable({ providedIn: 'root' })
export class IdeasService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  private url(path = ''): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(this.base, `/api/suggestions${path ? '/' + path : ''}`);
  }

  /** Query parameters, leaving out empty ones (the server treats them as "any"). */
  private params(query: Record<string, string | undefined>): HttpParams {
    let params = new HttpParams();
    for (const [key, value] of Object.entries(query)) {
      if (value != null && String(value).trim() !== '') params = params.set(key, String(value));
    }
    return params;
  }

  options(): Promise<IdeaOptions> {
    return firstValueFrom(this.http.get<IdeaOptions>(this.url('options')));
  }

  /** The company's board, or the caller's own ideas with `mine`. */
  board(query: IdeaQuery = {}, mine = false): Promise<Idea[]> {
    const params = this.params({ ...query, mine: mine ? '1' : undefined });
    return firstValueFrom(this.http.get<{ suggestions: Idea[] }>(this.url(), { params })).then(
      (r) => r.suggestions,
    );
  }

  post(idea: NewIdea): Promise<Idea> {
    return firstValueFrom(this.http.post<Idea>(this.url(), idea));
  }

  get(id: string): Promise<IdeaDetail> {
    return firstValueFrom(this.http.get<IdeaDetail>(this.url(encodeURIComponent(id))));
  }

  edit(id: string, changes: Partial<Omit<NewIdea, 'anonymous'>>): Promise<Idea> {
    return firstValueFrom(this.http.patch<Idea>(this.url(encodeURIComponent(id)), changes));
  }

  withdraw(id: string): Promise<void> {
    return firstValueFrom(this.http.delete<void>(this.url(encodeURIComponent(id))));
  }

  vote(id: string, vote: boolean): Promise<{ voted: boolean; voteCount: number }> {
    return firstValueFrom(
      this.http.post<{ voted: boolean; voteCount: number }>(
        this.url(`${encodeURIComponent(id)}/vote`),
        { vote },
      ),
    );
  }

  comment(id: string, body: string, anonymous: boolean): Promise<IdeaComment> {
    return firstValueFrom(
      this.http.post<IdeaComment>(this.url(`${encodeURIComponent(id)}/comments`), {
        body,
        anonymous,
      }),
    );
  }

  hideComment(id: string, commentId: string, hidden: boolean): Promise<IdeaComment> {
    return firstValueFrom(
      this.http.post<IdeaComment>(
        this.url(`${encodeURIComponent(id)}/comments/${encodeURIComponent(commentId)}/hide`),
        { hidden },
      ),
    );
  }

  moderate(id: string, changes: IdeaModeration): Promise<Idea> {
    return firstValueFrom(
      this.http.post<Idea>(this.url(`${encodeURIComponent(id)}/moderate`), changes),
    );
  }

  /** Admins: every idea (`view` = board, hidden or all) with counts per status. */
  manage(
    query: IdeaQuery & { view?: 'board' | 'hidden' | 'all'; tenant?: string } = {},
  ): Promise<IdeasManageList> {
    return firstValueFrom(
      this.http.get<IdeasManageList>(this.url('manage'), { params: this.params({ ...query }) }),
    );
  }
}
