# Certificates: QR check and expiry reminders

## What a certificate carries

Every Certificate of Completion (PDF) now shows:

- A **certificate code** like `7K3M-Q9TD-2HXW` under "Certificate ID" (12 characters,
  no I, L, O or U, so nothing is misread on paper).
- A **QR code** (bottom right) that opens `https://<root domain>/verify/<code>`.
- **Valid until**, when the course has a validity period, in place of "Issued by" (the
  issuer is already at the top).

The code lives in `learning.IssuedCertificate`, one row per finished pass (enrollment
cycle). It is issued when the learner finishes the course; completions from before this
change get theirs the first time their certificate is drawn. Name, course title and dates
are kept as issued, so renaming a course later doesn't change what a printed certificate
is checked against.

Layout: Rust `forge_report` (certificate spec 2, `qrcode` crate, QR drawn as vector
squares) with the reportlab fallback drawing the same QR. Django sends the new fields
only to a wheel reporting `CERTIFICATE_SPEC >= 2`; an older wheel gets the reportlab
version instead, so nothing breaks before the next `rust-wheels` release.

## The public check

- Page: storefront `/verify` (type a code) and `/verify/<code>` (QR link). It renders in
  the browser (`RenderMode.Client`), never pre-rendered.
- API: `GET /api/public/certificates/<code>`, no sign-in, rate-limited per IP
  (`FORGE_PUBLIC_VERIFY_RATE`, default 60/hour), `Cache-Control: no-store`, `noindex`.
- It shows only: status, code, learner name, course, issuer (tenant name), completion
  date, expiry date. Status is one of:
  - `current`: real and in date.
  - `expired`: real, past its "valid until" date.
  - `renewed`: the learner finished the course again; the newer certificate's expiry is shown.
  - `revoked`: withdrawn. Superadmins can withdraw one in Django admin ("Issued
    certificates", action "Withdraw").

## Validity period

Course setting **Certificate validity** (admin course editor, API `validForMonths`,
1 to 120 months; blank means it never expires). Expiry = completion date + months.
A change applies to certificates issued from then on.

## Reminders

`python manage.py send_certificate_reminders`, **once a day**. Safe to re-run.

- Points: `FORGE_CERTIFICATE_REMIND_DAYS` (default `90,60,30`) days before expiry, plus
  one "expired" notice after.
- Learner: one email per point (`certificate_expiring` / `certificate_expired`), when
  they have an email address. Courses the training matrix already tracks with a
  refresher period are left to the matrix (`docs/training-matrix.md`), so nobody gets
  two reminders.
- Tenant admins: one digest a day listing every certificate that reached a point
  (PIN-only learners included), linking to the "Expiring certifications" list on the
  client report page (`GET /api/reports/certificates/expiring?days=90`).
- Each certificate remembers the last point sent; a missed day sends only the most
  urgent one. Renewed, revoked and deactivated learners' certificates are skipped.

## Settings

| Variable                        | Default                              |
| ------------------------------- | ------------------------------------ |
| `FORGE_CERTIFICATE_VERIFY_URL`  | `https://<FORGE_ROOT_DOMAIN>/verify` |
| `FORGE_CERTIFICATE_REMIND_DAYS` | `90,60,30`                           |
| `FORGE_PUBLIC_VERIFY_RATE`      | `60/hour`                            |
