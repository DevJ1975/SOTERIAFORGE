"""Sales demo tenants (plan "demo", see `manage.py seed_showcase`): reset to a clean story.

The superadmin's "Reset demo" button (`DemoResetView`) calls `reset_demo`. In one
transaction it:

1. Clears everything people did in the demo: progress, quiz attempts, XP, badges,
   streaks, practical evaluations, live classes, arcade scores, coach questions,
   training-matrix assignments. XP and practicals are write-once everywhere else; the
   database lets them go only for a demo tenant (tenants migration 0008).
2. Puts the demo people back: names, roles, avatars, active, sign-in locks cleared, and
   the passwords and PINs from the sign-in sheet (hashes saved in `DemoBaseline`).
   Nobody's password is changed to a new one, so the printed sheet keeps working.
3. Removes people added during demos (deleted, or deactivated when the audit log names
   them). Demo testers a superadmin invited stay unless `keep_testers` is off.
4. Hides (archives) courses someone made during a demo, after the baseline was taken.
5. Puts back the company name, colours, modules and the quiet matrix settings.
6. Writes the seeded history again, dated from today (the same steps `seed_showcase`
   runs), so the dashboards, matrix and leaderboards look lived-in.

Support tickets, the error log, outgoing-email log and the audit trail are kept: they
are about the platform, not the demo story.
"""

from __future__ import annotations

import logging
import random
from datetime import UTC

from django.apps import apps
from django.db import IntegrityError, connection, transaction
from django.db.models import ProtectedError
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts import guard
from apps.accounts.models import Member
from apps.audit.models import record
from apps.learning.models import Course, PublishStatus

from . import rls, showcase
from .models import DEMO_PLAN, DemoBaseline, Tenant
from .modules import default_modules

log = logging.getLogger(__name__)

# What people did, child tables first. Deleted for the demo tenant on every reset.
ACTIVITY_MODELS = [
    "assessments.CheckAnswer",
    "assessments.QuizAttempt",
    "learning.IssuedCertificate",
    "learning.CompletionRecord",
    "learning.LessonProgress",
    "learning.SyncReceipt",
    "builder.SlideAnswer",
    "standards.AuStatement",
    "standards.AuSession",
    "standards.Statement",
    "standards.Launch",
    "engage.Session",  # live classes run during demos (activities, answers, attendance)
    "gamification.BadgeAward",
    "gamification.ActivityDay",
    "gamification.CrewMembership",
    "coach.Exchange",
    "arcade.ArcadeStanding",
    "arcade.ArcadeBest",
    "arcade.LeagueStanding",
    "arcade.ArcadeProfile",
    "workforce.TrainingNotice",
    "workforce.TrainingAssignment",
    "workforce.PositionAssignment",
    "workforce.EmployeeProfile",
    "learning.Enrollment",
    "accounts.PinFailure",
]


def is_demo(tenant: Tenant) -> bool:
    return tenant.plan == DEMO_PLAN


def seed_emails() -> set[str]:
    return {
        f"{spec['email']}@{showcase.EMAIL_DOMAIN}"
        for spec in showcase.STAFF + showcase.LEARNERS
        if spec.get("email")
    }


def seed_usernames() -> set[str]:
    return {spec["username"] for spec in showcase.STAFF + showcase.LEARNERS if spec.get("username")}


def _seed_people(tenant: Tenant):
    from django.db.models import Q

    return Member.objects.filter(tenant=tenant).filter(
        Q(email__in=seed_emails()) | Q(username__in=seed_usernames(), email="")
    )


def save_baseline(
    tenant: Tenant, *, refresh_credentials: bool = False, restamp: bool = False
) -> DemoBaseline:
    """Remember the demo accounts' password/PIN hashes (the sign-in sheet's), and when
    the demo's content was last loaded (`taken_at`).

    `seed_showcase` calls this at the end of every run (`restamp`), refreshing the hashes
    when it issued passwords. A reset takes it once, the first time, if the seed
    predates this feature.
    """
    baseline, created = DemoBaseline.objects.get_or_create(tenant=tenant)
    fields = []
    if created or refresh_credentials or not baseline.credentials:
        baseline.credentials = {
            str(m.pk): {"password": m.password, "pin": m.pin} for m in _seed_people(tenant)
        }
        fields.append("credentials")
    if restamp:
        baseline.taken_at = timezone.now()
        fields.append("taken_at")
    if fields:
        baseline.save(update_fields=fields)
    return baseline


