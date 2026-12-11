# Subprocessors (draft)

Vendors that store or process customer data on the Company's behalf. Review each at
least once a year (see the vendor management policy): collect its SOC 2 report or
equivalent, confirm a DPA is in place, and note any change in what it receives.

| Vendor             | Purpose                                                                                                                                        | Data it receives                                                                                                   | Location | SOC 2 report on file | DPA signed |
| ------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ | -------- | -------------------- | ---------- |
| Railway            | Hosting: API, database, storage, web apps                                                                                                      | All customer data                                                                                                  | US       | ☐                    | ☐          |
| GitHub (Microsoft) | Source code, CI                                                                                                                                | Code only; no customer data                                                                                        | US       | ☐                    | ☐          |
| Sentry             | Error monitoring                                                                                                                               | Error context; PII and request bodies scrubbed                                                                     | US       | ☐                    | ☐          |
| Bluehost (Newfold) | Email sending when FORGE_EMAIL_TRANSPORT=smtp (SMTP mailbox)                                                                                   | Member email addresses, names, course titles, certificate PDFs                                                     | US       | ☐                    | ☐          |
| None today (coach) | AI tutor runs on a self-hosted Ollama model                                                                                                    | Nothing leaves the Company's own hardware                                                                          | n/a      | n/a                  | n/a        |
| Zoom               | Live classes (Forge Engage)                                                                                                                    | Display names of attendees                                                                                         | US       | ☐                    | ☐          |
| LiveKit            | Live classes (Forge Engage)                                                                                                                    | Display names, audio/video streams                                                                                 | TBD      | ☐                    | ☐          |
| GoHighLevel        | Sales CRM (storefront leads); email sending when FORGE_EMAIL_TRANSPORT=ghl (every recipient becomes a contact; GHL keeps a copy of each email) | Contact details from the storefront form; with GHL email, member email addresses, email contents, certificate PDFs | US       | ☐                    | ☐          |

If the coach moves to a hosted model provider, add it here before go-live. Keep this list in sync with the public subprocessor page once one exists, and give
customers notice before adding one.
