import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';
import type { Branding, Role, TenantStatus } from '@assurance/shared';
import { firstValueFrom } from 'rxjs';

/*
 * Tenant administration against the Forge API (backend/apps/accounts/admin_views.py and
 * backend/apps/tenants/admin_views.py). The server decides who may do what; these are
 * thin, typed calls. Members are addressed by `member.id`.
 */

/**
 * The API's `{"detail": ...}` message, else the first field error of a 400
 * (`{"logoUrl": ["Use an https:// URL."]}`), else `fallback`.
 */
export function adminErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof HttpErrorResponse) {
    const body: unknown = error.error;
    if (body && typeof body === 'object') {
      if ('detail' in body && typeof body.detail === 'string') return body.detail;
      for (const [field, value] of Object.entries(body)) {
        const first: unknown = Array.isArray(value) ? value[0] : value;
        if (typeof first === 'string') {
          return field === 'non_field_errors' ? first : `${field}: ${first}`;
        }
      }
    }
  }
  return fallback;
}

export type MemberStatus = 'invited' | 'active' | 'deactivated';

/** A member as the API returns it. `uid` is only a legacy alias of `id`. */
export interface ApiMember {
  id: string;
  uid: string;
  tenantId: string | null;
  email: string;
  /** Sign-in id for field workers without email (blank when they have none). */
  username?: string;
  /** Whether the member can sign in with a username and PIN. */
  hasPin?: boolean;
  /** PIN sign-in is locked for new devices after wrong PINs; resetting the PIN clears it. */
  pinLocked?: boolean;
  displayName: string;
  role: Role;
  status: MemberStatus;
  /** Language their emails go out in: '' = the organization's default. */
  emailLanguage?: EmailLanguage;
  /** Invited people only: what happened to the newest invite email (null = none sent). */
  inviteEmail?: InviteEmail | null;
}

export type EmailLanguage = '' | 'en' | 'es';

/** The fate of the newest invite email, from the server's mail queue. */
export interface InviteEmail {
  status: 'queued' | 'sent' | 'failed' | 'suppressed' | 'bounced';
  at: string;
  error: string;
}

/**
 * What happened when Forge tried to email an invite:
 * sent, queued (it retries every minute), not_configured (no mail on the server:
 * copy the link instead) or no_email (they have no address).
 */
export type InviteEmailOutcome = 'sent' | 'queued' | 'not_configured' | 'no_email';

export interface ProvisionTenantInput {
  tenantId: string;
  name: string;
  plan?: string;
  adminEmail?: string;
}
export interface InviteMemberInput {
  email: string;
  role: Role;
  displayName?: string;
  /** '' (or left out) = the organization's default language. */
  emailLanguage?: EmailLanguage;
}
export interface InviteMemberResult {
  member: ApiMember;
  inviteLink: string;
  email?: InviteEmailOutcome;
}
/** A field worker who signs in with a username and PIN (no email needed). */
export interface AddPinMemberInput {
  displayName: string;
  /** Generated from the name when left out. */
  username?: string;
  /** Generated when left out. */
  pin?: string;
  /** Optional: lets them use password sign-in too, later. */
  email?: string;
}
/** The PIN in plain text, shown to the admin once; the server keeps only its hash. */
export interface PinResult {
  member: ApiMember;
  pin: string;
  /** The worker's sign-in page: the tenant's learner portal on the PIN tab. */
  signInUrl: string;
}

/** Tenant lifecycle (superadmin). */
@Injectable({ providedIn: 'root' })
export class TenantAdminService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  private url(path: string): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(this.base, `/api/${path}`);
  }

  async provisionTenant(input: ProvisionTenantInput): Promise<{ ok: boolean; tenantId: string }> {
    const { tenantId, ...rest } = input;
    await firstValueFrom(this.http.post(this.url('tenants'), { id: tenantId, ...rest }));
    return { ok: true, tenantId };
  }

  async setTenantStatus(tenantId: string, status: TenantStatus): Promise<{ ok: boolean }> {
    await firstValueFrom(this.http.patch(this.url(`tenants/${tenantId}`), { status }));
    return { ok: true };
  }
}

