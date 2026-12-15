/** A company to pick when one work email belongs to members of several tenants. */
export interface TenantChoice {
  id: string;
  name: string;
  branding: Record<string, unknown>;
}
