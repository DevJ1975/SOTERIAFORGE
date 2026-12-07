# Vendor Management Policy

> **Draft for adoption.** Not in force until the Security Owner approves it and staff
> acknowledge it. Replace the placeholders in the footer. Reflects the platform as of
> December 2026.

## 1. Scope

Vendors that store, process or can access customer data, or whose failure would stop
the service. The current list is in [subprocessors](../subprocessors.md).

## 2. Before onboarding

- Check the vendor's security: a current SOC 2 Type 2 or ISO 27001 report, or a
  security questionnaire when neither exists.
- Sign a DPA if it processes personal data.
- Send it only the data the feature needs (for example, Sentry gets scrubbed errors).
- Add it to the subprocessor list and give customers notice as contracts require.

## 3. Yearly review

For each vendor: get the newest report, read the exceptions and complementary user
entity controls, confirm we meet the ones that apply to us, and note the result in the
subprocessor list. A vendor with serious unaddressed issues goes in the risk register.

## 4. Offboarding

Remove access and keys, confirm deletion of our data, and update the subprocessor list.

---

_Owner: Security Owner (<name>). Approved by: <name>. Effective: <date>. Reviewed
yearly; next review: <date>._
