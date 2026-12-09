"""Outgoing email: queue, branding, retries, sending limits, bounces (apps/mailer)."""

import smtplib
from datetime import timedelta
from io import StringIO

import pytest
from django.core import mail
from django.core.cache import cache
from django.core.mail import EmailMultiAlternatives
from django.core.management import call_command
from django.utils import timezone

from apps.accounts.emails import send_link_email, send_sign_in_code_email
from apps.accounts.models import OneTimeToken, Role
from apps.learning.models import Enrollment
from apps.learning.progress import complete_lesson
from apps.mailer import bounces, content, outbox
from apps.mailer.models import EmailSuppression, OutboundEmail
from conftest import make_member
from tests.content import build_course


@pytest.fixture(autouse=True)
def mail_settings(settings):
    settings.DEFAULT_FROM_EMAIL = "Soteria Forge <no-reply@soteriaforge.online>"
    settings.EMAIL_REPLY_TO = "support@soteriaforge.online"
    settings.EMAIL_PER_HOUR = 0
    settings.EMAIL_PER_DAY = 0
    settings.EMAIL_URGENT_RESERVE = 0
    cache.delete(outbox.PAUSE_KEY)


@pytest.fixture
def branded(acme):
    acme.branding = {
        "colors": {"--assurance-color-primary": "#0B5FFF"},
        "logoUrl": "https://cdn.acme.test/logo.png",
    }
    acme.save()
    return acme


def failing_send(error):
    def send(self, fail_silently=False):
        raise error

    return send


def only_row() -> OutboundEmail:
    return OutboundEmail.objects.get()


# --- Sending and branding ----------------------------------------------------------


def test_password_reset_is_branded_queued_and_scrubbed_once_sent(branded):
    member = make_member(branded, "dana", display_name="Dana")
    send_link_email(member, OneTimeToken.Purpose.RESET, "tok123")

    sent = mail.outbox[0]
    assert sent.to == ["dana@example.com"]
    assert sent.from_email == "Acme via Soteria Forge <no-reply@soteriaforge.online>"
    assert sent.reply_to == ["support@soteriaforge.online"]
    assert "reset-password?token=tok123" in sent.body
    assert sent.extra_headers["Auto-Submitted"] == "auto-generated"
    assert sent.extra_headers["Message-ID"].endswith("@soteriaforge.online>")
    html = sent.alternatives[0][0]
    assert "#0B5FFF" in html and "https://cdn.acme.test/logo.png" in html
    assert "Sent by Soteria Forge for Acme" in html

    row = only_row()
    assert row.status == OutboundEmail.Status.SENT and row.urgent
    assert sent.extra_headers["X-Forge-Email-Id"] == str(row.pk)
    assert row.message_id == sent.extra_headers["Message-ID"]
    assert row.text_body == row.html_body == ""  # the link is not kept


def test_tenant_sender_name_wins_and_bad_branding_falls_back(acme):
    acme.branding = {
        "emailFromName": "Acme Safety\r\nBcc: x@evil.test",
        "colors": {"--assurance-color-primary": "red; background:url(x)"},
        "logoUrl": "http://insecure.test/logo.png",
    }
    acme.save()
    member = make_member(acme, "dana")
    send_link_email(member, OneTimeToken.Purpose.INVITE, "tok")

    sent = mail.outbox[0]
    assert sent.from_email == '"Acme SafetyBcc: x@evil.test" <no-reply@soteriaforge.online>'
    assert "\n" not in sent.from_email
    html = sent.alternatives[0][0]
    assert "#DC481B" in html and "insecure.test" not in html
    assert sent.subject == "You're invited to Acme on Soteria Forge"


def test_platform_email_uses_soteria_forge_branding(db):
    send_sign_in_code_email("pat@example.com", "482913", 10)
    sent = mail.outbox[0]
    assert sent.from_email == "Soteria Forge <no-reply@soteriaforge.online>"
    assert "482913" in sent.body and "482913" in sent.subject
    row = only_row()
    assert row.tenant is None
    assert "482913" not in row.subject  # the subject holds the code: scrubbed too


def test_plain_text_part_reads_on_its_own(acme):
    member = make_member(acme, "dana", display_name="Dana")
    outbox.send(
        "training_digest",
        member.email,
        content.training_digest("Dana", 2, ["Ann: Forklift", "Bo: LOTO"], "https://x.test/m"),
        tenant=acme,
    )
    body = mail.outbox[0].body
    assert body.startswith("Hi Dana,\n\n")
    assert "- Ann: Forklift\n- Bo: LOTO" in body
    assert "Open the training matrix: https://x.test/m" in body
    assert "&amp;" not in body and "&#x27;" not in body


# --- Retries --------------------------------------------------------------------


