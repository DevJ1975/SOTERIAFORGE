# Compliance — data protection & retention

This page describes what the code does **today**. Where a control is planned but not
built, it is listed under "Known gaps" rather than described as done. The SOC 2 /
ISO 27001 readiness work is tracked in the plan referenced at the end.

## Data subject rights (GDPR / CCPA)

Implemented as server-authoritative API endpoints (audit-logged):

| Right                | Endpoint                                       | Authorization                                  |
| -------------------- | ---------------------------------------------- | ---------------------------------------------- |
| Access / portability | `GET /api/members/{id}/export`                 | self, tenant_admin (own tenant), or superadmin |
| Erasure              | `POST /api/members/{id}/erase {confirm: true}` | superadmin + explicit `confirm`                |

**Export** returns the subject's member profile (including the PIN sign-in username
and whether a PIN is set, never the PIN), enrollments, lesson progress,
knowledge-check answers, quiz attempts, XP, activity days, crews, and public-program
sign-ups (company name, phone, seats) and class seats as JSON. It does
not yet include coach exchanges, practical evaluations, badge awards, Engage
attendance/responses/huddle notes, xAPI/cmi5 statements, or audit entries about the
member.

**Erasure** replaces the email and display name, clears the password, the PIN-sign-in
username and PIN hash, and the phone number on their public-program sign-ups,
deactivates the account, revokes refresh and one-time tokens, and blanks free-text knowledge-check and
quiz responses. Non-identifying aggregates (XP, completion counts) are kept for tenant
analytics. It does not yet remove: the MCP shadow `auth.User` (which holds the email),
OAuth grants/tokens, coach exchanges, practical-evaluation notes, Engage huddle notes,
attendance and responses, xAPI/cmi5 statements (pseudonymous by member ID), bucket
files the member uploaded, or copies in backups and at processors.

> Erasure is irreversible and requires `confirm: true`. Per the working
> agreement, destructive operations are never run without explicit confirmation.

## Personal data added by PIN sign-in and public programs

- **Members** may have a tenant-scoped `username` (often an employee number) and a
  PIN, stored only as a Django password hash. They may have no email. PINs are
  4 digits, so PIN sign-in is limited to learners; staff always use a password.
- **Public-program sign-ups** (`apps/programs` `Registration`, in the platform's
  `academy` tenant) store the contact's company name and phone number. Company
  coordinators can create learner accounts for their employees, by email invite or
  by username and PIN.

## Personal data sent to GoHighLevel (CRM)

When `GHL_ENABLED` is on (`apps/crm`, `docs/gohighlevel.md`), academy registrations and
storefront "Talk to us" leads are sent to GoHighLevel, a processor: name, email,
phone, company, the program signed up for, and a lead's team size and message. Nothing
from the learning record is sent, and employer tenants' members never are.

- **Consent**: `Member.marketing_opt_in_at` and `Lead.marketing_opt_in_at` record when
  someone ticked the (unticked by default) marketing box. Only they get the
  `sf-marketing-opt-in` tag. The member's consent time is in their data export.
- **Leads** (`crm.Lead`, academy tenant) are kept in Forge too, with no retention
  limit yet. They are not members, so export and erasure don't cover them; delete
  the row in Django admin and the GoHighLevel contact by hand on request.
- **Erasure** clears the member's consent, cancels their queued CRM events and queues
  deletion of their GoHighLevel contact.

## AI coach records

The coach **stores** each question and answer (`apps/coach` `Exchange`) for
`COACH_LOG_RETENTION_DAYS` (default 90). The learner is stored as an HMAC pseudonym,
and emails, SSNs and phone numbers are redacted from the text before it is saved.
`manage.py purge_coach_log` deletes expired rows; it is **not yet scheduled** in any
environment.

## Data retention

- Coach exchanges: 90 days via `purge_coach_log` (manual run until scheduled).
- Everything else — xAPI statements, audit log, Engage attendance/responses/notes,
  Django sessions and expired OAuth tokens — currently has **no retention limit and
  no purge job**. The audit log cannot be purged by the application role at all.

## Encryption

- **In transit**: TLS at the Railway and Vercel edge; the API redirects HTTP to HTTPS
  and sends HSTS (currently 1 hour).
- **At rest**: provider-managed volume/bucket encryption. No application-level
  field encryption. Customer-managed keys are a follow-up for compliance-sensitive
  tenants.

## Audit logging

Privileged actions (sign-in success/failure for known emails, password set/change,
role and status changes, invites, tenant provisioning/updates, branding, data
export/erasure, content and grading actions, release tools) append to the audit log
(`backend/apps/audit`), written server-side only. Append-only is enforced three ways:
the model refuses update/delete, a Postgres trigger blocks UPDATE/DELETE, and the
runtime role `forge_app` has no UPDATE/DELETE/TRUNCATE grant on the table.

## Posture toward SOC 2 / ISO 27001 / FedRAMP (GovCon)

In place:

- Tenant isolation enforced at the data layer (forced Postgres row-level security,
  runtime role without BYPASSRLS) plus API permissions, with isolation tests.
- Least-privilege roles; superadmin granted only by management command.
- Account lockout (5 failures / 15 min), 12-character password policy, rotating
  hashed refresh tokens in an HttpOnly cookie, access token held in memory only.
- Append-only audit trail of administrative actions.
- Separate staging and production Railway environments.

## Known gaps

Being closed by the SOC 2 / ISO 27001 readiness plan:

- No MFA and no tenant SSO (removed with Firebase).
- Per-IP rate limits exist only on PIN sign-in and public-program sign-up, and their
  counters are per API instance until a shared cache is configured. Password sign-in
  and password reset have none; all sign-ins share the per-account lockout.
- Audit entries lack source IP, user agent and request ID; no tamper-evident hash
  chain or off-database copy; logout, token reuse, OAuth client registration and
  Django-admin edits are not audited.
- Operational logs are plain text, not structured; Sentry has no request-body scrubber.
- No scheduled retention jobs (see above); erasure and export are incomplete (see above).
- No field-level encryption of sensitive free text.
- No dependency, secret or container scanning in CI; no CODEOWNERS or branch protection.
- No documented RPO/RTO, backup schedule evidence or restore drill.
- No written ISMS policies, incident response plan, risk register or subprocessor list.
