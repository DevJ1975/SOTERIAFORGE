import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';
import { firstValueFrom } from 'rxjs';

/*
 * Training matrix (backend/apps/workforce): positions x required courses, the
 * employees holding them, compliance, and supervisors' printable team lists.
 * Dates are ISO `YYYY-MM-DD` strings.
 */

export type TrainingState =
  | 'not_required'
  | 'scheduled'
  | 'not_started'
  | 'in_progress'
  | 'due_soon'
  | 'overdue'
  | 'completed'
  | 'expiring'
  | 'expired';

export type NoticeRoute = 'auto' | 'employee' | 'supervisor' | 'both';
export type NotifyPolicy = 'always' | 'overdue' | 'never';

export interface Position {
  id: string;
  name: string;
  code: string;
  description: string;
  active: boolean;
  holders: number;
}

export interface Requirement {
  positionId: string;
  courseId: string;
  onboarding: boolean;
  startOffsetDays: number;
  dueWithinDays: number | null;
  refresherMonths: number | null;
}

export type RequirementRules = Omit<Requirement, 'positionId' | 'courseId'>;

export interface MatrixCourse {
  id: string;
  title: string;
}

export interface Matrix {
  positions: Position[];
  courses: MatrixCourse[];
  requirements: Requirement[];
}

export interface PositionHolding {
  positionId: string;
  startsOn: string;
}

export interface Employee {
  id: string;
  name: string;
  email: string;
  role: string;
  status: string;
  supervisorId: string | null;
  hireDate: string | null;
  notifyRoute: NoticeRoute;
  positions: PositionHolding[];
}

export interface EmployeeUpdate {
  supervisorId?: string | null;
  hireDate?: string | null;
  notifyRoute?: NoticeRoute;
  positions?: PositionHolding[];
}

export interface TrainingItem {
  courseId: string;
  courseTitle: string;
  positionId: string;
  positionName: string;
  onboarding: boolean;
  availableOn: string;
  dueOn: string | null;
  expiresOn: string | null;
  progressPct: number;
  state: TrainingState;
  /** Pass through the course: 2+ is a refresher retake. */
  cycle: number;
}

export interface EmployeeDetail {
  employee: Employee;
  training: TrainingItem[];
  sync?: { enrolled: number; scheduled: number; withdrawn: number; reopened: number };
}

export interface Compliance {
  courses: MatrixCourse[];
  rows: {
    memberId: string;
    name: string;
    positions: string[];
    cells: { courseId: string; state: TrainingState; dueOn: string | null }[];
  }[];
  totals: Partial<Record<TrainingState, number>>;
}

export interface TeamReport {
  supervisorId: string;
  supervisorName: string;
  organization: string;
  generatedOn: string;
  members: {
    memberId: string;
    name: string;
    username: string;
    positions: string[];
    items: {
      courseTitle: string;
      onboarding: boolean;
      state: TrainingState;
      availableOn: string;
      dueOn: string | null;
      expiresOn: string | null;
      progressPct: number;
    }[];
  }[];
}

export interface MatrixSettings {
  notifyEmployee: boolean;
  notifySupervisor: NotifyPolicy;
  adminDigest: boolean;
  remindDaysBefore: number[];
}

/** Plain-words labels for training states (tables, print-outs). */
export const TRAINING_STATE_LABELS: Record<TrainingState, string> = {
  not_required: 'No longer required',
  scheduled: 'Scheduled',
  not_started: 'Not started',
  in_progress: 'In progress',
  due_soon: 'Due soon',
  overdue: 'Overdue',
  completed: 'Done',
  expiring: 'Refresher soon',
  expired: 'Expired',
};

@Injectable({ providedIn: 'root' })
export class WorkforceService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  private url(path: string): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(this.base, `/api/workforce/${path}`);
  }

  matrix(): Promise<Matrix> {
    return firstValueFrom(this.http.get<Matrix>(this.url('matrix')));
  }

  createPosition(name: string): Promise<Position> {
    return firstValueFrom(this.http.post<Position>(this.url('positions'), { name }));
  }

  updatePosition(id: string, patch: Partial<Position>): Promise<Position> {
    return firstValueFrom(this.http.patch<Position>(this.url(`positions/${id}`), patch));
  }

  deletePosition(id: string): Promise<unknown> {
    return firstValueFrom(this.http.delete(this.url(`positions/${id}`)));
  }

  setRequirement(
    positionId: string,
    courseId: string,
    rules: RequirementRules,
  ): Promise<Requirement> {
    return firstValueFrom(
      this.http.put<Requirement>(
        this.url(`positions/${positionId}/requirements/${courseId}`),
        rules,
      ),
    );
  }

  removeRequirement(positionId: string, courseId: string): Promise<unknown> {
    return firstValueFrom(
      this.http.delete(this.url(`positions/${positionId}/requirements/${courseId}`)),
    );
  }

  employees(): Promise<Employee[]> {
    return firstValueFrom(this.http.get<Employee[]>(this.url('employees')));
  }

  employee(id: string): Promise<EmployeeDetail> {
    return firstValueFrom(this.http.get<EmployeeDetail>(this.url(`employees/${id}`)));
  }

  updateEmployee(id: string, update: EmployeeUpdate): Promise<EmployeeDetail> {
    return firstValueFrom(this.http.put<EmployeeDetail>(this.url(`employees/${id}`), update));
  }

  /** Reopen a finished required course now; the finished pass stays in their history. */
  startRetake(memberId: string, courseId: string, dueWithinDays = 30): Promise<EmployeeDetail> {
    return firstValueFrom(
      this.http.post<EmployeeDetail>(this.url(`employees/${memberId}/retake/${courseId}`), {
        dueWithinDays,
      }),
    );
  }

  compliance(positionId?: string): Promise<Compliance> {
    const q = positionId ? `?position=${encodeURIComponent(positionId)}` : '';
    return firstValueFrom(this.http.get<Compliance>(this.url(`compliance${q}`)));
  }

  teamReport(supervisorId: string): Promise<TeamReport> {
    return firstValueFrom(
      this.http.get<TeamReport>(
        this.url(`team-report?supervisor=${encodeURIComponent(supervisorId)}`),
      ),
    );
  }

  myTeam(): Promise<TeamReport> {
    return firstValueFrom(this.http.get<TeamReport>(this.url('my-team')));
  }

  settings(): Promise<MatrixSettings> {
    return firstValueFrom(this.http.get<MatrixSettings>(this.url('settings')));
  }

  saveSettings(settings: MatrixSettings): Promise<MatrixSettings> {
    return firstValueFrom(this.http.put<MatrixSettings>(this.url('settings'), settings));
  }
}
