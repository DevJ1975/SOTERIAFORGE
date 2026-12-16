import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';
import { firstValueFrom } from 'rxjs';

/*
 * Forge Arcade endpoints (backend/apps/arcade, docs/arcade.md). Boards are computed on the
 * server from replayed simulator runs; nothing here can change a score. Boards show
 * players who chose to be on them as first initial and last name ("J. Lee"), and labels
 * tenants chose: never a full name or an email. Board rows keep the field name `handle`.
 */

export type ArcadeSeason = 'current' | 'daily' | string;
export type ArcadeCategory = 'construction' | 'general-industry' | 'equipment' | 'cross-industry';

export interface ApiArcadeBest {
  score: number;
  clean: boolean;
  passed: boolean;
  rankedAttempts: number;
}

/** One cabinet: a simulator lesson from the library, and where to play it here. */
export interface ApiArcadeGame {
  key: string;
  title: string;
  category: ArcadeCategory;
  kind: 'procedure' | 'quiz';
  /** Practice-only games (arcade quizzes, content not yet signed off) never rank. */
  ranked: boolean;
  daily: boolean;
  lessonId: string | null;
  courseId: string | null;
  enrolled: boolean;
  best: ApiArcadeBest | null;
}

export interface ApiArcadeGames {
  season: string;
  games: ApiArcadeGame[];
}

/** Your place: an exact rank in the top ten, a band below it. */
export interface ApiArcadePlace {
  rank?: number | null;
  band?: string | null;
  of?: number;
  onBoard: boolean;
}

export interface ApiArcadeRow {
  rank: number;
  handle: string;
  /** The tenant's label: its name if it chose to show it, else its alias. */
  crew: string;
  score: number;
  mistakes: number;
  clean: boolean;
  passed: boolean;
}

export interface ApiGameBoard {
  game: string;
  season: string;
  top: ApiArcadeRow[];
  me:
    | (ApiArcadePlace & {
        score: number;
        mistakes: number;
        clean: boolean;
        passed: boolean;
        rankedAttempts: number;
        practiceRuns: number;
      })
    | null;
}

export interface ApiStandingRow {
  rank: number;
  handle: string;
  crew: string;
  points: number;
  cleanRuns: number;
  games: number;
}

export interface ApiStandings {
  season: string;
  top: ApiStandingRow[];
  me: (ApiArcadePlace & { points: number; cleanRuns: number; games: number }) | null;
}

export interface ApiLeagueRow {
  rank: number;
  crew: string;
  participants: number;
  /** Average season points per participant. */
  average: number;
  cleanRuns: number;
}

export interface ApiLeague {
  season: string;
  minParticipants: number;
  table: ApiLeagueRow[];
  mine: (Partial<ApiLeagueRow> & { needed?: number }) | null;
}

export interface ApiDaily {
  day: string;
  game: { key: string; title: string; category: ArcadeCategory } | null;
  lessonId?: string | null;
  rankedAttemptUsed?: boolean;
  board?: ApiGameBoard;
}

export interface ApiArcadeProfile {
  /** How the member appears on boards ("J. Lee"); "" when their profile has no name. */
  name: string;
  joined: boolean;
  /** The name on the boards, or null when not shown. */
  handle: string | null;
  onBoards: boolean;
  tenantAllowsBoards: boolean;
  tenantInLeague: boolean;
}

export interface ApiArcadeSettings {
  league: boolean;
  individuals: boolean;
  showName: boolean;
  alias: string;
}

@Injectable({ providedIn: 'root' })
export class ArcadeApi {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  private url(path: string): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(this.base, `/api/arcade/${path}`);
  }

  games(): Promise<ApiArcadeGames> {
    return firstValueFrom(this.http.get<ApiArcadeGames>(this.url('games')));
  }

  daily(): Promise<ApiDaily> {
    return firstValueFrom(this.http.get<ApiDaily>(this.url('daily')));
  }

  board(key: string, season: ArcadeSeason = 'current'): Promise<ApiGameBoard> {
    // Keys look like `pack/lesson`; the slash is part of the path the API expects.
    const path = key.split('/').map(encodeURIComponent).join('/');
    return firstValueFrom(
      this.http.get<ApiGameBoard>(this.url(`games/${path}/board`), { params: { season } }),
    );
  }

  standings(season: ArcadeSeason = 'current'): Promise<ApiStandings> {
    return firstValueFrom(
      this.http.get<ApiStandings>(this.url('standings'), { params: { season } }),
    );
  }

  league(season: ArcadeSeason = 'current'): Promise<ApiLeague> {
    return firstValueFrom(this.http.get<ApiLeague>(this.url('league'), { params: { season } }));
  }

  profile(): Promise<ApiArcadeProfile> {
    return firstValueFrom(this.http.get<ApiArcadeProfile>(this.url('me')));
  }

  /** Join the boards as first initial and last name. `confirmAdult` must be true. */
  join(confirmAdult: boolean): Promise<ApiArcadeProfile> {
    return firstValueFrom(this.http.put<ApiArcadeProfile>(this.url('me'), { confirmAdult }));
  }

  /** Leave the public boards; `erase` also deletes your arcade results. */
  leave(erase = false): Promise<void> {
    return firstValueFrom(
      this.http.delete<void>(this.url('me'), { params: erase ? { erase: '1' } : {} }),
    );
  }

  /** Tenant admins: what this tenant lets the arcade show. */
  settings(): Promise<ApiArcadeSettings> {
    return firstValueFrom(this.http.get<ApiArcadeSettings>(this.url('settings')));
  }

  saveSettings(settings: ApiArcadeSettings): Promise<ApiArcadeSettings> {
    return firstValueFrom(this.http.put<ApiArcadeSettings>(this.url('settings'), settings));
  }
}
