# GoHighLevel CRM sync

Forge sends academy sign-ups, public program registrations and storefront "Talk to us"
leads to one GoHighLevel (GHL) sub-account. GHL runs sales follow-up and marketing.
Transactional email (invites, password resets) stays on Forge's own SMTP.

## What is sent

| Forge event                    | GHL contact                                                                   | Tags                                                                                | Opportunity                                  |
| ------------------------------ | ----------------------------------------------------------------------------- | ----------------------------------------------------------------------------------- | -------------------------------------------- |
| Program registration (academy) | Upsert by email: name, phone, company                                         | `soteria-forge`, `sf-academy`, `sf-program-<slug>`, `sf-individual` or `sf-company` | Registration pipeline, value = price x seats |
| Storefront "Talk to us"        | Upsert by email: name, phone, company, plus a note with team size and message | `soteria-forge`, `sf-lead`, `sf-b2b`                                                | Sales pipeline, named after the company      |
| Marketing consent ticked       |                                                                               | adds `sf-marketing-opt-in`                                                          |                                              |
| Member erased (superadmin)     | Contact deleted                                                               |                                                                                     |                                              |

Only the public academy tenant syncs. Employer tenants' learners never leave Forge.
Nothing from the learning record (scores, attempts, progress) is sent.

**Only market to contacts tagged `sf-marketing-opt-in`.** Build GHL workflows that
send newsletters or offers with that tag as a filter. Sales follow-up to a lead who
asked to be contacted is fine without it. Texting needs separate SMS consent.

## How it works

1. The request that registers someone or saves a lead also writes a `CrmEvent` row
   (ids only, no personal data) in the same transaction.
2. The `crm-worker` Railway cron runs `python manage.py forward_crm` every 5 minutes.
   It reads the current rows, calls GHL, stores the GHL ids in `CrmLink`, and retries
   failures with backoff (1 minute doubling to 6 hours).
3. Leads are also kept in Forge (Django admin, "CRM (GoHighLevel)" > Leads), so nothing
   is lost while the sync is off.

## Setting it up

1. In GHL, open the sub-account, then **Settings > Private Integrations > Create new
   integration**. Give it the scopes `contacts.write`, `contacts.readonly`,
   `opportunities.write` and `opportunities.readonly`. Copy the token (shown once).
2. Note the sub-account's **Location ID** (Settings > Business Profile).
3. Optional: create two pipelines, e.g. "Program registrations" and "B2B sales", and
   copy each pipeline's id and the id of the stage new deals should land in. Without
   them, Forge syncs contacts and tags only.
4. Set these variables on the Railway `api` service (the `crm-worker` references them):

   | Variable                                                    | Value                                                          |
   | ----------------------------------------------------------- | -------------------------------------------------------------- |
   | `GHL_ENABLED`                                               | `true`                                                         |
   | `GHL_TOKEN`                                                 | the Private Integration token (`railway variable set --stdin`) |
   | `GHL_LOCATION_ID`                                           | the Location ID                                                |
   | `GHL_REGISTRATION_PIPELINE_ID`, `GHL_REGISTRATION_STAGE_ID` | optional                                                       |
   | `GHL_SALES_PIPELINE_ID`, `GHL_SALES_STAGE_ID`               | optional                                                       |

   Optional overrides: `GHL_API_BASE` (default `https://services.leadconnectorhq.com`),
   `GHL_API_VERSION` (default `2021-07-28`), `FORGE_PUBLIC_LEAD_RATE` (default `10/hour`
   per IP).

5. Use a test sub-account on staging, or leave `GHL_ENABLED` off there.
6. Rotate the token every 90 days (GHL keeps the old one working for 7 days).

Only events created after `GHL_ENABLED` is turned on are sent.

## Payments: GHL checkout unlocks Forge

People pay in GoHighLevel (Stripe underneath). Forge picks up the paid order and
seats or enrolls them in the academy tenant. A refund takes that access away again.

**1. Map each GHL price to what it buys.** On the API service:

