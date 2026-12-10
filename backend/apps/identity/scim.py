"""SCIM 2.0 (RFC 7643/7644) so Microsoft Entra ID, Okta and other HR-driven directories
can add, update and switch off employees automatically.

Base URL: <PUBLIC_URL>/api/scim/v2 , authorized with a tenant's SCIM bearer token
(made on the admin "Sign-in & HR import" page; shown once, stored as a hash).

Mapping:
- userName: the work email (Entra's UPN), or a username / employee number for people
  without email (they sign in with a PIN on shared devices; a PIN is generated).
- active=false or DELETE: the member is switched off and signed out. Training records
  stay. DELETE also hides them from SCIM (they're gone as far as the directory knows).
- enterprise extension: employeeNumber, department, manager (supervisor).
- title: if a training-matrix position has that exact name, the person is given it
  (other positions stay), which queues the position's required courses.
Groups aren't provisioned (roles stay with the tenant admin).
"""

import hashlib
import re
import secrets
from datetime import date

from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import authentication, exceptions, status
from rest_framework.parsers import JSONParser
from rest_framework.permissions import BasePermission
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Member, Role
from apps.audit.models import record
from apps.tenants import rls
from apps.tenants.models import Tenant

from . import directory
from .directory import UNSET, Person
from .models import DirectoryProfile, DirectorySettings, ScimToken

USER = "urn:ietf:params:scim:schemas:core:2.0:User"
ENTERPRISE = "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"
LIST = "urn:ietf:params:scim:api:messages:2.0:ListResponse"
ERROR = "urn:ietf:params:scim:api:messages:2.0:Error"
PATCH_OP = "urn:ietf:params:scim:api:messages:2.0:PatchOp"
MAX_PAGE = 200
TOKEN_PREFIX = "sfscim_"  # noqa: S105 (a label, not a secret)


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def new_token() -> str:
    return TOKEN_PREFIX + secrets.token_urlsafe(36)


class ScimParser(JSONParser):
    media_type = "application/scim+json"


class ScimRenderer(JSONRenderer):
    media_type = "application/scim+json"
    format = "scim"


class ScimClient:
    """`request.user` for SCIM calls: the directory, not a person."""

    is_authenticated = True
    is_active = True
    is_superadmin = False

    def __init__(self, token: ScimToken):
        self.token = token


class ScimAuthentication(authentication.BaseAuthentication):
    def authenticate(self, request):
        header = authentication.get_authorization_header(request).decode("latin-1")
        scheme, _sep, raw = header.partition(" ")
        if scheme.lower() != "bearer" or not raw.strip().startswith(TOKEN_PREFIX):
            raise exceptions.AuthenticationFailed("A SCIM bearer token is required.")
        with rls.bypass():
            token = (
                ScimToken.objects.select_related("tenant")
                .filter(token_hash=hash_token(raw.strip()), revoked_at__isnull=True)
                .first()
            )
            if token is None or token.tenant.status != Tenant.Status.ACTIVE:
                raise exceptions.AuthenticationFailed("This SCIM token isn't valid.")
            now = timezone.now()
            if token.last_used_at is None or (now - token.last_used_at).total_seconds() > 300:
                ScimToken.objects.filter(pk=token.pk).update(last_used_at=now)
        rls.set_tenant(token.tenant_id)
        request.tenant = token.tenant
        return ScimClient(token), token

    def authenticate_header(self, request):
        return "Bearer"


class IsScimClient(BasePermission):
    def has_permission(self, request, view) -> bool:
        return isinstance(getattr(request, "user", None), ScimClient)


def _error(status_code: int, detail: str, scim_type: str = "") -> Response:
    body = {"schemas": [ERROR], "status": str(status_code), "detail": detail}
    if scim_type:
        body["scimType"] = scim_type
    return Response(body, status=status_code)


