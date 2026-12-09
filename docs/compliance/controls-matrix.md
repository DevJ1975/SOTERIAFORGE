# Controls matrix

Each control, the SOC 2 Trust Services Criteria it supports, where it lives, and the
evidence an auditor would sample. **Status** is one of: **In place** (built and
running), **Built — needs config** (in code, waiting on a production setting), **Process**
(a recurring task someone must do and record), or **Gap**.

Owner is the Security Owner unless noted. Replace with names before the audit.

## Access control (CC6)

| ID    | Control                                                                                                                           | Criteria     | Where                                                      | Evidence                                                 | Frequency   | Status                                                             |
| ----- | --------------------------------------------------------------------------------------------------------------------------------- | ------------ | ---------------------------------------------------------- | -------------------------------------------------------- | ----------- | ------------------------------------------------------------------ |
| AC-1  | Tenant isolation: every tenant row carries `tenant_id`, enforced by forced Postgres RLS and API scoping, with isolation tests     | CC6.1        | `backend/apps/tenants/rls.py`, `backend/tests/test_rls.py` | CI runs; isolation tests                                 | Every PR    | In place                                                           |
| AC-2  | Runtime DB role is not a superuser, has no BYPASSRLS, and cannot change the audit log                                             | CC6.1        | `backend/apps/tenants/dbroles.py`                          | `ensure_app_role` output; DB role listing                | Each deploy | In place                                                           |
| AC-3  | Role-based access; superadmin only by management command; tenant admins can't grant superadmin                                    | CC6.1, CC6.3 | `apps/accounts/permissions.py`, `grant_superadmin`         | Audit log `member.role.set`, `member.superadmin.granted` | Ongoing     | In place                                                           |
| AC-4  | Two-step sign-in (TOTP + recovery codes) required for superadmins and tenant admins; the API serves only enrolment until enrolled | CC6.1        | `apps/accounts/mfa.py`, `permissions.IsActiveMember`       | Access review `mfa` column; audit `auth.mfa.*`           | Ongoing     | In place                                                           |
| AC-5  | Password policy (12+ chars, common-password check) and lockout after 5 failures for 15 minutes; wrong codes count too             | CC6.1        | `forge/settings.py`, `apps/accounts/auth_views.py`         | Audit `auth.login.failed`, `auth.lockout`                | Ongoing     | In place                                                           |
| AC-6  | Per-IP rate limits on password, PIN and code sign-in, reset and sign-up                                                           | CC6.6        | `apps/accounts/throttles.py`                               | Settings; 429s in logs                                   | Ongoing     | Built — needs `FORGE_CACHE_URL` to share counters across instances |
| AC-7  | Sessions: 15-min access tokens; rotating refresh tokens with reuse detection; admins 12 h idle / 24 h max, others 14 d / 30 d     | CC6.1        | `apps/accounts/tokens.py`                                  | Settings; audit `auth.refresh.reused`                    | Ongoing     | In place                                                           |
| AC-8  | Admin consoles sign out after 30 minutes idle                                                                                     | CC6.1        | `libs/auth/src/lib/idle-sign-out.ts`                       | App config                                               | Ongoing     | In place                                                           |
| AC-9  | Sign out everywhere; password change and MFA reset end other sessions                                                             | CC6.1        | `/api/auth/sessions/revoke`                                | Audit `auth.sessions.revoked`, `auth.mfa.reset`          | On demand   | In place                                                           |
| AC-10 | Quarterly user access review of staff and admin accounts, signed off in the app                                                   | CC6.2, CC6.3 | `/access-review`, `manage.py access_review`                | Audit `access_review.completed` with a snapshot          | Quarterly   | Process                                                            |
| AC-11 | Deprovisioning: deactivating a member ends access at their next request                                                           | CC6.2        | `MemberStatusView`                                         | Audit `member.status.set`                                | On leave    | In place                                                           |
| AC-12 | Django admin off in production (`FORGE_DJANGO_ADMIN_ENABLED` for break-glass); edits mirrored to the audit log                    | CC6.1, CC6.6 | `forge/urls.py`, `apps/audit/signals.py`                   | Settings; audit `django_admin.*`                         | Ongoing     | In place                                                           |
| AC-13 | MFA on operator accounts: GitHub, Railway, Google Workspace, Sentry, Vercel, GoHighLevel                                          | CC6.1        | Each vendor's settings                                     | Screenshots                                              | Quarterly   | Process                                                            |
| AC-14 | AI assistant (MCP) access: OAuth 2.1 with PKCE, allowlisted redirect hosts, same sign-in and MFA as the app                       | CC6.1        | `apps/mcp/`                                                | Audit `oauth.client.registered`                          | Ongoing     | In place                                                           |

