# Risk Management Policy

> **Draft for adoption.** Not in force until the Security Owner approves it and staff
> acknowledge it. Replace the placeholders in the footer. Reflects the platform as of
> December 2026.

## 1. Risk assessment

At least once a year, and after major changes, the Security Owner reviews threats to
the platform (for example cross-tenant data exposure, account takeover, credential
leaks, vendor failure, data loss, loss of a key person, fraud) and records them in the
risk register.

## 2. Risk register

Each risk has: a description, likelihood and impact (1 to 5 each), current controls,
the decision (reduce, accept, transfer or avoid), an owner and a review date. Risks
scoring 15 or more need a treatment plan with a date. Accepted risks need the Security
Owner's sign-off.

Gaps in the [controls matrix](../controls-matrix.md), open security findings and accepted
dependency advisories (`.github/audit-allowlist.json`) feed the register.

## 3. Monitoring

The register is reviewed quarterly alongside the access review, and the Security
Owner reports the top risks to company leadership at least yearly.

---

_Owner: Security Owner (<name>). Approved by: <name>. Effective: <date>. Reviewed
yearly; next review: <date>._
