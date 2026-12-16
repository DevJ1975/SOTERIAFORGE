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
