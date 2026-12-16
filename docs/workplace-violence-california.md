# Workplace Violence Prevention: California (how to run it)

This is the yearly course for California sites. It covers the training topics in
California Labor Code 6401.9(e) (SB 553). It doesn't replace your own Workplace
Violence Prevention Plan (WVPP): your company still writes the plan, keeps the records,
and holds a short live question-and-answer session. This page walks an admin through
every step. Nothing here is legal advice; check your plan with your own counsel.

## What learners get

About 55 minutes with Coach Ray: why the training matters, your site's plan, what
counts as workplace violence (the four types), warning signs and risky setups, keeping
yourself safe, reporting without fear, the violent incident log and records, and who to
ask. Four picture-first activities (photo drag-and-drop sorts, and 20 practice calls
shown one at a time with a photo each), and a 15-question final check (80% to pass,
drawn from 27, six must-get-right questions). Each lesson has a written objective.

The course is calm on purpose: no injuries, weapons or blood are shown, and Ray tells
people early that it's okay to pause and talk to someone.

## Before your learners start

1. Sign in to the **admin app** as a tenant admin.
2. Click **Site profile** in the left menu.
3. Set **State the site is in** to `CA`. (Leave it blank if you have sites in several
   states; see [Site profile](site-profile.md).)
4. Fill in the five workplace violence fields: where to get a copy of the plan, who
   knows the plan, how to report, how the site raises the alarm, and how to ask for the
   incident log and records. Until you do, learners see a generic line such as "ask
   your supervisor for a free copy".
5. Click **Save**.

## Assign it every year

The course is valid for 12 months. Certificates run out a year after completion and the
usual expiry reminders (90, 60 and 30 days before) bring people back. Assign it with the
**Training matrix** (by position) or **Assign** on the course.

The law also asks for more training when the plan changes or a new hazard is found.
Assign the course again, or hold a short talk on the change, and keep a record.

## Hold the live Q&A

Labor Code 6401.9(e)(2)(F) asks for a chance to ask questions of someone who knows your
plan. The course tells learners who that is and lets them send a support ticket (it goes
to your company's admins). It also tells them your site will hold a short live Q&A.

1. Pick a person who knows the plan (often the plan administrator or EHS lead).
2. Hold a short session in person, by phone or by video after people finish the course.
3. Write down the date, the trainer's name and qualifications, and who attended
   (names and job titles). Keep it with the training records.

## Records the law asks you to keep

| Record                               | Keep for at least |
| ------------------------------------ | ----------------- |
| Training records                     | 1 year            |
| Violent incident log                 | 5 years           |
| Hazard identification and correction | 5 years           |
| Incident investigation records       | 5 years           |

Workers and their representatives can ask for copies of the training records, the log
and the hazard records. They must get them free within 15 calendar days. Forge keeps
the online part of the training record (who finished, when, the score and the course
version); the live Q&A and the log are yours to keep.

## Keeping the course current

Cal/OSHA is still writing a permanent standard (draft 8 CCR 3343). As of December 2026 it
was not adopted. Check its status before each year's training. When it's adopted, the
course gets a new version and a changelog entry.

## For developers

- Content: `backend/data/library/general-industry/wvp_california/` (course.json,
  exam-bank.json, media). Built by `build_wvp.py` in the project files
  (`wvp-california/build/`). Load it with
  `python manage.py seed_forge_manufacturing --tenant <id> --source data/library/general-industry/wvp_california`.
- `"validForMonths": 12` in course.json sets `Course.valid_for_months` on load.
- The `region:CA` tag plus `site_state` hides it from other states' learners
  (`apps/learning/access.py`, `listed_courses`).
- Folder: `workplace-violence` in `backend/data/library/folders/folders.json`; trailer
  from `scripts/folders/build_trailers.py --only workplace-violence`.
