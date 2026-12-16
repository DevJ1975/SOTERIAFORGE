# Business Continuity and Disaster Recovery Plan

> **Draft for adoption.** Not in force until the Security Owner approves it and staff
> acknowledge it. Replace the placeholders in the footer. Reflects the platform as of
> December 2026.

## 1. Targets

| Measure                        | Target                                         |
| ------------------------------ | ---------------------------------------------- |
| Recovery point objective (RPO) | 24 hours of data at most (daily backups)       |
| Recovery time objective (RTO)  | 8 hours to restore service                     |
| Availability goal              | 99.5% monthly, excluding announced maintenance |

## 2. What we back up

- **Postgres** (all customer data): Railway backups, daily, kept at least 14 days, plus
  a weekly copy kept 3 months.
- **Object storage** (uploaded course files): provider durability; content can be
  re-imported from source packages.
- **Code and infrastructure**: GitHub (the repository and `.railway/railway.ts`).
- **Secrets**: Railway variables; the list of names (not values) is kept in
  `docs/archive/railway-go-live-plan.md`. `FORGE_FIELD_ENCRYPTION_KEY` and
  `DJANGO_SECRET_KEY` are also kept in the Company password manager, because
  authenticator seeds can't be read without them.

## 3. Scenarios

| Scenario                    | Response                                                                                              |
| --------------------------- | ----------------------------------------------------------------------------------------------------- |
| Bad deploy                  | Roll back to the previous Railway deployment                                                          |
| Data corruption or deletion | Restore the latest good backup to a new database, verify, switch over                                 |
| Railway region outage       | Wait for recovery if within RTO; otherwise restore the latest backup into another region from the IaC |
| Vendor account loss         | Recover with the vendor; MFA and recovery codes for operator accounts kept in the password manager    |
| Key person unavailable      | A second person holds password-manager access and this plan                                           |

## 4. Testing

A restore test at least yearly: restore the latest backup to a scratch database, run
the isolation tests and a sign-in against it, time it against the RTO, and keep notes.

---

_Owner: Security Owner (<name>). Approved by: <name>. Effective: <date>. Reviewed
yearly; next review: <date>._
