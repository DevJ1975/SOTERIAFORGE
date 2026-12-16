"""Every email Forge sends goes through the mail queue, in the reader's language, and
admins can see and redo invite emails (admin People page and superadmin console)."""

from datetime import date

import pytest
from django.core import mail

from apps.accounts.models import Member, OneTimeToken, Role
from apps.mailer import content, i18n, outbox
from apps.mailer.models import EmailSuppression, OutboundEmail
from conftest import client_for, make_member, sign_in

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def mail_host(settings):
    # A mail host that "delivers" (to the test outbox), with no sending limits.
    settings.MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
    settings.EMAIL_PER_HOUR = settings.EMAIL_PER_DAY = settings.EMAIL_URGENT_RESERVE = 0


@pytest.fixture
def people(lakewood):
    return {
        "boss": make_member(lakewood, "boss", Role.TENANT_ADMIN),
        "ana": make_member(lakewood, "ana", display_name="Ana", email_language="es"),
        "root": make_member(None, "root", Role.SUPERADMIN),
    }


def as_(uid):
    return client_for(sign_in(uid))


# --- language ------------------------------------------------------------------------


def test_language_is_the_persons_then_the_tenants_then_english(lakewood):
    ana = make_member(lakewood, "ana", email_language="es")
    ben = make_member(lakewood, "ben")
    assert i18n.lang_for(ana) == "es"
    assert i18n.lang_for(ben) == "en"
    lakewood.branding = {"emailLanguage": "es"}
    lakewood.save()
    ben.refresh_from_db()
    assert i18n.lang_for(ben) == "es"
    assert i18n.lang_for(None, None) == "en"


def test_spanish_email_is_spanish_all_the_way_through(people):
    from apps.accounts.emails import send_link_email

    send_link_email(people["ana"], OneTimeToken.Purpose.RESET, "tok")
    (msg,) = mail.outbox
    assert msg.subject == "Restablezca su contraseña de Soteria Forge"
    html = msg.alternatives[0][0]
    assert '<html lang="es">' in html
    assert "Hola, Ana:" in msg.body and "¿No funciona el botón?" in html
    assert "Enviado por Soteria Forge para Lakewood University." in msg.body


def test_spanish_dates():
    assert i18n.long_date(date(2026, 12, 5), "es") == "5 de diciembre de 2026"
    assert i18n.long_date(date(2026, 12, 5), "en") == "December 5, 2026"


def test_every_builder_has_spanish_wording():
    """A builder that forgets `lang` would come out in English: catch it here."""
    samples = [
        content.invite("A", "Org", "https://x", lang="es"),
        content.password_reset("A", "https://x", lang="es"),
        content.sign_in_code("123456", 10, lang="es"),
        content.use_password(lang="es"),
        content.passkey_changed("A", "iPhone", True, "https://x", lang="es"),
        content.pin_paused("A", 20, 15, lang="es"),
        content.training_digest("A", 1, ["x"], "https://x", lang="es"),
        content.seat_invite("A", "Co", "P", "O", "https://x", lang="es"),
        content.purchase_ready("A", "P", "https://x", lang="es"),
        content.certificate("A", "C", "1 de enero de 2027", "https://x", lang="es"),
        content.certificate_expiring("A", "C", "x", 30, "https://x", lang="es"),
        content.certificate_expiry_digest("A", ["x"], "https://x", lang="es"),
        content.support_update("A", "1-1", "S", "L", "B", "https://x", staff=True, lang="es"),
        content.idea_update("A", 1, "T", "L", "D", "https://x", lang="es"),
        content.safety_idea(1, "T", "W", "", "B", "https://x", lang="es"),
        content.test_message("", lang="es"),
    ]
    for c in samples:
        assert c.lang == "es"
        english = {"You", "Your", "Open", "Sign in", "Read", "See"}
        assert not any(c.heading.startswith(w) for w in english), c.heading
        assert c.action is None or not c.action.label.startswith(("Open ", "Sign in")), c


# --- support tickets and ideas go through the queue --------------------------------


def test_support_and_idea_notices_are_queued_rows(
    people, settings, django_capture_on_commit_callbacks
):
    settings.SUPPORT_NOTIFY_EMAILS = ["desk@example.com"]
    ana = as_("ana")
    with django_capture_on_commit_callbacks(execute=True):
        res = ana.post(
            "/api/support/tickets",
            {"subject": "Can't open lesson", "body": "It spins.", "category": "lesson"},
            format="json",
        )
    assert res.status_code == 201, res.content
    row = OutboundEmail.objects.get(kind="support_staff")
    assert row.to_email == "desk@example.com" and row.status == "sent"
    assert mail.outbox[0].to == ["desk@example.com"]


# --- passkey notices -----------------------------------------------------------------


def test_owner_hears_when_a_passkey_is_added_or_removed(people, django_capture_on_commit_callbacks):
    from apps.accounts.passkeys import _tell_owner

    with django_capture_on_commit_callbacks(execute=True):
        _tell_owner(people["ana"], "iPhone", added=True)
        _tell_owner(people["ana"], "iPhone", added=False)
    kinds = sorted(OutboundEmail.objects.values_list("kind", flat=True))
    assert kinds == ["passkey_added", "passkey_removed"]
    assert all("huella o rostro" in m.subject for m in mail.outbox)


# --- invites: admin People page ------------------------------------------------------


