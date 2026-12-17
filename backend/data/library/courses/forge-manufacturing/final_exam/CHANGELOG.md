# Changelog: Forge Manufacturing · Final Exam

What changed in the final exam, newest first, written for trainers. The version is the
`"version"` in course.json. The exam is built from the lesson exam banks by
`build_final_exam.py`, so rebuild it after a bank changes and add an entry here.
How to add an entry and pick major, minor or patch: docs/course-versioning.md.

## [0.3.0] - 2026-12-17

### Changed

- Final exam is now 25 questions drawn from a bank of 70 (5 per lesson), so each try is different. One life-safety question per lesson is always asked, and a wrong answer on one means another try. Picture questions added. No question repeats a lesson check question. Minutes set to 25.

## [0.2.0] - 2026-12-15

<!-- PR 128 -->

### Changed

- Question 26 (Hazard Communication, what a shipped chemical label must show): the three wrong answers are now ones a learner can't rule out without knowing the content (opened date, SDS revision number, last user), rebuilt from the Lesson 6 bank.

## [0.1.0] - 2026-12-11

<!-- PR 102 -->

### Added

- First draft for trainer review: one fixed 50-question exam, pass mark 80%, drawn from the 14 lesson banks. Five questions from each required lesson (Lessons 1 to 6), three each from Lessons 7 to 10 and two each from Lessons 11 to 14, spread across each lesson's objectives.
