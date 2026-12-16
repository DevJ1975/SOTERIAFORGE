"""Ideas board: people post, vote and comment on their own company's board; admins
set status, respond, merge and hide; anonymous posts never show who wrote them."""

import json

import pytest
from django.core import mail

from apps.accounts.models import Role
from apps.audit.models import AuditEntry
from apps.gamification.models import XpEvent
from apps.suggestions.models import Suggestion, SuggestionVote
from apps.tenants import rls
from conftest import client_for, make_member, sign_in

pytestmark = pytest.mark.django_db(transaction=False)


@pytest.fixture
def people(lakewood, acme, settings):
    settings.SUGGESTIONS_SAFETY_EMAIL_ADMINS = True
    return {
        "ana": make_member(lakewood, "ana", display_name="Ana Reyes"),
        "ben": make_member(lakewood, "ben"),
        "boss": make_member(lakewood, "boss", Role.TENANT_ADMIN),
        "teach": make_member(lakewood, "teach", Role.INSTRUCTOR),
        "zed": make_member(acme, "zed"),
        "other": make_member(acme, "other", Role.TENANT_ADMIN),
        "root": make_member(None, "root", Role.SUPERADMIN),
    }


def as_(uid, tenant=None):
    return client_for(sign_in(uid), tenant)


def post_idea(uid="ana", **extra):
    body = {
        "title": "Mirror at the dock 4 blind corner",
        "body": "Forklifts come round the corner fast and you can't see them.",
        "category": "safety",
        "location": "Dock 4",
        **extra,
    }
    res = as_(uid).post("/api/suggestions", body, format="json")
    assert res.status_code == 201, res.content
    return res.data


def moderate(idea_id, uid="boss", tenant=None, **body):
    return as_(uid, tenant).post(f"/api/suggestions/{idea_id}/moderate", body, format="json")


def test_ideas_are_numbered_per_company(people):
    assert post_idea("ana")["number"] == 1
    assert post_idea("ben")["number"] == 2
    assert post_idea("zed")["number"] == 1


def test_board_shows_only_your_company(people):
    post_idea("ana")
    post_idea("zed", title="Acme idea")
    titles = [s["title"] for s in as_("ben").get("/api/suggestions").data["suggestions"]]
    assert titles == ["Mirror at the dock 4 blind corner"]
    acme = [s["title"] for s in as_("zed").get("/api/suggestions").data["suggestions"]]
    assert acme == ["Acme idea"]


def test_other_company_cannot_open_an_idea(people):
    idea = post_idea("ana")
    assert as_("zed").get(f"/api/suggestions/{idea['id']}").status_code == 404
    assert as_("other").get(f"/api/suggestions/{idea['id']}").status_code == 404
    assert moderate(idea["id"], "other", status="planned").status_code == 404


def test_named_idea_shows_the_name(people):
    idea = post_idea("ana")
    assert idea["author"] == {"anonymous": False, "name": "Ana Reyes"}
    assert idea["mine"] is True


def test_anonymous_idea_never_reveals_the_author_to_anyone(people, lakewood):
    idea = post_idea("ana", anonymous=True)
    for uid, tenant in (("ben", None), ("boss", None), ("root", lakewood.pk)):
        res = as_(uid, tenant).get(f"/api/suggestions/{idea['id']}")
        raw = json.dumps(res.data)
        assert res.data["suggestion"]["author"] == {"anonymous": True, "name": "Anonymous"}
        assert res.data["suggestion"]["mine"] is False
        assert "Ana" not in raw and "ana@example.com" not in raw
        assert str(people["ana"].pk) not in raw
    manage = json.dumps(as_("boss").get("/api/suggestions/manage").data)
    assert "Ana" not in manage and "ana@" not in manage
    # Stored without a name, and the audit entry has no actor.
    with rls.bypass():
        row = Suggestion.objects.get(pk=idea["id"])
        assert row.author_name == ""
        entry = AuditEntry.objects.get(action="suggestions.posted")
    assert entry.actor_id is None
    # The author still finds it under My ideas.
    mine = as_("ana").get("/api/suggestions?mine=1").data["suggestions"]
    assert [s["id"] for s in mine] == [idea["id"]] and mine[0]["mine"] is True