class ScimView(APIView):
    authentication_classes = [ScimAuthentication]
    permission_classes = [IsScimClient]
    parser_classes = [ScimParser, JSONParser]
    renderer_classes = [ScimRenderer, JSONRenderer]

    def handle_exception(self, exc):
        if isinstance(exc, exceptions.APIException):
            code = exc.status_code
            detail = exc.detail
            if isinstance(detail, dict | list):
                detail = "; ".join(_flatten(detail))
            response = _error(code, str(detail))
            if code == 401:
                response["WWW-Authenticate"] = "Bearer"
            return response
        return super().handle_exception(exc)


def _flatten(detail) -> list[str]:
    if isinstance(detail, dict):
        return [m for v in detail.values() for m in _flatten(v)]
    if isinstance(detail, list):
        return [m for v in detail for m in _flatten(v)]
    return [str(detail)]


def _visible(tenant):
    return (
        Member.objects.filter(tenant=tenant)
        .exclude(role=Role.SUPERADMIN)
        .exclude(directory__scim_deleted_at__isnull=False)
        .select_related("directory")
    )


def _location(request, member: Member) -> str:
    return request.build_absolute_uri(f"/api/scim/v2/Users/{member.pk}")


def user_json(request, member: Member) -> dict:
    profile = getattr(member, "directory", None)
    from apps.workforce.models import EmployeeProfile

    workforce = EmployeeProfile.objects.filter(member=member).first()
    body = {
        "schemas": [USER, ENTERPRISE],
        "id": str(member.pk),
        "userName": member.email or member.username,
        "displayName": member.display_name,
        "name": {
            "formatted": member.display_name,
            "givenName": profile.given_name if profile else "",
            "familyName": profile.family_name if profile else "",
        },
        "active": member.status != Member.Status.DEACTIVATED,
        "emails": (
            [{"value": member.email, "type": "work", "primary": True}] if member.email else []
        ),
        "title": profile.title if profile else "",
        ENTERPRISE: {
            "employeeNumber": profile.employee_number if profile else "",
            "department": profile.department if profile else "",
        },
        "meta": {
            "resourceType": "User",
            "created": member.created_at.isoformat(),
            "lastModified": member.updated_at.isoformat(),
            "location": _location(request, member),
        },
    }
    if profile and profile.scim_external_id:
        body["externalId"] = profile.scim_external_id
    if workforce and workforce.supervisor_id:
        body[ENTERPRISE]["manager"] = {"value": str(workforce.supervisor_id)}
    return body


# The attribute has no spaces outside its [...] part, so no two parts can match
# the same characters (keeps the match linear on hostile input).
FILTER = re.compile(
    r'^\s*([\w.:]+(?:\[[^\]]*\])?(?:\.\w+)?)\s+eq\s+"((?:[^"\\]|\\.)*)"\s*$', re.IGNORECASE
)
MAX_FILTER = 512


def _filtered(queryset, expression: str):
    expression = expression or ""
    match = FILTER.match(expression) if len(expression) <= MAX_FILTER else None
    if not match:
        raise exceptions.ValidationError("Only 'attribute eq \"value\"' filters are supported.")
    attribute = match.group(1).replace(" ", "").lower()
    value = match.group(2).replace('\\"', '"')
    if attribute == "username":
        return queryset.filter(
            email__iexact=value if "@" in value else "__none__"
        ) | queryset.filter(username=value.lower())
    if attribute == "externalid":
        return queryset.filter(directory__scim_external_id=value)
    if attribute in ("emails.value", 'emails[type eq"work"].value', 'emails[typeeq"work"].value'):
        return queryset.filter(email__iexact=value)
    if attribute.endswith("employeenumber"):
        return queryset.filter(directory__employee_number__iexact=value)
    if attribute == "id":
        try:
            return queryset.filter(pk=value)
        except ValueError:
            return queryset.none()
    raise exceptions.ValidationError(f"Filtering on '{match.group(1)}' isn't supported.")


def _bool(value) -> bool:
    if isinstance(value, str):
        return value.strip().lower() == "true"
    return bool(value)


def _primary_email(emails) -> str:
    if not isinstance(emails, list):
        return ""
    chosen = None
    for item in emails:
        if (
            isinstance(item, dict)
            and item.get("value")
            and (item.get("primary") in (True, "true", "True") or chosen is None)
        ):
            chosen = item
    return str(chosen["value"]).strip().lower() if chosen else ""