def test_admin_invite_in_spanish_then_resend(people):
    boss = as_("boss")
    res = boss.post(
        "/api/members/invite",
        {"email": "luis@example.com", "role": "learner", "emailLanguage": "es"},
        format="json",
    )
    assert res.status_code == 201, res.content
    assert res.json()["email"] == "sent"
    assert mail.outbox[0].subject.startswith("Tiene una invitación")
    luis = Member.objects.get(email="luis@example.com")
    assert luis.email_language == "es"

    rows = {r["email"]: r for r in boss.get("/api/members").json()}
    assert rows["luis@example.com"]["inviteEmail"]["status"] == "sent"
    assert rows["ana@example.com"]["inviteEmail"] is None  # not invited

    again = boss.post(f"/api/members/{luis.pk}/invite/resend")
    assert again.status_code == 200, again.content
    assert again.json()["email"] == "sent"
    assert len(mail.outbox) == 2
    assert again.json()["inviteLink"] in mail.outbox[1].body
    # The first link no longer works.
    first = res.json()["inviteLink"].split("token=", 1)[1]
    old = client_for().post(
        "/api/auth/password-reset/confirm",
        {"token": first, "password": "correct horse battery"},
        format="json",
    )
    assert old.status_code == 400


def test_resend_refuses_someone_who_already_accepted(people):
    res = as_("boss").post(f"/api/members/{people['ana'].pk}/invite/resend")
    assert res.status_code == 400


def test_admin_sets_someones_email_language(people):
    res = as_("boss").put(
        f"/api/members/{people['ana'].pk}/email-language", {"emailLanguage": "en"}, format="json"
    )
    assert res.status_code == 200 and res.json()["emailLanguage"] == "en"
    assert (
        as_("ana")
        .put(
            f"/api/members/{people['ana'].pk}/email-language",
            {"emailLanguage": "es"},
            format="json",
        )
        .status_code
        == 403
    )


# --- invites: superadmin console -----------------------------------------------------


def test_console_resend_email_issues_a_new_link_and_emails_it(people, lakewood):
    root = as_("root")
    made = root.post(
        "/api/tenants/lakewood/invites",
        {"email": "kim@example.com", "role": "instructor", "emailLanguage": "es"},
        format="json",
    ).json()
    assert made["email"] == "sent" and "invitación" in mail.outbox[0].subject
    member_id = made["member"]["id"]
    quiet = root.post(f"/api/tenants/lakewood/invites/{member_id}/link", {}, format="json")
    assert quiet.json()["email"] == "skipped" and len(mail.outbox) == 1
    loud = root.post(
        f"/api/tenants/lakewood/invites/{member_id}/link", {"sendEmail": True}, format="json"
    )
    assert loud.json()["email"] == "sent" and len(mail.outbox) == 2
    listing = root.get("/api/tenants/lakewood/invites").json()["invites"]
    assert listing[0]["inviteEmail"]["status"] == "sent"


# --- console email log ---------------------------------------------------------------


def test_email_log_is_superadmin_only_and_hides_bodies(people, settings):
    settings.SUPPORT_NOTIFY_EMAILS = ["desk@example.com"]
    outbox.send("test", "x@example.com", content.test_message(""))
    assert as_("boss").get("/api/platform/email").status_code == 403
    data = as_("root").get("/api/platform/email").json()
    assert data["setup"]["delivers"] is True
    assert data["setup"]["supportNotify"] == ["desk@example.com"]
    assert data["counts"]["sentToday"] == 1
    (row,) = data["emails"]
    assert row["to"] == "x@example.com" and row["status"] == "sent"
    assert "text_body" not in row and "html_body" not in row
    assert as_("root").get("/api/platform/email?status=failed").json()["emails"] == []


def test_console_sends_a_test_email(people):
    res = as_("root").post(
        "/api/platform/email/test", {"to": "me@example.com", "language": "es"}, format="json"
    )
    assert res.status_code == 200 and res.json()["status"] == "sent"
    assert mail.outbox[0].subject == "Correo de prueba de Soteria Forge"


def test_retry_sends_a_queued_email_now(people, monkeypatch):
    def broken(self, fail_silently=False):
        raise OSError("down")

    from django.core.mail import EmailMultiAlternatives

    with monkeypatch.context() as m:
        m.setattr(EmailMultiAlternatives, "send", broken)
        row = outbox.send("test", "y@example.com", content.test_message(""))
    assert row.status == "queued"
    res = as_("root").post(f"/api/platform/email/{row.pk}/retry")
    assert res.status_code == 200 and res.json()["status"] == "sent"
    again = as_("root").post(f"/api/platform/email/{row.pk}/retry")
    assert again.status_code == 400  # sent: nothing left to retry


def test_unsuppress_takes_an_address_off_the_list(people):
    EmailSuppression.objects.create(email="gone@example.com", reason="hard_bounce")
    root = as_("root")
    assert (
        root.post(
            "/api/platform/email/unsuppress", {"email": "Gone@example.com"}, format="json"
        ).status_code
        == 204
    )
    assert not EmailSuppression.objects.exists()
    assert (
        root.post(
            "/api/platform/email/unsuppress", {"email": "gone@example.com"}, format="json"
        ).status_code
        == 400
    )


def test_branding_sets_the_organization_email_language(people, lakewood):
    """Branding's "Email language" is the default for everyone without their own choice."""
    boss = as_("boss")
    res = boss.put("/api/tenants/lakewood/branding", {"emailLanguage": "es"}, format="json")
    assert res.status_code == 200, res.content
    lakewood.refresh_from_db()
    assert lakewood.branding["emailLanguage"] == "es"
    people["boss"].refresh_from_db()
    assert i18n.lang_for(people["boss"]) == "es"
    bad = boss.put("/api/tenants/lakewood/branding", {"emailLanguage": "fr"}, format="json")
    assert bad.status_code == 400
