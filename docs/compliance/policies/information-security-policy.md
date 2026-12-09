# Information Security Policy

> **Draft for adoption.** Not in force until the Security Owner approves it and staff
> acknowledge it. Replace the placeholders in the footer. Reflects the platform as of
> December 2026.

## 1. Purpose and scope

Sets how Trainovations (the Company) protects Soteria Forge and the customer data in
it. Applies to everyone with access to the platform's code, infrastructure or
customer data: employees, contractors and anyone acting for the Company.

## 2. Roles

- **Security Owner** — accountable for this policy set, risk, incidents and the
  compliance program. Reports to the CEO (or is the CEO in a founder-led company,
  with an outside advisor reviewing the program yearly).
- **Control owners** — named in the [controls matrix](../controls-matrix.md); run
  their controls and keep the evidence.
- **Everyone** — follows these policies and reports suspected incidents at once to
  security@trainovations.com.

## 3. Policy set

| Policy                                                                             | Covers                                         |
| ---------------------------------------------------------------------------------- | ---------------------------------------------- |
| [Access control](./access-control-policy.md)                                       | Accounts, roles, MFA, reviews, offboarding     |
| [Change management](./change-management-policy.md)                                 | Code, infrastructure and configuration changes |
| [Incident response](./incident-response-plan.md)                                   | Detecting, handling and reporting incidents    |
| [Business continuity and DR](./business-continuity-and-dr-plan.md)                 | Backups, restore, RPO/RTO                      |
| [Data classification and retention](./data-retention-and-classification-policy.md) | Data levels, handling, disposal                |
| [Vendor management](./vendor-management-policy.md)                                 | Choosing and reviewing vendors                 |
| [Acceptable use](./acceptable-use-policy.md)                                       | Devices, accounts, data handling by staff      |
| [Risk management](./risk-management-policy.md)                                     | Risk assessment and the register               |

## 4. People security

- Background checks (as local law allows) before anyone gets production or customer
  data access.
- Security awareness training at hire and every year; the acceptable use policy is
  signed at hire and after each change.
- Onboarding grants only the access the role needs (access control policy §4).
  Offboarding removes all access on the last working day, recorded on a checklist.
- Breaches of these policies may lead to disciplinary action up to termination.

## 5. Security principles

- **Least privilege** and **separation of tenants** in the product and in operations.
- **Defense in depth**: API checks, Postgres row-level security, network isolation.
- **Secure by default**: secrets only as Railway variables, never in code; private
  storage; TLS everywhere.
- **Evidence**: controls should leave records (audit log, CI runs, tickets) without
  extra work.

## 6. Exceptions

An exception needs the Security Owner's written approval, a reason, compensating
controls and an expiry date. Exceptions are listed in the risk register.

## 7. Review

The policy set is reviewed at least yearly and after major changes to the platform or
the business.

---

_Owner: Security Owner (<name>). Approved by: <name>. Effective: <date>. Reviewed
yearly; next review: <date>._