def test_anonymous_comment_hides_the_name(people):
    idea = post_idea("ana")
    res = as_("ben").post(
        f"/api/suggestions/{idea['id']}/comments",
        {"body": "Yes, nearly got hit there.", "anonymous": True},
        format="json",
    )
    assert res.status_code == 201
    detail = as_("boss").get(f"/api/suggestions/{idea['id']}").data
    assert detail["comments"][0]["author"]["name"] == "Anonymous"
    assert "ben" not in json.dumps(detail["comments"])


def test_votes_count_once_and_can_be_taken_back(people):
    idea = post_idea("ana")
    url = f"/api/suggestions/{idea['id']}/vote"
    assert as_("ben").post(url, {"vote": True}, format="json").data["voteCount"] == 1
    assert as_("ben").post(url, {"vote": True}, format="json").data["voteCount"] == 1
    assert as_("ana").post(url, {"vote": True}, format="json").data["voteCount"] == 2
    assert as_("ben").post(url, {"vote": False}, format="json").data["voteCount"] == 1
    board = as_("ana").get("/api/suggestions").data["suggestions"]
    assert board[0]["voted"] is True and board[0]["voteCount"] == 1


def test_superadmin_cannot_vote_on_a_company_idea(people, lakewood):
    idea = post_idea("ana")
    res = as_("root", lakewood.pk).post(
        f"/api/suggestions/{idea['id']}/vote", {"vote": True}, format="json"
    )
    assert res.status_code == 403


def test_sort_by_votes(people):
    first = post_idea("ana", title="First")
    second = post_idea("ana", title="Second")
    as_("ben").post(f"/api/suggestions/{second['id']}/vote", {"vote": True}, format="json")
    top = [s["title"] for s in as_("ben").get("/api/suggestions?sort=top").data["suggestions"]]
    new = [s["title"] for s in as_("ben").get("/api/suggestions?sort=new").data["suggestions"]]
    assert top == ["Second", "First"]
    assert new == ["Second", "First"]
    assert first["number"] == 1


def test_only_admins_moderate(people):
    idea = post_idea("ana")
    assert moderate(idea["id"], "ben", status="planned").status_code == 403
    assert moderate(idea["id"], "teach", status="planned").status_code == 403
    assert as_("ben").get("/api/suggestions/manage").status_code == 403


def test_status_and_response_email_the_author_and_leave_a_note(
    people, django_capture_on_commit_callbacks
):
    idea = post_idea("ana", category="workplace")
    with django_capture_on_commit_callbacks(execute=True):
        res = moderate(idea["id"], status="planned", response="Ordering mirrors this week.")
    assert res.status_code == 200, res.content
    assert res.data["status"] == "planned"
    assert res.data["response"] == "Ordering mirrors this week."
    assert len(mail.outbox) == 1
    msg = mail.outbox[0]
    assert msg.to == ["ana@example.com"]
    assert "Planned" in msg.body and "Ordering mirrors" in msg.body
    assert f"/ideas/{idea['id']}" in msg.body
    detail = as_("ana").get("/api/suggestions?mine=1").data["suggestions"][0]
    assert detail["hasUpdate"] is True
    opened = as_("ana").get(f"/api/suggestions/{idea['id']}").data
    assert [c["statusChange"] for c in opened["comments"]] == ["planned"]
    assert opened["comments"][0]["staff"] is True
    assert as_("ana").get("/api/suggestions?mine=1").data["suggestions"][0]["hasUpdate"] is False


