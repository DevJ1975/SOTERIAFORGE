# Seat time and game XP milestones

## Seat time: how long learners really spend on a lesson

While a learner has a lesson open and on screen, the learner app counts the time and
sends it to Forge every 30 seconds. Time in a hidden tab, or while offline, is not
counted. Forge caps every report by its own clock, so a learner can't claim more time
than has actually passed, and two open tabs don't double the time.

### See seat time

1. Sign in to the **admin app** as a tenant admin or instructor.
2. In the left menu, click **Reports**.
3. The enrollments table has a **Time spent** column, such as "1 h 05 min", for each
   learner and course.
4. Click the download button to export the table as CSV. The **minutesSpent** column
   holds the same numbers in whole minutes.

Only enrolled learners collect seat time. Staff who preview a course don't.

## Game XP milestones

In Unity game and simulator lessons, learners earn bonus XP the first time they reach
each score milestone:

| Score      | Bonus XP |
| ---------- | -------- |
| 70 or more | 10       |
| 90 or more | 15       |
| 100        | 25       |

Each milestone pays once per learner and lesson. A learner who scores 75, then plays
again and scores 100, gets 10 XP the first time and 40 XP (15 + 25) the second. A
failed run pays nothing. The bonus comes on top of the lesson's normal completion XP.

## For developers

- Seat time: `POST /api/lessons/<id>/time` with `{"seconds": n}`;
  `apps/learning/progress.py` `add_seat_time` (at most 60 s per beat, and never more
  than the time since the last beat plus 5 s). Stored on `LessonProgress.seconds_spent`.
  Learner app: `apps/learner/src/app/services/seat-timer.ts`.
- Milestones: `apps/gamification/awards.py` `GAME_MILESTONES`, XP source
  `game_milestone` with source id `<lesson>:<threshold>`. Paid from
  `apps/standards/cmi5.py` for `unity` lessons. The cmi5 session's completion carries
  `milestoneXp`.