## Encryption and boundaries (CC6.7, C1)

| ID   | Control                                                                                                      | Criteria    | Where                                    | Evidence                      | Status                                         |
| ---- | ------------------------------------------------------------------------------------------------------------ | ----------- | ---------------------------------------- | ----------------------------- | ---------------------------------------------- |
| EN-1 | TLS everywhere; HTTP redirects to HTTPS; HSTS (raise to 1 year once every host is HTTPS-only)                | CC6.7       | `forge/settings.py`                      | Settings; SSL scan            | Built — HSTS at 1 h until F12                  |
| EN-2 | Data at rest encrypted by the provider (Railway volumes and bucket)                                          | CC6.7, C1.1 | Railway                                  | Railway security docs / SOC 2 | In place (vendor)                              |
| EN-3 | Authenticator seeds encrypted in the database (Fernet, `FORGE_FIELD_ENCRYPTION_KEY`)                         | C1.1        | `apps/accounts/mfa.py`                   | Code; settings                | Built — set the key in production              |
| EN-4 | Passwords, PINs, refresh tokens and recovery codes stored only as hashes                                     | C1.1        | `apps/accounts/`                         | Code                          | In place                                       |
| EN-5 | Private bucket; media served by short-lived signed URLs                                                      | C1.1        | `apps/assets`                            | Bucket settings               | In place                                       |
| EN-6 | Security headers: nosniff, frame denial on the API, CSP (report-only) and Permissions-Policy on the web apps | CC6.6       | `forge/settings.py`, `docker/nginx.conf` | Response headers              | Built — move CSP to enforce after a clean week |

## Monitoring and logging (CC4, CC7)

| ID   | Control                                                                                        | Criteria     | Where                                       | Evidence                           | Status                                          |
| ---- | ---------------------------------------------------------------------------------------------- | ------------ | ------------------------------------------- | ---------------------------------- | ----------------------------------------------- |
| LG-1 | Append-only audit log of privileged and security events, with IP, user agent and request id    | CC7.2        | `backend/apps/audit`                        | `/audit`, CSV export               | In place                                        |
| LG-2 | Every audit entry copied as a JSON line to the `forge.audit` logger for off-database retention | CC7.2        | `apps/audit/models.py`                      | Log drain retention setting        | Built — needs a log drain with 1-year retention |
| LG-3 | Structured JSON application logs with request ids; `X-Request-ID` on every response            | CC7.2        | `forge/logging.py`, `apps/audit/context.py` | Log samples                        | In place                                        |
| LG-4 | Error monitoring with alerting; PII, request bodies and tokens scrubbed                        | CC7.2, CC7.3 | `forge/sentry.py`, `libs/ui` sentry sink    | Sentry alert rules, issue history  | Built — needs `SENTRY_DSN` and alert rules      |
| LG-5 | Superadmin access to a tenant recorded (once per hour per tenant)                              | CC7.2        | `apps/accounts/authentication.py`           | Audit `superadmin.tenant.accessed` | In place                                        |
| LG-6 | Uptime monitoring of `/healthz` and the web apps with paging                                   | A1.1, CC7.2  | External monitor                            | Monitor history                    | Gap                                             |
| LG-7 | Monthly review of security alerts and the audit log for anomalies                              | CC4.1, CC7.3 | Process                                     | Dated review note                  | Process                                         |

## Change management (CC8)

