"""Load employees from an HR system's CSV export (ADP, Paycom, UKG, BambooHR, Excel...).

One row per employee. Headers are matched loosely ("Employee ID", "employee_number",
"EmpID" all work); see `COLUMNS`. Only `email` or `employee_id` / `username` is
required. Empty cells leave a field alone, so a file with just ids and positions only
updates positions.

`run(..., dry_run=True)` does every change inside a transaction and rolls it back, so
the preview shows exactly what the real import will do, row by row.
"""

import csv
import io
import logging
import re
from dataclasses import dataclass, field
from datetime import date, datetime

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts import services as member_services
from apps.accounts.models import Member, Role
from apps.audit.models import record
from apps.tenants.models import Tenant

from . import directory
from .directory import Person
from .models import DirectoryProfile

log = logging.getLogger(__name__)

MAX_ROWS = 5000
MAX_BYTES = 2 * 1024 * 1024

COLUMNS: dict[str, tuple[str, ...]] = {
    "email": ("email", "emailaddress", "workemail", "mail", "businessemail"),
    "employee_number": (
        "employeeid", "employeenumber", "employeeno", "empid", "empno", "badge", "badgenumber",
        "personnelnumber", "workerid", "fileno", "filenumber",
    ),
    "username": ("username", "login", "userid"),
    "display_name": ("name", "fullname", "displayname", "employeename"),
    "given_name": ("firstname", "givenname", "first", "legalfirstname", "preferredname"),
    "family_name": ("lastname", "familyname", "surname", "last"),
    "department": ("department", "dept", "homedepartment", "costcenter"),
    "title": ("title", "jobtitle"),
    "positions": ("position", "positions", "job", "jobcode", "role_position"),
    "supervisor": (
        "supervisor", "supervisoremail", "manager", "manageremail", "supervisorid",
        "managerid", "reportsto", "supervisoremployeeid", "manageremployeeid",
    ),
    "hire_date": ("hiredate", "startdate", "dateofhire", "originalhiredate"),
    "role": ("forgerole", "accessrole", "systemrole"),
    "status": ("status", "active", "employmentstatus", "employeestatus"),
}  # fmt: skip
_LOOKUP = {alias: key for key, aliases in COLUMNS.items() for alias in aliases}
INACTIVE = {"inactive", "terminated", "term", "deactivated", "no", "false", "0", "left", "leave"}
ACTIVE = {"active", "yes", "true", "1", "hired", "rehired"}
ROLE_WORDS = {
    "learner": Role.LEARNER,
    "employee": Role.LEARNER,
    "instructor": Role.INSTRUCTOR,
    "trainer": Role.INSTRUCTOR,
    "admin": Role.TENANT_ADMIN,
    "tenant_admin": Role.TENANT_ADMIN,
    "administrator": Role.TENANT_ADMIN,
}
TEMPLATE = (
    "employee_id,email,first_name,last_name,position,supervisor,hire_date,department,status\n"
    "10042,jordan.reyes@example.com,Jordan,Reyes,Forklift Operator,10007,2026-01-12,"
    "Warehouse,active\n"
    "10043,,Sam,Patel,Forklift Operator;Picker,10007,2026-02-01,Warehouse,active\n"
)


@dataclass
class RowResult:
    row: int
    action: str  # created | updated | unchanged | deactivated | error
    name: str = ""
    email: str = ""
    username: str = ""
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    pin: str = ""


@dataclass
class ImportResult:
    dry_run: bool
    rows: list[RowResult] = field(default_factory=list)
    unknown_columns: list[str] = field(default_factory=list)

    def count(self, action: str) -> int:
        return sum(1 for r in self.rows if r.action == action)


def _key(header: str) -> str:
    return re.sub(r"[^a-z0-9_]", "", header.strip().lower()).replace("_", "")


def _date(value: str) -> date | None:
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%d-%b-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise ValidationError(f"Can't read the date '{value}'. Use YYYY-MM-DD.")


