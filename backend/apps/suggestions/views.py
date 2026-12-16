"""Ideas board API (`/api/suggestions/...`).

Who does what
-------------
- Everyone signed in to a tenant (learners, instructors, admins) sees their company's
  board, posts ideas, votes and comments.
- Moderators run the board: a tenant's admins for their own tenant, and a Soteria
  Forge superadmin for any tenant (the console lists "This app" feedback from every
  company by default, because that feedback is about our product, not theirs).
- The author of an idea can edit or withdraw it while it is still New. After an admin
  has looked at it, the words stay as posted so votes and comments keep their meaning.

Ideas are addressed by their UUID in URLs (stable, and what the Swift app will use).
The short per-company number (#12) is for people, and for merging by number.

Anonymity
---------
`author_json()` and `comment_json()` are the only places that turn an author into
something the client sees. For an anonymous post they return "Anonymous" and never an
id, a name or an email, whoever is asking (admins and superadmins included). The
author still gets `mine: true` on their own posts so the app can show "My ideas".
Audit entries for anonymous posts are written without an actor for the same reason.
"""

from django.db import IntegrityError, transaction
from django.db.models import Count, F, Q
from django.http import Http404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.accounts.permissions import IsActiveMember
from apps.audit.models import record as audit
from apps.gamification.awards import award_xp
from apps.gamification.models import XpSource
from apps.tenants import rls

from . import notify
from .models import (
    CLOSED,
    Category,
    Status,
    Suggestion,
    SuggestionComment,
    SuggestionVote,
    next_number,
)

# XP for the author of a (named) idea the company marks Done. Worth about two lessons:
# a real improvement at work is a bigger deal than a quiz, but we don't want people
# posting ideas just to farm XP. Anonymous ideas earn none (see award_done_xp).
SUGGESTION_DONE_XP = 100

ANONYMOUS = "Anonymous"


class PostThrottle(UserRateThrottle):
    """New ideas: plenty for a person with a lot to say, too few for a script."""

    scope = "suggestions_post"
    rate = "20/hour"


class CommentThrottle(UserRateThrottle):
    scope = "suggestions_comment"
    rate = "60/hour"


# --- who may do what ------------------------------------------------------------------


def can_moderate(member, tenant_id: str | None = None) -> bool:
    """Superadmins anywhere; tenant admins for their own tenant's board."""
    if member.is_superadmin:
        return True
    if member.role != Role.TENANT_ADMIN:
        return False
    return tenant_id is None or tenant_id == member.tenant_id


def get_suggestion(request, pk) -> tuple[Suggestion, bool]:
    """The idea and whether the caller moderates it. 404 for anyone outside the company.

    Read with RLS bypassed so the platform desk can open any tenant's idea, then check
    access by hand: a member only reaches ideas in the tenant they are signed in to.
    """
    member = request.user
    with rls.bypass():
        idea = Suggestion.objects.select_related("merged_into").filter(pk=pk).first()
    if idea is None:
        raise Http404
    moderator = can_moderate(member, idea.tenant_id)
    if not member.is_superadmin and (
        request.tenant is None
        or idea.tenant_id != request.tenant.pk
        or member.tenant_id != idea.tenant_id
    ):
        raise Http404
    # Hidden and merged ideas stay readable for their author and the moderators (the
    # author needs to see why it was hidden, and a merged link must still open).
    if idea.hidden and not moderator and idea.author_id != member.pk:
        raise Http404
    return idea, moderator


# --- JSON shapes ----------------------------------------------------------------------


def author_json(*, anonymous: bool, name: str) -> dict:
    """How a post's author is shown to everyone. Never an id or an email."""
    if anonymous:
        return {"anonymous": True, "name": ANONYMOUS}
    return {"anonymous": False, "name": name or "Former member"}


