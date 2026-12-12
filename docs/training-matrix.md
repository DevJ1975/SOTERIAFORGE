# Training matrix

Tenant admins map **positions** to the **courses** each requires (Admin → Training matrix).
Backend: `backend/apps/workforce` (module `training_matrix`, API under `/api/workforce/`).
To set positions up from a Training track's role blueprints (Forge Manufacturing), see
[role-blueprints.md](role-blueprints.md).

## How it works

- **Matrix cell** (`PositionRequirement`): onboarding flag; unlocks `startOffsetDays` after
  the employee starts the position; due `dueWithinDays` after unlocking; optional
  `refresherMonths` (certification expires that long after completion).
- **Employee** (`EmployeeProfile` + `PositionAssignment`): supervisor, hire date, positions
  with start dates (future dates schedule the training), and where notices go.
- Saving an employee or a matrix cell runs `services.sync_member` at once: unlocked,
  published courses become ordinary `Enrollment`s; existing enrollments are reused and never
  reset. An enrollment the matrix created follows the earliest due date among the
  requirements covering it (so moving a start date moves it either way); one assigned by
  hand keeps its date unless a requirement needs it sooner.
- Changing position: the new position's training is set up first, then the old one is
  withdrawn, so a course both positions require is handed over (same enrollment, same
  progress) instead of deleted and created again.
- Removing a requirement or a position withdraws training never started; started or finished
  training stays, marked "not required". This includes a position whose start date was
  moved into the future after its training had unlocked.
- Refreshers: a certification expires `refresherMonths` after completion. 30 days before
  that (or half the certification's life when that is shorter, and never on the day it was
  finished: a 1-month refresher finished Feb 1 expires Mar 1), the daily job reopens the course (`learning.progress.start_new_cycle`): the finished
  pass is archived in `learning.CompletionRecord` (date and each lesson's score), lesson
  completions, scores and SCORM/cmi5 runtime state are cleared, `Enrollment.cycle` goes up,
  and quiz attempts count afresh (`QuizAttempt.cycle`; `max_attempts` is per cycle). The
  retake is due by the old expiry (`TrainingAssignment.refresher_due_on`), and the employee
  gets a "Refresher open" email. Admins can also start a retake early ("Start retake",
  `POST /api/workforce/employees/{member}/retake/{course}`). XP is awarded again for the
  retake's lessons. Knowledge-check and slide-question answers (`CheckAnswer`,
  `builder.SlideAnswer`) are kept per cycle, so every check is answered afresh in the
  retake. Once the retake is finished, `refresher_due_on` is cleared.

## Daily job

`python manage.py run_training_matrix` (once a day, e.g. a Railway cron service on the API
image, `0 11 * * *`). It unlocks scheduled training and sends reminders. Safe to re-run:
each email is recorded in `TrainingNotice` and goes out once; a failed send is retried next run.
`--date YYYY-MM-DD` runs as another day; `--no-email` only unlocks.

It looks after active and invited members (a new hire who hasn't signed in yet still has
training unlocked and reminders sent); deactivated members are skipped until reactivated.
An error with one employee is logged and the run carries on with the rest of the tenant.

Dates are the server's (`TIME_ZONE`, UTC): "today", completion days and the 23:59:59 due
time. Run the job in the morning UTC so it falls on the same calendar day as US sites.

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
  `employee`, `supervisor` (no company email), `both`. `employee` for someone without an
  email behaves like `auto`. With no supervisor set, an employee who has an email gets
  their own notices.
- When several positions require the same course, the most urgent requirement decides the
  one notice sent for it (overdue beats "due in 6 days").
- Dedupe: every notice key holds the employee and the course
  (`emp:<member>:<course>:<kind>:<suffix>`, `sup:<boss>:<member>:...`), and the
  refresher "already sent?" check matches that whole tail, never just the date and cycle.
- Tenant admins: Monday digest of overdue training.

Supervisors print their team's list at `/my-team` in the learner portal; admins print any
supervisor's list from the "Supervisor print-outs" tab.
