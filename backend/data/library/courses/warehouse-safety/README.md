# Warehouse Safety track

Courses for warehousing and distribution, built around the hazard areas in OSHA's
warehousing National Emphasis Program (CPL 03-00-026, renewed 2026-07-31).

- `build_dock_to_rack.py` writes `../../warehouse/dock_to_rack/course.json`. Edit the
  script, not the JSON, then run it from the repo root:
  `python3 backend/data/library/courses/warehouse-safety/build_dock_to_rack.py`.
  It checks that every picture is used and listed, and prints the narration length.
  Then run `npx prettier --write backend/data/library/warehouse/dock_to_rack/course.json`
  so CI's format check passes (Python's JSON writer wraps arrays differently).
- Narration clips are `media/<slide_id>.mp3`, recorded in Coach Ray's voice
  (ElevenLabs, eleven_v4). If you change a slide's narration, re-record that clip.
- Spoken narration never reads a `{{site.*}}` token aloud; it says "on your screen" and
  the slide shows the token. Keep it that way when you add slides.

Load it for a tenant:
`python manage.py seed_forge_manufacturing --tenant <id> --source data/library/warehouse/dock_to_rack`.
The learner folder is "Warehouse Safety" in `../../folders/folders.json`.

Planned next (see the plan doc linked from the PR): a Lead Walk course for leads and
supervisors, a Warehouse role in the position blueprints, and a Floor Walk mode in
the Unity forklift sim.
