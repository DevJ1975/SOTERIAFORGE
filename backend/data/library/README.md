# Content library

Reusable lessons, grouped by industry, plus the courses built from them.

- `general-industry/<topic>/`: one lesson per topic (`loto`, `exit_fire`, `ppe`, ...).
  Each has `course.json`, `exam-bank.json`, `media/` and `games/` (forge-sim format 3
  scoring files, ids `<topic>.<game>`). Most topics are OSHA 10 General Industry topics,
  so any course that needs them points at the same folder rather than copying it.
  Translations go beside the English files in `<topic>/i18n/<locale>/` with the same ids.
- `courses/<course>/`: what belongs to one course: `manifest.json` (which topics, in
  which order, and the final exam), its final exam, its game list (`games.json`) and the
  scripts that build them. Forge Manufacturing is `courses/forge-manufacturing/`.

- `warehouse/<course>/`: courses for warehousing and distribution, in the same lesson
  format. Warehouse Safety: Dock to Rack is `warehouse/dock_to_rack/`, built by
  `courses/warehouse-safety/build_dock_to_rack.py`.
- `folders/`: the learner course folders (`folders.json`) and their preview videos.

A picture in `course.json` can be borrowed from another lesson instead of copied:
`{"file": "eye_contact.jpg", "from": "general-industry/pit"}` loads
`general-industry/pit/media/eye_contact.jpg`. The path must stay inside this library.
Borrow when the picture fits as it is; if you need to change it, copy it into the
course's own `media/` so the other lesson isn't changed by accident.

It sits under `backend/` so the API image (built from `backend/`) ships it and the
seed commands can load it on the server.

Every lesson folder and course folder has a version and a `CHANGELOG.md`. When you change
what a learner sees, run `python scripts/content/version.py bump <folder> major|minor|patch -m "..."`
from the repository root; CI fails otherwise. See `docs/course-versioning.md`.
