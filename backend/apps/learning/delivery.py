"""Course completion delivery: everything that happens after a learner finishes a course.

`deliver(enrollment)` runs once the completion is committed (progress.complete_lesson).
Each step is recorded on a `CompletionDelivery` row and is skipped when already done, so
running it twice (a retry, a replayed offline completion) sends nothing twice:

1. Certificate: issued (or found) with its check code, expiry and QR code.
2. Skills matrix: the employee's required training is brought up to date at once
   (workforce.services.sync_member), instead of waiting for the daily job; the
   requirements this course satisfied are noted.
3. Learner: certificate email with the PDF, plus the wallet card PDF when the tenant
   keeps that on (CompletionSettings.attach_wallet_card).
4. Supervisor: told who finished what, with the certificate code and how much of their
   required training is now done.
5. HR: the same, to each HR address, per completion or in a daily digest.
6. Other systems: the xAPI `completed` statement goes to the tenant's LRS (queued by
   progress.py, now carrying the certificate code); and, when set up, a signed JSON
   webhook is POSTed by `send_completion_webhooks` (every 5 minutes, with retries).

LinkedIn is the learner's choice: `linkedin_url()` builds LinkedIn's "Add to profile"
link, shown as a button on their certificates page. Forge never posts for anyone.

Email goes through apps.mailer, so with no mail transport set up everything waits in the
outbox and is sent once it is.
"""

import hashlib
import hmac
import json
import logging
from datetime import timedelta
from urllib.parse import urlencode

import httpx
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.tenants import rls

from . import certificates
from .models import CompletionDelivery, CompletionSettings, Enrollment, IssuedCertificate

log = logging.getLogger(__name__)

WEBHOOK_MAX_ATTEMPTS = 8
WEBHOOK_TIMEOUT = httpx.Timeout(10.0, connect=5.0)
# Tests swap in an httpx.MockTransport.
WEBHOOK_TRANSPORT: httpx.BaseTransport | None = None
LINKEDIN_ADD_URL = "https://www.linkedin.com/profile/add"


def settings_for(tenant_id) -> CompletionSettings:
    found = CompletionSettings.objects.filter(tenant_id=tenant_id).first()
    return found or CompletionSettings(tenant_id=tenant_id)


def _long(day) -> str:
    return day.strftime("%B %-d, %Y")


# --- LinkedIn ---------------------------------------------------------------------


def linkedin_url(cert: IssuedCertificate, setup: CompletionSettings, issuer: str) -> str:
    """LinkedIn's "Add licence or certification" form, filled in. The learner opens it,
    checks it, and saves it on their own profile."""
    completed = timezone.localtime(cert.completed_at).date()
    params = {
        "startTask": "CERTIFICATION_NAME",
        "name": cert.course_title,
        "issueYear": completed.year,
        "issueMonth": completed.month,
        "certUrl": certificates.verify_url(cert.code),
        "certId": certificates.display_code(cert.code),
    }
    if setup.linkedin_organization_id:
        params["organizationId"] = setup.linkedin_organization_id
    else:
        params["organizationName"] = issuer
    if cert.expires_on:
        params["expirationYear"] = cert.expires_on.year
        params["expirationMonth"] = cert.expires_on.month
    return f"{LINKEDIN_ADD_URL}?{urlencode(params)}"


def badge_url(cert: IssuedCertificate) -> str:
    base = settings.PUBLIC_URL.rstrip("/")
    return f"{base}/api/public/certificates/{cert.code}/badge.svg"


# --- The steps --------------------------------------------------------------------