def suggestion_json(idea: Suggestion, member, *, voted: bool, moderator: bool) -> dict:
    mine = idea.author_id is not None and idea.author_id == member.pk
    out = {
        "id": str(idea.id),
        "number": idea.number,
        "title": idea.title,
        "body": idea.body,
        "category": idea.category,
        "categoryLabel": Category(idea.category).label,
        "location": idea.location,
        "status": idea.status,
        "statusLabel": Status(idea.status).label,
        "author": author_json(anonymous=idea.anonymous, name=idea.author_name),
        "mine": mine,
        "voteCount": idea.vote_count,
        "commentCount": idea.comment_count,
        "voted": voted,
        "response": idea.response or None,
        "responseBy": idea.response_by or None,
        "respondedAt": idea.responded_at.isoformat() if idea.responded_at else None,
        "hidden": idea.hidden,
        # The reason is for the author and the moderators, not the whole company.
        "hiddenReason": (idea.hidden_reason or None) if (mine or moderator) else None,
        "mergedInto": (
            {"id": str(idea.merged_into_id), "number": idea.merged_into.number}
            if idea.merged_into_id
            else None
        ),
        "createdAt": idea.created_at.isoformat(),
        "lastActivityAt": idea.last_activity_at.isoformat(),
        # "Update" pill on the author's own list: an admin changed it since they looked.
        "hasUpdate": mine and idea.has_update,
        # The author may change or withdraw it only while nobody has acted on it yet.
        "canEdit": mine and idea.status == Status.NEW and not idea.hidden,
    }
    if moderator:
        out["tenantId"] = idea.tenant_id
    return out


def comment_json(c: SuggestionComment, member, *, moderator: bool) -> dict:
    return {
        "id": str(c.id),
        "author": author_json(anonymous=c.anonymous, name=c.author_name),
        "mine": c.author_id is not None and c.author_id == member.pk,
        "staff": c.staff,
        "body": c.body,
        "statusChange": c.status_change or None,
        "statusChangeLabel": Status(c.status_change).label if c.status_change else None,
        "hidden": c.hidden,
        "createdAt": c.created_at.isoformat(),
    }


def staff_name(member) -> str:
    """Moderators sign answers with their name and who they answer for."""
    team = "Soteria Forge" if member.is_superadmin else "your company"
    return f"{member.label} ({team})"


# --- request bodies -------------------------------------------------------------------


class _Text(serializers.CharField):
    """A text field with runs of spaces and blank lines tidied up."""

    def to_internal_value(self, data):
        value = super().to_internal_value(data)
        return value.strip()


class IdeaCreateSerializer(serializers.Serializer):
    title = _Text(max_length=150)
    body = _Text(max_length=3000)
    category = serializers.ChoiceField(choices=Category.choices, default=Category.WORKPLACE)
    location = _Text(max_length=120, required=False, allow_blank=True, default="")
    anonymous = serializers.BooleanField(default=False)

    def validate_title(self, value):
        value = " ".join(value.split())
        if not value:
            raise serializers.ValidationError("Give your idea a short title.")
        return value

    def validate_body(self, value):
        if not value:
            raise serializers.ValidationError("Tell us about your idea.")
        return value


class IdeaEditSerializer(serializers.Serializer):
    title = _Text(max_length=150, required=False)
    body = _Text(max_length=3000, required=False)
    category = serializers.ChoiceField(choices=Category.choices, required=False)
    location = _Text(max_length=120, required=False, allow_blank=True)

    validate_title = IdeaCreateSerializer.validate_title
    validate_body = IdeaCreateSerializer.validate_body


class IdeaCommentSerializer(serializers.Serializer):
    body = _Text(max_length=2000)
    anonymous = serializers.BooleanField(default=False)

    def validate_body(self, value):
        if not value:
            raise serializers.ValidationError("Write a comment.")
        return value


class IdeaModerateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Status.choices, required=False)
    # Replaces the public response; an empty string removes it.
    response = serializers.CharField(max_length=3000, required=False, allow_blank=True)
    hidden = serializers.BooleanField(required=False)
    hiddenReason = serializers.CharField(max_length=300, required=False, allow_blank=True)
    # The number (#) of the idea this one duplicates.
    mergeInto = serializers.IntegerField(required=False, min_value=1)


class IdeaVoteSerializer(serializers.Serializer):
    vote = serializers.BooleanField()


# --- views ----------------------------------------------------------------------------


def pairs(choices) -> list[dict]:
    return [{"value": v, "label": label} for v, label in choices.choices]


