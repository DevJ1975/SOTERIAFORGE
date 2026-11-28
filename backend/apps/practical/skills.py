"""The nine skills an evaluator watches on the real truck.

Copied from the Forge forklift course definition, `"skills"` in
ForkliftSim/Classroom/forge-course.json (entries like "01 Pre-shift inspection": the id
is the two-digit prefix, the name the rest). Keep the ids stable: stored evaluations are
keyed by them.
"""

SKILLS: tuple[tuple[str, str], ...] = (
    ("01", "Pre-shift inspection"),
    ("02", "Belt on and start-up"),
    ("03", "Travel and people"),
    ("04", "Read the load"),
    ("05", "Rack work"),
    ("06", "Blocked view"),
    ("07", "Dock and trailer"),
    ("08", "Yard and rail"),
    ("09", "Park and shut down"),
)

SKILL_IDS: tuple[str, ...] = tuple(skill_id for skill_id, _ in SKILLS)
SKILL_NAMES: dict[str, str] = dict(SKILLS)
