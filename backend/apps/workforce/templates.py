"""Training modules and their position templates (docs/role-blueprints.md).

A training module (Forge Manufacturing) is a library of courses plus position
templates: which of its courses each job needs, when they are due, how often they
repeat, and the OSHA rule behind each. The modules are data files in
`backend/data/training_modules/*.json`, reviewed like content packs.

A tenant admin applies templates from the Training matrix. Applying is additive and
safe to repeat:

- the position is created (or the tenant's position with the same name is linked);
- each chosen template course the tenant has becomes a `PositionRequirement`, matched
  by the course's stable `content_key` (library copies and seed commands keep it),
  falling back to the course title;
- a course the tenant does not have yet becomes a `PendingRequirement` ("Coming soon",
  "Not in your library yet", "Your own course", "Outside training"), which turns into a
  real requirement when the course arrives (`resolve_pending`, also run by the daily job);
- nothing the admin set up is removed or changed, so customizing a position is safe.

Every position remembers the template version and course keys it was applied with;
when a module update adds courses to a template, the admin sees them as new.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.db.models import Q

from apps.audit.models import record
from apps.learning.models import Course, PublishStatus

from . import services
from .models import PendingRequirement, Position, PositionKind, PositionRequirement

MODULE_FORMAT = 1
ROOT = Path(settings.BASE_DIR) / "data" / "training_modules"
COURSE_STATUSES = ("available", "planned", "tenant", "external")
KEY = re.compile(r"^[a-z0-9]+(?:[-/][a-z0-9]+)*$")


class TemplateError(ValueError):
    """A training module data file breaks the authoring rules."""


@dataclass(frozen=True)
class CourseSpec:
    key: str
    title: str
    status: str
    titles: tuple[str, ...] = ()
    cite: str = ""
    note: str = ""
    tier: int | None = None
    onboarding: bool = False
    start_offset_days: int = 0
    due_within_days: int | None = None
    refresher_months: int | None = None


@dataclass(frozen=True)
class RequirementSpec:
    course: CourseSpec
    condition: str = ""
    onboarding: bool = False
    start_offset_days: int = 0
    due_within_days: int | None = None
    refresher_months: int | None = None

    @property
    def default_on(self) -> bool:
        """Conditional requirements start unticked: they apply only to some sites."""
        return not self.condition


@dataclass(frozen=True)
class PositionSpec:
    key: str
    name: str
    kind: str
    titles: str
    description: str
    requirements: tuple[RequirementSpec, ...]

    def requirement(self, course_key: str) -> RequirementSpec | None:
        return next((r for r in self.requirements if r.course.key == course_key), None)


@dataclass(frozen=True)
class TrainingModule:
    key: str
    version: str
    title: str
    industry: str
    description: str
    review_status: str
    courses: dict[str, CourseSpec]
    positions: tuple[PositionSpec, ...] = field(default=())

    def position(self, key: str) -> PositionSpec | None:
        return next((p for p in self.positions if p.key == key), None)


# ---------------------------------------------------------------- loading


def _int(where: str, value, *, low: int, high: int, null: bool = True) -> int | None:
    if value is None and null:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise TemplateError(f"{where}: expected a whole number from {low} to {high}.")
    return value


def _text(where: str, value, *, limit: int, required: bool = False) -> str:
    if value is None and not required:
        return ""
    if not isinstance(value, str) or (required and not value.strip()) or len(value) > limit:
        raise TemplateError(f"{where}: expected text of at most {limit} characters.")
    return value.strip()


def _timing(where: str, data: dict, base=None) -> dict:
    def pick(name, default):
        return data[name] if name in data else (getattr(base, default) if base else None)

    onboarding = pick("onboarding", "onboarding")
    return {
        "onboarding": bool(onboarding) if onboarding is not None else False,
        "start_offset_days": _int(
            f"{where}.startOffsetDays",
            pick("startOffsetDays", "start_offset_days") or 0,
            low=0,
            high=3650,
            null=False,
        ),
        "due_within_days": _int(
            f"{where}.dueWithinDays", pick("dueWithinDays", "due_within_days"), low=0, high=3650
        ),
        "refresher_months": _int(
            f"{where}.refresherMonths", pick("refresherMonths", "refresher_months"), low=1, high=120
        ),
    }


def parse_module(data: dict) -> TrainingModule:
    """Validate one module file and build it. Raises `TemplateError` with where and why."""
    if not isinstance(data, dict) or data.get("format") != MODULE_FORMAT:
        raise TemplateError(f"module: format must be {MODULE_FORMAT}.")
    key = data.get("key")
    if not isinstance(key, str) or not KEY.match(key) or len(key) > 80:
        raise TemplateError("module.key: lower-case words joined by '-'.")
    where = key

    courses: dict[str, CourseSpec] = {}
    for i, c in enumerate(data.get("courses") or []):
        at = f"{where}.courses[{i}]"
        ckey = c.get("key") if isinstance(c, dict) else None
        if not isinstance(ckey, str) or not KEY.match(ckey) or len(ckey) > 200:
            raise TemplateError(f"{at}.key: lower-case words joined by '-' or '/'.")
        if ckey in courses:
            raise TemplateError(f"{at}.key: '{ckey}' is listed twice.")
        status = c.get("status")
        if status not in COURSE_STATUSES:
            raise TemplateError(f"{at}.status: one of {', '.join(COURSE_STATUSES)}.")
        titles = c.get("titles") or []
        if not isinstance(titles, list) or not all(isinstance(t, str) for t in titles):
            raise TemplateError(f"{at}.titles: a list of course titles.")
        tier = c.get("tier")
        courses[ckey] = CourseSpec(
            key=ckey,
            title=_text(f"{at}.title", c.get("title"), limit=300, required=True),
            status=status,
            titles=tuple(titles),
            cite=_text(f"{at}.cite", c.get("cite"), limit=300),
            note=_text(f"{at}.note", c.get("note"), limit=500),
            tier=_int(f"{at}.tier", tier, low=1, high=3),
            **_timing(at, c),
        )
    if not courses:
        raise TemplateError(f"{where}.courses: list at least one course.")

    groups = data.get("groups") or {}
    for name, members in groups.items():
        for ckey in members:
            if ckey not in courses:
                raise TemplateError(f"{where}.groups.{name}: unknown course '{ckey}'.")

    positions: list[PositionSpec] = []
    seen_keys: set[str] = set()
    seen_names: set[str] = set()
    for i, p in enumerate(data.get("positions") or []):
        at = f"{where}.positions[{i}]"
        pkey = p.get("key") if isinstance(p, dict) else None
        if not isinstance(pkey, str) or not KEY.match(pkey) or "/" in pkey or len(pkey) > 80:
            raise TemplateError(f"{at}.key: lower-case words joined by '-'.")
        name = _text(f"{at}.name", p.get("name"), limit=120, required=True)
        if pkey in seen_keys or name.lower() in seen_names:
            raise TemplateError(f"{at}: '{pkey}' or '{name}' is listed twice.")
        seen_keys.add(pkey)
        seen_names.add(name.lower())
        kind = p.get("kind", PositionKind.POSITION)
        if kind not in PositionKind.values:
            raise TemplateError(f"{at}.kind: 'position' or 'duty'.")

        entries: list = []
        for group in p.get("include") or []:
            if group not in groups:
                raise TemplateError(f"{at}.include: unknown group '{group}'.")
            entries.extend(groups[group])
        entries.extend(p.get("courses") or [])
        reqs: dict[str, RequirementSpec] = {}
        for j, entry in enumerate(entries):
            spec = {"course": entry} if isinstance(entry, str) else entry
            rat = f"{at}.courses[{j}]"
            if not isinstance(spec, dict) or spec.get("course") not in courses:
                raise TemplateError(f"{rat}: unknown course '{spec}'.")
            course = courses[spec["course"]]
            if course.key in reqs:
                raise TemplateError(f"{rat}: '{course.key}' is required twice.")
            reqs[course.key] = RequirementSpec(
                course=course,
                condition=_text(f"{rat}.condition", spec.get("condition"), limit=300),
                **_timing(rat, spec, base=course),
            )
        if not reqs:
            raise TemplateError(f"{at}: require at least one course.")
        positions.append(
            PositionSpec(
                key=pkey,
                name=name,
                kind=kind,
                titles=_text(f"{at}.titles", p.get("titles"), limit=300),
                description=_text(f"{at}.description", p.get("description"), limit=500),
                requirements=tuple(reqs.values()),
            )
        )
    if not positions:
        raise TemplateError(f"{where}.positions: list at least one position.")

    return TrainingModule(
        key=key,
        version=_text(f"{where}.version", data.get("version"), limit=40, required=True),
        title=_text(f"{where}.title", data.get("title"), limit=120, required=True),
        industry=_text(f"{where}.industry", data.get("industry"), limit=60),
        description=_text(f"{where}.description", data.get("description"), limit=500),
        review_status=str((data.get("review") or {}).get("status") or "draft"),
        courses=courses,
        positions=tuple(positions),
    )


@lru_cache(maxsize=1)
def _load(root: str) -> dict[str, TrainingModule]:
    modules: dict[str, TrainingModule] = {}
    for path in sorted(Path(root).glob("*.json")):
        module = parse_module(json.loads(path.read_text(encoding="utf-8")))
        if module.key in modules:
            raise TemplateError(f"{path.name}: module '{module.key}' is defined twice.")
        modules[module.key] = module
    return modules


def modules() -> dict[str, TrainingModule]:
    return _load(str(ROOT))


def get_module(key: str) -> TrainingModule | None:
    return modules().get(key)


# ---------------------------------------------------------------- matching


def find_course(tenant, spec: CourseSpec) -> Course | None:
    """The tenant's copy of a template course: by content key, else by title.

    Published copies win over drafts, then the newest.
    """
    titles = [spec.title, *spec.titles]
    query = Q(content_key=spec.key) | Q(title__in=titles)
    candidates = list(Course.objects.filter(query, tenant=tenant).order_by("-created_at"))
    if not candidates:
        return None

    def rank(c: Course):
        return (c.content_key != spec.key, c.status != PublishStatus.PUBLISHED)

    return min(candidates, key=rank)


def pending_reason(spec: CourseSpec) -> str:
    if spec.status == "available":
        return PendingRequirement.Reason.MISSING
    return {
        "planned": PendingRequirement.Reason.PLANNED,
        "tenant": PendingRequirement.Reason.TENANT,
        "external": PendingRequirement.Reason.EXTERNAL,
    }[spec.status]


# ---------------------------------------------------------------- preview


def _linked_position(tenant, module: TrainingModule, spec: PositionSpec) -> Position | None:
    by_template = Position.objects.filter(
        tenant=tenant, template_module=module.key, template_key=spec.key
    ).first()
    if by_template:
        return by_template
    return Position.objects.filter(tenant=tenant, name__iexact=spec.name).first()


def preview(tenant, module: TrainingModule) -> dict:
    """What applying each template would do in this tenant (nothing is written)."""
    found: dict[str, Course | None] = {
        key: find_course(tenant, spec) for key, spec in module.courses.items()
    }
    positions = []
    for spec in module.positions:
        position = _linked_position(tenant, module, spec)
        applied_from_template = bool(
            position and position.template_module == module.key and position.template_key
        )
        required = (
            set(
                PositionRequirement.objects.filter(position=position).values_list(
                    "course_id", flat=True
                )
            )
            if position
            else set()
        )
        pending = (
            set(
                PendingRequirement.objects.filter(position=position).values_list(
                    "course_key", flat=True
                )
            )
            if position
            else set()
        )
        known = set(position.template_courses or []) if applied_from_template else set()
        reqs = []
        for r in spec.requirements:
            course = found[r.course.key]
            in_position = (course is not None and course.pk in required) or r.course.key in pending
            reqs.append(
                {
                    "courseKey": r.course.key,
                    "title": course.title if course else r.course.title,
                    "courseId": course.pk if course else None,
                    "courseStatus": course.status if course else None,
                    "availability": "ready" if course else pending_reason(r.course),
                    "cite": r.course.cite,
                    "note": r.course.note,
                    "condition": r.condition,
                    "defaultOn": r.default_on,
                    "onboarding": r.onboarding,
                    "startOffsetDays": r.start_offset_days,
                    "dueWithinDays": r.due_within_days,
                    "refresherMonths": r.refresher_months,
                    "inPosition": in_position,
                    "isNew": applied_from_template and r.course.key not in known,
                }
            )
        positions.append(
            {
                "key": spec.key,
                "name": spec.name,
                "kind": spec.kind,
                "titles": spec.titles,
                "description": spec.description,
                "positionId": position.pk if position else None,
                "positionName": position.name if position else None,
                "applied": applied_from_template,
                "outdated": applied_from_template and position.template_version != module.version,
                "requirements": reqs,
            }
        )
    gaps = [
        {
            "courseKey": c.key,
            "title": c.title,
            "tier": c.tier,
            "cite": c.cite,
            "note": c.note,
            "positions": [p.name for p in module.positions if p.requirement(c.key)],
        }
        for c in module.courses.values()
        if c.status == "planned"
    ]
    return {
        "key": module.key,
        "version": module.version,
        "title": module.title,
        "industry": module.industry,
        "description": module.description,
        "reviewStatus": module.review_status,
        "positions": positions,
        "gaps": sorted(gaps, key=lambda g: (g["tier"] or 9, g["title"])),
    }


def summary(tenant, module: TrainingModule) -> dict:
    applied = Position.objects.filter(tenant=tenant, template_module=module.key)
    by_key = {p.template_key: p for p in applied}
    return {
        "key": module.key,
        "version": module.version,
        "title": module.title,
        "industry": module.industry,
        "description": module.description,
        "reviewStatus": module.review_status,
        "positions": sum(1 for p in module.positions if p.kind == PositionKind.POSITION),
        "duties": sum(1 for p in module.positions if p.kind == PositionKind.DUTY),
        "applied": len(by_key),
        "outdated": sum(1 for p in by_key.values() if p.template_version != module.version),
        "gaps": sum(1 for c in module.courses.values() if c.status == "planned"),
    }


# ---------------------------------------------------------------- applying


@dataclass
class ApplyResult:
    created: list[str] = field(default_factory=list)
    linked: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    requirements_added: int = 0
    pending_added: int = 0

    def as_json(self) -> dict:
        return {
            "created": self.created,
            "linked": self.linked,
            "updated": self.updated,
            "requirementsAdded": self.requirements_added,
            "pendingAdded": self.pending_added,
        }


def _timing_fields(r: RequirementSpec) -> dict:
    return {
        "onboarding": r.onboarding,
        "start_offset_days": r.start_offset_days,
        "due_within_days": r.due_within_days,
        "refresher_months": r.refresher_months,
    }


def apply(
    tenant, module: TrainingModule, choices: dict[str, list[str] | None], actor
) -> ApplyResult:
    """Apply templates: `choices` maps a template key to the course keys to add
    (None: the template's default courses). Additive; never removes anything."""
    result = ApplyResult()
    unknown = [k for k in choices if module.position(k) is None]
    if unknown:
        raise TemplateError(f"Unknown position template: {', '.join(unknown)}.")
    with transaction.atomic():
        for template_key, course_keys in choices.items():
            spec = module.position(template_key)
            if course_keys is None:
                picked = [r for r in spec.requirements if r.default_on]
            else:
                bad = [k for k in course_keys if spec.requirement(k) is None]
                if bad:
                    raise TemplateError(f"{spec.name}: not in the template: {', '.join(bad)}.")
                picked = [spec.requirement(k) for k in course_keys]

            position = _linked_position(tenant, module, spec)
            if position is None:
                position = Position.objects.create(
                    tenant=tenant,
                    name=spec.name,
                    description=(spec.description or spec.titles)[:500],
                    kind=spec.kind,
                )
                result.created.append(position.name)
            elif position.template_module != module.key:
                result.linked.append(position.name)
            else:
                result.updated.append(position.name)
            position.kind = spec.kind
            position.template_module = module.key
            position.template_key = spec.key
            position.template_version = module.version
            position.template_courses = [r.course.key for r in spec.requirements]
            position.save()

            changed = False
            for r in picked:
                course = find_course(tenant, r.course)
                if course is not None:
                    req, created = PositionRequirement.objects.get_or_create(
                        position=position,
                        course=course,
                        defaults={"tenant": tenant, "cite": r.course.cite, **_timing_fields(r)},
                    )
                    if created:
                        result.requirements_added += 1
                        changed = True
                    elif not req.cite and r.course.cite:
                        req.cite = r.course.cite
                        req.save(update_fields=["cite", "updated_at"])
                    continue
                _, created = PendingRequirement.objects.get_or_create(
                    position=position,
                    course_key=r.course.key,
                    defaults={
                        "tenant": tenant,
                        "title": r.course.title,
                        "reason": pending_reason(r.course),
                        "cite": r.course.cite,
                        "note": r.course.note,
                        **_timing_fields(r),
                    },
                )
                result.pending_added += int(created)

            record(
                action="workforce.template.applied",
                actor=actor,
                tenant=tenant,
                target=position,
                module=module.key,
                template=spec.key,
                version=module.version,
            )
            if changed:
                services.sync_position(position, actor=actor)
    return result


def link_pending(pending: PendingRequirement, course: Course, actor) -> PositionRequirement:
    """A tenant admin points a pending requirement at a course of their own.

    Every other position waiting for the same blueprint course (site orientation, CPR)
    gets the same course, so an admin links their orientation once, not per position.
    """
    others = PendingRequirement.objects.filter(
        tenant=pending.tenant, course_key=pending.course_key
    ).exclude(pk=pending.pk)
    for other in list(others):
        _link_one(other, course, actor)
    return _link_one(pending, course, actor)


def _link_one(pending: PendingRequirement, course: Course, actor) -> PositionRequirement:
    with transaction.atomic():
        req, _ = PositionRequirement.objects.get_or_create(
            position=pending.position,
            course=course,
            defaults={
                "tenant": pending.tenant,
                "cite": pending.cite,
                "onboarding": pending.onboarding,
                "start_offset_days": pending.start_offset_days,
                "due_within_days": pending.due_within_days,
                "refresher_months": pending.refresher_months,
            },
        )
        position = pending.position
        record(
            action="workforce.pending.linked",
            actor=actor,
            tenant=pending.tenant,
            target=position,
            courseKey=pending.course_key,
            course=str(course.pk),
        )
        pending.delete()
        services.sync_position(position, actor=actor)
    return req


def resolve_pending(tenant=None, actor=None) -> int:
    """Turn pending requirements into real ones where the course has arrived."""
    pendings = PendingRequirement.objects.select_related("position", "tenant")
    if tenant is not None:
        pendings = pendings.filter(tenant=tenant)
    resolved = 0
    for pending in list(pendings):
        module = get_module(pending.position.template_module)
        spec = module.courses.get(pending.course_key) if module else None
        if spec is None or spec.status in ("tenant", "external"):
            continue
        course = find_course(pending.tenant, spec)
        if course is None:
            if spec.status == "available" and pending.reason != PendingRequirement.Reason.MISSING:
                pending.reason = PendingRequirement.Reason.MISSING
                pending.save(update_fields=["reason"])
            continue
        link_pending(pending, course, actor)
        resolved += 1
    return resolved