def read_csv(text: str) -> tuple[list[dict], list[str]]:
    """Rows keyed by our column names, and the headers we didn't recognise."""
    if len(text.encode()) > MAX_BYTES:
        raise ValidationError("The file is larger than 2 MB. Split it into smaller files.")
    text = text.lstrip("﻿")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(text), dialect)
    try:
        headers = next(reader)
    except StopIteration as exc:
        raise ValidationError("The file is empty.") from exc
    mapping: dict[int, str] = {}
    unknown: list[str] = []
    for i, header in enumerate(headers):
        key = _LOOKUP.get(_key(header))
        if key and key not in mapping.values():
            mapping[i] = key
        elif header.strip():
            unknown.append(header.strip())
    if not {"email", "employee_number", "username"} & set(mapping.values()):
        raise ValidationError(
            "The file needs an email, employee ID or username column. "
            "Download the template to see the headers we read."
        )
    rows = []
    for cells in reader:
        if not any(c.strip() for c in cells):
            continue
        rows.append({key: cells[i].strip() for i, key in mapping.items() if i < len(cells)})
        if len(rows) > MAX_ROWS:
            raise ValidationError(f"Import up to {MAX_ROWS} people at a time.")
    return rows, unknown


def _person(row: dict, positions_by_name: dict, has_matrix: bool, today: date):
    warnings: list[str] = []
    person = Person(
        email=row.get("email", ""),
        username=row.get("username", ""),
        display_name=row.get("display_name", ""),
        given_name=row.get("given_name", ""),
        family_name=row.get("family_name", ""),
        employee_number=row.get("employee_number", ""),
        department=row.get("department", ""),
        title=row.get("title", ""),
    )
    if person.email and "@" not in person.email:
        raise ValidationError(f"'{person.email}' isn't an email address.")
    if row.get("role"):
        role = ROLE_WORDS.get(row["role"].strip().lower())
        if role is None:
            raise ValidationError(
                f"Unknown role '{row['role']}'. Use learner, instructor or admin."
            )
        person.role = role
    status = row.get("status", "").strip().lower()
    if status in INACTIVE:
        person.active = False
    elif status in ACTIVE:
        person.active = True
    elif status:
        warnings.append(f"Status '{row['status']}' not understood; left as is.")
    if row.get("hire_date"):
        person.hire_date = _date(row["hire_date"])
    if row.get("positions"):
        if not has_matrix:
            warnings.append("Positions skipped: the training matrix isn't switched on.")
        else:
            wanted = {}
            for name in re.split(r"[;|]", row["positions"]):
                name = name.strip()
                if not name:
                    continue
                position = positions_by_name.get(name.lower())
                if position is None:
                    warnings.append(f"No position called '{name}'; add it in Training matrix.")
                    continue
                wanted[position.pk] = person.hire_date or today
            if wanted:
                person.positions = wanted
    return person, warnings


def _supervisor(tenant: Tenant, value: str) -> Member | None:
    value = value.strip()
    if "@" in value:
        return Member.objects.filter(tenant=tenant, email__iexact=value).first()
    profile = (
        DirectoryProfile.objects.select_related("member")
        .filter(tenant=tenant, employee_number__iexact=value)
        .first()
    )
    if profile is not None:
        return profile.member
    return Member.objects.filter(tenant=tenant, username=value.lower()).first()


class _Rollback(Exception):
    pass