def reset_demo(tenant_id: str, actor: Member, *, keep_testers: bool = True) -> dict:
    """Reset a demo tenant (see the module docstring). Returns what was done, in counts."""
    from apps.tenants.management.commands.seed_showcase import Command as Seed

    with transaction.atomic(), rls.bypass():
        tenant = Tenant.objects.select_for_update().filter(pk=tenant_id).first()
        if tenant is None:
            raise ValidationError("No such tenant.")
        if not is_demo(tenant):
            raise ValidationError("Only a demo tenant (plan “demo”) can be reset.")
        seed = Seed()
        seed.rng = random.Random(f"showcase:{tenant.pk}")  # noqa: S311  (made-up history)
        seed.now = timezone.now()
        seed.today = seed.now.astimezone(UTC).date()
        seed.secrets = []
        try:
            courses = seed._courses(tenant)  # the demo's courses must already be loaded
        except Course.DoesNotExist as exc:
            raise ValidationError(
                "This demo tenant's courses aren't loaded. Run manage.py seed_showcase first."
            ) from exc

        baseline = save_baseline(tenant)
        summary = {"cleared": _clear_activity(tenant)}
        summary["hiddenCourses"] = _hide_demo_courses(tenant, baseline)
        summary.update(_tidy_people(tenant, keep_testers))
        _restore_tenant(tenant)

        people = seed._people(tenant, False)  # names, roles, avatars; no new passwords
        summary["people"] = len(people)
        restored = _restore_credentials(tenant, baseline)
        summary["passwordsRestored"] = restored
        seed._matrix(tenant, courses, people)
        summary["enrollmentsWithHistory"] = seed._history(tenant, courses, people)
        seed._practicals(tenant, courses, people)
        seed._crews(tenant, people)

        baseline.last_reset_at = seed.now
        baseline.last_reset_by = actor
        baseline.save(update_fields=["last_reset_at", "last_reset_by"])
        record(
            action="tenant.demo.reset",
            actor=actor,
            tenant=tenant,
            target=tenant,
            keep_testers=keep_testers,
            **{k: v for k, v in summary.items() if k != "cleared"},
        )
    summary["resetAt"] = seed.now.isoformat()
    return summary


def _clear_activity(tenant: Tenant) -> int:
    with connection.cursor() as cur:
        cur.execute("SELECT forge_demo_purge(%s)", [tenant.pk])
        xp, practicals = cur.fetchone()[0]
    cleared = xp + practicals
    for label in ACTIVITY_MODELS:
        model = apps.get_model(label)
        try:
            with transaction.atomic():
                deleted, _ = model.objects.filter(tenant=tenant).delete()
        except (ProtectedError, IntegrityError) as exc:
            log.exception("Demo reset couldn't clear %s for %s", label, tenant.pk)
            raise ValidationError(
                "The reset couldn't clear some demo records; nothing was changed. "
                "The server log has the detail."
            ) from exc
        cleared += deleted
    return cleared


def _hide_demo_courses(tenant: Tenant, baseline: DemoBaseline) -> int:
    """Archive courses someone built in the course builder during a demo, after the
    baseline was taken. Loaders and seeds set no author or ran before it. Archived, not
    deleted, in case one is wanted."""
    return (
        Course.objects.filter(tenant=tenant, created_at__gt=baseline.taken_at)
        .exclude(created_by__isnull=True)
        .exclude(status=PublishStatus.ARCHIVED)
        .update(status=PublishStatus.ARCHIVED, updated_at=timezone.now())
    )


def _tidy_people(tenant: Tenant, keep_testers: bool) -> dict:
    seed_ids = set(_seed_people(tenant).values_list("pk", flat=True))
    extras = Member.objects.filter(tenant=tenant).exclude(pk__in=seed_ids)
    if keep_testers:
        extras = extras.exclude(demo_tester=True, status__in=["active", "invited"])
    removed = deactivated = 0
    for member in extras:
        try:
            with transaction.atomic():
                member.delete()
            removed += 1
        except (ProtectedError, IntegrityError):
            # The audit trail names them, so they stay on file, signed out for good.
            if member.status != Member.Status.DEACTIVATED:
                member.status = Member.Status.DEACTIVATED
                member.save(update_fields=["status", "updated_at"])
                from apps.accounts import tokens

                tokens.revoke_all(member)
                deactivated += 1
    return {"peopleRemoved": removed, "peopleDeactivated": deactivated}


def _restore_tenant(tenant: Tenant) -> None:
    from apps.workforce.models import MatrixSettings, NotifyPolicy

    tenant.name = showcase.COMPANY
    tenant.status = Tenant.Status.ACTIVE
    tenant.branding = {**(tenant.branding or {}), "colors": dict(showcase.BRAND_COLORS)}
    tenant.modules = default_modules()
    tenant.save(update_fields=["name", "status", "branding", "modules", "updated_at"])
    MatrixSettings.objects.update_or_create(
        tenant=tenant,
        defaults={
            "notify_employee": False,
            "notify_supervisor": NotifyPolicy.NEVER,
            "admin_digest": False,
        },
    )


def _restore_credentials(tenant: Tenant, baseline: DemoBaseline) -> int:
    restored = 0
    for member in _seed_people(tenant):
        saved = baseline.credentials.get(str(member.pk))
        fields = guard.reset_fields(member, guard.PASSWORD) + guard.reset_fields(member, guard.PIN)
        if saved and (member.password, member.pin) != (saved["password"], saved["pin"]):
            member.password, member.pin = saved["password"], saved["pin"]
            fields += ["password", "pin"]
            restored += 1
        member.save(update_fields=[*set(fields), "updated_at"])
    return restored