/** Members of the acting tenant (staff reads; tenant admins write). */
@Injectable({ providedIn: 'root' })
export class MemberAdminService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  private url(path: string): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(this.base, `/api/${path}`);
  }

  listMembers(): Promise<ApiMember[]> {
    return firstValueFrom(this.http.get<ApiMember[]>(this.url('members')));
  }

  inviteMember(input: InviteMemberInput): Promise<InviteMemberResult> {
    return firstValueFrom(this.http.post<InviteMemberResult>(this.url('members/invite'), input));
  }

  /** A fresh invite link, emailed again. The old link stops working. */
  resendInvite(memberId: string): Promise<InviteMemberResult> {
    return firstValueFrom(
      this.http.post<InviteMemberResult>(this.url(`members/${memberId}/invite/resend`), {}),
    );
  }

  /** English or Spanish emails for this person ('' = organization default). */
  setMemberEmailLanguage(memberId: string, emailLanguage: EmailLanguage): Promise<ApiMember> {
    return firstValueFrom(
      this.http.put<ApiMember>(this.url(`members/${memberId}/email-language`), { emailLanguage }),
    );
  }

  setMemberRole(memberId: string, role: Role): Promise<ApiMember> {
    return firstValueFrom(
      this.http.patch<ApiMember>(this.url(`members/${memberId}/role`), { role }),
    );
  }

  setMemberStatus(memberId: string, status: 'active' | 'deactivated'): Promise<ApiMember> {
    return firstValueFrom(
      this.http.patch<ApiMember>(this.url(`members/${memberId}/status`), { status }),
    );
  }

  /**
   * Lost or stolen device: clears the member's authenticator app and passkeys
   * (fingerprint / face sign-in) and signs them out everywhere. They sign in with
   * their password and set things up again.
   */
  resetMemberSignIn(memberId: string): Promise<unknown> {
    return firstValueFrom(this.http.post(this.url(`members/${memberId}/mfa/reset`), {}));
  }

  deactivateMember(memberId: string): Promise<ApiMember> {
    return this.setMemberStatus(memberId, 'deactivated');
  }

  reactivateMember(memberId: string): Promise<ApiMember> {
    return this.setMemberStatus(memberId, 'active');
  }

  addPinMember(input: AddPinMemberInput): Promise<PinResult> {
    return firstValueFrom(this.http.post<PinResult>(this.url('members/pin'), input));
  }

  /** A new PIN (generated when left out); ends their sessions and clears any PIN lock. */
  resetMemberPin(memberId: string, pin?: string): Promise<PinResult> {
    return firstValueFrom(
      this.http.post<PinResult>(this.url(`members/${memberId}/pin`), pin ? { pin } : {}),
    );
  }

  /** Turns PIN sign-in off (only for members who also have an email). */
  clearMemberPin(memberId: string): Promise<ApiMember> {
    return firstValueFrom(this.http.delete<ApiMember>(this.url(`members/${memberId}/pin`)));
  }

  /** Everything Forge holds about one member (data portability). */
  exportMember(memberId: string): Promise<unknown> {
    return firstValueFrom(this.http.get<unknown>(this.url(`members/${memberId}/export`)));
  }
}

/** One row of `GET /api/reports/enrollments`. */
export interface EnrollmentReportRow {
  memberId: string;
  memberName: string;
  email: string;
  courseId: string;
  courseTitle: string;
  progressPct: number;
  completedAt: string | null;
  dueAt: string | null;
  lastActivityAt: string | null;
  /** Seat time across the course's lessons, in whole minutes. */
  minutesSpent: number;
}

/** Optional scope for the staff analytics endpoints. */
export interface ReportScope {
  courseId?: string | null;
  cohortId?: string | null;
}

/** Scope and period for the client compliance & competency report (dates are YYYY-MM-DD). */
export interface ClientReportScope extends ReportScope {
  from?: string | null;
  to?: string | null;
}

