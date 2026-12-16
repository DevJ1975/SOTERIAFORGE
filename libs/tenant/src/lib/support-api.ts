import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';
import { firstValueFrom } from 'rxjs';

/*
 * Support tickets (backend/apps/support). Learners open tickets in the learner portal;
 * tenant admins and the Soteria Forge desk answer them. A ticket is addressed by its
 * number, which always starts with the tenant number: `482917-000012`.
 */

export type TicketStatus = 'open' | 'in_progress' | 'waiting' | 'resolved' | 'closed';
export type TicketCategory =
  | 'signing_in'
  | 'lesson'
  | 'app'
  | 'live_class'
  | 'certificates'
  | 'problem'
  | 'other';
export type TicketPriority = 'normal' | 'high';

export interface SupportOption<T extends string = string> {
  value: T;
  label: string;
}

export interface SupportOptions {
  categories: SupportOption<TicketCategory>[];
  priorities: SupportOption<TicketPriority>[];
  statuses: SupportOption<TicketStatus>[];
  /** True for tenant admins and superadmins (they answer tickets). */
  canAnswer: boolean;
  /** The one-tap reasons on the Report a problem sheet, with the server's labels. */
  reasons?: SupportOption<ProblemReason>[];
}

/** Why the learner tapped Report a problem (backend apps/support/models.ProblemReason). */
export type ProblemReason = 'wrong_answer' | 'words' | 'media' | 'stuck' | 'broken' | 'other';

/**
 * Where the learner was when they reported a problem. Collected from the page by
 * `collectReportContext`; the server keeps only these keys and looks the course and
 * lesson up itself (titles + content version), so the page can't misname them.
 */
export interface ProblemContext {
  app: 'learner' | 'admin' | 'ios';
  /** The page path only. Never the query string: it can hold sign-in tokens. */
  path?: string;
  pageTitle?: string;
  courseId?: string;
  lessonId?: string;
  slide?: number;
  slideCount?: number;
  slideId?: string;
  slideTitle?: string;
  question?: number;
  questionCount?: number;
  questionId?: string;
  questionText?: string;
  gameId?: string;
  gameTitle?: string;
  buildVersion?: string;
  appVersion?: string;
  screen?: string;
  lang?: string;
  online?: boolean;
}

export interface NewProblemReport {
  reason: ProblemReason;
  note?: string;
  /** It stops their work or required training (sorts first for support). */
  blocking?: boolean;
  context: ProblemContext;
}

/** What a problem ticket carries. Staff also get the details and the spot link. */
export interface ProblemReportInfo {
  reason: ProblemReason;
  reasonLabel: string;
  /** Course, lesson, slide... biggest first. */
  where: string[];
  context?: ProblemContext & Record<string, unknown>;
  /** One line per fact (course + content version, lesson, slide, device). */
  details?: string[];
  /** A link straight back to the page (and slide) it was reported from. */
  spotUrl?: string;
}

export interface SupportTicket {
  id: string;
  number: string;
  subject: string;
  category: TicketCategory;
  categoryLabel: string;
  priority: TicketPriority;
  status: TicketStatus;
  statusLabel: string;
  createdAt: string;
  lastActivityAt: string;
  resolvedAt: string | null;
  /** Learner view: support replied since they last opened it. */
  unread: boolean;
  messageCount?: number;
  /** Staff view only. */
  tenantId?: string;
  requester?: { id: string; name: string; email: string; username: string };
  device?: string;
  /** Problem reports only (category `problem`). */
  report?: ProblemReportInfo;
}

export interface SupportMessage {
  id: string;
  authorName: string;
  staff: boolean;
  body: string;
  statusChange: TicketStatus | null;
  statusChangeLabel: string | null;
  createdAt: string;
}

export interface SupportThread {
  ticket: SupportTicket;
  messages: SupportMessage[];
  asStaff: boolean;
}

export interface NewTicket {
  subject: string;
  body: string;
  category: TicketCategory;
  priority: TicketPriority;
}

export type InboxFilter = TicketStatus | 'active' | 'all';

export interface SupportInbox {
  tickets: SupportTicket[];
  counts: Record<TicketStatus, number>;
}

/** Statuses as the learner reads them (what happens next, in plain words). */
export const TICKET_STATUS_HELP: Record<TicketStatus, string> = {
  open: 'We have it. Someone will pick it up soon.',
  in_progress: 'Someone is working on it.',
  waiting: 'Support replied and needs something from you.',
  resolved: 'Support thinks it is fixed. Reply if it is not.',
  closed: 'Finished. Reply to open it again.',
};

@Injectable({ providedIn: 'root' })
export class SupportService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  private url(path: string): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(this.base, `/api/support/${path}`);
  }

  options(): Promise<SupportOptions> {
    return firstValueFrom(this.http.get<SupportOptions>(this.url('options')));
  }

  myTickets(): Promise<SupportTicket[]> {
    return firstValueFrom(this.http.get<{ tickets: SupportTicket[] }>(this.url('tickets'))).then(
      (r) => r.tickets,
    );
  }

  open(ticket: NewTicket): Promise<SupportTicket> {
    return firstValueFrom(this.http.post<SupportTicket>(this.url('tickets'), ticket));
  }

  /** Report a problem from the page the learner is on (POST support/problems). */
  reportProblem(report: NewProblemReport): Promise<SupportTicket> {
    return firstValueFrom(this.http.post<SupportTicket>(this.url('problems'), report));
  }

  thread(number: string): Promise<SupportThread> {
    return firstValueFrom(
      this.http.get<SupportThread>(this.url(`tickets/${encodeURIComponent(number)}`)),
    );
  }

  reply(
    number: string,
    body: string,
    status?: TicketStatus,
  ): Promise<{ ticket: SupportTicket; message: SupportMessage | null }> {
    return firstValueFrom(
      this.http.post<{ ticket: SupportTicket; message: SupportMessage | null }>(
        this.url(`tickets/${encodeURIComponent(number)}/replies`),
        status ? { body, status } : { body },
      ),
    );
  }

  inbox(status: InboxFilter = 'active', q = ''): Promise<SupportInbox> {
    let params = new HttpParams().set('status', status);
    if (q.trim()) params = params.set('q', q.trim());
    return firstValueFrom(this.http.get<SupportInbox>(this.url('inbox'), { params }));
  }
}
