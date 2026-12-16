# Outgoing email

Forge sends every email through one queue (`backend/apps/mailer`). Production sends
through a **Bluehost mailbox over SMTP**: `no-reply@soteriaforge.online`, with replies
going to `support@soteriaforge.online`.

## What Forge sends

| Kind                                                                  | When                                                                 | Urgent\* | Code                    |
| --------------------------------------------------------------------- | -------------------------------------------------------------------- | -------- | ----------------------- |
| `invite`                                                              | A member or tenant admin is invited                                  | yes      | `accounts/emails.py`    |
| `password_reset`                                                      | "Forgot password"                                                    | yes      | `accounts/emails.py`    |
| `sign_in_code`                                                        | Mobile app sign-in with a work email (6-digit code)                  | yes      | `accounts/emails.py`    |
| `use_password`                                                        | Code asked for a staff account (they use a password)                 | yes      | `accounts/emails.py`    |
| `pin_paused`                                                          | Many wrong PINs in a tenant: alert to each tenant admin              | yes      | `accounts/guard.py`     |
| `training_due` / `_overdue` / `_expiring` / `_expired` / `_refresher` | Training matrix reminders, to the employee and/or supervisor         | no       | `workforce/notify.py`   |
| `training_digest`                                                     | Monday overdue digest to tenant admins                               | no       | `workforce/notify.py`   |
| `certificate`                                                         | A learner finishes a course (Certificate of Completion PDF attached) | no       | `learning/progress.py`  |
| `certificate_expiring` / `_expired`                                   | 90/60/30 days before a certificate expires, and once after           | no       | `learning/expiry.py`    |
| `certificate_expiry_digest`                                           | Daily list for tenant admins of certificates that hit a reminder     | no       | `learning/expiry.py`    |
| `seat_invite`                                                         | A company offers an academy learner a seat in a class                | no       | `programs/services.py`  |
| `purchase_ready`                                                      | A GoHighLevel purchase was provisioned                               | no       | `crm/payments.py`       |
| `support_staff` / `support_reply`                                     | Support ticket opened or answered (staff) / answered or resolved     | no       | `support/notify.py`     |
| `idea_update` / `safety_idea`                                         | Ideas board: status/answer for the author / new safety idea (admins) | no       | `suggestions/notify.py` |
| `passkey_added` / `passkey_removed`                                   | Someone added or removed fingerprint/face sign-in on the account     | yes      | `accounts/passkeys.py`  |
| `test`                                                                | `manage.py send_test_email`                                          | yes      | `mailer/management`     |

\*Urgent mail may use the last `FORGE_EMAIL_URGENT_RESERVE` sends of the hour, so a
password reset still goes out when reminders have used up most of the limit.

Wording is in `mailer/content.py`; the layout (HTML + plain text) is
`mailer/templates/mailer/email.{html,txt}`.

## Language (English / Spanish)

Every email exists in English and Spanish (`usted`). `mailer/i18n.lang_for()` picks:

1. the person's own choice (`Member.email_language`: admin People page, or the console's
   Invite people form),
2. else the organization's default (`branding.emailLanguage`: admin app > Branding),
3. else English.

Dates are written out per language (`5 de diciembre de 2026`). A new email kind must
pass `lang` to its `content.py` builder; `test_every_builder_has_spanish_wording`
fails otherwise.

## Seeing what was sent (console Email page)

The superadmin console's **Email** page (`/email`, API `/api/platform/email`) shows the
setup (provider, From, limits, paused or not, who gets new support tickets), counts,
the newest 100 emails across every organization (filter by status, organization, kind,
address), **Send test email** (EN/ES), **Try now** for a queued email, and the
do-not-send list with **Allow again**. Bodies are never sent to the browser.

Invites show their email status in both places people are invited (console Invite
people, admin People page), with **Resend email** / **Resend invite**: a fresh link,
emailed again; the old link stops working.

## Tenant branding

Each email uses the tenant's branding (admin app > Branding), falling back to Soteria
Forge's own:

- **Sender name**: `branding.emailFromName`, else "<Tenant name> via Soteria Forge".
  The address is always `no-reply@<root domain>` so SPF/DKIM/DMARC pass.
- **Logo**: `branding.logoUrl` (https only), else the Forge shield.
- **Button and top bar color**: `branding.colors["--assurance-color-primary"]` (hex only),
  else Forge ember `#DC481B`.

## How sending works

