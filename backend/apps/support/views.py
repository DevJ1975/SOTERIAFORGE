"""Support tickets API.

- Anyone signed in to a tenant opens tickets and follows their own (`/support/tickets`).
- Whoever answers tickets works from the inbox (`/support/inbox`): a tenant's admins
  see their tenant's tickets; a Soteria Forge superadmin sees every tenant's (or one
  tenant's when acting inside it).
- A ticket is addressed by its number, which starts with the tenant number.
"""

from django.db import transaction
from django.db.models import Case, Count, IntegerField, Q, Value, When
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
from apps.tenants import rls

from . import notify, problems
from .models import (
    DONE,
    Category,
    Priority,
    ProblemReason,
    Status,
    Ticket,
    TicketMessage,
    next_number,
)

# "It stops my work" tickets first.
URGENT_FIRST = Case(
    When(priority=Priority.HIGH, then=Value(0)), default=Value(1), output_field=IntegerField()
)


class TicketThrottle(UserRateThrottle):
    """New tickets and replies: plenty for a person, too few for a script."""

    scope = "support"
    rate = "30/hour"


def is_support_staff(member, ticket_tenant_id: str | None = None) -> bool:
    """Superadmins anywhere; tenant admins for their own tenant's tickets."""
    if member.is_superadmin:
        return True
    if member.role != Role.TENANT_ADMIN:
        return False
    return ticket_tenant_id is None or ticket_tenant_id == member.tenant_id


def ticket_json(ticket: Ticket, *, staff_view: bool, message_count: int | None = None) -> dict:
    out = {
        "id": str(ticket.id),
        "number": ticket.number,
        "subject": ticket.subject,
        "category": ticket.category,
        "categoryLabel": Category(ticket.category).label,
        "priority": ticket.priority,
        "status": ticket.status,
        "statusLabel": Status(ticket.status).label,
        "createdAt": ticket.created_at.isoformat(),
        "lastActivityAt": ticket.last_activity_at.isoformat(),
        "resolvedAt": ticket.resolved_at.isoformat() if ticket.resolved_at else None,
        "unread": ticket.unread if not staff_view else False,
    }
    if message_count is not None:
        out["messageCount"] = message_count
    if staff_view:
        member = ticket.requester
        out["tenantId"] = ticket.tenant_id
        out["requester"] = {
            "id": str(member.pk),
            "name": member.label,
            "email": member.email,
            "username": member.username,
        }
        out["device"] = ticket.device
    if ticket.category == Category.PROBLEM:
        # The learner sees what they reported; staff also get the lines and the link
        # straight back to the spot.
        out["report"] = {
            "reason": ticket.reason,
            "reasonLabel": problems.reason_label(ticket.reason),
            "where": problems.where_bits(ticket.context),
        }
        if staff_view:
            out["report"]["context"] = ticket.context
            out["report"]["details"] = problems.details(ticket.context)
            out["report"]["spotUrl"] = problems.spot_url(ticket.context, ticket.requester)
    return out


def message_json(message: TicketMessage) -> dict:
    return {
        "id": str(message.id),
        "authorName": message.author_name,
        "staff": message.staff,
        "body": message.body,
        "statusChange": message.status_change or None,
        "statusChangeLabel": Status(message.status_change).label if message.status_change else None,
        "createdAt": message.created_at.isoformat(),
    }


def get_ticket(request, number: str) -> tuple[Ticket, bool]:
    """The ticket and whether the caller sees it as staff. 404 for anyone else."""
    member = request.user
    with rls.bypass():
        ticket = Ticket.objects.select_related("requester").filter(number=number).first()
    if ticket is None:
        raise Http404
    # The platform desk (superadmin) answers every tenant's tickets, whichever tenant
    # its console is scoped to.
    if (
        request.tenant is not None
        and ticket.tenant_id != request.tenant.pk
        and not member.is_superadmin
    ):
        raise Http404
    if ticket.requester_id == member.pk:
        return ticket, False
    if is_support_staff(member, ticket.tenant_id):
        return ticket, True
    raise Http404


class CreateSerializer(serializers.Serializer):
    subject = serializers.CharField(max_length=200)
    body = serializers.CharField(max_length=5000)
    category = serializers.ChoiceField(choices=Category.choices, default=Category.OTHER)
    priority = serializers.ChoiceField(choices=Priority.choices, default=Priority.NORMAL)

    def validate_subject(self, value):
        value = " ".join(value.split())
        if not value:
            raise serializers.ValidationError("Tell us what it's about.")
        return value

    def validate_body(self, value):
        if not value.strip():
            raise serializers.ValidationError("Tell us what happened.")
        return value.strip()


class ReplySerializer(serializers.Serializer):
    body = serializers.CharField(max_length=5000, required=False, allow_blank=True, default="")
    # Staff: any status. Requester: only `closed` (done) or `open` (reopen).
    status = serializers.ChoiceField(choices=Status.choices, required=False)


