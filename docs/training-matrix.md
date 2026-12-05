# Training matrix

Tenant admins map **positions** to the **courses** each requires (Admin → Training matrix).
Backend: `backend/apps/workforce` (module `training_matrix`, API under `/api/workforce/`).

## How it works

- **Matrix cell** (`PositionRequirement`): onboarding flag; unlocks `startOffsetDays` after
  the employee starts the position; due `dueWithinDays` after unlocking; optional
  `refresherMonths` (certification expires that long after completion).
- **Employee** (`EmployeeProfile` + `PositionAssignment`): supervisor, hire date, positions
  with start dates (future dates schedule the training), and where notices go.
- Saving an employee or a matrix cell runs `services.sync_member` at once: unlocked,
  published courses become ordinary `Enrollment`s; existing enrollments are reused and never
  reset (their due date only moves earlier).
- Removing a requirement or a position withdraws training never started; started or finished
  training stays, marked "not required".
- Refreshers (v1): expiry is tracked, shown ("Refresher soon" / "Expired") and reminded.
  Re-taking a finished course needs enrollment cycles in `apps/learning` (follow-up).

## Daily job

`python manage.py run_training_matrix` (once a day, e.g. a Railway cron service on the API
image, `0 11 * * *`). It unlocks scheduled training and sends reminders. Safe to re-run:
each email is recorded in `TrainingNotice` and goes out once; a failed send is retried next run.
`--date YYYY-MM-DD` runs as another day; `--no-email` only unlocks.

## Who is emailed

- Employee: N days before due (default 7 and 1), overdue (then weekly), refresher due / expired.
- Supervisor: copied when overdue or expired (tenant setting: always / overdue / never).
- Notice route per employee: `auto` (employee if they have an email, else supervisor),
  `employee`, `supervisor` (no company email), `both`. With no supervisor set, an employee
  who has an email gets their own notices.
- Tenant admins: Monday digest of overdue training.

Supervisors print their team's list at `/my-team` in the learner portal; admins print any
supervisor's list from the "Supervisor print-outs" tab.
