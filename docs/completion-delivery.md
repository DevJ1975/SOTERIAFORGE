# Certificates and completion delivery

When a learner finishes a course, Forge now does all of this on its own:

1. Issues the certificate (PDF), a wallet card (PDF, credit-card size) and a digital badge.
2. Updates the training matrix for that person.
3. Emails the learner their certificate, with the wallet card attached.
4. Emails their supervisor (from the training matrix).
5. Emails HR, once per completion or in one summary each morning.
6. Sends the completion to the company's LMS: over xAPI to their LRS, and/or as a signed
   webhook to any other system (HRIS, non-xAPI LMS, Zapier).
7. Offers an "Add to LinkedIn" button on the learner's **My certificates** page.

Nothing is ever posted to LinkedIn for anyone. The button opens LinkedIn's own "Add license or
certification" form, filled in, and the learner decides whether to save it.

The wallet card and the certificate both say they are Soteria Forge completion documents and
**not** U.S. Department of Labor (DOL) or OSHA Outreach Training Program cards. Official
Outreach cards still come only through OSHA.

## What it looks like

### Certificate (letter, landscape)

![Certificate](images/completion-delivery/certificate.png)

Every certificate has a code and a QR code. Anyone can check it on the verify page
(`/verify/<code>`). The signature line is blank until the signature picture is added (see
[Adding the signature](#adding-the-signature)).

### Wallet card (3.375 × 2.125 in, front and back)

![Wallet card front and back](images/completion-delivery/wallet-card.png)

Page 1 of the PDF is the front, page 2 the back. Print at 100% (no "fit to page").

### Digital badge

![Badge states](images/completion-delivery/badges.png)

The badge is a picture (SVG) at `/api/public/certificates/<code>/badge.svg`. It changes by
itself: **current**, **expiring** (inside the reminder window), **expired**, **revoked**,
**renewed** (a newer certificate replaced it). People can put it in an email signature or on a
website and it always shows the true state.

## For learners: My certificates

The **History** item in the learner menu now opens **My certificates**.

![My certificates on a computer](images/completion-delivery/learner-certificates-desktop.png)

Each certificate has:

- **Certificate (PDF)** and **Wallet card (PDF)** downloads.
- **Badge**: opens the badge picture.
- **Check page**: the public page anyone can use to check it.
- **Add to LinkedIn**: only when the certificate is current and the company has LinkedIn
  turned on.

On iPhone Duo, folded and open:

| Folded (466 pt wide)                                                      | Open (890 pt wide)                                                    |
| ------------------------------------------------------------------------- | --------------------------------------------------------------------- |
| ![Folded](images/completion-delivery/learner-certificates-duo-folded.png) | ![Open](images/completion-delivery/learner-certificates-duo-open.png) |

## For company admins: Completion delivery settings

1. Sign in to the admin app.
2. On the dashboard, open **Certificates and completion notices**.

   ![Dashboard tile](images/completion-delivery/admin-dashboard-tile.png)

3. Choose who hears about each completion, then press **Save**.

   ![Completion delivery settings](images/completion-delivery/admin-completion-delivery.png)

| Setting                  | Default            | What it does                                                                                                                                   |
| ------------------------ | ------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| Attach the wallet card   | On                 | Adds the card PDF to the learner's email.                                                                                                      |
| Add to LinkedIn button   | On                 | Shows the button on My certificates.                                                                                                           |
| Company LinkedIn page ID | Blank              | With it, the certification shows the company logo on LinkedIn. It is the number in `linkedin.com/company/<number>/admin`.                      |
| Email the supervisor     | On                 | Uses the supervisor set in the training matrix. Says what was finished, the certificate code, and how much of their required training is done. |
| HR email addresses       | Blank              | Up to 10, comma separated.                                                                                                                     |
| HR emails                | One per completion | Or **One summary a day** (sent each morning with the daily jobs), or **Don't email HR**.                                                       |
| Webhook address          | Blank              | An `https` address that gets every completion as JSON (see below).                                                                             |
| Webhook secret           | Blank              | Used to sign each webhook. Write-only: it is never shown again.                                                                                |

The page works on iPhone Duo too:

![Settings folded](images/completion-delivery/admin-completion-delivery-duo-folded.png)

### A line on the certificate per course

In **Courses**, open a course. Under **Certificate validity** there is **Line on the
certificate**: a short note (up to 300 characters) printed under the course name, for example
_"Covers topics aligned with OSHA 10-hour General Industry training."_ Press **Save** under it.

![Line on the certificate](images/completion-delivery/admin-course-certificate-note.png)

## For connected systems

### xAPI (LMS / LRS)

If the company connected its LRS (admin **LRS** page), every `completed` statement now carries
the certificate in `result.extensions`:

- `<activity base>/extensions/certificate-code`
- `<activity base>/extensions/certificate-url` (the check page)
- `<activity base>/extensions/certificate-expires` (only when the certificate expires)

`<activity base>` is `XAPI_ACTIVITY_BASE`, the same base as every other Forge statement.

### Webhook (anything else)

Forge POSTs this JSON to the webhook address after each completion:

```json
{
  "event": "course.completed",
  "id": "delivery id (use it to ignore repeats)",
  "occurredAt": "2026-12-11T18:04:00+00:00",
  "tenant": { "id": "acme", "name": "Acme Manufacturing" },
  "learner": { "id": "…", "name": "Lee Learner", "email": "lee@acme.com" },
  "course": { "id": "…", "title": "Forklift Operator Safety" },
  "cycle": 1,
  "certificate": {
    "code": "49K6-NE5G-BE39",
    "verifyUrl": "https://soteriaforge.online/verify/49K6-NE5G-BE39",
    "badgeUrl": "https://…/api/public/certificates/49K6NE5GBE39/badge.svg",
    "expiresOn": "2027-01-05"
  },
  "requiredTraining": ["ids of the training-matrix assignments this completion satisfied"]
}
```

Headers: `X-Forge-Event: course.completed`, `X-Forge-Delivery: <id>`, and
`X-Forge-Signature: sha256=<hex>`, the HMAC-SHA256 of the raw body with the webhook secret.
To check it (Python):

```python
import hashlib, hmac
expected = "sha256=" + hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
ok = hmac.compare_digest(expected, request.headers["X-Forge-Signature"])
```

Any 2xx answer counts as delivered. Otherwise Forge tries again after 5, 10, 20, 40… minutes,
8 tries in all, then marks it failed (shown on the settings page). Only public `https`
addresses are allowed, and redirects are not followed. **Send a test webhook** on the settings
page sends a sample so the other side can be set up.

Systems that need more than this (for example a vendor LMS with its own API and no xAPI or
webhook intake) need a small connector built for that vendor. Tell us which one.

## For Jay / the server

### Adding the signature

The certificates show _Authorized signature_ over a blank line until a signature picture is
added. Either:

- put a PNG (transparent background, about 600 × 200 px) at
  `backend/apps/reports/assets/forge/signature.png` in the repo, or
- put it on the server and set `FORGE_CERTIFICATE_SIGNATURE_FILE=/path/to/signature.png`.

Then set the name and title printed under it:

```
FORGE_CERTIFICATE_SIGNER_NAME="Jay …"
FORGE_CERTIFICATE_SIGNER_TITLE="…"
```

The signature goes on every certificate and on the back of every wallet card.

### Other settings

| Variable                   | Default    |                                                 |
| -------------------------- | ---------- | ----------------------------------------------- |
| `FORGE_CERTIFICATE_DESIGN` | `forge`    | `classic` switches back to the old certificate. |
| `FORGE_PUBLIC_BADGE_RATE`  | `600/hour` | Badge picture requests per visitor.             |
| `FORGE_WEBHOOK_CHECK_RATE` | `30/hour`  | "Send a test webhook" presses per admin.        |

### Jobs

`deploy/vps/jobs.sh` now runs:

- every 5 minutes: `python manage.py send_completion_webhooks` (sends and retries webhooks);
- daily: `python manage.py send_completion_digest` (the HR summary).

Emails go through the normal email queue, so they send once outgoing email is set up.

### Notes

- Each step runs once per certificate and is remembered, so a retry never sends doubles.
- Turning HR emails on later does not send old completions.
- The Forge design is drawn in Python (reportlab). The Rust report renderer is still used when
  `FORGE_CERTIFICATE_DESIGN=classic`.
- The badge is SVG only for now (no PNG).