```
python manage.py ghl_products set <ghl price id> --label "Cohort seat" --offering <offering id>
python manage.py ghl_products set <ghl price id> --label "Team of 10" --offering <offering id> --seats 10
python manage.py ghl_products set <ghl price id> --label "Virtual Forklift Academy" --course <course id>
python manage.py ghl_products list
python manage.py ghl_products payments   # recent orders and what happened to each
```

One unit of a price with `--seats 1` registers the buyer as an individual and seats
them. More seats make a company registration the buyer fills from the portal, as for
any company sign-up. A `--course` price enrolls the buyer in that course.

**2. Turn on the order pull (recommended, no GHL workflow needed).** Put the sub-account's
Private Integration Token in `GHL_TOKEN` and its id in `GHL_LOCATION_ID` on the API
service (the crm-worker cron inherits them). The token needs the
`payments/orders.readonly` and `invoices.readonly` scopes as well as the contact ones.
Every 5 minutes the crm-worker lists orders and invoices paid, refunded or voided in the
last 30 days and applies the new ones
(`apps/crm/order_sync.py`). This works even with `GHL_ENABLED` off; that switch only
controls the contact sync. The worker log shows `Order sync: applied N, unmatched N, ...`.

**Invoices.** For a company paying by invoice, create the GHL invoice with a mapped
price as a line item (or start from the "Soteria Forge" invoice templates). When the
invoice is paid, the buyer on the invoice gets the seats like a checkout purchase; a
refunded or voided invoice takes them back. An order GHL records for the paid invoice is
skipped, so it never counts twice.

**Optional: instant webhook.** For access within seconds instead of within 5 minutes,
also put a long random value in `GHL_WEBHOOK_SECRET` and build two GHL workflows
(Automation, then Workflows). Without the secret the webhook answers 503; the order
pull still works. Both paths are idempotent, so running both never doubles an order.

| Workflow             | Trigger                                              | Action               |
| -------------------- | ---------------------------------------------------- | -------------------- |
| Forge: grant access  | Payment Received (and Order Submitted for $0 prices) | Custom Webhook, POST |
| Forge: revoke access | Refund, or subscription cancelled                    | Custom Webhook, POST |

Custom Webhook settings: URL `https://<api host>/api/integrations/ghl/payment`, header
`X-Forge-Webhook-Secret: <the secret>`, JSON body:

```json
{
  "event": "paid",
  "orderId": "{{order.id}}",
  "priceId": "{{order.price_id}}",
  "email": "{{contact.email}}",
  "firstName": "{{contact.first_name}}",
  "lastName": "{{contact.last_name}}",
  "company": "{{contact.company_name}}",
  "phone": "{{contact.phone}}",
  "quantity": "{{order.quantity}}",
  "amount": "{{order.amount}}"
}
```

Pick the real merge fields from the workflow's custom-value picker; the names above are
placeholders. The revoke workflow sends `"event": "refunded"` (or `"cancelled"`) with
the same `orderId`. Snake case keys (`order_id`, `price_id`) are accepted too.

**What Forge does**

- **Idempotent:** each `orderId` is applied once; a retried webhook changes nothing.
- **New buyers** get an academy account and the usual set-your-password invite.
  Existing learners get a short "You're in" email.
- **Unmatched price or a full/closed class:** stored as `unmatched` or `failed`, logged
  and audited, and nothing is granted. Fix the mapping or the class, then re-send the
  webhook from the workflow's history; it is applied then.
- **Refund or cancellation:** the registration is cancelled and its seats freed;
  enrollments nobody started are removed. Progress already made and certificates
  earned stay on record.
- GHL always gets 200 for a handled order (even `unmatched`/`failed`), because retrying
  won't fix those; a person will.

## Privacy

- Sign-up and registration take `marketingOptIn` (unticked by default); the time it was
  given is stored on the member (`marketing_opt_in_at`) and shown in their data export.
- Erasure clears the consent, cancels anything still queued for the member, and queues
  deletion of their GHL contact (sent even if the sync was turned off since).
- Leads are not members; delete a lead's row in Django admin and its GHL contact by hand
  if they ask.
- The privacy policy should list GoHighLevel as a processor.
