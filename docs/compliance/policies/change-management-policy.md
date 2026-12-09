# Change Management Policy

> **Draft for adoption.** Not in force until the Security Owner approves it and staff
> acknowledge it. Replace the placeholders in the footer. Reflects the platform as of
> December 2026.

## 1. Scope

Every change to Soteria Forge's code, database schema, infrastructure (`.railway/`)
and production configuration (Railway variables, DNS, GitHub settings).

## 2. Standard changes

1. Work happens on a branch and reaches `main` (production) or the integration branch
   (staging) only through a pull request.
2. Every pull request needs at least one approval from someone other than the author
   (code owners per `.github/CODEOWNERS`), and passing CI and Security checks. GitHub
   rulesets enforce this; force pushes and branch deletion are blocked.
3. The pull request describes the change, its risk and how it was tested (template in
   `.github/pull_request_template.md`).
4. Railway deploys only after CI passes. Staging is checked before production.
5. Database migrations are reviewed in the pull request and must be reversible or have
   a written rollback plan.

For a one-person team, a second reviewer may be an outside contractor or advisor; if
nobody is available, the author records a self-review checklist on the PR and the
Security Owner reviews merged changes monthly. This is an exception (see the
information security policy §6) to remove as the team grows.

## 3. Emergency changes

A fix needed to stop an active incident may be merged with a lighter review, but must
still pass CI. It is reviewed after the fact within two business days and linked from
the incident record.

## 4. Configuration changes

Changes to production variables, DNS and GitHub or Railway security settings are made
by the Security Owner or with their approval, recorded in a ticket, and checked in the
quarterly settings review (`docs/compliance/runbooks/repository-settings.md`).

## 5. Dependencies

Dependabot raises version and security updates weekly. High and critical advisories
block CI; one that cannot be fixed yet may be accepted only by the risk owner in
`.github/audit-allowlist.json`, with a reason and an expiry date.

---

_Owner: Security Owner (<name>). Approved by: <name>. Effective: <date>. Reviewed
yearly; next review: <date>._