def _manager(tenant, value):
    """`manager` may be {"value": id}, an id string, or empty (clears it)."""
    if isinstance(value, dict):
        value = value.get("value")
    if not value:
        return None
    member = Member.objects.filter(tenant=tenant, pk=value).first() if _is_uuid(value) else None
    if member is None:
        member = Member.objects.filter(tenant=tenant, directory__scim_external_id=value).first()
    return member if member is not None else UNSET


def _is_uuid(value) -> bool:
    return bool(re.fullmatch(r"[0-9a-fA-F-]{36}", str(value)))


def _apply_attributes(tenant, person: Person, attrs: dict) -> None:
    """Copy SCIM attributes (lower-cased keys, dotted for sub-attributes) onto `person`."""
    for key, value in attrs.items():
        if key == "username" and value:
            value = str(value).strip().lower()
            if "@" in value:
                person.email = value
            else:
                person.username = value
        elif key == "emails":
            person.email = _primary_email(value) or person.email
        elif key.startswith("emails") and key.endswith("value") and value:
            person.email = str(value).strip().lower()
        elif key == "displayname":
            person.display_name = str(value or "")
        elif key == "name" and isinstance(value, dict):
            lowered = {k.lower(): v for k, v in value.items()}
            person.given_name = str(lowered.get("givenname") or "")
            person.family_name = str(lowered.get("familyname") or "")
            if not person.display_name and lowered.get("formatted"):
                person.display_name = str(lowered["formatted"])
        elif key == "name.givenname":
            person.given_name = str(value or "")
        elif key == "name.familyname":
            person.family_name = str(value or "")
        elif key == "name.formatted" and not person.display_name:
            person.display_name = str(value or "")
        elif key == "active":
            person.active = _bool(value)
        elif key == "externalid":
            person.scim_external_id = str(value or "")
        elif key == "title":
            person.title = str(value or "")
        elif key == ENTERPRISE.lower() and isinstance(value, dict):
            _apply_attributes(
                tenant, person, {f"{ENTERPRISE.lower()}:{k.lower()}": v for k, v in value.items()}
            )
        elif key == f"{ENTERPRISE.lower()}:employeenumber":
            person.employee_number = str(value or "")
        elif key == f"{ENTERPRISE.lower()}:department":
            person.department = str(value or "")
        elif key in (f"{ENTERPRISE.lower()}:manager", f"{ENTERPRISE.lower()}:manager.value"):
            manager = _manager(tenant, value)
            if manager is not UNSET:
                person.supervisor = manager


def _with_title_position(tenant, member: Member | None, person: Person) -> None:
    """Give the person the training-matrix position named like their job title."""
    if not person.title or not tenant.has_module("training_matrix"):
        return
    from apps.workforce.models import Position, PositionAssignment

    position = Position.objects.filter(
        tenant=tenant, active=True, name__iexact=person.title
    ).first()
    if position is None:
        return
    today = timezone.localdate()
    current: dict = {}
    if member is not None:
        current = {
            pa.position_id: pa.starts_on
            for pa in PositionAssignment.objects.filter(member=member).exclude(ends_on__lte=today)
        }
    if position.pk not in current:
        person.positions = {**current, position.pk: today}


def _save(request, person: Person, *, existing: Member | None) -> directory.Outcome:
    tenant = request.tenant
    _with_title_position(tenant, existing, person)
    settings = DirectorySettings.objects.filter(tenant=tenant).first()
    send_invite = bool(settings and settings.scim_send_invites)
    try:
        with transaction.atomic():
            outcome = directory.apply(
                tenant,
                person,
                actor=None,
                source=DirectoryProfile.Source.SCIM,
                send_invite=send_invite,
                today=date.today(),
                member=existing,
            )
            record(
                action="directory.scim.user." + ("created" if outcome.created else "updated"),
                actor=None,
                tenant=tenant,
                target=outcome.member,
                token=str(request.user.token.pk),
            )
    except exceptions.ValidationError as exc:
        message = "; ".join(_flatten(exc.detail))
        if "already" in message:
            raise _Conflict(message) from exc
        raise
    if outcome.invite_token:
        from apps.accounts import services

        services.send_invite(outcome.member, outcome.invite_token)
    return outcome


