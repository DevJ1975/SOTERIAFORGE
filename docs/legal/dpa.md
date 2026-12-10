# Data processing agreement

_Last updated 2026-12-10_

> **DRAFT for counsel review.** Not yet approved; do not rely on it.

## 1. Scope

This data processing agreement ("DPA") is part of the terms of service, or other agreement, between Trainovation Technologies, LLC ("processor", "we") and the customer organization ("customer"). It applies to personal data that we process for the customer when providing Soteria Forge ("customer personal data"). If this DPA and the agreement conflict about personal data, this DPA wins. A countersigned copy is available on request.

## 2. Roles

The customer is the controller (or a processor acting for its own client) and we are its processor or service provider. Each side follows the data-protection laws that apply to it, including, where relevant, the GDPR, UK GDPR, the California Consumer Privacy Act (CCPA) and other US state privacy laws.

## 3. Instructions

We process customer personal data only on the customer’s documented instructions: the agreement, this DPA, and the customer’s use and configuration of the service. We will tell the customer if we believe an instruction breaks the law. We do not sell or share customer personal data, use it for targeted advertising, combine it with other data except as needed to provide the service, or use it to train AI models.

## 4. Our people

Everyone we allow to access customer personal data is bound by confidentiality, is trained on our security policies, and gets only the access their job needs. Access is reviewed regularly.

## 5. Security

We maintain the technical and organizational measures in Annex 2 and may improve them over time, but will not materially weaken them during the agreement.

## 6. Subprocessors

The customer authorizes the subprocessors listed on our subprocessors page. We bind each to data-protection terms at least as protective as this DPA and remain responsible for them. We will give at least 30 days’ notice (by email to the customer’s admin contact and on the subprocessors page) before adding or replacing one. If the customer objects on reasonable data-protection grounds and we cannot resolve it, the customer may end the affected service and receive a refund of prepaid fees for the unused term.

## 7. Helping the customer

Administrators can export, correct and delete learner records in the service. Where they cannot, we will help the customer answer requests from individuals, and pass on any request we receive directly. We will also give reasonable help with data-protection impact assessments and with consultations with regulators.

## 8. Security incidents

We will notify the customer without undue delay, and within 72 hours, after becoming aware of a breach of security leading to accidental or unlawful destruction, loss, alteration, unauthorized disclosure of, or access to customer personal data. The notice will describe what happened, the data and people affected, likely consequences and what we are doing about it, and we will update it as we learn more.

## 9. Return and deletion

Administrators can export customer data at any time. When the agreement ends, we keep customer personal data for 30 days so the customer can export it, then delete it from live systems. Copies in encrypted backups expire within 13 months. We may keep data longer only where the law requires it, and then only for that purpose.

## 10. Audits

Our security program is built to SOC 2 controls. On request, once a year, we will answer the customer’s reasonable security questionnaire and share our policies and, once available, our independent audit report under confidentiality. If those are not enough to show compliance, or a regulator requires it, the customer may audit us, at its own cost, with 30 days’ notice, during business hours and in a way that protects other customers’ data.

## 11. International transfers

Customer personal data is stored and processed in the United States. Where data-protection law requires a transfer mechanism, the European Commission’s Standard Contractual Clauses (Module 2, controller to processor, or Module 3, processor to processor) and, for UK data, the UK International Data Transfer Addendum are incorporated into this DPA, with the annexes below as their appendices, Irish law and courts for the Clauses, and the optional clauses left out.

## Annex 1: Details of the processing

- Subject matter and duration: providing Soteria Forge for the term of the agreement, plus the 30-day export period.
- Purpose: online and live safety training, assessment, simulation, certification, reporting and support.
- People: the customer’s employees, contractors, learners, instructors, evaluators and administrators.
- Data: name, work email or username, organization, role and position, profile photo or avatar, training progress, answers, scores, evaluations and certificates, live-class participation, AI tutor questions, and technical and audit logs.
- Sensitive data: none is required. Customers should not put health or other special-category data into free-text fields.
- Frequency: continuous, while the customer uses the service.

## Annex 2: Security measures

- Encryption of data in transit (TLS) and at rest; sensitive secrets such as second-factor seeds are encrypted at field level.
- Each customer’s data is separated at the database level (row-level security), not just in application code.
- Passwords and PINs stored only as salted hashes; minimum password length; rate limits on sign-in, reset and second-factor attempts.
- Multi-factor authentication required for administrators; idle sign-out, session limits and "sign out everywhere".
- Tamper-resistant audit log of administrative actions, and periodic access reviews with recorded sign-off.
- Hardened servers: key-only remote access, firewall, automatic security updates and intrusion blocking.
- Encrypted daily backups kept 35 days and monthly backups kept 13 months, with an off-site copy and a weekly automated restore test; documented business-continuity and disaster-recovery plan.
- Error reports scrubbed of names, emails and request bodies; AI tutor logs pseudonymized and deleted after 90 days.
- Written security policies covering access control, change management, incident response, vendor management and data retention, reviewed at least yearly.

## Annex 3: Subprocessors

The current list is on our subprocessors page and forms part of this DPA.

## Contact

Trainovation Technologies, LLC, Las Vegas, Nevada. support@soteriaforge.online
