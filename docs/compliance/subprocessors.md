# Subprocessors (draft)

Vendors that store or process customer data on the Company's behalf. Review each at
least once a year (see the vendor management policy): collect its SOC 2 report or
equivalent, confirm a DPA is in place, and note any change in what it receives.

| Vendor                            | Purpose                                                 | Data it receives                                                  | Location | SOC 2 report on file | DPA signed |
| --------------------------------- | ------------------------------------------------------- | ----------------------------------------------------------------- | -------- | -------------------- | ---------- |
| Newfold Digital (Bluehost) VPS    | Hosting: API, database, file storage, backups           | All customer data                                                 | US       | ☐                    | ☐          |
| Backblaze B2                      | Off-site backups (PR 82), rclone crypt before upload    | Encrypted backups only; key stays with us                         | US       | ☐                    | ☐          |
| Better Stack                      | Uptime monitors and heartbeats (PR 82)                  | No personal data (URLs and heartbeat pings)                       | US/EU    | ☐                    | ☐          |
| Railway                           | Hosting until the VPS cutover is finished               | All customer data                                                 | US       | ☐                    | ☐          |
| HighLevel (GoHighLevel)           | CRM for leads/support, purchases, transactional email   | Lead contact details; name + email of every member we email       | US       | ☐                    | ☐          |
| Stripe (via GoHighLevel checkout) | Card payments                                           | Buyer name, email, billing and card data                          | US       | ☐                    | ☐          |
| Vercel AI Gateway                 | Routes AI tutor and website Otis questions to the model | Question, retrieved course text, recent turns; no names or emails | US       | ☐                    | ☐          |
| DeepInfra (via Vercel)            | Runs alibaba/qwen-3-14b for the tutor                   | Same as Vercel AI Gateway; prompt training disallowed team-wide   | US       | ☐                    | ☐          |
| ElevenLabs                        | Otis voice on the public site                           | Text of Otis's replies only                                       | US       | ☐                    | ☐          |
| Zoom                              | Live classes (Forge Engage)                             | Attendee display names, audio/video                               | US       | ☐                    | ☐          |
| LiveKit                           | Live classes (Forge Engage), if used instead of Zoom    | Display names, audio/video streams                                | TBD      | ☐                    | ☐          |
| Sentry                            | Error monitoring                                        | Error context; PII and request bodies scrubbed                    | US       | ☐                    | ☐          |
| ImprovMX                          | Forwards support@, sales@, admin@ to Jay                | Content of inbound email                                          | Confirm  | ☐                    | ☐          |
| GitHub (Microsoft)                | Source code                                             | Code only; no customer data                                       | US       | ☐                    | ☐          |
| Google Workspace                  | SMTP fallback only (FORGE_EMAIL_TRANSPORT=smtp)         | Member email addresses, names                                     | US       | ☐                    | ☐          |

The public list lives at `/subprocessors` on the storefront (`SUBPROCESSORS` in
apps/storefront/src/app/pages/legal-content.ts). Change both in the same pull request,
and give customers 30 days' notice before adding or replacing one (DPA section 6).
LiveKit, Better Stack, GitHub and the Google SMTP fallback are left off the public list because they
receive no customer personal data today; add them if that changes.
