# Supervisor floor checks

Some courses can't be finished on a screen. HazCom ends with a short check on the job:
the learner shows their supervisor where the SDSs are, reads a real label, walks to the
eyewash. A **floor check** is a lesson of type `signoff` for exactly that.

## How it works

- **Authoring.** Add a lesson with content type `signoff`. Its **key points** are the
  checklist, one item each (title plus an optional detail). Content seeds set them with
  `"keyPoints": [{"title": ..., "body": ...}]` on the lesson spec in `course.json`.
- **Learner.** The lesson page shows the checklist and says to ask a supervisor. There is
  no "Mark complete" button, and `POST /api/lessons/<id>/complete` answers 409.
- **Supervisor.** Admin app, **Floor checks** (tenant admins and instructors). It lists
  every learner enrolled in a course that has a floor check, waiting or signed off. Start
  check, watch the learner, tick each item, add a note if needed, Sign off.
- **What a sign-off does.** Stores `runtime.signoff` on the learner's lesson progress
  (`at`, `byName`, `byId`, `checked`, `note`), completes the lesson through the normal
  progress path (course progress, XP, certificate, xAPI and completion events), and writes
  `learning.lesson.signed_off` to the audit log with the supervisor as actor.

## Rules the server enforces

- Every checklist item must be ticked (`checks` is one `true` per item, in order).
- Nobody signs off their own floor check.
- A sign-off is final: a second one answers 409. There is no undo endpoint on purpose.
- The learner sees the supervisor's display name, never their email.

## API

| Method | Path                                          | Who   | What                                          |
| ------ | --------------------------------------------- | ----- | --------------------------------------------- |
| GET    | `/api/floor-checks?status=pending\|done\|all` | staff | rows of learner × floor-check lesson          |
| POST   | `/api/floor-checks/<lesson id>`               | staff | `{memberId, checks: [bool], note?}` signs off |

Code: `backend/apps/learning/floor_checks.py`, `apps/admin/src/app/pages/floor-checks.component.ts`,
`libs/lms-core/src/lib/floor-check-api.ts`. Tests: `backend/tests/test_floor_checks.py`.

## Related: course credits and follow-ups (same PR)

`Course.also_completes` (course.json `alsoCompletes`, a list of course titles): finishing
the course marks each listed course in the same tenant finished too (the learner is
enrolled if needed), with its own certificate and a `learning.course.credited` audit entry.
No lesson XP is paid for the covered course. HazCom: Your Right to Know covers Forge
Manufacturing Lesson 6.

`Course.follow_ups` (course.json `followUps`, `[{"course": title, "whenState": "CA"}]`):
finishing the course enrolls the learner in each follow-up, due in 30 days. `whenState`
limits it to tenants whose site profile "US state of this site" (`site_state`) matches.
HazCom switches on its California add-on this way.
