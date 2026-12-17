"""Oil and gas paths: a company admin turns on Upstream, Midstream and/or Downstream in the
site profile (`energy_paths`), and learners only see the path courses that are turned on.
The Offshore Core has no path tag, so every learner keeps it."""

import pytest

from apps.accounts.models import Role
from apps.learning.models import Course, PublishStatus
from apps.tenants import site_profile
from apps.tenants.models import Tenant
from conftest import client_for, make_member, sign_in


def test_paths_are_checked_and_stored_tidily():
    assert site_profile.problems({"energy_paths": "upstream, sideways"})
    assert site_profile.clean({"energy_paths": " Midstream,upstream  upstream"}) == {
        "energy_paths": "upstream, midstream"
    }
    assert site_profile.clean({"energy_paths": ""}) == {}


def test_facility_type_must_be_a_known_kind():
    assert site_profile.problems({"facility_type": "spaceship"})
    assert site_profile.clean({"facility_type": "JACKUP"}) == {"facility_type": "jackup"}


def test_not_chosen_means_every_path():
    assert site_profile.energy_paths({}) is None
    assert site_profile.energy_paths({"energy_paths": "downstream"}) == {"downstream"}


def test_offshore_slots_fall_back_to_safe_wording():
    # An installation that hasn't filled these in still points the learner somewhere real.
    for key in (
        "alarm_signals",
        "primary_muster",
        "lifeboat_station",
        "ptw_system",
        "standing_orders_location",
        "stop_work_contact",
    ):
        assert site_profile.SLOTS[key][1], key


@pytest.mark.django_db
class TestVisibility:
    @pytest.fixture
    def courses(self, lakewood):
        make_member(lakewood, "learner")
        make_member(lakewood, "teacher", Role.INSTRUCTOR)
        for title, tags in (
            ("Core", ["oil-gas", "energy-core"]),
            ("Upstream", ["oil-gas", "energy-path:upstream"]),
            ("Midstream", ["oil-gas", "energy-path:midstream"]),
            ("Downstream", ["oil-gas", "energy-path:downstream"]),
            ("Forklift", ["forklift"]),
        ):
            Course.objects.create(
                tenant=lakewood, title=title, tags=tags, status=PublishStatus.PUBLISHED
            )

    def titles(self, uid):
        res = client_for(sign_in(uid)).get("/api/courses")
        assert res.status_code == 200, res.content
        body = res.json()
        rows = body["results"] if isinstance(body, dict) else body
        return {row["title"] for row in rows}

    def test_no_choice_shows_everything(self, courses):
        assert self.titles("learner") == {"Core", "Upstream", "Midstream", "Downstream", "Forklift"}

    def test_learners_see_only_the_chosen_paths(self, courses, lakewood):
        Tenant.objects.filter(pk=lakewood.pk).update(site_profile={"energy_paths": "upstream"})
        assert self.titles("learner") == {"Core", "Upstream", "Forklift"}

    def test_authors_still_see_every_path(self, courses, lakewood):
        Tenant.objects.filter(pk=lakewood.pk).update(site_profile={"energy_paths": "upstream"})
        assert {"Midstream", "Downstream"} <= self.titles("teacher")