def deliver(enrollment: Enrollment) -> CompletionDelivery | None:
    """Run every completion step for the enrollment's finished pass (idempotent)."""
    with rls.bypass():  # runs after commit, sometimes outside a tenant's request
        enrollment = (
            Enrollment.objects.select_related("member", "course", "tenant")
            .filter(pk=enrollment.pk)
            .first()
        )
        if enrollment is None or enrollment.completed_at is None:
            return None
        cert = certificates.issue(enrollment)
        setup = settings_for(enrollment.tenant_id)
        delivery, _ = CompletionDelivery.objects.get_or_create(
            certificate=cert,
            defaults={
                "tenant_id": enrollment.tenant_id,
                "webhook_status": (
                    CompletionDelivery.Webhook.PENDING
                    if setup.webhook_url
                    else CompletionDelivery.Webhook.OFF
                ),
                "webhook_next_at": timezone.now() if setup.webhook_url else None,
            },
        )
        for step in (_matrix, _learner, _supervisor, _hr):
            try:
                with transaction.atomic():
                    step(enrollment, cert, delivery, setup)
            except Exception:
                log.exception("Completion step %s failed for %s", step.__name__, cert.pk)
    return delivery


def _mark(delivery: CompletionDelivery, **fields) -> None:
    for name, value in fields.items():
        setattr(delivery, name, value)
    delivery.save(update_fields=list(fields))


def _matrix(enrollment, cert, delivery, setup) -> None:
    if delivery.matrix_updated_at:
        return
    from apps.workforce import services
    from apps.workforce.models import TrainingAssignment

    services.sync_member(enrollment.member)
    satisfied = list(
        TrainingAssignment.objects.filter(enrollment=enrollment)
        .exclude(status=TrainingAssignment.Status.NOT_REQUIRED)
        .values_list("pk", flat=True)
    )
    _mark(
        delivery,
        matrix_updated_at=timezone.now(),
        matrix_assignments=[str(pk) for pk in satisfied],
    )


def matrix_line(member) -> str:
    """ "Required training: 6 of 7 done." for the employee, or "" when the training
    matrix doesn't track them."""
    from apps.workforce import rules
    from apps.workforce.models import TrainingAssignment

    trainings = list(
        TrainingAssignment.objects.filter(member=member)
        .exclude(status=TrainingAssignment.Status.NOT_REQUIRED)
        .select_related("enrollment")
    )
    if not trainings:
        return ""
    states = rules.states(trainings, timezone.localdate())
    done = sum(1 for state in states if state in (rules.State.COMPLETED, rules.State.EXPIRING))
    overdue = sum(1 for state in states if state in (rules.State.OVERDUE, rules.State.EXPIRED))
    line = f"Required training: {done} of {len(trainings)} done."
    if overdue:
        line += f" {overdue} overdue or expired."
    elif done == len(trainings):
        line = f"All {done} required courses are done."
    return line


def _learner(enrollment, cert, delivery, setup) -> None:
    if delivery.learner_emailed_at:
        return
    member = enrollment.member
    if not (settings.EMAIL_CERTIFICATES and member.email):
        return
    from apps.accounts.emails import _base_url
    from apps.mailer import content, outbox

    message = content.certificate(
        member.label,
        cert.course_title,
        _long(timezone.localtime(cert.completed_at).date()),
        _base_url(member) + "/history",
        expires_on=_long(cert.expires_on) if cert.expires_on else "",
        code=certificates.display_code(cert.code),
        verify_link=certificates.verify_url(),
        with_card=setup.attach_wallet_card,
        linkedin=setup.linkedin_enabled,
    )
    outbox.send(
        "certificate",
        member.email,
        message,
        tenant=enrollment.tenant,
        member=member,
        attachment={"certificate": str(enrollment.pk), "card": setup.attach_wallet_card},
    )
    _mark(delivery, learner_emailed_at=timezone.now())


def _notice(enrollment, cert, *, name: str, role: str, link: str):
    from apps.mailer import content

    return content.completion_notice(
        name,
        cert.recipient,
        cert.course_title,
        _long(timezone.localtime(cert.completed_at).date()),
        code=certificates.display_code(cert.code),
        verify_link=certificates.verify_url(),
        expires_on=_long(cert.expires_on) if cert.expires_on else "",
        matrix_line=matrix_line(enrollment.member),
        link=link,
        role=role,
    )


def _admin_link(member) -> str:
    from apps.accounts.emails import _base_url

    return f"{_base_url(member)}/training-matrix"


