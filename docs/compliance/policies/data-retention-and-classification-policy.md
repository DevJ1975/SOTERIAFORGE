# Data Classification and Retention Policy

> **Draft for adoption.** Not in force until the Security Owner approves it and staff
> acknowledge it. Replace the placeholders in the footer. Reflects the platform as of
> December 2026.

## 1. Classification

| Level        | Examples                                                                               | Handling                                                                            |
| ------------ | -------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------- |
| Restricted   | Password/PIN hashes, token hashes, authenticator seeds, secrets and keys               | Never exported or logged; secrets only in Railway variables or the password manager |
| Confidential | Customer data: members, progress, answers, evaluations, uploads, coach logs, audit log | Only in the platform and approved vendors; exports only through audited features    |
| Internal     | Code, runbooks, non-customer business documents                                        | Company systems only                                                                |
| Public       | Storefront, marketing, published docs                                                  | No restrictions                                                                     |

Customer data never goes into tickets, chat or email beyond what an investigation
needs, and is never used in development or testing; use seeded demo data instead.

## 2. Retention

| Data                                     | Kept for                                          | How it is removed                          |
| ---------------------------------------- | ------------------------------------------------- | ------------------------------------------ |
| Customer data                            | The contract term, then 30 days                   | Tenant deletion on request; member erasure |
| Coach exchanges                          | 90 days                                           | `purge_expired` (daily cron)               |
| Expired refresh tokens and emailed links | 30 days after expiry                              | `purge_expired`                            |
| Sessions and expired OAuth tokens        | Until expiry                                      | `purge_expired`                            |
| Audit log                                | At least 1 year in the database and the log drain | Kept; trimmed only by a reviewed change    |
| Backups                                  | 14 days daily, 3 months weekly                    | Provider retention                         |
| Application logs                         | 30 days (90 for security-relevant)                | Log drain retention                        |

## 3. Disposal

Deletion uses the platform's own jobs and features, whose output is the evidence.
Devices that held customer data are wiped before reuse or disposal.

---

_Owner: Security Owner (<name>). Approved by: <name>. Effective: <date>. Reviewed
yearly; next review: <date>._
