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
and whether a PIN is set, never the PIN), enrollments, lesson progress (with
what the app synced offline: `offlineSync` receipts),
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

## Profile pictures

- A member picks a preset avatar (shipped artwork, no personal data) or uploads a
  photo of themselves. The browser crops and shrinks the photo to a 512 px JPEG;
  the API accepts only JPEG, PNG or WebP (checked by the file's first bytes) up to
  512 KB, and stores it as an asset (`purpose = avatar`) in the member's own tenant,
  read through short-lived signed URLs. It never appears in the course builder's
  file list.
- Only the latest photo is kept: a new photo, a preset or "use my initials" deletes
  the old one. Erasure deletes it too. The data export lists the member's `avatar`
  choice. Changes are audited (`member.avatar.*`).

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
`manage.py purge_coach_log` deletes expired rows; the daily `retention` cron
(`manage.py purge_expired`, `.railway/railway.ts`) runs it.

## Data retention

- Coach exchanges: 90 days. Expired refresh tokens, emailed links and emailed sign-in
  codes (the mobile app's work-email sign-in; email address + hashed code): 30 days after
  expiry. Django sessions and OAuth tokens: until expiry. All by the daily
  `purge_expired` job.
- Outgoing email log (`mailer.OutboundEmail`: address, subject, status): bodies are
  blanked once sent or given up on; rows deleted after 90 days by `purge_expired`, and
  at once on erasure. The do-not-send list (`mailer.EmailSuppression`) keeps bounced
  addresses until removed by hand.
- xAPI statements, the audit log and Engage attendance/responses/notes have **no
  retention limit yet**. The audit log cannot be purged by the application role at all.

## Encryption

- **In transit**: TLS at the Railway and Vercel edge; the API redirects HTTP to HTTPS
  and sends HSTS (currently 1 hour).
- **At rest**: provider-managed volume/bucket encryption. Authenticator seeds are
  also encrypted in the database (`FORGE_FIELD_ENCRYPTION_KEY`); no other
  application-level field encryption. Customer-managed keys are a follow-up for compliance-sensitive
  tenants.

## Audit logging

Privileged actions (sign-in success/failure for known emails, password set/change,
role and status changes, invites, tenant provisioning/updates, branding, data
export/erasure, content and grading actions, release tools) append to the audit log
(`backend/apps/audit`), written server-side only. Append-only is enforced three ways:
the model refuses update/delete, a Postgres trigger blocks UPDATE/DELETE, and the
runtime role `forge_app` has no UPDATE/DELETE/TRUNCATE grant on the table.

The XP ledger and practical evaluations are write-once the same way (trigger, and no
DELETE grant on XP). The one exception is a sales demo tenant (plan `demo`, made only by
`manage.py seed_showcase`, holding made-up people): the superadmin "Reset demo" button
clears its history through `forge_demo_purge(tenant)`, a SECURITY DEFINER function that
refuses any other tenant, and the triggers allow the delete only inside it. The API
refuses to switch a tenant to the `demo` plan. Each reset is audited (`tenant.demo.reset`).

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

The SOC 2 readiness work (December 2026) closed several: two-step sign-in for admins,
richer audit entries with an off-database copy, an audit log viewer and export, access
reviews, session limits, per-IP limits on every sign-in path, JSON logs, a Sentry
scrubber and a daily retention job. What remains is tracked in
[`compliance/controls-matrix.md`](./compliance/controls-matrix.md); in short:

- No tenant SSO (SAML/OIDC).
- Rate-limit counters are per API instance until `FORGE_CACHE_URL` points at a shared Redis.
- The MCP sign-in page shares the account lockout but has no per-IP limit.
- No tamper-evident hash chain on the audit log; the JSON copy needs a log drain with
  at least a year's retention.
- xAPI statements and Engage attendance have no retention limit yet.
- No field-level encryption of sensitive free text.
- No documented restore drill yet; backups schedule pending.
- Policies in `compliance/policies/` are drafts until adopted.
