# Legal pages (draft, for counsel review)

The public Terms of Service, Privacy Policy, Data Processing Agreement and
subprocessor list are served by the storefront at `/terms`, `/privacy`, `/dpa` and
`/subprocessors`, and linked from the storefront footer, the sign-in pages and the
footers of the learner, admin and superadmin apps.

**Source of truth:** `apps/storefront/src/app/pages/legal-content.ts`. The `.md`
files here are generated from it for redlining:

    node scripts/legal-to-markdown.mjs

Every page shows a "Draft for review" banner while `LEGAL_DRAFT` is `true`. Set it
to `false` only after a lawyer has approved the text.

## Questions for counsel

These are assumptions written into the drafts. Please confirm or change them.

1. **Legal entity.** "Trainovation Technologies, LLC", Las Vegas, Nevada. Confirm the
   exact registered name and state of formation (GoHighLevel shows "Trainovate
   Technologies").
2. **Governing law and venue.** Nevada law, Clark County courts (Terms 17).
3. **Liability cap.** 12 months of fees, or $100 for free/beta use, with carve-outs
   for payment, confidentiality, indemnity (Terms 15). Consider whether a super-cap
   for data breaches is needed for enterprise buyers.
4. **Indemnities** are mutual and narrow (Terms 16).
5. **Payment terms.** Net 30, auto-renewal unless notice before renewal, refunds case
   by case, no sales tax collected today (Terms 4).
6. **Safety disclaimer** (Terms 7, 8): training and certificates do not replace the
   employer's OSHA duties (e.g. 29 CFR 1910.178(l) operator evaluation).
7. **DPA transfer terms.** EU SCCs Modules 2/3 and the UK Addendum are incorporated by
   reference with Irish law (DPA 11). Decide whether this is needed for a US-only
   beta, or should move to a separate signed addendum.
8. **Breach notice.** 72 hours to customers (DPA 8). Matches the incident response plan.
9. **Deletion.** 30-day export window, then deletion; encrypted backups expire within
   13 months (DPA 9), matching PR 82's schedule (daily 35 days, monthly 13 months).
   The retention policy doc still says 14 days / 3 months: update it, or shorten the
   monthly backups if buyers push back.
10. **Audits** (DPA 10): questionnaire + policies + future SOC 2 report; on-site audit
    only if those are not enough. We say "built to SOC 2 controls", never "certified".
11. **Children.** Not directed at under-16s. If any customer trains minors (e.g.
    youth job programs), COPPA and state law need a look.
12. **US state privacy laws.** The privacy policy gives everyone the same rights and
    says we do not sell or share. Check thresholds (CCPA etc.) and whether a "Notice at
    collection" is needed on the demo form.
13. **AI disclosures.** Tutor and website assistant prompts go to Vercel AI Gateway →
    DeepInfra with prompt training disallowed; browser speech recognition may be done
    by Apple/Google. Check any state AI-disclosure rules.
14. **GoHighLevel as email sender.** Every person Forge emails becomes a GHL contact.
    This is disclosed; confirm HighLevel's DPA covers it.
15. **Spanish.** Courses are bilingual; the legal texts are English-only with an
    "English controls" clause. Translate after approval.

## Before go-live (Jay)

- Sign or accept each vendor's DPA and file SOC 2 reports
  (docs/compliance/subprocessors.md checkboxes). ImprovMX's processing location is
  unconfirmed.
- Remove Railway from the subprocessor list once the VPS cutover is done (30 days'
  notice is not needed for removing one).
- Backblaze B2 (PR 82 off-site backups) is already listed. If PR 82 does not ship,
  remove it and restore the old backup wording.