def test_anonymous_author_still_gets_their_email_and_nobody_else_does(
    people, django_capture_on_commit_callbacks
):
    idea = post_idea("ana", anonymous=True, category="training")
    with django_capture_on_commit_callbacks(execute=True):
        moderate(idea["id"], status="under_review")
    assert [m.to for m in mail.outbox] == [["ana@example.com"]]


def test_new_safety_idea_emails_the_company_admins_without_an_anonymous_name(
    people, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        post_idea("ana", anonymous=True)
    assert len(mail.outbox) == 1
    msg = mail.outbox[0]
    assert msg.to == ["boss@example.com"]
    assert "Someone (anonymous)" in msg.body and "Ana" not in msg.body
    assert "Dock 4" in msg.body


def test_other_categories_do_not_email_admins(people, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        post_idea("ana", category="app")
    assert mail.outbox == []


def test_safety_email_can_be_turned_off(people, settings, django_capture_on_commit_callbacks):
    settings.SUGGESTIONS_SAFETY_EMAIL_ADMINS = False
    with django_capture_on_commit_callbacks(execute=True):
        post_idea("ana")
    assert mail.outbox == []


def test_done_pays_xp_once_for_a_named_idea(people):
    idea = post_idea("ana")
    moderate(idea["id"], status="done")
    moderate(idea["id"], status="planned")
    moderate(idea["id"], status="done")
    with rls.bypass():
        events = list(XpEvent.objects.filter(member=people["ana"], source="suggestion_done"))
    assert [e.amount for e in events] == [100]


def test_done_pays_no_xp_for_an_anonymous_idea(people):
    idea = post_idea("ana", anonymous=True)
    moderate(idea["id"], status="done")
    with rls.bypass():
        assert not XpEvent.objects.filter(source="suggestion_done").exists()


def test_closed_ideas_take_no_votes(people):
    idea = post_idea("ana")
    moderate(idea["id"], status="not_now")
    res = as_("ben").post(f"/api/suggestions/{idea['id']}/vote", {"vote": True}, format="json")
    assert res.status_code == 403


def test_author_edits_and_withdraws_only_while_new(people):
    idea = post_idea("ana")
    url = f"/api/suggestions/{idea['id']}"
    assert as_("ben").patch(url, {"title": "Mine now"}, format="json").status_code == 403
    res = as_("ana").patch(url, {"title": "Convex mirror at dock 4"}, format="json")
    assert res.status_code == 200 and res.data["title"] == "Convex mirror at dock 4"
    moderate(idea["id"], status="under_review")
    assert as_("ana").patch(url, {"title": "x"}, format="json").status_code == 403
    assert as_("ana").delete(url).status_code == 403
    second = post_idea("ana")
    assert as_("ana").delete(f"/api/suggestions/{second['id']}").status_code == 204
    # Numbers are never reused.
    assert post_idea("ana")["number"] == 3


def test_hidden_idea_leaves_the_board_but_the_author_sees_why(people):
    idea = post_idea("ana")
    res = moderate(idea["id"], hidden=True, hiddenReason="Personal complaint, not an idea.")
    assert res.status_code == 200
    assert as_("ben").get("/api/suggestions").data["suggestions"] == []
    assert as_("ben").get(f"/api/suggestions/{idea['id']}").status_code == 404
    own = as_("ana").get(f"/api/suggestions/{idea['id']}").data["suggestion"]
    assert own["hidden"] is True and own["hiddenReason"] == "Personal complaint, not an idea."
    hidden = as_("boss").get("/api/suggestions/manage?view=hidden").data
    assert [s["id"] for s in hidden["suggestions"]] == [idea["id"]]
    assert hidden["hiddenCount"] == 1


def test_merge_moves_votes_and_counts_each_person_once(people):
    main = post_idea("ana", title="Mirror at dock 4")
    dupe = post_idea("ben", title="Dock 4 corner is dangerous")
    for uid in ("ana", "ben"):
        as_(uid).post(f"/api/suggestions/{dupe['id']}/vote", {"vote": True}, format="json")
    as_("ana").post(f"/api/suggestions/{main['id']}/vote", {"vote": True}, format="json")
    res = moderate(dupe["id"], mergeInto=main["number"])
    assert res.status_code == 200, res.content
    assert res.data["mergedInto"] == {"id": main["id"], "number": main["number"]}
    with rls.bypass():
        assert Suggestion.objects.get(pk=main["id"]).vote_count == 2
        assert SuggestionVote.objects.filter(suggestion_id=main["id"]).count() == 2
        assert not SuggestionVote.objects.filter(suggestion_id=dupe["id"]).exists()
    board = [s["title"] for s in as_("ben").get("/api/suggestions").data["suggestions"]]
    assert board == ["Mirror at dock 4"]
    detail = as_("ben").get(f"/api/suggestions/{main['id']}").data["suggestion"]
    assert detail["mergedFrom"] == [dupe["number"]]


def test_merge_rejects_unknown_or_self(people):
    idea = post_idea("ana")
    assert moderate(idea["id"], mergeInto=idea["number"]).status_code == 400
    assert moderate(idea["id"], mergeInto=99).status_code == 400


def test_admin_comment_is_official_and_hiding_a_comment(people):
    idea = post_idea("ana")
    rude = (
        as_("ben")
        .post(f"/api/suggestions/{idea['id']}/comments", {"body": "rude words"}, format="json")
        .data
    )
    official = (
        as_("boss")
        .post(
            f"/api/suggestions/{idea['id']}/comments",
            {"body": "Thanks, we're on it.", "anonymous": True},
            format="json",
        )
        .data
    )
    assert official["staff"] is True and official["author"]["anonymous"] is False
    res = as_("boss").post(
        f"/api/suggestions/{idea['id']}/comments/{rude['id']}/hide", {"hidden": True}, format="json"
    )
    assert res.status_code == 200
    seen = as_("ana").get(f"/api/suggestions/{idea['id']}").data
    assert [c["body"] for c in seen["comments"]] == ["Thanks, we're on it."]
    assert seen["suggestion"]["commentCount"] == 1


def test_superadmin_lists_app_feedback_from_every_company(people, lakewood):
    post_idea("ana", category="app", title="Dark mode please")
    post_idea("zed", category="app", title="Bigger buttons")
    post_idea("ana", category="safety")
    res = as_("root", lakewood.pk).get("/api/suggestions/manage?category=app")
    assert res.status_code == 200
    assert sorted(s["title"] for s in res.data["suggestions"]) == [
        "Bigger buttons",
        "Dark mode please",
    ]
    assert sum(res.data["counts"].values()) == 2  # counts follow the topic filter
    one = as_("root", lakewood.pk).get("/api/suggestions/manage?category=app&tenant=acme")
    assert [s["title"] for s in one.data["suggestions"]] == ["Bigger buttons"]


def test_filters_and_search(people):
    post_idea("ana", title="Mirror", category="safety")
    post_idea("ana", title="Spanish quiz", category="training", location="")
    res = as_("ben").get("/api/suggestions?category=training").data["suggestions"]
    assert [s["title"] for s in res] == ["Spanish quiz"]
    res = as_("ben").get("/api/suggestions?q=%232").data["suggestions"]
    assert [s["title"] for s in res] == ["Spanish quiz"]
    assert as_("ben").get("/api/suggestions?status=bogus").status_code == 400


def test_options(people):
    data = as_("ana").get("/api/suggestions/options").data
    assert [c["value"] for c in data["categories"]] == ["safety", "training", "workplace", "app"]
    assert data["canModerate"] is False
    assert as_("boss").get("/api/suggestions/options").data["canModerate"] is True


def test_blank_title_is_refused(people):
    res = as_("ana").post("/api/suggestions", {"title": "   ", "body": "x"}, format="json")
    assert res.status_code == 400
