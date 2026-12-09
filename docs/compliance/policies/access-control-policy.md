# Access Control Policy

> **Draft for adoption.** Not in force until the Security Owner approves it and staff
> acknowledge it. Replace the placeholders in the footer. Reflects the platform as of
> December 2026.

## 1. Scope

Access to Soteria Forge itself (customer users and Company operators) and to the
systems that run it: GitHub, Railway, Sentry, Google Workspace, Vercel and the domain
registrar.

## 2. Platform roles

| Role                  | Who               | Scope                                                                    |
| --------------------- | ----------------- | ------------------------------------------------------------------------ |
| superadmin            | Company operators | All tenants; granted only with `manage.py grant_superadmin`              |
| tenant_admin          | Customer staff    | Their tenant: members, roles, content, reports, audit log, access review |
| instructor            | Customer staff    | Their tenant: content, grading, cohorts                                  |
| learner, b2c_customer | Customer users    | Their own training                                                       |

Tenant admins can grant any role except superadmin, only in their own tenant. Role
changes take effect on the next request and are recorded in the audit log.

## 3. Authentication

- Passwords: at least 8 characters (NIST SP 800-63B minimum; `FORGE_PASSWORD_MIN_LENGTH`), checked against common passwords; stored only as
  hashes. Five wrong attempts lock the account for 15 minutes.
- **Two-step sign-in (TOTP)** is required for superadmins and tenant admins. Until they
  enrol, the API serves them only enrolment. Recovery codes are single-use. A lost
  authenticator is reset by a tenant admin (for their staff) or a superadmin (for any
  admin); the reset signs the member out everywhere and is audited.
- Field workers may sign in with a username and 4-digit PIN; PINs are allowed only for
  the learner role.
- Sessions: admins are signed out after 30 minutes idle in the console, 12 idle hours
  and 24 hours at most on the API; other members after 14 idle days and 30 days at most.

## 4. Granting and removing access

- **Operators**: access to GitHub, Railway and other systems is requested by the
  person's manager, approved by the Security Owner, and limited to what the role needs.
  MFA is required on every operator account.
- **Customer users**: managed by their tenant admins (complementary user entity control).
- **Removal**: operator access is removed on the last working day; a deactivated
  member loses access at their next request.

## 5. Access reviews

- **Quarterly**: the Security Owner reviews superadmins and every tenant's admins in
  the superadmin console's Access review page and signs off. Tenant admins are
  encouraged to do the same for their tenant.
- **Quarterly**: operator accounts in GitHub, Railway, Sentry, Google Workspace and
  Vercel, with screenshots kept as evidence.
- Anything that shouldn't be there is removed before sign-off; the notes say what changed.

## 6. Break-glass access

The Django admin is off in production. Turning it on (`FORGE_DJANGO_ADMIN_ENABLED`)
needs the Security Owner's approval and a reason recorded in a ticket; every edit is
mirrored to the audit log; it is turned off again when the task is done.

---

_Owner: Security Owner (<name>). Approved by: <name>. Effective: <date>. Reviewed
yearly; next review: <date>._