class _Conflict(exceptions.APIException):
    status_code = 409


class UsersView(ScimView):
    @extend_schema(exclude=True)
    def get(self, request):
        queryset = _visible(request.tenant).order_by("created_at", "pk")
        if request.query_params.get("filter"):
            queryset = _filtered(queryset, request.query_params["filter"])
        total = queryset.count()
        try:
            start = max(int(request.query_params.get("startIndex", 1)), 1)
            count = min(max(int(request.query_params.get("count", 100)), 0), MAX_PAGE)
        except ValueError as exc:
            raise exceptions.ValidationError("startIndex and count are numbers.") from exc
        page = list(queryset[start - 1 : start - 1 + count])
        return Response(
            {
                "schemas": [LIST],
                "totalResults": total,
                "startIndex": start,
                "itemsPerPage": len(page),
                "Resources": [user_json(request, m) for m in page],
            }
        )

    @extend_schema(exclude=True)
    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        person = Person(active=True)
        _apply_attributes(request.tenant, person, {k.lower(): v for k, v in data.items()})
        if not (person.email or person.username or person.employee_number):
            return _error(400, "userName is required.", "invalidValue")
        existing = directory.find_member(request.tenant, person)
        if existing is not None and not (
            getattr(existing, "directory", None) and existing.directory.scim_deleted_at
        ):
            return _error(409, "A user with this userName already exists.", "uniqueness")
        if person.scim_external_id is None:
            person.scim_external_id = ""
        outcome = _save(request, person, existing=existing)
        member = Member.objects.select_related("directory").get(pk=outcome.member.pk)
        response = Response(user_json(request, member), status=status.HTTP_201_CREATED)
        response["Location"] = _location(request, member)
        return response


class UserView(ScimView):
    def _member(self, request, user_id) -> Member:
        member = _visible(request.tenant).filter(pk=user_id).first()
        if member is None:
            raise exceptions.NotFound("User not found.")
        return member

    @extend_schema(exclude=True)
    def get(self, request, user_id):
        return Response(user_json(request, self._member(request, user_id)))

    @extend_schema(exclude=True)
    def put(self, request, user_id):
        member = self._member(request, user_id)
        data = request.data if isinstance(request.data, dict) else {}
        person = Person(email=member.email, username=member.username)
        _apply_attributes(request.tenant, person, {k.lower(): v for k, v in data.items()})
        if "active" not in {k.lower() for k in data}:
            person.active = None
        self._check_same_person(request, member, person)
        _save(request, person, existing=member)
        return Response(user_json(request, self._member(request, user_id)))

    @extend_schema(exclude=True)
    def patch(self, request, user_id):
        member = self._member(request, user_id)
        data = request.data if isinstance(request.data, dict) else {}
        person = Person(email=member.email, username=member.username)
        for op in data.get("Operations") or []:
            if not isinstance(op, dict):
                continue
            kind = str(op.get("op", "")).lower()
            path = str(op.get("path") or "").strip()
            value = op.get("value")
            if kind == "remove":
                if path.lower().endswith("manager"):
                    person.supervisor = None
                continue
            if kind not in ("add", "replace"):
                return _error(400, f"Unsupported operation '{op.get('op')}'.", "invalidSyntax")
            if path:
                key = path.lower()
                if key.startswith(ENTERPRISE.lower() + ":"):
                    key = ENTERPRISE.lower() + ":" + key.split(":")[-1]
                if key.startswith("emails["):
                    key = "emails.value"
                attrs = {key: value}
            elif isinstance(value, dict):
                attrs = {k.lower(): v for k, v in value.items()}
            else:
                return _error(400, "A PatchOp without a path needs an object value.")
            _apply_attributes(request.tenant, person, attrs)
        self._check_same_person(request, member, person)
        _save(request, person, existing=member)
        return Response(user_json(request, self._member(request, user_id)))

    @extend_schema(exclude=True)
    def delete(self, request, user_id):
        member = self._member(request, user_id)
        with transaction.atomic():
            if member.status != Member.Status.DEACTIVATED:
                directory.apply(
                    request.tenant,
                    Person(active=False),
                    actor=None,
                    source=DirectoryProfile.Source.SCIM,
                    member=member,
                )
            DirectoryProfile.objects.filter(member=member).update(scim_deleted_at=timezone.now())
            record(
                action="directory.scim.user.deleted",
                actor=None,
                tenant=request.tenant,
                target=member,
                token=str(request.user.token.pk),
            )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @staticmethod
    def _check_same_person(request, member: Member, person: Person) -> None:
        """A changed userName / employee number mustn't silently point at someone else."""
        other = directory.find_member(request.tenant, person)
        # find_member prefers the employee number; only refuse a real clash.
        if (
            other is not None
            and other.pk != member.pk
            and (
                (person.email and other.email == person.email)
                or (person.username and other.username == person.username)
            )
        ):
            raise _Conflict("Another user already has that userName.")


