import type { Role } from '@assurance/shared';

/** `GET /api/me` from the Forge API (backend/apps/accounts/serializers.py). */
export interface ForgeMe {
  member: {
    id: string;
    uid: string;
    tenantId: string | null;
    email: string;
    /** Sign-in id for field employees without email (absent from older API builds). */
    username?: string;
    displayName: string;
    /** Profile picture: "" (initials), "preset:<slug>" or "photo" (absent from older API builds). */
    avatar?: string;
    role: Role;
    status: 'invited' | 'active' | 'deactivated';
  };
  tenant: {
    id: string;
    name: string;
    status: string;
    branding: Record<string, unknown>;
    /** The 6-digit Tenant ID that connects the desktop course builder; null for the library. */
    identityNumber?: string | null;
  } | null;
  canAuthor: boolean;
  /** Two-step sign-in state (absent from older API builds). */
  mfa?: ForgeMfaStatus;
  /** Short-lived URL of the member's own photo when `member.avatar` is "photo". */
  avatarUrl?: string | null;
}

export interface ForgeMfaStatus {
  enabled: boolean;
  /** The member's role must use two-step sign-in. */
  required: boolean;
  /** The API serves nothing but sign-in and enrolment until the member enrols. */
  enrolmentPending: boolean;
  recoveryCodesLeft: number;
}

/** Joins the configured API base URL and a path (`/api/me`). */
export function forgeApiUrl(base: string, path: string): string {
  return `${base.replace(/\/+$/, '')}/${path.replace(/^\/+/, '')}`;
}

/** A Tenant ID as people read it out: "482917" -> "482 917". */
export function formatTenantId(identityNumber: string | null | undefined): string {
  if (!identityNumber || identityNumber.length !== 6) return identityNumber ?? '';
  return `${identityNumber.slice(0, 3)} ${identityNumber.slice(3)}`;
}
