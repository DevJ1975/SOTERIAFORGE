import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';
import { firstValueFrom } from 'rxjs';

/*
 * Practical (workplace) forklift evaluations, 29 CFR 1910.178(l) (backend/apps/practical).
 * The record is the employer's evaluation: Soteria Forge stores it and does not certify
 * operators. Records are immutable; a correction is a new record with `supersedesId`.
 * Staff (instructor, tenant admin) record and list the tenant's; a learner reads their own.
 */

export type PracticalSkillResult = 'pass' | 'needs_practice' | 'not_observed';
export type PracticalResult = 'pass' | 'needs_practice';
export type TruckType =
  | 'counterbalance_sit_down'
  | 'stand_up_reach'
  | 'order_picker'
  | 'powered_pallet_jack'
  | 'rough_terrain'
  | 'other';

export interface PracticalPerson {
  id: string;
  displayName: string;
  email: string;
}

export interface PracticalSkill {
  id: string;
  name: string;
  result: PracticalSkillResult;
  note: string;
}

export interface PracticalEvaluation {
  id: string;
  operator: PracticalPerson;
  evaluator: PracticalPerson;
  courseId: string | null;
  courseTitle: string | null;
  truckType: TruckType;
  truckTypeLabel: string;
  truckModel: string;
  site: string;
  trainingDate: string;
  evaluationDate: string;
  skills: PracticalSkill[];
  result: PracticalResult;
  notes: string;
  /** Evaluation date plus three years ((l)(4)(iii)), computed on the server. */
  nextEvaluationDue: string;
  supersedesId: string | null;
  supersededById: string | null;
  createdAt: string;
}

export interface PracticalChecklist {
  skills: { id: string; name: string }[];
  truckTypes: { id: TruckType; label: string }[];
  results: { id: PracticalSkillResult; label: string }[];
  reEvaluationYears: number;
}

export interface NewPracticalEvaluation {
  operatorId: string;
  courseId?: string | null;
  truckType: TruckType;
  truckModel?: string;
  site?: string;
  trainingDate: string;
  evaluationDate: string;
  skills: { id: string; result: PracticalSkillResult; note?: string }[];
  notes?: string;
  supersedesId?: string | null;
}

export interface PracticalFilters {
  operator?: string;
  result?: PracticalResult;
  /** ISO date: next evaluation due on or before it. */
  dueBefore?: string;
}

/** The overall result the server will compute: pass only when every skill passed. */
export function practicalOverall(results: (PracticalSkillResult | null)[]): PracticalResult {
  return results.length > 0 && results.every((r) => r === 'pass') ? 'pass' : 'needs_practice';
}

export const PRACTICAL_RESULT_LABELS: Record<PracticalSkillResult, string> = {
  pass: 'Pass',
  needs_practice: 'Needs practice',
  not_observed: 'Not observed',
};

@Injectable({ providedIn: 'root' })
export class PracticalApi {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  private url(path: string): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(this.base, `/api/practical/${path}`);
  }

  checklist(): Promise<PracticalChecklist> {
    return firstValueFrom(this.http.get<PracticalChecklist>(this.url('checklist')));
  }

  evaluations(filters: PracticalFilters = {}): Promise<PracticalEvaluation[]> {
    let params = new HttpParams();
    for (const [key, value] of Object.entries(filters)) {
      if (value) params = params.set(key, value);
    }
    return firstValueFrom(
      this.http.get<PracticalEvaluation[]>(this.url('evaluations'), { params }),
    );
  }

  evaluation(id: string): Promise<PracticalEvaluation> {
    return firstValueFrom(this.http.get<PracticalEvaluation>(this.url(`evaluations/${id}`)));
  }

  record(input: NewPracticalEvaluation): Promise<PracticalEvaluation> {
    return firstValueFrom(this.http.post<PracticalEvaluation>(this.url('evaluations'), input));
  }
}