| ID   | Control                                                                                    | Criteria     | Where                                      | Evidence                       | Status                             |
| ---- | ------------------------------------------------------------------------------------------ | ------------ | ------------------------------------------ | ------------------------------ | ---------------------------------- |
| CM-1 | Changes reach production only through reviewed pull requests with passing CI               | CC8.1        | GitHub rulesets (runbook)                  | PR history, ruleset screenshot | Gap — rulesets not yet set         |
| CM-2 | CI: lint, type checks, unit and isolation tests, migrations check, OpenAPI contract        | CC8.1        | `.github/workflows/ci.yml`                 | Workflow runs                  | In place                           |
| CM-3 | Security scanning: CodeQL, gitleaks, pip-audit, npm audit, Rust audit, Trivy images, SBOMs | CC7.1, CC8.1 | `.github/workflows/security.yml`, `ci.yml` | Workflow runs; Security tab    | In place                           |
| CM-4 | Dependabot version and security updates                                                    | CC7.1        | `.github/dependabot.yml`                   | Dependabot PRs                 | Built — turn on security updates   |
| CM-5 | Risk acceptance for unfixable advisories, with owner and expiry                            | CC3.2, CC7.1 | `.github/audit-allowlist.json`             | Reviewed PRs                   | In place                           |
| CM-6 | Separate staging and production environments; deploys wait for CI                          | CC8.1        | `.railway/railway.ts`                      | Railway settings               | Built — production env still empty |
| CM-7 | Infrastructure as code                                                                     | CC8.1        | `.railway/railway.ts`                      | Git history                    | In place                           |

## Availability (A1)

| ID   | Control                                             | Criteria | Where               | Evidence                   | Status                          |
| ---- | --------------------------------------------------- | -------- | ------------------- | -------------------------- | ------------------------------- |
| AV-1 | Daily database backups with retention               | A1.2     | Railway backups     | Backup schedule screenshot | Gap — schedule pending approval |
| AV-2 | Restore test at least yearly, timed against the RTO | A1.3     | BC/DR plan          | Restore drill notes        | Process                         |
| AV-3 | RPO 24 h and RTO 8 h targets documented             | A1.2     | BC/DR plan          | Plan                       | In place (draft)                |
| AV-4 | Health checks and automatic restarts                | A1.1     | `/healthz`, Railway | Railway settings           | In place                        |

## Confidentiality and retention (C1)

| ID   | Control                                                                | Criteria | Where                                       | Evidence                            | Status                          |
| ---- | ---------------------------------------------------------------------- | -------- | ------------------------------------------- | ----------------------------------- | ------------------------------- |
| CF-1 | Daily retention job: expired tokens, sessions, OAuth tokens, coach log | C1.2     | `manage.py purge_expired`, `retention` cron | Cron log                            | Built — deploy the cron service |
| CF-2 | Member data export and erasure                                         | C1.2, P  | `docs/compliance.md`                        | Audit `data.export`, `data.erasure` | In place                        |
| CF-3 | Data classification and handling rules                                 | C1.1     | Data policy                                 | Adopted policy                      | Process                         |

## Governance, risk and vendors (CC1–CC5, CC9)

| ID    | Control                                                               | Criteria     | Evidence                            | Status   |
| ----- | --------------------------------------------------------------------- | ------------ | ----------------------------------- | -------- |
| GV-1  | Information security policies adopted, reviewed yearly                | CC1.1, CC5.3 | Signed policies                     | Process  |
| GV-2  | Named Security Owner and control owners                               | CC1.3        | Org chart                           | Process  |
| GV-3  | Background checks before production access                            | CC1.4        | Check records                       | Process  |
| GV-4  | Security awareness training at hire and yearly; acceptable use signed | CC1.4, CC2.2 | Training records                    | Process  |
| GV-5  | Annual risk assessment and risk register                              | CC3.1–CC3.4  | Register                            | Process  |
| GV-6  | Vendor reviews (SOC 2 reports, DPAs) yearly                           | CC9.2        | [Subprocessors](./subprocessors.md) | Process  |
| GV-7  | Incident response plan; yearly tabletop                               | CC7.3–CC7.5  | Tabletop notes; incident tickets    | Process  |
| GV-8  | Annual third-party penetration test                                   | CC4.1, CC7.1 | Report and remediation              | Process  |
| GV-9  | Vulnerability disclosure contact                                      | CC2.3        | `SECURITY.md`                       | In place |
| GV-10 | Laptops with production access: disk encryption, screen lock, updates | CC6.8        | MDM or compliance-platform agent    | Process  |
