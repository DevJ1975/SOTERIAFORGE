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
knowledge-check answers, quiz attempts, XP, activity days, crews, public-program
sign-ups (company name, phone, seats), class seats and seat invites from companies, badge awards, practical
evaluations where they were the operator (skills, result, notes, evaluator name),
live-class attendance and answers, their coach questions and answers, and the AI apps
connected through MCP, as JSON. It does not include Engage huddle notes (shared crew
text, not attributable to one person), xAPI/cmi5 statements, or audit entries about the
member; those are provided on request from the database.

**Erasure** replaces the email and display name, clears the password, the PIN-sign-in
username and PIN hash, and the phone number on their public-program sign-ups,
deactivates the account, revokes refresh and one-time tokens, blanks free-text
knowledge-check and quiz responses, deletes their coach questions and answers, and
deletes their MCP shadow `auth.User` rows, which also deletes their OAuth grants and
access and refresh tokens. Non-identifying aggregates (XP, completion counts) are kept
for tenant analytics.

Kept on purpose:

- **Practical evaluations** (forklift operator certifications) are records the
  employer must keep under OSHA 29 CFR 1910.178(l)(6). They are kept and tied to the
  now-anonymous member, under the legal-obligation exception.
- **Live-class attendance and answers** are kept as training records, linked only to
  the anonymous member.
- **Engage huddle notes** are shared crew text; they are not removed.
- **xAPI/cmi5 statements** are pseudonymous (member ID, no name or email) and kept.
- **Bucket files** are course content uploaded by staff, not learner data.
- **Backups** keep erased data until they expire; processors delete per their terms.

Coach rows are found by an HMAC of `DJANGO_SECRET_KEY`. Rotating that key orphans
older rows from erasure until `purge_coach_log` removes them.

> Erasure is irreversible and requires `confirm: true`. Per the working
> agreement, destructive operations are never run without explicit confirmation.

## Personal data added by PIN sign-in and public programs

- **Members** may have a tenant-scoped `username` (often an employee number) and a
  PIN, stored only as a Django password hash. They may have no email. PINs are
  4 digits, so PIN sign-in is limited to learners; staff always use a password.
- **Public-program sign-ups** (`apps/programs` `Registration`, in the platform's
  `academy` tenant) store the contact's company name and phone number. Company
  coordinators can create learner accounts for their employees, by email invite or
  by username and PIN. When the email already has an academy account, the person is
  asked first (`SeatInvite`) and seated only if they accept; the coordinator sees
  nothing about that account until then. Coordinators never see invite links.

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
- Account lockout per sign-in method (5 failures, then 15 min growing to 16 h for
  repeat locks), answered like a wrong password so it doesn't reveal accounts; devices
  a member signed in on before have their own short lock (`apps/accounts/guard.py`).
- A per-tenant budget of failed PIN attempts that pauses PIN sign-in on new devices
  and alerts tenant admins. Field-worker PINs are 6 digits with common ones refused.
- 12-character password policy, rotating hashed refresh tokens in an HttpOnly cookie,
  access token held in memory only.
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
