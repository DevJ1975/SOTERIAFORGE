# Changelog: Forge Manufacturing (the program)

What changed in the course as a whole: which lessons it has, their order and its game
list (manifest.json, games.json). Each lesson and the final exam have their own
changelog in their own folder. The version is in the VERSION file.
How to add an entry and pick major, minor or patch: docs/course-versioning.md.

## [0.2.0] - 2026-12-17

### Added

- Wave A repair tools: revise/apply_revisions.py and one revision file per lesson (the record of every lesson-check and exam-bank change, with checks for answer-length clues and matching feedback). build_final_exam.py rebuilt for the drawn final.

## [0.1.0] - 2026-12-11

<!-- PR 113 -->

### Added

- The course outline: 14 lessons in order (Lessons 1 to 6 required, 7 to 14 electives) and the final exam, read from the shared content library.
- The list of all 52 lesson games, with their ids, for the Forge game screens.
