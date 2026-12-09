# Compliance — SOC 2 readiness

> **Not an attestation.** Soteria Forge has not been audited. These documents describe
> the controls in place and the policies the company intends to adopt. A SOC 2 report
> needs a licensed CPA firm, and a Type 2 report also needs an observation period
> (usually 3 to 12 months) during which these controls operate and leave evidence.

| Document                                                         | What it is                                                        |
| ---------------------------------------------------------------- | ----------------------------------------------------------------- |
| [System description](./system-description.md)                    | What is in scope: components, data, people, subprocessors         |
| [Controls matrix](./controls-matrix.md)                          | Each control, the criteria it meets, where it lives, its evidence |
| [Subprocessors](./subprocessors.md)                              | Vendors that store or process customer data                       |
| [Policies](./policies/)                                          | Drafts to adopt: security, access, change, incident, BC/DR, …     |
| [Repository settings runbook](./runbooks/repository-settings.md) | GitHub and Railway settings that back change management           |
| [Personal data and retention](../compliance.md)                  | GDPR/CCPA handling, export, erasure, retention                    |

Scope: the **Security** criteria (CC1 to CC9), plus **Availability** (A1) and
**Confidentiality** (C1). Processing Integrity and Privacy are out of scope for the
first report.

## Evidence

Most evidence comes from the system itself:

- **Audit log** (`/audit` in the admin and superadmin consoles; CSV export): sign-ins,
  two-step sign-in events, role and status changes, access review sign-offs,
  exports, erasures, superadmin access to tenants.
- **Access review** (`/access-review`; `manage.py access_review`): quarterly sign-off
  recorded in the audit log.
- **GitHub**: pull requests, reviews, CI and Security workflow runs, Dependabot.
- **Railway**: deployment history, backup schedule, the `retention` cron log.
- **Sentry**: error alerts and their resolution.

Keep dated screenshots of settings pages and the outputs of periodic tasks in a
compliance platform or `docs/compliance/evidence/` (outside version control if they
show personal data).