def run(
    tenant: Tenant,
    text: str,
    *,
    actor: Member,
    dry_run: bool = True,
    send_invites: bool = False,
    deactivate_missing: bool = False,
) -> ImportResult:
    rows, unknown = read_csv(text)
    result = ImportResult(dry_run=dry_run, unknown_columns=unknown)
    today = timezone.localdate()
    has_matrix = tenant.has_module("training_matrix")
    positions_by_name = {}
    if has_matrix:
        from apps.workforce.models import Position

        for p in Position.objects.filter(tenant=tenant, active=True):
            positions_by_name[p.name.lower()] = p
            if p.code:
                positions_by_name.setdefault(p.code.lower(), p)
    invites: list[tuple[Member, str]] = []
    try:
        with transaction.atomic():
            seen: set = set()
            pending_supervisors: list[tuple[RowResult, Member, str]] = []
            for number, row in enumerate(rows, start=2):  # row 1 is the header
                outcome_row = RowResult(row=number, action="error", email=row.get("email", ""))
                result.rows.append(outcome_row)
                try:
                    with transaction.atomic():
                        person, warnings = _person(row, positions_by_name, has_matrix, today)
                        outcome_row.warnings.extend(warnings)
                        outcome = directory.apply(
                            tenant,
                            person,
                            actor=actor,
                            source=DirectoryProfile.Source.CSV,
                            send_invite=send_invites and not dry_run,
                            today=today,
                        )
                except ValidationError as exc:
                    outcome_row.errors.extend(_messages(exc))
                    continue
                member = outcome.member
                if member.pk in seen:
                    outcome_row.warnings.append("This person is in the file twice.")
                seen.add(member.pk)
                outcome_row.name = member.label
                outcome_row.email = member.email
                outcome_row.username = member.username
                outcome_row.pin = outcome.pin
                if outcome.created:
                    outcome_row.action = "created"
                elif "status" in outcome.changed and member.status == Member.Status.DEACTIVATED:
                    outcome_row.action = "deactivated"
                elif outcome.changed:
                    outcome_row.action = "updated"
                else:
                    outcome_row.action = "unchanged"
                if outcome.invite_token:
                    invites.append((member, outcome.invite_token))
                if row.get("supervisor"):
                    pending_supervisors.append((outcome_row, member, row["supervisor"]))
            # Second pass: supervisors may be people further down the same file.
            for outcome_row, member, value in pending_supervisors:
                supervisor = _supervisor(tenant, value)
                if supervisor is None:
                    outcome_row.warnings.append(f"Supervisor '{value}' not found.")
                    continue
                try:
                    with transaction.atomic():
                        update = directory.apply(
                            tenant,
                            Person(supervisor=supervisor),
                            actor=actor,
                            source=DirectoryProfile.Source.CSV,
                            today=today,
                            member=member,
                        )
                except ValidationError as exc:
                    outcome_row.warnings.extend(_messages(exc))
                    continue
                if "supervisor" in update.changed and outcome_row.action == "unchanged":
                    outcome_row.action = "updated"
            if deactivate_missing:
                _deactivate_missing(tenant, seen, actor, result)
            record(
                action="directory.csv.imported" if not dry_run else "directory.csv.previewed",
                actor=actor,
                tenant=tenant,
                target=tenant,
                created=result.count("created"),
                updated=result.count("updated"),
                deactivated=result.count("deactivated"),
                errors=result.count("error"),
            )
            if dry_run:
                raise _Rollback
    except _Rollback:
        pass
    if dry_run:
        for r in result.rows:
            r.pin = ""  # nothing was saved, so these PINs mean nothing
    for member, raw in invites:
        member_services.send_invite(member, raw)
    return result


def _deactivate_missing(tenant: Tenant, seen: set, actor: Member, result: ImportResult) -> None:
    """People an earlier CSV import added who aren't in this file any more."""
    gone = (
        Member.objects.filter(
            tenant=tenant,
            directory__source=DirectoryProfile.Source.CSV,
            role__in=[Role.LEARNER, Role.INSTRUCTOR],
        )
        .exclude(status=Member.Status.DEACTIVATED)
        .exclude(pk__in=seen)
        .exclude(pk=actor.pk)
    )
    for member in gone:
        directory.apply(
            tenant,
            Person(active=False),
            actor=actor,
            source=DirectoryProfile.Source.CSV,
            member=member,
        )
        result.rows.append(
            RowResult(
                row=0,
                action="deactivated",
                name=member.label,
                email=member.email,
                username=member.username,
                warnings=["Not in this file, so switched off. Their training record stays."],
            )
        )


def _messages(exc: ValidationError) -> list[str]:
    detail = exc.detail
    if isinstance(detail, dict):
        return [
            str(m) for msgs in detail.values() for m in (msgs if isinstance(msgs, list) else [msgs])
        ]
    if isinstance(detail, list):
        return [str(m) for m in detail]
    return [str(detail)]
