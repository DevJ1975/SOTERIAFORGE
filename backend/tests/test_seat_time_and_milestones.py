"""Seat time (lesson heartbeats, capped by the server clock) and game score milestone XP."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.models import Role
from apps.gamification.awards import GAME_MILESTONES, award_game_milestones, total_xp
from apps.gamification.models import XpEvent
from apps.learning.models import Enrollment, LessonProgress
from apps.learning.progress import add_seat_time
from conftest import client_for, make_member, sign_in
from tests.content import build_course

pytestmark = pytest.mark.django_db


@pytest.fixture
def people(lakewood):
    return {
        "teacher": make_member(lakewood, "teacher", Role.INSTRUCTOR),
        "learner": make_member(lakewood, "learner"),
        "stranger": make_member(lakewood, "stranger"),
    }


@pytest.fixture
def content(lakewood, people):
    return build_course(lakewood, people["teacher"])


@pytest.fixture
def learner(content):
    client = client_for(sign_in("learner"))
    client.post(f"/api/courses/{content.course.pk}/enroll")
    return client


@pytest.fixture
def enrollment(learner, people):
    return Enrollment.objects.get(member=people["learner"])


def beat(client, lesson, seconds):
    return client.post(f"/api/lessons/{lesson.pk}/time", {"seconds": seconds}, format="json")


# --- Seat time ----------------------------------------------------------------


def test_a_beat_adds_seat_time(content, learner):
    res = beat(learner, content.video, 30)
    assert res.status_code == 200 and res.json() == {"secondsSpent": 30}


def test_a_beat_counts_for_at_most_a_minute(content, learner):
    assert beat(learner, content.video, 600).json() == {"secondsSpent": 60}


def test_beats_cannot_claim_more_time_than_has_passed(content, enrollment):
    start = timezone.now()
    add_seat_time(enrollment, content.video, 30, now=start)
    # 10 seconds later another 30-second claim only gets the 10 (+5 slack) that passed.
    total = add_seat_time(enrollment, content.video, 30, now=start + timedelta(seconds=10))
    assert total == 45
    total = add_seat_time(enrollment, content.video, 30, now=start + timedelta(seconds=50))
    assert total == 75


def test_time_is_kept_per_lesson(content, enrollment):
    add_seat_time(enrollment, content.video, 20)
    progress = LessonProgress.objects.get(enrollment=enrollment, lesson=content.video)
    assert progress.seconds_spent == 20 and progress.completed_at is None


@pytest.mark.parametrize("bad", [0, -5, 601, "lots", None])
def test_bad_beats_are_rejected(content, learner, bad):
    assert beat(learner, content.video, bad).status_code == 400


def test_only_enrolled_learners_get_seat_time(content):
    stranger = client_for(sign_in("stranger"))
    assert beat(stranger, content.video, 30).status_code in (403, 404)
    assert not LessonProgress.objects.exists()


def test_the_enrollment_report_shows_minutes(content, enrollment):
    start = timezone.now()
    for i in range(5):  # five full beats, a minute apart: 5 minutes
        add_seat_time(enrollment, content.video, 60, now=start + timedelta(minutes=i))
    rows = client_for(sign_in("teacher")).get("/api/reports/enrollments").json()
    assert [r["minutesSpent"] for r in rows] == [5]


# --- Game score milestones -------------------------------------------------------


def test_milestones_pay_once_each(content, enrollment, people):
    assert award_game_milestones(enrollment=enrollment, lesson=content.video, score=75) == 10
    assert award_game_milestones(enrollment=enrollment, lesson=content.video, score=80) == 0
    # A better replay pays only the new milestones.
    assert award_game_milestones(enrollment=enrollment, lesson=content.video, score=100) == 40
    assert total_xp(people["learner"]) == sum(xp for _, xp in GAME_MILESTONES)
    assert set(XpEvent.objects.values_list("source", "source_id")) == {
        ("game_milestone", f"{content.video.pk}:{t}") for t, _ in GAME_MILESTONES
    }


def test_low_or_missing_scores_pay_nothing(content, enrollment):
    assert award_game_milestones(enrollment=enrollment, lesson=content.video, score=69) == 0
    assert award_game_milestones(enrollment=enrollment, lesson=content.video, score=None) == 0
    assert not XpEvent.objects.exists()