export type ClientExportKind = 'pdf' | 'pptx' | 'both';

export interface ClientComplianceCounts {
  assigned: number;
  completed: number;
  completedOnTime: number;
  overdue: number;
  dueSoon: number;
  completionRate: number;
  complianceRate: number;
}

export interface ClientReportSummary extends ClientComplianceCounts {
  learners: number;
  compliantLearners: number;
  averageQuizScore: number | null;
  firstAttemptPassRate: number | null;
  knowledgeCheckFirstTryPct: number | null;
  simulatorAverageScore: number | null;
  practicalCurrentRate: number | null;
}

export interface ClientCourseRow extends ClientComplianceCounts {
  courseId: string;
  title: string;
}

export interface ClientCohortRow extends ClientComplianceCounts {
  cohortId: string;
  name: string;
  learners: number;
}

export interface ClientOverdueRow {
  memberId: string;
  memberName: string;
  courseTitle: string;
  dueAt: string;
  daysOverdue: number;
  progressPct: number;
}

export interface ClientRegulationRow {
  citation: string;
  lessons: number;
  learners: number;
  covered: number;
  coverageRate: number;
}

export type CertificationStatus = 'current' | 'expiring' | 'expired' | 'needs_practice';

export interface ClientCertificationRow {
  memberId: string;
  memberName: string;
  truckType: string;
  site: string;
  evaluationDate: string;
  nextEvaluationDue: string;
  status: CertificationStatus;
}

export interface ClientPractical {
  operators: number;
  current: number;
  expiring: number;
  expired: number;
  needsPractice: number;
  currentRate: number;
  certifications: ClientCertificationRow[];
  skills: { skillId: string; name: string; observed: number; passRate: number | null }[];
}

/** Required-training counts from the training matrix (its own states and thresholds). */
export interface ClientMatrixCounts {
  required: number;
  completed: number;
  overdue: number;
  dueSoon: number;
  expiring: number;
  expired: number;
  completionRate: number | null;
  complianceRate: number | null;
}

export interface ClientPositionRow extends ClientMatrixCounts {
  positionId: string;
  name: string;
  learners: number;
}

export interface ClientSupervisorRow extends ClientMatrixCounts {
  supervisorId: string;
  name: string;
  reports: number;
}

export interface ClientQuizRow {
  quizTitle: string;
  learners: number;
  attempts: number;
  averageBestScore: number;
  passRate: number;
  firstAttemptPassRate: number;
  averageAttemptsToPass: number | null;
}

export interface ClientSimulationRow {
  lessonTitle: string;
  runs: number;
  learners: number;
  averageScore: number;
  passRate: number;
}

export type LearnerComplianceStatus = 'compliant' | 'at_risk' | 'non_compliant';

export interface ClientLearnerRow {
  memberId: string;
  memberName: string;
  email: string;
  assigned: number;
  completed: number;
  overdue: number;
  dueSoon: number;
  status: LearnerComplianceStatus;
  averageQuizScore: number | null;
  quizzesPassed: number;
  quizzesTaken: number;
  firstTryPct: number | null;
  simulatorAverage: number | null;
}

export interface ClientTrendRow {
  month: string;
  completions: number;
  quizAttempts: number;
  averageQuizScore: number | null;
  firstAttemptPassRate: number | null;
}

/** GET /api/reports/client (backend/apps/reports/client_report.py). */
export interface ClientReport {
  generatedAt: string;
  tenant: { id: string; name: string };
  period: { from: string; to: string };
  filters: { courseId: string | null; cohortId: string | null };
  rules: { dueSoonDays: number; expiringDays: number };
  summary: ClientReportSummary;
  compliance: {
    courses: ClientCourseRow[];
    cohorts: ClientCohortRow[];
    overdue: ClientOverdueRow[];
    overdueTotal: number;
    regulations: ClientRegulationRow[];
    practical: ClientPractical | null;
    /** Null when the tenant does not have the training matrix module. */
    workforce: { positions: ClientPositionRow[]; supervisors: ClientSupervisorRow[] } | null;
  };
  competency: {
    quizzes: ClientQuizRow[];
    simulations: ClientSimulationRow[];
    weakTopics: { lessonTitle: string; answers: number; firstTryPct: number }[];
    learners: ClientLearnerRow[];
  };
  trends: ClientTrendRow[];
}

