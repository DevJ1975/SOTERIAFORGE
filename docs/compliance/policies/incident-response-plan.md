# Incident Response Plan

> **Draft for adoption.** Not in force until the Security Owner approves it and staff
> acknowledge it. Replace the placeholders in the footer. Reflects the platform as of
> December 2026.

## 1. What counts as an incident

Any event that harms, or could harm, the confidentiality, integrity or availability of
Soteria Forge or customer data: unauthorized access, data exposure across tenants,
leaked credentials, malware, a vendor breach that affects us, or an outage beyond the
availability targets.

## 2. Roles

- **Incident lead**: the Security Owner, or whoever they name. Runs the response.
- **Responders**: engineers and vendors as needed.
- **Communications**: the CEO, or the incident lead when the same person.

## 3. Severity

| Level | Example                                                        | Response                      |
| ----- | -------------------------------------------------------------- | ----------------------------- |
| SEV1  | Confirmed customer data exposure; production down              | Start within 1 hour, any time |
| SEV2  | Suspected exposure; a security control failing; partial outage | Start within 4 hours          |
| SEV3  | Vulnerability with no sign of use; minor issue                 | Next business day             |

## 4. Steps

1. **Detect and report**: Sentry alerts, uptime alerts, audit log anomalies
   (lockouts, `auth.refresh.reused`, unexpected `superadmin.tenant.accessed`), vendor
   notices, or reports to security@trainovations.com.
2. **Triage**: open an incident record (ticket) with time, reporter and severity.
3. **Contain**: revoke sessions (sign out everywhere, MFA reset, deactivate members),
   rotate secrets in Railway, block the source, or take a service offline.
4. **Investigate**: use the audit log (filter by request id, IP, actor), JSON logs and
   Sentry. Preserve evidence before changing it.
5. **Eradicate and recover**: fix through the change process (emergency path if
   needed); restore from backup if data was damaged.
6. **Notify**: affected customers without undue delay, and within any contractual or
   legal deadline (for example 72 hours where GDPR applies). The notice says what
   happened, what data, what we did and what they should do.
7. **Review**: a blameless post-incident review within five business days, with
   actions tracked to completion.

## 5. Testing

A tabletop exercise at least once a year, with notes kept as evidence.

---

_Owner: Security Owner (<name>). Approved by: <name>. Effective: <date>. Reviewed
yearly; next review: <date>._