1. `outbox.send(...)` stores an `OutboundEmail` row and tries to send it straight away.
2. If the mail host is down, refuses the login, or times out, the row stays `queued`
   and `manage.py send_queued_email` retries it with backoff (1, 2, 4 ... minutes, up to
   6 hours apart), `FORGE_EMAIL_MAX_ATTEMPTS` times (default 8), then marks it `failed`.
3. **Sending limits.** Bluehost caps outgoing mail (Professional Email: 200 per hour and
   500 per day per mailbox; cPanel mail: 200 per hour per domain). Forge stays under
   `FORGE_EMAIL_PER_HOUR` (180) and `FORGE_EMAIL_PER_DAY` (480). Anything over waits in the
   queue and goes out the next hour. If Bluehost still answers "exceeded the max emails",
   Forge pauses all sending for `FORGE_EMAIL_LIMIT_PAUSE_MINUTES` (30).
4. Bodies can hold a sign-in link or code, so they are blanked once an email is sent or
   given up on. Log rows are deleted after `FORGE_EMAIL_LOG_RETENTION_DAYS` (90) by
   `purge_expired`.
5. **Bounces.** Bluehost has no bounce webhooks. `manage.py process_email_bounces`
   reads new messages in the sending mailbox over IMAP and puts hard-bounced addresses
   (5.x.x) and spam complaints on the do-not-send list (`EmailSuppression`). Forge never
   emails a listed address again; delete the row in Django admin to undo that.

Superadmins can see the queue and the do-not-send list in Django admin (`/admin/`,
when `FORGE_DJANGO_ADMIN_ENABLED` is on): "Outgoing email". Bodies are never shown there.

## Cron jobs

| Command                                       | How often                 |
| --------------------------------------------- | ------------------------- |
| `python manage.py send_queued_email`          | every minute              |
| `python manage.py process_email_bounces`      | every 15 minutes          |
| `python manage.py purge_expired`              | daily (already scheduled) |
| `python manage.py send_certificate_reminders` | daily                     |

On the VPS these go in `deploy/vps/jobs.sh`. On Railway, add a cron service with the
API image.

## Sending through GoHighLevel (current choice)

`FORGE_EMAIL_TRANSPORT=ghl` sends every email through GoHighLevel's LC Email instead
of SMTP, using the same GHL integration as the CRM sync (`GHL_TOKEN`,
`GHL_LOCATION_ID`). The queue, retries, throttle and suppression list work the same.
For each email, `apps/mailer/ghl_transport.py`:

1. Upserts the recipient as a GHL contact (email only, so a name the sales team keeps
   is not overwritten) and tags it `forge-transactional`. The contact id is cached
   for a day.
2. Uploads a certificate PDF, if there is one, to the conversation's attachments.
3. Sends the HTML and plain-text parts with `POST /conversations/messages`
   (`type: Email`). GHL's email message id is stored as the row's `message_id`.

Errors: 429 pauses all sending (like an SMTP limit reply). A 400/404/413/415/422 fails
the email for good. A 401/403 (token or scope) and anything else are retried.

What changes compared with SMTP:

- Every recipient, including employer tenants' learners, becomes a GHL contact, and
  GHL keeps a copy of every email (reset links included) in that contact's
  conversation. Keep `forge-transactional` contacts out of marketing campaigns.
- There is no Reply-To field: replies land in the GHL conversation inbox.
- Bounces: GHL has no bounce mailbox, so `process_email_bounces` asks GHL about each
  email sent in the last 3 days (`GET /conversations/messages/email/{id}`, needs the
  token scope `conversations/message.readonly`). `bounced`/`failed`/`undelivered` mark
  the row bounced and put the address on the do-not-send list; `complained` too, as a
  complaint. Delivered/opened emails are remembered (cache) and not asked about again.
  A contact who is set to email DND in GHL stops getting Forge email too.
- Erasure: `DataErasureView` deletes the person's GHL contact (found by email). If
  GHL can't be reached, the audit entry says `ghl_contact: not deleted` and the
  contact must be deleted in GHL by hand.

Setup in GHL (Jay):

1. **Sending domain.** Settings > Email Services > Dedicated Domain: add a subdomain
   such as `mg.soteriaforge.online`, then add the DNS records GHL shows to Bluehost DNS
   and click Verify. Mail then goes out as `no-reply@soteriaforge.online` with DKIM for
   the subdomain, which passes DMARC (relaxed alignment). Without this, GHL sends from
   its shared domain and resets are likelier to land in spam.