def _supervisor(enrollment, cert, delivery, setup) -> None:
    if delivery.supervisor_notified_at or not setup.notify_supervisor:
        return
    from apps.mailer import outbox
    from apps.workforce.models import EmployeeProfile

    profile = (
        EmployeeProfile.objects.select_related("supervisor")
        .filter(member=enrollment.member)
        .first()
    )
    boss = profile.supervisor if profile else None
    if boss is None or not boss.email or boss.pk == enrollment.member_id:
        return
    from apps.accounts.emails import _base_url

    outbox.send(
        "completion_supervisor",
        boss.email,
        _notice(
            enrollment, cert, name=boss.label, role="supervisor", link=f"{_base_url(boss)}/my-team"
        ),
        tenant=enrollment.tenant,
        member=boss,
    )
    _mark(delivery, supervisor_notified_at=timezone.now())


def _hr(enrollment, cert, delivery, setup) -> None:
    if delivery.hr_notified_at:
        return
    addresses = setup.hr_addresses()
    if setup.hr_mode == CompletionSettings.HrMode.DAILY and addresses:
        return  # left for the daily digest (send_completion_digest)
    if setup.hr_mode == CompletionSettings.HrMode.EACH and addresses:
        from apps.mailer import outbox

        message = _notice(enrollment, cert, name="", role="hr", link=_admin_link(enrollment.member))
        for address in addresses:
            outbox.send("completion_hr", address, message, tenant=enrollment.tenant)
    # Off, or nobody to tell: handled, so a list added later doesn't replay old ones.
    _mark(delivery, hr_notified_at=timezone.now())


# --- HR daily digest --------------------------------------------------------------


def send_digests(now=None) -> int:
    """One email per HR address per tenant with completions not yet reported. Returns
    the number of completions reported."""
    from apps.accounts.emails import _base_url
    from apps.mailer import content, outbox
    from apps.tenants.models import Tenant

    now = now or timezone.now()
    reported = 0
    with rls.bypass():
        waiting = (
            CompletionDelivery.objects.filter(hr_notified_at__isnull=True)
            .select_related("certificate", "certificate__enrollment__member")
            .order_by("certificate__completed_at")
        )
        by_tenant: dict = {}
        for delivery in waiting:
            by_tenant.setdefault(delivery.tenant_id, []).append(delivery)
        for tenant_id, rows in by_tenant.items():
            setup = settings_for(tenant_id)
            addresses = setup.hr_addresses()
            if setup.hr_mode != CompletionSettings.HrMode.DAILY or not addresses:
                CompletionDelivery.objects.filter(pk__in=[r.pk for r in rows]).update(
                    hr_notified_at=now
                )
                continue
            tenant = Tenant.objects.get(pk=tenant_id)
            items = []
            for row in rows:
                cert = row.certificate
                line = (
                    f"{cert.recipient}: {cert.course_title} "
                    f"(code {certificates.display_code(cert.code)}"
                )
                line += f", valid until {_long(cert.expires_on)})" if cert.expires_on else ")"
                items.append(line)
            member = rows[0].certificate.enrollment.member
            day = _long(timezone.localtime(now).date() - timedelta(days=1))
            message = content.completion_digest(items, day, f"{_base_url(member)}/training-matrix")
            for address in addresses:
                outbox.send("completion_hr_digest", address, message, tenant=tenant)
            CompletionDelivery.objects.filter(pk__in=[r.pk for r in rows]).update(
                hr_notified_at=now
            )
            reported += len(rows)
    return reported


# --- Webhook ----------------------------------------------------------------------


def webhook_payload(delivery: CompletionDelivery) -> dict:
    cert = delivery.certificate
    enrollment = cert.enrollment
    member = enrollment.member
    return {
        "event": "course.completed",
        "id": str(delivery.pk),
        "occurredAt": cert.completed_at.isoformat(),
        "tenant": {"id": str(enrollment.tenant_id), "name": enrollment.tenant.name},
        "learner": {
            "id": str(member.pk),
            "name": cert.recipient,
            "email": member.email or None,
        },
        "course": {"id": str(enrollment.course_id), "title": cert.course_title},
        "cycle": cert.cycle,
        "certificate": {
            "code": certificates.display_code(cert.code),
            "verifyUrl": certificates.verify_url(cert.code),
            "badgeUrl": badge_url(cert),
            "expiresOn": cert.expires_on.isoformat() if cert.expires_on else None,
        },
        "requiredTraining": delivery.matrix_assignments,
    }


def sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def post_webhook(url: str, secret: str, event: str, delivery_id: str, payload: dict) -> str:
    """POST the JSON to the tenant's address (public https hosts only, no redirects).
    "" when it answered 2xx, else a short error for the row."""
    from apps.standards import lrs

    body = json.dumps(payload, separators=(",", ":"), allow_nan=False).encode()
    try:
        target = lrs.parse_endpoint(url)
        address = lrs.public_address(target.host, target.port)
    except lrs.Refused as error:
        return f"refused: {lrs.describe(error)}"[:200]
    literal = f"[{address}]" if ":" in address else address
    headers = {
        "Host": target.host if target.port == 443 else f"{target.host}:{target.port}",
        "Content-Type": "application/json",
        "User-Agent": "SoteriaForge-Webhook/1",
        "X-Forge-Event": event,
        "X-Forge-Delivery": delivery_id,
    }
    if secret:
        headers["X-Forge-Signature"] = sign(secret, body)
    try:
        with httpx.Client(
            timeout=WEBHOOK_TIMEOUT,
            follow_redirects=False,
            trust_env=False,
            transport=WEBHOOK_TRANSPORT,
        ) as client:
            response = client.post(
                f"https://{literal}:{target.port}{target.path or '/'}",
                headers=headers,
                content=body,
                extensions={"sni_hostname": target.host},
            )
    except httpx.HTTPError as error:
        return f"transport: {type(error).__name__}"
    if 200 <= response.status_code < 300:
        return ""
    return f"HTTP {response.status_code}"


def webhook_secret(setup: CompletionSettings) -> str:
    if not setup.webhook_secret:
        return ""
    from apps.accounts.mfa import decrypt

    try:
        return decrypt(setup.webhook_secret)
    except Exception:
        return ""


def send_webhooks(limit: int = 200, now=None) -> tuple[int, int]:
    """Send pending completion webhooks; (sent, failed this run)."""
    now = now or timezone.now()
    sent = failed = 0
    with rls.bypass():
        due = list(
            CompletionDelivery.objects.filter(
                webhook_status=CompletionDelivery.Webhook.PENDING, webhook_next_at__lte=now
            )
            .select_related(
                "certificate", "certificate__enrollment__member", "certificate__enrollment__tenant"
            )
            .order_by("webhook_next_at")[:limit]
        )
        for delivery in due:
            setup = settings_for(delivery.tenant_id)
            if not setup.webhook_url:
                _mark(delivery, webhook_status=CompletionDelivery.Webhook.OFF, webhook_next_at=None)
                continue
            error = post_webhook(
                setup.webhook_url,
                webhook_secret(setup),
                "course.completed",
                str(delivery.pk),
                webhook_payload(delivery),
            )
            attempts = delivery.webhook_attempts + 1
            if not error:
                _mark(
                    delivery,
                    webhook_status=CompletionDelivery.Webhook.SENT,
                    webhook_attempts=attempts,
                    webhook_next_at=None,
                    webhook_error="",
                )
                sent += 1
            elif attempts >= WEBHOOK_MAX_ATTEMPTS:
                _mark(
                    delivery,
                    webhook_status=CompletionDelivery.Webhook.FAILED,
                    webhook_attempts=attempts,
                    webhook_next_at=None,
                    webhook_error=error[:200],
                )
                failed += 1
            else:
                _mark(
                    delivery,
                    webhook_attempts=attempts,
                    webhook_next_at=now + timedelta(minutes=5 * 2 ** (attempts - 1)),
                    webhook_error=error[:200],
                )
    return sent, failed
