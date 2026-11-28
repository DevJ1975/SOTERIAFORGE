"""Practical (workplace) evaluations of forklift operators, 29 CFR 1910.178(l).

The record is the employer's: a trainer or evaluator at the tenant watched the operator
on a real truck and wrote down what they saw. Soteria Forge stores the record; it does
not certify anyone.

Records are immutable. A correction is a new record that names the one it `supersedes`;
the database refuses UPDATE and DELETE (migration 0002).
"""

import calendar
import datetime
import uuid

from django.db import models

from .skills import SKILL_IDS

# (l)(4)(iii): evaluate each operator's performance at least once every three years.
RE_EVALUATION_YEARS = 3


class TruckType(models.TextChoices):
    COUNTERBALANCE_SIT_DOWN = "counterbalance_sit_down", "Counterbalance sit-down"
    STAND_UP_REACH = "stand_up_reach", "Stand-up reach"
    ORDER_PICKER = "order_picker", "Order picker"
    POWERED_PALLET_JACK = "powered_pallet_jack", "Pallet jack (powered)"
    ROUGH_TERRAIN = "rough_terrain", "Rough terrain"
    OTHER = "other", "Other"


class SkillResult(models.TextChoices):
    PASS = "pass", "Pass"
    NEEDS_PRACTICE = "needs_practice", "Needs practice"
    NOT_OBSERVED = "not_observed", "Not observed"


class OverallResult(models.TextChoices):
    PASS = "pass", "Pass"
    NEEDS_PRACTICE = "needs_practice", "Needs practice"


def overall_result(skills: dict) -> str:
    """Pass only when every one of the nine skills was observed and passed."""
    passed = all(
        (skills.get(skill_id) or {}).get("result") == SkillResult.PASS for skill_id in SKILL_IDS
    )
    return OverallResult.PASS if passed else OverallResult.NEEDS_PRACTICE


def add_years(day: datetime.date, years: int) -> datetime.date:
    """`day` plus whole years; 29 February falls back to 28 February."""
    year = day.year + years
    last = calendar.monthrange(year, day.month)[1]
    return day.replace(year=year, day=min(day.day, last))


def next_evaluation_due(evaluation_date: datetime.date) -> datetime.date:
    return add_years(evaluation_date, RE_EVALUATION_YEARS)


class PracticalEvaluation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    operator = models.ForeignKey(
        "accounts.Member", on_delete=models.PROTECT, related_name="practical_evaluations"
    )
    evaluator = models.ForeignKey("accounts.Member", on_delete=models.PROTECT, related_name="+")
    course = models.ForeignKey(
        "learning.Course", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    truck_type = models.CharField(max_length=40, choices=TruckType)
    truck_model = models.CharField(max_length=200, blank=True, default="")
    site = models.CharField(max_length=200, blank=True, default="")
    training_date = models.DateField()
    evaluation_date = models.DateField()
    # {"01": {"result": "pass", "note": ""}, ...} for every id in skills.SKILL_IDS.
    skills = models.JSONField()
    result = models.CharField(max_length=20, choices=OverallResult)
    notes = models.TextField(max_length=4000, blank=True, default="")
    next_evaluation_due = models.DateField()
    supersedes = models.OneToOneField(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="superseded_by",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-evaluation_date", "-created_at"]
        indexes = [
            models.Index(fields=["tenant", "operator", "-evaluation_date"]),
            models.Index(fields=["tenant", "next_evaluation_due"]),
        ]

    def __str__(self) -> str:
        return f"{self.operator_id} {self.evaluation_date} {self.result}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RuntimeError("Practical evaluations are immutable; record a correction instead.")
        # Derived fields are always computed here, never taken from the caller.
        self.result = overall_result(self.skills or {})
        self.next_evaluation_due = next_evaluation_due(self.evaluation_date)
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError("Practical evaluations are immutable.")
