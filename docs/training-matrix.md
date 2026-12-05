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
- Refreshers: a certification expires `refresherMonths` after completion. 30 days before
  that, the daily job reopens the course (`learning.progress.start_new_cycle`): the finished
  pass is archived in `learning.CompletionRecord` (date and each lesson's score), lesson
  completions, scores and SCORM/cmi5 runtime state are cleared, `Enrollment.cycle` goes up,
  and quiz attempts count afresh (`QuizAttempt.cycle`; `max_attempts` is per cycle). The
  retake is due by the old expiry (`TrainingAssignment.refresher_due_on`), and the employee
  gets a "Refresher open" email. Admins can also start a retake early ("Start retake",
  `POST /api/workforce/employees/{member}/retake/{course}`). XP is awarded again for the
  retake's lessons. Knowledge-check answers (`CheckAnswer`) are not reset.

## Daily job

`python manage.py run_training_matrix` (once a day, e.g. a Railway cron service on the API
image, `0 11 * * *`). It unlocks scheduled training and sends reminders. Safe to re-run:
each email is recorded in `TrainingNotice` and goes out once; a failed send is retried next run.
`--date YYYY-MM-DD` runs as another day; `--no-email` only unlocks.

## Rules engine (Rust)

The decisions (unlock and due dates, each training's state, certification expiry, which
reminder is due today, and who receives it) live in `apps/workforce/rules.py`. They run
on `forge_matrix`, the Rust crate in `rust/forge-matrix`, when its wheel is installed,
and on an identical Python copy otherwise. Django still loads and writes every row under
the tenant's row-level security; Rust only answers questions about the rows it is given.

`FORGE_MATRIX_ENGINE` chooses: `auto` (default), `rust` (fail without the wheel) or
`python`. `tests/test_matrix_rules.py` runs thousands of generated trainings through both
engines and requires identical answers, and every test in `tests/test_workforce.py` runs
once per engine.

## Who is emailed

- Employee: N days before due (default 7 and 1), overdue (then weekly), refresher due / expired.
- Supervisor: copied when overdue or expired (tenant setting: always / overdue / never).
- Notice route per employee: `auto` (employee if they have an email, else supervisor),
  `employee`, `supervisor` (no company email), `both`. With no supervisor set, an employee
  who has an email gets their own notices.
- Tenant admins: Monday digest of overdue training.

Supervisors print their team's list at `/my-team` in the learner portal; admins print any
supervisor's list from the "Supervisor print-outs" tab.
