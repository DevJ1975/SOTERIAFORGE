# Regulatory watch: course wording that waits on a rule

Some course wording depends on a rule that is still moving. This page lists each
one, where the wording lives, what it says today, and the replacement wording to
swap in when the rule settles. Keeping it in one place means nobody has to
re-research the rule, or hunt through course.json files, on the day it changes.

How to use it:

1. Check each item's "Watch" link about once a month, and before a content release.
2. When a rule changes, swap the wording in the files listed, re-record any Coach Ray
   clip whose narration changed (voice `1S5D8qkOhodSWhgvRavU`, model `eleven_v4`,
   saved as `media/<slide id>.mp3`), and bump the course with
   `scripts/content/version.py` (see `docs/course-versioning.md`). A rule change that
   changes what a learner must do is a **major** bump; a status note is **minor**.
3. Run the CSP safety content review on the new wording before the PR merges.
4. Update the item below (status, date checked) or move it to "Settled".

Last full check: **2026-12-16**.

---

## 1. OSHA lockout/tagout update (29 CFR 1910.147)

- **Status (2026-12-16):** on OSHA's regulatory agenda as RIN 1218-AD00, proposed
  rule targeted for November 2026, **not published**. The 2019 request for
  information asked about control-circuit devices and computer-based safety
  systems. Today 1910.147(b) still says push buttons, selector switches and other
  control-circuit devices are not energy-isolating devices.
- **Watch:** reginfo.gov RIN 1218-AD00; federalregister.gov search "control of
  hazardous energy".
- **Where:** Forge Manufacturing Lesson 7,
  `backend/data/library/general-industry/loto/course.json`, deck `b`, slide `b8`
  ("What's coming: OSHA's lockout update"), clip `loto/media/b8.mp3`.
- **Swap when a proposal is published:** change the callout to
  "Status <month year>: OSHA has proposed changes to the lockout rule (<FR cite>).
  It is a proposal, not a rule. 29 CFR 1910.147 applies as written." The
  narration can stay ("Nothing has changed yet" is still true for a proposal).
- **Swap when a final rule is published:** rewrite slide `b8`, slide `b4`
  ("Isolate": "Buttons, switches and interlocks do not"), the Lockout Breakout
  procedure and the exam bank to match the final text. This is a **major** bump
  (retraining), and needs Jay's technical sign-off before it ships.

## 2. Respirator medical evaluation (29 CFR 1910.134(e))

- **Status (2026-12-16):** proposed rule 90 FR 28463 (2025-07-01) would drop the
  medical evaluation requirement for filtering facepiece respirators (N95 type) and
  loose-fitting PAPRs. Record reopened 91 FR 33130 (2026-06-03, comments closed
  2026-07-06) after OSHA's construction advisory committee voted 5-4 against it.
  **Not final.** Today every required respirator needs a medical evaluation first.
- **Watch:** federalregister.gov docket for 2026-11093; osha.gov/deregulatory-rulemaking.
- **Where:** Forge Manufacturing Lesson 5,
  `backend/data/library/general-industry/ppe/course.json`, slide `b5`
  ("Respirators": bullet "Medical evaluation first.", narration, clip
  `ppe/media/b5.mp3`); the knowledge check question "What must happen before you
  wear a tight-fitting respirator at work?"; and the planned standalone PPE course
  (plan doc, "Respirator medical evaluation: swappable block").
- **Today's wording (keep):** "Medical evaluation first." /
  "Before you use a tight-fitting respirator at work, you need a medical
  evaluation, a fit test on that exact make, model and size, and training."
- **Swap if the rule goes final as proposed:**
  - Bullet: "Medical evaluation first, unless your employer tells you your
    respirator type no longer needs one."
  - Narration: "Before you use a tight-fitting respirator at work, you need a fit
    test on that exact make, model and size, and training. Most respirators also
    need a medical evaluation first. Your employer will tell you if yours is one
    of the types that doesn't."
  - Keep fit testing and the seal check exactly as they are: the proposal does not
    touch fit testing for filtering facepieces.
  - Check the final text before swapping: if it differs from the proposal, rewrite
    from the final text, not from this note.

## 3. Cal/OSHA first aid (8 CCR 3400, construction 1512)

- **Status (2026-12-16):** the Standards Board adopted amendments in 2026 (kits to
  ANSI/ISEA Z308.1-2021 Class A or contents set by an employer-authorized licensed
  health care professional; enough kits for the locations and hazards; locations
  communicated and marked; inspected and restocked; extra supplies for unusual,
  serious hazards). Trade press says "expected 2027-01-01, pending OAL approval".
  The Board's rulemaking page shows **no OAL approval or effective date yet**, so
  no course text was changed.
- **Watch:** dir.ca.gov/OSHSB/First-Aid-2025.html (effective date field) and OAL
  notices.
- **Where to add once approved:** the HazCom California add-on,
  `backend/data/library/general-industry/hazcom_california/course.json`. It has no
  first aid slide today (ca_1 to ca_5), so add a short slide after `ca_4` ("Your
  rights, and the IIPP") with a new Coach Ray clip. Proposed line: "In California, first aid
  kits must meet ANSI/ISEA Z308.1-2021 Class A, or contain what a licensed health
  care professional chose for your site. If your work has a chemical hazard, the kit
  and your emergency steps should match the SDS. Know where the kit is." Cite
  "8 CCR 3400 (effective <date>)". Coordinate with whoever owns the HazCom files.

## 4. NFPA 70E

- **Status (2026-12-16):** the 2027 edition is current (effective 2026-05-06). Course
  rule boxes now name it: Lesson 4 Electrical slides `b1` and `c1`, Lesson 7 slide
  `b7`. It is an industry consensus standard, not an OSHA rule; keep that phrasing.
- **Watch:** the next edition is expected for 2030; update the edition year in those
  three callouts then (minor bump).

---

## Settled

Nothing yet.
