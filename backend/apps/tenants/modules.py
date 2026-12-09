"""The product modules a tenant can have switched on.

A superadmin picks them when provisioning a tenant (and can change them later). The
apps hide what a tenant lacks, and the API refuses it: `IsActiveMember` checks
`blocked_module` for every request. Keep aligned with TENANT_MODULES in
libs/shared/src/lib/constants.ts.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ModuleInfo:
    key: str
    label: str
    description: str
    # API path prefixes that belong to the module; empty means app-only (nav, pages).
    api_prefixes: tuple[str, ...] = ()
    # Always on: the module the rest of the platform is built on.
    required: bool = False


MODULES: tuple[ModuleInfo, ...] = (
    ModuleInfo(
        "courses",
        "Courses & lessons",
        "Assigned courses, lessons, quizzes and progress.",
        required=True,
    ),
    ModuleInfo(
        "virtual_classroom",
        "Virtual classroom",
        "Live instructor-led classes with video, polls, crews and attendance.",
        api_prefixes=("/api/engage/",),
    ),
    ModuleInfo(
        "gamification",
        "Gamification",
        "XP, streaks, mission badges and crew leaderboards.",
    ),
    ModuleInfo(
        "arcade",
        "Safety arcade",
        "Short safety games with daily challenges and a league.",
        api_prefixes=("/api/arcade/",),
    ),
    ModuleInfo(
        "games",
        "Interactive games",
        "Game-based lessons built in the game editor.",
        api_prefixes=("/api/games",),
    ),
    ModuleInfo(
        "ai_coach",
        "AI safety coach",
        "A tutor that answers from the tenant's own course material.",
        api_prefixes=("/api/coach/",),
    ),
    ModuleInfo(
        "course_builder",
        "Course builder",
        "Build narrated slide courses with pictures, Vimeo video, quizzes and games.",
        api_prefixes=("/api/builder/",),
    ),
    ModuleInfo(
        "practical",
        "Practical evaluations",
        "Hands-on skill checklists signed off by an evaluator.",
        api_prefixes=("/api/practical/",),
    ),
    ModuleInfo(
        "training_matrix",
        "Training matrix",
        "Positions and the courses each requires; auto-enrollment and due reminders.",
        api_prefixes=("/api/workforce/",),
    ),
)

BY_KEY = {m.key: m for m in MODULES}
MODULE_KEYS = tuple(BY_KEY)
REQUIRED = frozenset(m.key for m in MODULES if m.required)


def default_modules() -> list[str]:
    """Every module: what tenants had before modules could be switched off."""
    return list(MODULE_KEYS)


def normalize(keys) -> list[str]:
    """`keys` plus the required modules, deduplicated, in catalog order."""
    chosen = set(keys) | REQUIRED
    return [k for k in MODULE_KEYS if k in chosen]


def blocked_module(path: str, enabled) -> ModuleInfo | None:
    """The switched-off module that `path` belongs to, if any."""
    for module in MODULES:
        if module.key not in enabled and any(path.startswith(p) for p in module.api_prefixes):
            return module
    return None