def test_a_failed_send_stays_queued_and_the_worker_retries_it(acme, monkeypatch):
    member = make_member(acme, "dana")
    monkeypatch.setattr(
        EmailMultiAlternatives, "send", failing_send(ConnectionRefusedError("down"))
    )
    send_link_email(member, OneTimeToken.Purpose.RESET, "tok")  # never raises
    row = only_row()
    assert row.status == OutboundEmail.Status.QUEUED
    assert row.attempts == 1 and row.next_attempt_at > timezone.now()
    assert "down" in row.last_error and "token=tok" in row.text_body

    monkeypatch.undo()
    assert outbox.deliver_due() == (0, 0)  # not due yet
    OutboundEmail.objects.update(next_attempt_at=timezone.now())
    out = StringIO()
    call_command("send_queued_email", stdout=out)
    assert "1 sent" in out.getvalue()
    row.refresh_from_db()
    assert row.status == OutboundEmail.Status.SENT and row.attempts == 2
    assert len(mail.outbox) == 1


def test_gives_up_after_the_last_attempt(acme, monkeypatch, settings):
    settings.EMAIL_MAX_ATTEMPTS = 2
    monkeypatch.setattr(EmailMultiAlternatives, "send", failing_send(TimeoutError()))
    outbox.send("test", "a@example.com", content.test_message(""), tenant=acme)
    OutboundEmail.objects.update(next_attempt_at=timezone.now())
    outbox.deliver_due()
    row = only_row()
    assert row.status == OutboundEmail.Status.FAILED and row.attempts == 2
    assert row.last_error == "mail host timed out" and row.text_body == ""


def test_a_permanent_refusal_is_not_retried(acme, monkeypatch):
    refused = smtplib.SMTPRecipientsRefused({"bad@": (553, b"5.1.3 Invalid address")})
    monkeypatch.setattr(EmailMultiAlternatives, "send", failing_send(refused))
    outbox.send("test", "bad@", content.test_message(""), tenant=acme)
    row = only_row()
    assert row.status == OutboundEmail.Status.FAILED and "Invalid address" in row.last_error


# --- Sending limits ---------------------------------------------------------------


def test_reminders_stop_short_of_the_hourly_limit_and_urgent_mail_still_goes(acme, settings):
    settings.EMAIL_PER_HOUR, settings.EMAIL_URGENT_RESERVE = 3, 1
    message = content.test_message("")
    for n in range(3):
        outbox.send("training_due", f"e{n}@example.com", message, tenant=acme)
    assert len(mail.outbox) == 2
    waiting = OutboundEmail.objects.get(status=OutboundEmail.Status.QUEUED)
    assert waiting.attempts == 0 and "limit" in waiting.last_error

    outbox.send("password_reset", "r@example.com", message, tenant=acme, urgent=True)
    assert len(mail.outbox) == 3  # the reserve is for this
    outbox.send("password_reset", "s@example.com", message, tenant=acme, urgent=True)
    assert len(mail.outbox) == 3  # the hard cap holds for everyone

    # An hour later the backlog drains.
    OutboundEmail.objects.filter(status="sent").update(sent_at=timezone.now() - timedelta(hours=2))
    OutboundEmail.objects.update(next_attempt_at=timezone.now())
    assert outbox.deliver_due() == (2, 0)
    assert [m.to[0] for m in mail.outbox[3:]] == ["s@example.com", "e2@example.com"]


def test_daily_limit(acme, settings):
    settings.EMAIL_PER_DAY = 1
    OutboundEmail.objects.create(
        kind="test",
        to_email="x@example.com",
        from_email="x",
        subject="x",
        status="sent",
        sent_at=timezone.now() - timedelta(hours=20),
        next_attempt_at=timezone.now(),
    )
    outbox.send("test", "a@example.com", content.test_message(""), urgent=True)
    assert mail.outbox == []


def test_a_limit_refusal_pauses_all_sending(acme, monkeypatch):
    refused = smtplib.SMTPDataError(
        550, b"Domain soteriaforge.online has exceeded the max emails per hour (200/200)"
    )
    monkeypatch.setattr(EmailMultiAlternatives, "send", failing_send(refused))
    outbox.send("test", "a@example.com", content.test_message(""), urgent=True)
    row = only_row()
    assert row.status == OutboundEmail.Status.QUEUED and row.attempts == 0
    assert outbox.paused_until() > timezone.now()

    monkeypatch.undo()
    outbox.send("test", "b@example.com", content.test_message(""), urgent=True)
    assert mail.outbox == []  # paused
    cache.delete(outbox.PAUSE_KEY)
    OutboundEmail.objects.update(next_attempt_at=timezone.now())
    assert outbox.deliver_due() == (2, 0)


# --- Do-not-send list and bounces --------------------------------------------------


def test_suppressed_addresses_are_never_emailed(acme):
    EmailSuppression.objects.create(email="Gone@Example.com", reason="hard_bounce")
    member = make_member(acme, "gone")
    send_link_email(member, OneTimeToken.Purpose.RESET, "tok")
    assert mail.outbox == []
    row = only_row()
    assert row.status == OutboundEmail.Status.SUPPRESSED and row.text_body == ""