class GroupsView(ScimView):
    @extend_schema(exclude=True)
    def get(self, request):
        return Response(
            {"schemas": [LIST], "totalResults": 0, "startIndex": 1, "itemsPerPage": 0,
             "Resources": []}
        )  # fmt: skip

    @extend_schema(exclude=True)
    def post(self, request):
        return _error(501, "Groups aren't provisioned; roles are set by the tenant admin.")


class ServiceProviderConfigView(ScimView):
    @extend_schema(exclude=True)
    def get(self, request):
        return Response(
            {
                "schemas": ["urn:ietf:params:scim:schemas:core:2.0:ServiceProviderConfig"],
                "documentationUri": "https://soteriaforge.online/support",
                "patch": {"supported": True},
                "bulk": {"supported": False, "maxOperations": 0, "maxPayloadSize": 0},
                "filter": {"supported": True, "maxResults": MAX_PAGE},
                "changePassword": {"supported": False},
                "sort": {"supported": False},
                "etag": {"supported": False},
                "authenticationSchemes": [
                    {
                        "type": "oauthbearertoken",
                        "name": "Bearer token",
                        "description": "Token from Admin > Sign-in & HR import",
                        "primary": True,
                    }
                ],
            }
        )


class ResourceTypesView(ScimView):
    @extend_schema(exclude=True)
    def get(self, request):
        user = {
            "schemas": ["urn:ietf:params:scim:schemas:core:2.0:ResourceType"],
            "id": "User",
            "name": "User",
            "endpoint": "/Users",
            "schema": USER,
            "schemaExtensions": [{"schema": ENTERPRISE, "required": False}],
        }
        return Response(
            {"schemas": [LIST], "totalResults": 1, "startIndex": 1, "itemsPerPage": 1,
             "Resources": [user]}
        )  # fmt: skip


class SchemasView(ScimView):
    @extend_schema(exclude=True)
    def get(self, request):
        def attr(name, kind="string", **extra):
            return {
                "name": name, "type": kind, "multiValued": False, "required": False,
                "mutability": "readWrite", "returned": "default", **extra,
            }  # fmt: skip

        user = {
            "id": USER,
            "name": "User",
            "attributes": [
                attr("userName", required=True, uniqueness="server"),
                attr("displayName"),
                attr("title"),
                attr("active", "boolean"),
                attr("externalId"),
                {**attr("emails", "complex"), "multiValued": True},
                attr("name", "complex"),
            ],
        }
        enterprise = {
            "id": ENTERPRISE,
            "name": "EnterpriseUser",
            "attributes": [attr("employeeNumber"), attr("department"), attr("manager", "complex")],
        }
        return Response(
            {"schemas": [LIST], "totalResults": 2, "startIndex": 1, "itemsPerPage": 2,
             "Resources": [user, enterprise]}
        )  # fmt: skip