2. **Token scopes.** Settings > Private Integrations > "Soteria Forge API": make sure
   it has `contacts.write`, `conversations.write`, `conversations/message.write` and,
   for bounce checks, `conversations/message.readonly`.
3. **Server settings:** `FORGE_EMAIL_TRANSPORT=ghl`, `GHL_TOKEN`, `GHL_LOCATION_ID`.
   `GHL_EMAIL_FROM` only if the From address must differ from `DEFAULT_FROM_EMAIL`.
4. Test with `manage.py send_test_email you@example.com`.

LC Email is billed per email sent from the GHL wallet. Raise `FORGE_EMAIL_PER_HOUR`
and `FORGE_EMAIL_PER_DAY` (or set 0 for no limit) when GHL is the host, since the
Bluehost mailbox limits no longer apply.

## Setting it up with SMTP (Bluehost mailbox, fallback)

### 1. Create the mailbox in Bluehost

Bluehost Portal > Email > create `no-reply@soteriaforge.online` (Professional Email, or
cPanel email if the plan has it). Pick a long password and keep it in your password
manager. **Do not change the MX records** if Bluehost offers to: admin@ and support@
keep arriving through ImprovMX (see "Trade-off" below). Afterwards, check the DNS tab:
if Bluehost replaced the MX records with its own (`mx1.titan.email` / `mx2.titan.email`
or `soteriaforge.online`), put back `mx1.improvmx.com` (priority 10) and
`mx2.improvmx.com` (priority 20) and delete Bluehost's.

### 2. DNS records in Bluehost

Bluehost Portal > Domains > soteriaforge.online > DNS. The full list with copy-ready
values is in the project file `go-live/email-dns-records.md`. In short:

| Type                        | Host                                        | Value                                                          |
| --------------------------- | ------------------------------------------- | -------------------------------------------------------------- |
| TXT (edit the existing SPF) | `@`                                         | `v=spf1 include:spf.improvmx.com include:spf.titan.email ~all` |
| TXT (DKIM)                  | as shown by Bluehost, ends in `._domainkey` | as shown by Bluehost (`v=DKIM1; k=rsa; p=...`)                 |
| TXT (DMARC)                 | `_dmarc`                                    | `v=DMARC1; p=none; rua=mailto:admin@soteriaforge.online; fo=1` |

- There must be **only one** SPF record. Edit the existing ImprovMX one, don't add a
  second. With **cPanel email** instead of Professional Email, use the `include:` that
  cPanel > Email Deliverability suggests in place of `include:spf.titan.email`.
- DKIM: Professional Email > Email Reputation > Add DKIM record shows the host name and
  value; cPanel > Email Deliverability shows them for cPanel mail. Then click Verify.
- DMARC: start with `p=none` (report only). After two to four weeks of clean reports
  (they arrive at admin@), change it to `p=quarantine`.

### 3. Server settings

On the VPS run `deploy/vps/set-secret.sh` for the password (it never goes in chat):

```
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.titan.email           # cPanel mail: mail.soteriaforge.online
EMAIL_PORT=465
EMAIL_USE_SSL=true
EMAIL_HOST_USER=no-reply@soteriaforge.online
EMAIL_HOST_PASSWORD=<set-secret.sh>
DEFAULT_FROM_EMAIL=Soteria Forge <no-reply@soteriaforge.online>
FORGE_EMAIL_REPLY_TO=support@soteriaforge.online
# Bounce processing (same mailbox; user/password default to the SMTP ones):
EMAIL_BOUNCE_IMAP_HOST=imap.titan.email   # cPanel mail: mail.soteriaforge.online
```

Then check it: `python manage.py send_test_email you@yourdomain.com --tenant <tenant-id>`.
It prints "Sent." or the mail host's error.

Railway note: Railway only allows outbound SMTP on the Pro plan and above. On the Hobby
plan the send times out; the VPS has no such block.

### Trade-off: keeping ImprovMX for incoming mail

admin@ and support@ arrive through ImprovMX, so the MX records point there, not at
Bluehost. Sending through Bluehost works without its MX records. The catch is bounces:
a remote server returns a bounce to `no-reply@soteriaforge.online`, which goes to
ImprovMX, not the Bluehost mailbox. So `process_email_bounces` only sees bounces that
Bluehost's own server writes back to the mailbox. If Forge ever needs full bounce
handling, move MX to Bluehost and recreate admin@ and support@ as forwarders there,
then drop ImprovMX.

## Local development

With no `EMAIL_BACKEND`, emails print to the API log (console backend), still through
the queue. Tests use Django's in-memory outbox.