def dsn(recipient: str, status: str, email_id: str, action: str = "failed") -> bytes:
    return f"""From: Mail Delivery System <MAILER-DAEMON@box.bluehost.com>
To: no-reply@soteriaforge.online
Subject: Mail delivery failed: returning message to sender
MIME-Version: 1.0
Content-Type: multipart/report; report-type=delivery-status; boundary="B"

--B
Content-Type: text/plain

This message was created automatically by mail delivery software.

--B
Content-Type: message/delivery-status

Reporting-MTA: dns; box.bluehost.com

Action: {action}
Final-Recipient: rfc822;{recipient}
Status: {status}
Diagnostic-Code: smtp; 550 5.1.1 User unknown

--B
Content-Type: text/rfc822-headers

From: Acme via Soteria Forge <no-reply@soteriaforge.online>
To: {recipient}
X-Forge-Email-Id: {email_id}

--B--
""".replace("\n", "\r\n").encode()


def test_a_hard_bounce_suppresses_the_address_and_marks_the_email(acme):
    email = outbox.send("test", "Ghost@Example.com", content.test_message(""), tenant=acme)
    found = bounces.parse(dsn("Ghost@Example.com", "5.1.1", str(email.pk)))
    assert [(b.recipient, b.hard, b.email_id) for b in found] == [
        ("ghost@example.com", True, str(email.pk))
    ]
    assert bounces.record(found[0]) is True
    email.refresh_from_db()
    assert email.status == OutboundEmail.Status.BOUNCED and "5.1.1" in email.last_error
    assert outbox.is_suppressed("ghost@example.com")


def test_soft_bounces_and_other_mail_are_not_suppressed(db):
    soft = bounces.parse(dsn("full@example.com", "4.2.2", ""))
    assert soft and not soft[0].hard
    assert bounces.record(soft[0]) is False
    assert bounces.parse(dsn("x@example.com", "4.4.7", "", action="delayed")) == []
    assert bounces.parse(b"From: a@b.c\r\nSubject: hello\r\n\r\nthanks!") == []
    assert not EmailSuppression.objects.exists()


def test_spam_complaints_suppress(db):
    raw = b"""Content-Type: multipart/report; report-type=feedback-report; boundary="F"\r
\r
--F\r
Content-Type: message/feedback-report\r
\r
Feedback-Type: abuse\r
Original-Rcpt-To: <angry@example.com>\r
\r
--F--\r
"""
    (found,) = bounces.parse(raw)
    assert found.complaint and bounces.record(found)
    assert EmailSuppression.objects.get().reason == "complaint"


def test_bounce_processing_is_off_without_a_mailbox(db):
    out = StringIO()
    call_command("process_email_bounces", stdout=out)
    assert "off" in out.getvalue()


# --- Callers ----------------------------------------------------------------------


def test_finishing_a_course_emails_the_certificate(acme, django_capture_on_commit_callbacks):
    author = make_member(acme, "author", role=Role.TENANT_ADMIN)
    learner = make_member(acme, "dana", display_name="Dana")
    built = build_course(acme, author)
    enrollment = Enrollment.objects.create(tenant=acme, course=built.course, member=learner)
    with django_capture_on_commit_callbacks(execute=True):
        for lesson in (built.video, built.checked, built.exam):
            complete_lesson(enrollment, lesson)
    (sent,) = mail.outbox
    assert sent.subject == "Your certificate: AI Cyber Defender"
    name, pdf, mimetype = sent.attachments[0]
    assert mimetype == "application/pdf" and pdf.startswith(b"%PDF")
    assert name.startswith("certificate-ai-cyber-defender")


def test_no_certificate_email_when_switched_off(acme, settings, django_capture_on_commit_callbacks):
    settings.EMAIL_CERTIFICATES = False
    author = make_member(acme, "author", role=Role.TENANT_ADMIN)
    built = build_course(acme, author)
    enrollment = Enrollment.objects.create(
        tenant=acme, course=built.course, member=make_member(acme, "dana")
    )
    with django_capture_on_commit_callbacks(execute=True):
        for lesson in (built.video, built.checked, built.exam):
            complete_lesson(enrollment, lesson)
    assert mail.outbox == []


def test_purge_keeps_queued_mail_and_deletes_old_log_rows(acme, settings):
    old = timezone.now() - timedelta(days=settings.EMAIL_LOG_RETENTION_DAYS + 1)
    for status in ("sent", "queued"):
        row = OutboundEmail.objects.create(
            kind="test",
            to_email="x@example.com",
            from_email="x",
            subject="x",
            status=status,
            next_attempt_at=old,
        )
        OutboundEmail.objects.filter(pk=row.pk).update(created_at=old)
    call_command("purge_expired", stdout=StringIO())
    assert list(OutboundEmail.objects.values_list("status", flat=True)) == ["queued"]


def test_send_test_email_command(acme):
    out = StringIO()
    call_command("send_test_email", "jay@example.com", "--tenant", "acme", stdout=out)
    assert "Sent." in out.getvalue()
    assert mail.outbox[0].subject == "Soteria Forge test email"
    assert "for Acme" in mail.outbox[0].body
