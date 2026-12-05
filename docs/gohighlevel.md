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

## Privacy

- Sign-up and registration take `marketingOptIn` (unticked by default); the time it was
  given is stored on the member (`marketing_opt_in_at`) and shown in their data export.
- Erasure clears the consent, cancels anything still queued for the member, and queues
  deletion of their GHL contact (sent even if the sync was turned off since).
- Leads are not members; delete a lead's row in Django admin and its GHL contact by hand
  if they ask.
- The privacy policy should list GoHighLevel as a processor.