class OptionsView(APIView):
    """Categories, priorities and statuses with their labels (for forms and filters)."""

    permission_classes = [IsActiveMember]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        pairs = lambda e: [{"value": v, "label": label} for v, label in e.choices]  # noqa: E731
        return Response(
            {
                # "Problem on a page" is only filed by the Report a problem button (it
                # carries the page context), so the plain new-ticket form doesn't offer it.
                "categories": [c for c in pairs(Category) if c["value"] != Category.PROBLEM],
                "reasons": pairs(ProblemReason),
                "priorities": pairs(Priority),
                "statuses": pairs(Status),
                "canAnswer": is_support_staff(request.user),
            }
        )


class MyTicketsView(APIView):
    permission_classes = [IsActiveMember]

    def get_throttles(self):
        return [TicketThrottle()] if self.request.method == "POST" else []

    @extend_schema(operation_id="support_tickets_list", responses=OpenApiTypes.OBJECT)
    def get(self, request):
        tickets = (
            Ticket.objects.filter(requester=request.user)
            .select_related("requester")
            .annotate(n=Count("messages"))
        )
        rows = [ticket_json(t, staff_view=False, message_count=t.n) for t in tickets[:200]]
        return Response({"tickets": rows})

    @extend_schema(request=CreateSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        tenant = request.tenant
        if tenant is None or request.user.tenant_id is None:
            raise PermissionDenied("Open tickets from your organization's portal.")
        body = CreateSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        now = timezone.now()
        with transaction.atomic():
            sequence, number = next_number(tenant)
            ticket = Ticket.objects.create(
                tenant=tenant,
                number=number,
                sequence=sequence,
                requester=request.user,
                subject=data["subject"],
                category=data["category"],
                priority=data["priority"],
                device=request.META.get("HTTP_USER_AGENT", "")[:300],
                last_activity_at=now,
                requester_read_at=now,
            )
            TicketMessage.objects.create(
                tenant=tenant,
                ticket=ticket,
                author=request.user,
                author_name=request.user.label,
                body=data["body"],
            )
            audit(
                action="support.ticket.opened",
                actor=request.user,
                tenant=tenant,
                target=ticket,
                number=number,
            )
            notify.staff_about(ticket, "opened", data["body"], request.user.label)
        return Response(ticket_json(ticket, staff_view=False, message_count=1), status=201)


class ProblemSerializer(serializers.Serializer):
    reason = serializers.ChoiceField(choices=ProblemReason.choices)
    # Optional: many learners won't type, and the picture they tapped plus the captured
    # context is usually enough to find the problem.
    note = serializers.CharField(max_length=2000, required=False, allow_blank=True, default="")
    # It stops their work or required training: sorts first in the inbox.
    blocking = serializers.BooleanField(required=False, default=False)
    context = serializers.JSONField(required=False, default=dict)


class ProblemView(APIView):
    """Report a problem from the page the learner is on (see problems.py).

    Files a normal support ticket in the "Problem on a page" category, so it shows in
    the learner's own ticket list and in the support inbox, gets a tenant-prefixed
    number, and emails the support desk at once with the spot and a link to it.
    """

    permission_classes = [IsActiveMember]
    throttle_classes = [TicketThrottle]

    @extend_schema(request=ProblemSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        tenant = request.tenant
        if tenant is None or request.user.tenant_id is None:
            raise PermissionDenied("Report problems from your organization's portal.")
        body = ProblemSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        context = problems.clean_context(data["context"])
        problems.resolve_location(context, tenant.pk, request.user)
        reason = data["reason"]
        note = data["note"].strip()
        now = timezone.now()
        with transaction.atomic():
            sequence, number = next_number(tenant)
            ticket = Ticket.objects.create(
                tenant=tenant,
                number=number,
                sequence=sequence,
                requester=request.user,
                subject=problems.subject_for(reason, context),
                category=Category.PROBLEM,
                priority=Priority.HIGH if data["blocking"] else Priority.NORMAL,
                device=request.META.get("HTTP_USER_AGENT", "")[:300],
                reason=reason,
                context=context,
                last_activity_at=now,
                requester_read_at=now,
            )
            TicketMessage.objects.create(
                tenant=tenant,
                ticket=ticket,
                author=request.user,
                author_name=request.user.label,
                # The thread needs a first message; the reason stands in for a note.
                body=note or problems.reason_label(reason),
            )
            audit(
                action="support.problem.reported",
                actor=request.user,
                tenant=tenant,
                target=ticket,
                number=number,
                reason=reason,
                path=context.get("path", ""),
            )
            notify.problem_reported(ticket, note, request.user.label)
        return Response(ticket_json(ticket, staff_view=False, message_count=1), status=201)


class TicketView(APIView):
    """One ticket with its conversation. Opening it marks staff replies as read."""

    permission_classes = [IsActiveMember]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request, number):
        ticket, staff_view = get_ticket(request, number)
        if not staff_view:
            ticket.requester_read_at = timezone.now()
            with rls.bypass():
                Ticket.objects.filter(pk=ticket.pk).update(
                    requester_read_at=ticket.requester_read_at
                )
        with rls.bypass():
            messages = [message_json(m) for m in ticket.messages.all()]
        return Response(
            {
                "ticket": ticket_json(ticket, staff_view=staff_view),
                "messages": messages,
                "asStaff": staff_view,
            }
        )


class ReplyView(APIView):
    """Add a message and/or change the status.

    A staff reply without a status moves the ticket to "Waiting on you". A learner's
    reply reopens a waiting, resolved or closed ticket. A learner may close their own.
    """

    permission_classes = [IsActiveMember]
    throttle_classes = [TicketThrottle]

    @extend_schema(request=ReplySerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request, number):
        ticket, staff_view = get_ticket(request, number)
        body = ReplySerializer(data=request.data)
        body.is_valid(raise_exception=True)
        text = body.validated_data["body"].strip()
        wanted = body.validated_data.get("status")
        if not text and not wanted:
            raise ValidationError({"body": ["Write a reply or choose a status."]})

        if staff_view:
            new_status = wanted or (Status.WAITING if text else ticket.status)
        elif wanted == Status.CLOSED:
            new_status = Status.CLOSED
        elif wanted in (None, Status.OPEN):
            # Writing back reopens a ticket that was waiting on them or finished.
            reopen = wanted == Status.OPEN or ticket.status in (Status.WAITING, *DONE)
            new_status = Status.OPEN if reopen else ticket.status
        else:
            raise PermissionDenied("Only support can set that status.")

        now = timezone.now()
        changed = new_status != ticket.status
        with rls.bypass(), transaction.atomic():
            message = None
            if text or changed:
                message = TicketMessage.objects.create(
                    tenant_id=ticket.tenant_id,
                    ticket=ticket,
                    author=request.user,
                    author_name=_staff_name(request.user) if staff_view else request.user.label,
                    staff=staff_view,
                    body=text,
                    status_change=new_status if changed else "",
                )
            if changed:
                audit(
                    action="support.ticket.status",
                    actor=request.user,
                    tenant=ticket.tenant,
                    target=ticket,
                    number=ticket.number,
                    old=ticket.status,
                    new=new_status,
                )
            ticket.status = new_status
            ticket.last_activity_at = now
            if new_status in DONE:
                ticket.resolved_at = ticket.resolved_at or now
            else:
                ticket.resolved_at = None
            if staff_view and text:
                ticket.last_staff_reply_at = now
            if not staff_view:
                ticket.requester_read_at = now
            ticket.save()
            if staff_view and (text or new_status == Status.RESOLVED):
                notify.requester_about(ticket, "replied" if text else "resolved", text)
            elif not staff_view and text:
                notify.staff_about(ticket, "replied", text, request.user.label)
        return Response(
            {
                "ticket": ticket_json(ticket, staff_view=staff_view),
                "message": message_json(message) if message else None,
            }
        )


def _staff_name(member) -> str:
    """Staff sign replies with their name and who they answer for."""
    team = "Soteria Forge support" if member.is_superadmin else "your training team"
    return f"{member.label} ({team})"


class InboxView(APIView):
    """Tickets to answer. `?status=` a status or `active` (default: not resolved or
    closed) or `all`; `?q=` matches number, subject or requester; superadmins may
    add `?tenant=` to see one tenant's."""

    permission_classes = [IsActiveMember]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        member = request.user
        if not is_support_staff(member):
            raise PermissionDenied("Only support staff can see the inbox.")
        if member.is_superadmin:
            # Every tenant's tickets, or one tenant's with `?tenant=`. The superadmin
            # console always sends a tenant header, so that header does not scope this.
            tenant_id = request.query_params.get("tenant", "").strip() or None
            with rls.bypass():
                return self._inbox(request, tenant_id)
        if request.tenant is None:
            raise PermissionDenied("Select a tenant.")
        return self._inbox(request, request.tenant.pk)

    def _inbox(self, request, tenant_id: str | None) -> Response:
        tickets = Ticket.objects.select_related("requester").annotate(n=Count("messages"))
        counts_qs = Ticket.objects.all()
        if tenant_id is not None:
            tickets = tickets.filter(tenant_id=tenant_id)
            counts_qs = counts_qs.filter(tenant_id=tenant_id)
        status = request.query_params.get("status", "active")
        if status == "active":
            tickets = tickets.exclude(status__in=DONE)
        elif status in Status.values:
            tickets = tickets.filter(status=status)
        elif status != "all":
            raise ValidationError({"status": ["Use a status, `active` or `all`."]})
        q = request.query_params.get("q", "").strip()
        if q:
            tickets = tickets.filter(
                Q(number__icontains=q)
                | Q(subject__icontains=q)
                | Q(requester__email__icontains=q)
                | Q(requester__display_name__icontains=q)
                | Q(requester__username__icontains=q)
            )
        counts = dict(counts_qs.values_list("status").annotate(c=Count("id")))
        rows = [
            ticket_json(t, staff_view=True, message_count=t.n)
            for t in tickets.order_by(URGENT_FIRST, "-last_activity_at")[:300]
        ]
        return Response({"tickets": rows, "counts": {s: counts.get(s, 0) for s in Status.values}})