/** A certificate that expires soon or has expired (newest per enrollment). */
export interface ExpiringCertificate {
  code: string;
  enrollmentId: string;
  memberId: string;
  recipient: string;
  course: string;
  completedOn: string;
  expiresOn: string;
  /** Negative once expired. */
  daysLeft: number;
  /** The public check page for this certificate. */
  verifyUrl: string;
}

/** A downloaded export: the file and the name the server gave it. */
export interface ReportFile {
  blob: Blob;
  filename: string;
}

const EXPORT_EXTENSIONS: Record<ClientExportKind, string> = {
  pdf: 'pdf',
  pptx: 'pptx',
  both: 'zip',
};

/** The filename in a Content-Disposition header, else a sensible default. */
export function attachmentName(header: string | null, kind: ClientExportKind): string {
  const match = header ? /filename="([^"]+)"/.exec(header) : null;
  return match ? match[1] : `client-report.${EXPORT_EXTENSIONS[kind]}`;
}

export interface AnalyticsTotals {
  learners: number;
  activeLast7Days: number;
  enrollments: number;
  completions: number;
  /** 0-100 with one decimal. */
  completionRate: number;
  averageProgressPct: number;
  /** Share of knowledge-check questions answered correctly first try; null with no answers. */
  firstTryPct: number | null;
}

export interface AnalyticsCourseRow {
  courseId: string;
  title: string;
  enrollments: number;
  completions: number;
  averageProgressPct: number;
}

export interface AnalyticsLessonRow {
  lessonId: string;
  title: string;
  moduleTitle: string;
  completions: number;
  enrollments: number;
  firstTryPct: number | null;
}

export interface AnalyticsWeek {
  /** Monday of the week, `YYYY-MM-DD`. */
  weekStart: string;
  activeLearners: number;
  lessonsCompleted: number;
}

export interface TenantAnalytics {
  generatedAt: string;
  totals: AnalyticsTotals;
  courses: AnalyticsCourseRow[];
  /** Empty unless a course is selected. */
  lessons: AnalyticsLessonRow[];
  /** The last eight weeks, oldest first. */
  weeks: AnalyticsWeek[];
}

export type AtRiskReason = 'inactive' | 'overdue' | 'behind' | 'low_scores' | 'missed_sessions';

export interface AtRiskRules {
  inactiveDays: number;
  behindPoints: number;
  firstTryPct: number;
  missedSessions: number;
}

export interface AtRiskLearner {
  memberId: string;
  memberName: string;
  email: string;
  cohortName: string | null;
  crewName: string | null;
  progressPct: number;
  lastActivityAt: string | null;
  firstTryPct: number | null;
  sessionsMissed: number;
  reasons: AtRiskReason[];
}

export interface AtRiskReport {
  generatedAt: string;
  rules: AtRiskRules;
  /** Most at risk first. */
  learners: AtRiskLearner[];
}