class OptionsView(APIView):
    """Categories and statuses with their labels, and whether the caller moderates."""

    permission_classes = [IsActiveMember]

    @extend_schema(operation_id="suggestions_options", responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response(
            {
                "categories": pairs(Category),
                "statuses": pairs(Status),
                "canModerate": can_moderate(request.user),
                "doneXp": SUGGESTION_DONE_XP,
            }
        )


SORTS = {
    "top": ("-vote_count", "-last_activity_at"),
    "new": ("-created_at",),
    "active": ("-last_activity_at",),
}


def filter_ideas(qs, params):
    """Shared filters for the board and the moderators' list.

    `status`: a status, `open` (not Done / Not now) or `all`; `category`; `q` matches
    the title, the words or the number.
    """
    status = params.get("status", "all")
    if status == "open":
        qs = qs.exclude(status__in=CLOSED)
    elif status in Status.values:
        qs = qs.filter(status=status)
    elif status != "all":
        raise ValidationError({"status": ["Use a status, `open` or `all`."]})
    category = params.get("category", "")
    if category:
        if category not in Category.values:
            raise ValidationError({"category": ["Unknown category."]})
        qs = qs.filter(category=category)
    q = params.get("q", "").strip().lstrip("#")
    if q:
        match = Q(title__icontains=q) | Q(body__icontains=q) | Q(location__icontains=q)
        if q.isdigit():
            match |= Q(number=int(q))
        qs = qs.filter(match)
    sort = params.get("sort", "top")
    if sort not in SORTS:
        raise ValidationError({"sort": ["Use top, new or active."]})
    return qs.order_by(*SORTS[sort])


def voted_ids(member, ideas) -> set:
    return set(
        SuggestionVote.objects.filter(member=member, suggestion__in=ideas).values_list(
            "suggestion_id", flat=True
        )
    )


class BoardView(APIView):
    """GET: the company's board. POST: a new idea.

    `?mine=1` lists the caller's own ideas instead (including hidden and merged ones,
    so they can see what happened to them).
    """

    permission_classes = [IsActiveMember]

    def get_throttles(self):
        return [PostThrottle()] if self.request.method == "POST" else []

    def _tenant(self, request):
        tenant = request.tenant
        if tenant is None or request.user.tenant_id != tenant.pk:
            raise PermissionDenied("Open the Ideas board from your organization's portal.")
        return tenant

    @extend_schema(operation_id="suggestions_list", responses=OpenApiTypes.OBJECT)
    def get(self, request):
        self._tenant(request)
        member = request.user
        if request.query_params.get("mine") in ("1", "true"):
            qs = Suggestion.objects.filter(author=member)
        else:
            qs = Suggestion.objects.filter(hidden=False, merged_into__isnull=True)
        ideas = list(filter_ideas(qs.select_related("merged_into"), request.query_params)[:300])
        mine = voted_ids(member, ideas)
        moderator = can_moderate(member, request.tenant.pk)
        return Response(
            {
                "suggestions": [
                    suggestion_json(i, member, voted=i.id in mine, moderator=moderator)
                    for i in ideas
                ]
            }
        )

    @extend_schema(
        operation_id="suggestions_create",
        request=IdeaCreateSerializer,
        responses=OpenApiTypes.OBJECT,
    )
    def post(self, request):
        tenant = self._tenant(request)
        member = request.user
        body = IdeaCreateSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        now = timezone.now()
        with transaction.atomic():
            idea = Suggestion.objects.create(
                tenant=tenant,
                number=next_number(tenant),
                author=member,
                anonymous=data["anonymous"],
                author_name="" if data["anonymous"] else member.label,
                title=data["title"],
                body=data["body"],
                category=data["category"],
                location=data["location"],
                last_activity_at=now,
                author_seen_at=now,
            )
            audit(
                action="suggestions.posted",
                # No actor for an anonymous idea: the audit log is readable by admins.
                actor=None if idea.anonymous else member,
                tenant=tenant,
                target=idea,
                number=idea.number,
                category=idea.category,
                anonymous=idea.anonymous,
            )
            notify.new_idea(idea)
        return Response(suggestion_json(idea, member, voted=False, moderator=False), status=201)


class SuggestionView(APIView):
    """One idea with its comments (GET), the author's edit (PATCH) or withdrawal (DELETE)."""

    permission_classes = [IsActiveMember]

    @extend_schema(operation_id="suggestions_retrieve", responses=OpenApiTypes.OBJECT)
    def get(self, request, pk):
        idea, moderator = get_suggestion(request, pk)
        member = request.user
        if idea.author_id == member.pk:
            # Opening it clears the "Update" pill on their list.
            idea.author_seen_at = timezone.now()
            with rls.bypass():
                Suggestion.objects.filter(pk=idea.pk).update(author_seen_at=idea.author_seen_at)
        with rls.bypass():
            comments = idea.comments.all()
            if not moderator:
                comments = comments.filter(hidden=False)
            comments = [comment_json(c, member, moderator=moderator) for c in comments]
            voted = idea.votes.filter(member=member).exists()
            merged_from = list(idea.merged_from.values_list("number", flat=True))
        out = suggestion_json(idea, member, voted=voted, moderator=moderator)
        out["mergedFrom"] = sorted(merged_from)
        return Response({"suggestion": out, "comments": comments, "canModerate": moderator})

    @extend_schema(
        operation_id="suggestions_update", request=IdeaEditSerializer, responses=OpenApiTypes.OBJECT
    )
    def patch(self, request, pk):
        idea, moderator = self._own_new_idea(request, pk)
        body = IdeaEditSerializer(data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        for field, value in body.validated_data.items():
            setattr(idea, field, value)
        with rls.bypass():
            idea.save()
        return Response(suggestion_json(idea, request.user, voted=False, moderator=moderator))

    @extend_schema(operation_id="suggestions_destroy", responses={204: None})
    def delete(self, request, pk):
        idea, _ = self._own_new_idea(request, pk)
        with rls.bypass(), transaction.atomic():
            audit(
                action="suggestions.withdrawn",
                actor=None if idea.anonymous else request.user,
                tenant=idea.tenant,
                number=idea.number,
            )
            idea.delete()
        return Response(status=204)

    def _own_new_idea(self, request, pk):
        idea, moderator = get_suggestion(request, pk)
        if idea.author_id != request.user.pk:
            raise PermissionDenied("Only the person who posted an idea can change it.")
        if idea.status != Status.NEW or idea.hidden:
            raise PermissionDenied(
                "Your company has already started on this idea, so it can't be changed. "
                "Add a comment instead."
            )
        return idea, moderator


class VoteView(APIView):
    """Vote for an idea (`{"vote": true}`) or take the vote back (`false`). Idempotent."""

    permission_classes = [IsActiveMember]

    @extend_schema(
        operation_id="suggestions_vote", request=IdeaVoteSerializer, responses=OpenApiTypes.OBJECT
    )
    def post(self, request, pk):
        idea, _ = get_suggestion(request, pk)
        member = request.user
        if member.tenant_id != idea.tenant_id:
            # The platform desk reads every board but doesn't vote on a company's ideas.
            raise PermissionDenied("Only people in this company can vote.")
        if not idea.on_board or idea.status in CLOSED:
            raise PermissionDenied("Voting is closed for this idea.")
        body = IdeaVoteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        want = body.validated_data["vote"]
        with transaction.atomic():
            if want:
                try:
                    with transaction.atomic():  # savepoint: a double tap must not 500
                        SuggestionVote.objects.create(
                            tenant_id=idea.tenant_id, suggestion=idea, member=member
                        )
                    changed = 1
                except IntegrityError:
                    changed = 0
            else:
                changed = -SuggestionVote.objects.filter(suggestion=idea, member=member).delete()[0]
            if changed:
                Suggestion.objects.filter(pk=idea.pk).update(vote_count=F("vote_count") + changed)
            idea.refresh_from_db(fields=["vote_count"])
        return Response({"voted": want, "voteCount": idea.vote_count})


class CommentsView(APIView):
    """Add a comment. Moderators' comments are marked as official answers."""

    permission_classes = [IsActiveMember]
    throttle_classes = [CommentThrottle]

    @extend_schema(
        operation_id="suggestions_comment",
        request=IdeaCommentSerializer,
        responses=OpenApiTypes.OBJECT,
    )
    def post(self, request, pk):
        idea, moderator = get_suggestion(request, pk)
        member = request.user
        if not idea.on_board and not moderator:
            raise PermissionDenied("This idea is closed for comments.")
        body = IdeaCommentSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        # A moderator speaks for the company, so their answer is never anonymous.
        anonymous = data["anonymous"] and not moderator
        # Moderators sign as the company; anonymous comments store no name at all.
        name = staff_name(member) if moderator else ("" if anonymous else member.label)
        now = timezone.now()
        with rls.bypass(), transaction.atomic():
            comment = SuggestionComment.objects.create(
                tenant_id=idea.tenant_id,
                suggestion=idea,
                author=member,
                anonymous=anonymous,
                author_name=name,
                staff=moderator,
                body=data["body"],
            )
            updates = {"comment_count": F("comment_count") + 1, "last_activity_at": now}
            if moderator:
                updates["staff_updated_at"] = now
            Suggestion.objects.filter(pk=idea.pk).update(**updates)
            if moderator:
                notify.author_about(idea, "Your company commented on your idea.", data["body"])
        return Response(comment_json(comment, member, moderator=moderator), status=201)


class CommentHideView(APIView):
    """Moderators hide (or un-hide) a comment that doesn't belong on the board."""

    permission_classes = [IsActiveMember]

    @extend_schema(
        operation_id="suggestions_comment_hide",
        request=OpenApiTypes.OBJECT,
        responses=OpenApiTypes.OBJECT,
    )
    def post(self, request, pk, comment_id):
        idea, moderator = get_suggestion(request, pk)
        if not moderator:
            raise PermissionDenied("Only admins can hide comments.")
        hidden = bool(request.data.get("hidden", True))
        with rls.bypass(), transaction.atomic():
            comment = idea.comments.filter(pk=comment_id).first()
            if comment is None:
                raise Http404
            if comment.hidden != hidden:
                comment.hidden = hidden
                comment.save(update_fields=["hidden"])
                Suggestion.objects.filter(pk=idea.pk).update(
                    comment_count=F("comment_count") + (-1 if hidden else 1)
                )
                audit(
                    action="suggestions.comment.hidden" if hidden else "suggestions.comment.shown",
                    actor=request.user,
                    tenant=idea.tenant,
                    target=idea,
                    number=idea.number,
                )
        return Response(comment_json(comment, request.user, moderator=True))


class ModerateView(APIView):
    """Moderators: set the status, write the public response, hide, or merge.

    Every change is in one request so the admin page can send "Planned + here's why"
    as one action, and the author gets one email instead of two.
    """

    permission_classes = [IsActiveMember]

    @extend_schema(
        operation_id="suggestions_moderate",
        request=IdeaModerateSerializer,
        responses=OpenApiTypes.OBJECT,
    )
    def post(self, request, pk):
        idea, moderator = get_suggestion(request, pk)
        if not moderator:
            raise PermissionDenied("Only admins can change an idea's status.")
        body = IdeaModerateSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        if not data:
            raise ValidationError({"status": ["Nothing to change."]})
        member = request.user
        now = timezone.now()
        with rls.bypass(), transaction.atomic():
            idea = Suggestion.objects.select_for_update().get(pk=idea.pk)
            old_status = idea.status
            tell_author = []  # lines for the author's email

            if "mergeInto" in data:
                target = self._merge(idea, data["mergeInto"], member)
                tell_author.append(
                    f"It's the same idea as #{target.number} ({target.title}), so we "
                    f"joined them. Your vote moved there; follow #{target.number} for news."
                )

            new_status = data.get("status", idea.status)
            if new_status != old_status:
                idea.status = new_status
                SuggestionComment.objects.create(
                    tenant_id=idea.tenant_id,
                    suggestion=idea,
                    author=member,
                    author_name=staff_name(member),
                    staff=True,
                    status_change=new_status,
                )
                idea.comment_count += 1
                tell_author.append(f"Its status is now: {Status(new_status).label}.")
                audit(
                    action="suggestions.status",
                    actor=member,
                    tenant=idea.tenant,
                    target=idea,
                    number=idea.number,
                    old=old_status,
                    new=new_status,
                )

            if "response" in data and data["response"].strip() != idea.response:
                idea.response = data["response"].strip()
                idea.response_by = staff_name(member) if idea.response else ""
                idea.responded_at = now if idea.response else None
                if idea.response:
                    tell_author.append(f"Response: {idea.response}")

            if "hidden" in data and data["hidden"] != idea.hidden:
                idea.hidden = data["hidden"]
                idea.hidden_reason = data.get("hiddenReason", "").strip() if idea.hidden else ""
                audit(
                    action="suggestions.hidden" if idea.hidden else "suggestions.shown",
                    actor=member,
                    tenant=idea.tenant,
                    target=idea,
                    number=idea.number,
                    reason=idea.hidden_reason,
                )
                if idea.hidden:
                    reason = f" Reason: {idea.hidden_reason}" if idea.hidden_reason else ""
                    tell_author.append(f"An admin took it off the board.{reason}")

            if tell_author:
                idea.staff_updated_at = now
                idea.last_activity_at = now
            idea.save()

            if idea.status == Status.DONE and old_status != Status.DONE:
                award_done_xp(idea)
            if tell_author:
                notify.author_about(idea, "There's news about your idea.", "\n\n".join(tell_author))
            # Still inside the bypass: a superadmin's console may be scoped to another
            # tenant, and the merged-into idea is read lazily here.
            out = suggestion_json(
                idea, member, voted=idea.votes.filter(member=member).exists(), moderator=True
            )
        return Response(out)

    def _merge(self, idea: Suggestion, number: int, member) -> Suggestion:
        """Point `idea` at the idea numbered `number` in the same company and move its
        votes there (a person who voted for both still counts once)."""
        if number == idea.number:
            raise ValidationError({"mergeInto": ["An idea can't be merged into itself."]})
        target = (
            Suggestion.objects.select_for_update()
            .filter(tenant_id=idea.tenant_id, number=number)
            .first()
        )
        if target is None:
            raise ValidationError({"mergeInto": [f"There is no idea #{number} on this board."]})
        if not target.on_board:
            raise ValidationError(
                {"mergeInto": [f"#{number} is hidden or merged itself. Pick the main idea."]}
            )
        already = set(
            SuggestionVote.objects.filter(suggestion=target).values_list("member_id", flat=True)
        )
        moved = 0
        for vote in SuggestionVote.objects.filter(suggestion=idea):
            if vote.member_id not in already:
                SuggestionVote.objects.create(
                    tenant_id=target.tenant_id, suggestion=target, member_id=vote.member_id
                )
                moved += 1
        SuggestionVote.objects.filter(suggestion=idea).delete()
        target.vote_count = SuggestionVote.objects.filter(suggestion=target).count()
        target.last_activity_at = timezone.now()
        target.save(update_fields=["vote_count", "last_activity_at"])
        idea.vote_count = 0
        idea.merged_into = target
        audit(
            action="suggestions.merged",
            actor=member,
            tenant=idea.tenant,
            target=idea,
            number=idea.number,
            into=target.number,
            votes_moved=moved,
        )
        return target


def award_done_xp(idea: Suggestion) -> None:
    """XP for the author of an idea the company finished. Paid once per idea.

    Anonymous ideas earn nothing: the XP history (and its audit entry) names the
    member and the idea, which would quietly give the author away.
    """
    if idea.anonymous or idea.author_id is None:
        return
    author = idea.author
    if author.tenant_id != idea.tenant_id:
        return
    award_xp(
        tenant=idea.tenant,
        member=author,
        amount=SUGGESTION_DONE_XP,
        source=XpSource.SUGGESTION_DONE,
        source_id=str(idea.id),
        active_day=False,
    )


class ManageView(APIView):
    """The moderators' list: every idea including hidden and merged ones, with counts.

    Tenant admins see their own company. A superadmin sees every company's ideas, or
    one company's with `?tenant=`; the console always sends a tenant header, so that
    header does not scope this list (same rule as the support inbox).
    """

    permission_classes = [IsActiveMember]

    @extend_schema(operation_id="suggestions_manage", responses=OpenApiTypes.OBJECT)
    def get(self, request):
        member = request.user
        if not can_moderate(member):
            raise PermissionDenied("Only admins can manage the Ideas board.")
        if member.is_superadmin:
            tenant_id = request.query_params.get("tenant", "").strip() or None
            with rls.bypass():
                return self._list(request, tenant_id)
        if request.tenant is None:
            raise PermissionDenied("Select a tenant.")
        return self._list(request, request.tenant.pk)

    def _list(self, request, tenant_id: str | None) -> Response:
        member = request.user
        qs = Suggestion.objects.select_related("merged_into")
        if tenant_id is not None:
            qs = qs.filter(tenant_id=tenant_id)
        # Counts follow the topic filter, so "Still open (6)" means six of what is shown.
        counts_qs = qs.filter(hidden=False, merged_into__isnull=True)
        if request.query_params.get("category") in Category.values:
            counts_qs = counts_qs.filter(category=request.query_params["category"])
        view = request.query_params.get("view", "board")
        if view == "hidden":
            qs = qs.filter(Q(hidden=True) | Q(merged_into__isnull=False))
        elif view == "board":
            qs = qs.filter(hidden=False, merged_into__isnull=True)
        elif view != "all":
            raise ValidationError({"view": ["Use board, hidden or all."]})
        ideas = list(filter_ideas(qs, request.query_params)[:300])
        mine = voted_ids(member, ideas)
        counts = dict(counts_qs.values_list("status").annotate(c=Count("id")))
        return Response(
            {
                "suggestions": [
                    suggestion_json(i, member, voted=i.id in mine, moderator=True) for i in ideas
                ],
                "counts": {s: counts.get(s, 0) for s in Status.values},
                "hiddenCount": Suggestion.objects.filter(
                    Q(hidden=True) | Q(merged_into__isnull=False),
                    **({"tenant_id": tenant_id} if tenant_id else {}),
                ).count(),
            }
        )
