# Training tracks and role blueprints

A **Training track** (Forge Manufacturing is the first) is a library of courses. Its **role
blueprints** say which of those courses each job needs, when they're due, how often they
repeat and which OSHA rule requires them. A client's admin picks the jobs they have, and
Forge sets those positions up in the Training matrix with the courses already attached.

Code: `backend/apps/workforce/templates.py` (API `/api/workforce/templates…`), data in
`backend/data/training_modules/*.json`, admin page `apps/admin/src/app/pages/role-blueprints.component.ts`.
Plan and position list approved by Jay on 2026-12-11.

> Every citation, due window and refresher in the Forge Manufacturing track is a **draft
> for Jay's technical review**. The admin page shows "Citations under review" until the
> track's `review.status` is `approved`.

## For client admins (how-to)

### 1. Open Role blueprints

Admin → **Training matrix** → **Role blueprints** tab, or the **Start from a role blueprint**
link on the Matrix tab.

![Matrix tab with the role blueprint link](role-blueprints/1-matrix-desktop.jpg)

The track lists **Positions** (the job someone is hired into) and **Duty add-ons** (extra
duties on top of a job, such as First Aid / CPR Responder or Overhead Crane and Rigging).
Each card shows whether it is already **Set up**, and how many of its courses your
organization already has (**10/11 ready**).

![Role blueprints list](role-blueprints/2-blueprints-desktop.jpg)

### 2. Check the courses of a blueprint

Press **Courses** on a card. Each course shows:

- **Ready**: you have the course. **Ready (not published yet)**: you have it as a draft;
  people are enrolled when you publish it.
- **Coming soon**: Soteria is still building it. It waits on the position and joins it on
  its own when released.
- **Not in your library yet**: Soteria has it, but it hasn't been shared to you. Ask Soteria
  support.
- **Link your own course**: your own training, such as site orientation.
- **Outside training**: a hands-on class from an outside provider, such as CPR.
- **Onboarding / Due in Nd / Every N years**: the schedule the requirement gets.
- **Why:** the OSHA standard behind it. Orange text means the course only applies at some
  sites (for example "Only for mechanical power press operators"). Those start unticked.

Untick anything you don't want; tick a site-specific course you do want.

![Courses of the Industrial Electrician blueprint](role-blueprints/3-blueprint-courses-desktop.jpg)

### 3. Set them up

Tick the jobs you have and press **Set up N positions**.

![Two blueprints selected](role-blueprints/4-blueprints-selected-desktop.jpg)

Forge creates each position (or links your position with the same name), adds the ready
courses as requirements, and enrolls anyone who already holds the position. The message
says how many courses are required now and how many are waiting for a course.

![Positions set up](role-blueprints/5-blueprints-done-desktop.jpg)

Setting up is safe to repeat. It never removes a course or changes a due date you set, so
rename positions and change courses freely on the Matrix tab afterwards.

### 4. Courses coming soon

The bottom of the tab lists the courses Soteria is building, by priority tier, and which of
your positions need them.

![Courses coming soon](role-blueprints/6-coming-soon-desktop.jpg)

### 5. Waiting for a course

On the Matrix tab, **Waiting for a course** lists the blueprint courses you don't have yet.
For **Link your own course** and **Outside training**, pick one of your courses and press
**Link**: it becomes a requirement for every position waiting on it (link your orientation
once, not once per position). **Remove** drops it from that position.

![Waiting for a course](role-blueprints/7-waiting-for-course-desktop.jpg)

### 6. Give people their positions

Nothing changes here: on the **Employees** tab give each person their position, plus any
duty add-ons as extra positions. Their courses load right away, or on the start date.

### When Soteria updates a blueprint

If a new version of the track adds a course to a blueprint you set up, its card shows
**Update: N new** and the new course is marked **New**. Tick the card and press Set up to add
just the new courses.

### iPhone Duo

Both tabs fit the folded (466 pt) and open (890 pt) screens with no sideways scrolling; the
matrix grid scrolls inside its own box and the Set up bar stays at the bottom.

| Folded                                                            | Open                                                          |
| ----------------------------------------------------------------- | ------------------------------------------------------------- |
| ![Folded matrix](role-blueprints/8-matrix-duo-folded.jpg)         | ![Open matrix](role-blueprints/8-matrix-duo-open.jpg)         |
| ![Folded blueprints](role-blueprints/9-blueprints-duo-folded.jpg) | ![Open blueprints](role-blueprints/9-blueprints-duo-open.jpg) |

## For Soteria (authoring a track)

A track is one JSON file in `backend/data/training_modules/`:

- `key`, `version` (bump it when blueprints change, so clients see **Update**), `title`,
  `description`, `review` (`status: approved` once Jay has signed off the citations).
- `courses`: each with a stable `key` and a `status`:
  - `available`: a real course. The tenant's copy is found by `Course.content_key` (set by
    the seed commands from `courseKey` in each Forge Manufacturing `course.json`, kept on
    library copies), then by `title` / `titles`.
  - `planned`: a gap course we are building, with a `tier` (1 = first).
  - `tenant`: the client's own course. `external`: an outside class.
  - Default schedule: `onboarding`, `startOffsetDays`, `dueWithinDays`, `refresherMonths`,
    plus `cite` (shown as "Why") and `note`.
- `groups`: named lists of course keys (`floor-core` is what everyone on the floor gets).
- `positions`: `key`, `name`, `kind` (`position` or `duty`), `titles`, `include` (groups),
  and `courses` (a key, or `{course, condition, …schedule overrides}`; a `condition` makes it
  start unticked).

`tests/test_position_templates.py` loads the real file and fails on authoring mistakes
(unknown course, duplicates, bad numbers). When a planned course ships, give its course
the same `content_key` and switch its status to `available`; the daily
`run_training_matrix` job turns every waiting requirement for it into a real one.

## Forge Manufacturing track (2026.12.1)

13 positions: Production Associate, Machine Operator, Material Handler, Forklift Operator,
Shipping and Receiving, Maintenance Technician, Industrial Electrician, Welder / Fabricator,
Quality Inspector, Sanitation Crew, Team Lead, Production Supervisor, Office Staff on the Floor.

10 duty add-ons: LOTO Authorized Employee, First Aid / CPR Responder, Confined Space
Entrant / Attendant / Entry Supervisor, Overhead Crane and Rigging, Aerial / Scissor Lift
Operator, Respirator User, Hearing Conservation, Spill / Emergency Responder, Fire
Extinguisher User, Safety Committee Member.

Planned courses (build order): Tier 1 NFPA 70E for qualified workers (first), electrical
emergency response, LOTO authorized employee, electrical safe work for unqualified workers,
hearing conservation, respiratory protection, Manufacturing Supervisor; Tier 2 hot work and
welding, welding fumes, cranes and rigging, confined space entry roles, bloodborne
pathogens, hand and power tools, power presses, aerial lifts, fire extinguisher (wrap the
PASS trainer); Tier 3 dock and trailer, conveyors, ladders, HAZWOPER awareness, chemical
washdown, visitor floor safety, leading safe work, safety committee, heat illness
(recommended only; not in any blueprint).

## Not done yet

- Matrix-wide employee grid by track and a gap report export (plan Phase C).
- Recording outside or paper training, and hands-on sign-off for any requirement (Phase D).
- A per-tenant switch for which tracks a client bought; today every tenant with the
  Training matrix sees every track, and only courses shared to them count as Ready.