@Injectable({ providedIn: 'root' })
export class ReportsApi {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  private url(path: string): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(this.base, `/api/reports/${path}`);
  }

  private scope(scope: ReportScope): { params: Record<string, string> } {
    const params: Record<string, string> = {};
    if (scope.courseId) params['courseId'] = scope.courseId;
    if (scope.cohortId) params['cohortId'] = scope.cohortId;
    return { params };
  }

  enrollments(): Promise<EnrollmentReportRow[]> {
    return firstValueFrom(this.http.get<EnrollmentReportRow[]>(this.url('enrollments')));
  }

  analytics(scope: ReportScope = {}): Promise<TenantAnalytics> {
    return firstValueFrom(this.http.get<TenantAnalytics>(this.url('analytics'), this.scope(scope)));
  }

  atRisk(scope: ReportScope = {}): Promise<AtRiskReport> {
    return firstValueFrom(this.http.get<AtRiskReport>(this.url('at-risk'), this.scope(scope)));
  }

  private clientParams(scope: ClientReportScope): Record<string, string> {
    const params = this.scope(scope).params;
    if (scope.from) params['from'] = scope.from;
    if (scope.to) params['to'] = scope.to;
    return params;
  }

  /** The client compliance & competency report (tenant admins). */
  client(scope: ClientReportScope = {}): Promise<ClientReport> {
    return firstValueFrom(
      this.http.get<ClientReport>(this.url('client'), { params: this.clientParams(scope) }),
    );
  }

  /** The client report as a PDF, a PowerPoint deck, or both in a zip. */
  async clientExport(kind: ClientExportKind, scope: ClientReportScope = {}): Promise<ReportFile> {
    const response = await firstValueFrom(
      this.http.get(this.url('client/export'), {
        params: { ...this.clientParams(scope), kind },
        responseType: 'blob',
        observe: 'response',
      }),
    );
    return {
      blob: response.body ?? new Blob(),
      filename: attachmentName(response.headers.get('Content-Disposition'), kind),
    };
  }

  /**
   * Every Certificate of Completion earned in the period (and course, when one is
   * picked), one page each in a single PDF. Tenant staff only; the cohort filter
   * doesn't apply.
   */
  async certificates(scope: ClientReportScope = {}): Promise<ReportFile> {
    const params: Record<string, string> = {};
    if (scope.from) params['from'] = scope.from;
    if (scope.to) params['to'] = scope.to;
    if (scope.courseId) params['courseId'] = scope.courseId;
    const response = await firstValueFrom(
      this.http.get(this.url('certificates'), {
        params,
        responseType: 'blob',
        observe: 'response',
      }),
    );
    return {
      blob: response.body ?? new Blob(),
      filename: attachmentName(response.headers.get('Content-Disposition'), 'pdf'),
    };
  }

  /** Certificates expiring within `days` (default 90) or already expired. Tenant staff. */
  async expiringCertificates(days = 90): Promise<ExpiringCertificate[]> {
    return firstValueFrom(
      this.http.get<ExpiringCertificate[]>(this.url('certificates/expiring'), {
        params: { days: String(days) },
      }),
    );
  }
}

/** A tenant's branding (own tenant_admin or superadmin writes). */
@Injectable({ providedIn: 'root' })
export class BrandingService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  private url(path: string): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(this.base, `/api/${path}`);
  }

  /** The acting tenant's current branding (public endpoint; the interceptor adds the tenant). */
  async getBranding(): Promise<Branding | null> {
    const t = await firstValueFrom(
      this.http.get<{ branding?: Branding }>(this.url('tenant/branding')),
    );
    return t.branding && Object.keys(t.branding).length > 0 ? t.branding : null;
  }

  updateBranding(tenantId: string, branding: Branding): Promise<unknown> {
    return firstValueFrom(this.http.put(this.url(`tenants/${tenantId}/branding`), branding));
  }
}

/** One plant fact that courses fill in as `{{site.<key>}}` (GET/PUT /api/tenants/:id/site-profile). */
export interface SiteProfileSlot {
  key: string;
  label: string;
  /** Shown to learners while the tenant leaves this blank. */
  default: string;
  hint: string;
  /** The tenant's own value; blank means the generic default is used. */
  value: string;
}

/** A tenant's site profile (staff read; tenant admins and superadmins write). */
@Injectable({ providedIn: 'root' })
export class SiteProfileService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  private url(tenantId: string): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(this.base, `/api/tenants/${tenantId}/site-profile`);
  }

  get(tenantId: string): Promise<SiteProfileSlot[]> {
    return firstValueFrom(this.http.get<SiteProfileSlot[]>(this.url(tenantId)));
  }

  /** Saves every value at once; blanks go back to the generic default. */
  save(tenantId: string, values: Record<string, string>): Promise<SiteProfileSlot[]> {
    return firstValueFrom(this.http.put<SiteProfileSlot[]>(this.url(tenantId), { values }));
  }
}
