"""Site profile: plant facts a generic course fills in with {{site.<slot>}}."""

import re
from pathlib import Path

import pytest
from django.conf import settings as django_settings

from apps.accounts.models import Role
from apps.audit.models import AuditEntry
from apps.builder import deck as rules
from apps.learning.models import Lesson
from apps.tenants import site_profile
from apps.tenants.models import Tenant
from conftest import client_for, make_member, sign_in
from tests.content import build_course

DATA = Path(django_settings.BASE_DIR) / "data" / "library"


def test_fill_uses_the_tenants_value_else_the_generic_wording():
    doc = {"a": ["Call {{site.emergency_number}}.", {"b": "{{ site.assembly_point }}"}], "n": 3}
    filled = site_profile.fill(doc, {"emergency_number": "ext. 5000"})
    assert filled["a"][0] == "Call ext. 5000."
    assert filled["a"][1]["b"] == site_profile.SLOTS["assembly_point"][1]
    assert filled["n"] == 3
    assert doc["a"][0] == "Call {{site.emergency_number}}."  # the original is untouched
    assert site_profile.fill("x {{site.nope}} y", {}) == "x  y"


def test_clean_keeps_known_slots_and_drops_blanks():
    assert site_profile.clean({"spill_kit": "  Dock 2  ", "rescue_number": " "}) == {
        "spill_kit": "Dock 2"
    }
    with pytest.raises(ValueError):
        site_profile.clean({"nope": "x"})
    with pytest.raises(ValueError):
        site_profile.clean({"spill_kit": "x" * 201})


def test_every_token_in_forge_manufacturing_names_a_slot():
    used = set()
    for path in DATA.glob("**/course.json"):
        used |= set(re.findall(r"\{\{\s*site\.([a-z_]+)\s*\}\}", path.read_text(encoding="utf-8")))
    assert used and used <= set(site_profile.SLOTS)


@pytest.mark.django_db
class TestApi:
    @pytest.fixture
    def people(self, lakewood, acme):
        make_member(lakewood, "boss", Role.TENANT_ADMIN)
        make_member(lakewood, "teacher", Role.INSTRUCTOR)
        make_member(lakewood, "learner")
        make_member(acme, "wile", Role.TENANT_ADMIN)

    def url(self, tenant):
        return f"/api/tenants/{tenant.pk}/site-profile"

    def test_admin_sets_and_staff_read(self, people, lakewood):
        boss = client_for(sign_in("boss"))
        res = boss.put(
            self.url(lakewood),
            {"values": {"assembly_point": "North lot", "spill_kit": ""}},
            format="json",
        )
        assert res.status_code == 200, res.json()
        rows = {row["key"]: row for row in res.json()}
        assert rows["assembly_point"]["value"] == "North lot"
        assert rows["spill_kit"]["value"] == "" and rows["spill_kit"]["default"]
        lakewood.refresh_from_db()
        assert lakewood.site_profile == {"assembly_point": "North lot"}
        assert AuditEntry.objects.filter(action="tenant.site_profile.set").count() == 1
        read = client_for(sign_in("teacher")).get(self.url(lakewood))
        assert read.status_code == 200 and len(read.json()) == len(site_profile.SLOTS)

    def test_others_cannot(self, people, lakewood):
        learner = client_for(sign_in("learner"))
        assert learner.get(self.url(lakewood)).status_code == 403
        teacher = client_for(sign_in("teacher"))
        body = {"values": {"spill_kit": "x"}}
        assert teacher.put(self.url(lakewood), body, format="json").status_code == 403
        wile = client_for(sign_in("wile"))
        assert wile.put(self.url(lakewood), body, format="json").status_code == 403

    def test_unknown_slots_are_refused(self, people, lakewood):
        boss = client_for(sign_in("boss"))
        res = boss.put(self.url(lakewood), {"values": {"nope": "x"}}, format="json")
        assert res.status_code == 400
        assert Tenant.objects.get(pk=lakewood.pk).site_profile == {}


@pytest.mark.django_db
@pytest.mark.skipif(rules.forge_deck is None, reason="forge_deck wheel not installed")
def test_learners_see_their_plants_values_in_the_deck(lakewood):
    teacher = make_member(lakewood, "teacher", Role.INSTRUCTOR)
    make_member(lakewood, "learner")
    content = build_course(lakewood, teacher)
    lesson = Lesson.objects.create(
        tenant=lakewood, module=content.module, title="Exits", order=4, content_type="slides"
    )
    staff = client_for(sign_in("teacher"))
    base = f"/api/builder/lessons/{lesson.pk}"
    text = {"type": "text", "id": "s1-t", "text": "Meet at {{site.assembly_point}}."}
    doc = {"format": 1, "slides": [{"id": "s1", "title": "Get out", "blocks": [text]}]}
    assert staff.put(f"{base}/deck", {"deck": doc, "revision": 0}, format="json").status_code == 200
    assert staff.post(f"{base}/publish", {"revision": 1}, format="json").status_code == 201

    learner = client_for(sign_in("learner"))
    played = learner.get(f"{base}/published").json()["deck"]["slides"][0]["blocks"][0]["text"]
    assert played == f"Meet at {site_profile.SLOTS['assembly_point'][1]}."

    Tenant.objects.filter(pk=lakewood.pk).update(site_profile={"assembly_point": "the flagpole"})
    played = learner.get(f"{base}/published").json()["deck"]["slides"][0]["blocks"][0]["text"]
    assert played == "Meet at the flagpole."


def test_site_state_is_two_letters_and_upper_cased():
    assert site_profile.problems({"site_state": "California"})
    assert site_profile.clean({"site_state": " ca "}) == {"site_state": "CA"}
    assert site_profile.clean({"site_state": ""}) == {}


def test_hospitality_slots_fall_back_to_safe_wording():
    # A property that hasn't filled these in still gets a safe instruction, never a blank:
    # "don't touch it yourself" matters most for needles.
    for key in ("sharps_contact", "panic_button", "safety_committee", "eyewash_location"):
        assert site_profile.SLOTS[key][1]
    assert "don't touch" in site_profile.fill("{{site.sharps_contact}}", {})
