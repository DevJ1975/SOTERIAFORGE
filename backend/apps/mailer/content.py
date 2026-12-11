"""What each email says. One `Content` per email, laid out by `render.py`.

Wording lives here so every email reads the same way: a heading, a few short
paragraphs, at most one button, and fine print. Keep the plain-text version
readable on its own: many mail apps and screen readers show only that.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Action:
    label: str
    url: str


@dataclass(frozen=True)
class Content:
    subject: str
    heading: str
    paragraphs: tuple[str, ...] = ()
    action: Action | None = None
    # A one-time code shown large (sign-in codes).
    code: str = ""
    # Bulleted list after the paragraphs (the admin digest).
    items: tuple[str, ...] = ()
    fine_print: tuple[str, ...] = ()
    # The grey preview line mail apps show next to the subject.
    preheader: str = ""
    greeting_name: str = ""
    # True when the subject or body holds something that signs a person in.
    secret: bool = False
    extra: dict = field(default_factory=dict)


IGNORE = "If you didn't expect this email, you can ignore it."


def invite(name: str, org: str, link: str) -> Content:
    where = f"{org} on Soteria Forge" if org else "Soteria Forge"
    return Content(
        subject=f"You're invited to {where}",
        heading="You're invited",
        greeting_name=name,
        paragraphs=(f"You've been invited to {where}. Set your password to get started.",),
        action=Action("Set your password", link),
        fine_print=("This link works once and expires soon.", IGNORE),
        preheader="Set your password to get started.",
        secret=True,
    )


def password_reset(name: str, link: str) -> Content:
    return Content(
        subject="Reset your Soteria Forge password",
        heading="Reset your password",
        greeting_name=name,
        paragraphs=("Someone asked to reset the password for your Soteria Forge account.",),
        action=Action("Choose a new password", link),
        fine_print=(
            "This link works once and expires soon.",
            "If you didn't ask for this, you can ignore this email and your password "
            "will stay the same.",
        ),
        preheader="Use the link inside to choose a new password.",
        secret=True,
    )


def sign_in_code(code: str, minutes: int) -> Content:
    return Content(
        subject=f"{code} is your Soteria Forge sign-in code",
        heading="Your sign-in code",
        paragraphs=(
            f"Type this code in the app to sign in. It works once and expires in "
            f"{minutes} minutes.",
        ),
        code=code,
        fine_print=(
            "If you didn't ask for this, you can ignore this email. Nobody can sign in "
            "without the code.",
        ),
        preheader=f"It expires in {minutes} minutes.",
        secret=True,
    )


def use_password() -> Content:
    return Content(
        subject="Sign in to Soteria Forge with your password",
        heading="Sign in with your password",
        paragraphs=(
            "Someone asked for a Soteria Forge sign-in code for this email.",
            "Your account is a staff account, which signs in with your password (and "
            "authenticator app) on the admin site, not with an emailed code.",
        ),
        fine_print=(IGNORE,),
    )


def training_notice(name: str, subject: str, line: str, link: str, *, team: bool) -> Content:
    return Content(
        subject=subject,
        heading=subject.split(": ", 1)[0],
        greeting_name=name,
        paragraphs=(line,),
        action=Action("Open my team" if team else "Open Soteria Forge", link),
        preheader=line[:120],
    )


def training_digest(name: str, count: int, items: list[str], link: str) -> Content:
    return Content(
        subject=f"Overdue training this week ({count})",
        heading="Overdue training this week",
        greeting_name=name,
        paragraphs=(f"{count} employee(s) have overdue required training:",),
        items=tuple(items),
        action=Action("Open the training matrix", link),
        preheader=f"{count} employee(s) have overdue required training.",
    )


def seat_invite(name: str, company: str, program: str, offering: str, link: str) -> Content:
    return Content(
        subject=f"{company} added you to a Soteria Forge class",
        heading="You've been offered a seat",
        greeting_name=name,
        paragraphs=(
            f"{company} wants to give you a seat in {program} ({offering}).",
            "Sign in to Soteria Forge to accept or decline. You won't be added unless you accept.",
        ),
        action=Action("Sign in to answer", link),
    )


def purchase_ready(name: str, product: str, link: str) -> Content:
    return Content(
        subject=f"You're in: {product}",
        heading="You're in",
        greeting_name=name,
        paragraphs=(f"Thanks for your purchase. {product} is ready in Soteria Forge.",),
        action=Action("Sign in", link),
    )


def pin_paused(name: str, failures: int, minutes: int) -> Content:
    return Content(
        subject="Soteria Forge: PIN sign-in paused after many wrong PINs",
        heading="PIN sign-in is paused",
        greeting_name=name,
        paragraphs=(
            f"There were {failures} or more wrong PINs in your organization in the last "
            f"{minutes} minutes, which can mean someone is guessing.",
            "PIN sign-in is paused for new devices until the attempts drop off. Workers "
            "who have signed in on this phone or kiosk before can still sign in, and "
            "email sign-in is not affected.",
            "If this keeps happening, reset the PINs of anyone who may have shared theirs.",
        ),
    )


def certificate(
    name: str,
    course: str,
    completed_on: str,
    link: str,
    *,
    expires_on: str = "",
    code: str = "",
    verify_link: str = "",
    with_card: bool = False,
    linkedin: bool = False,
) -> Content:
    attached = (
        "Your Certificate of Completion and a wallet card are attached as PDFs."
        if with_card
        else "Your Certificate of Completion is attached as a PDF."
    )
    paragraphs = [
        f'Well done. You finished "{course}" on {completed_on}.',
        f"{attached} Keep it for your records or show it to your supervisor.",
        "Your digital badge is on the My certificates page"
        + (
            ", where you can also add the certification to your LinkedIn profile."
            if linkedin
            else "."
        ),
    ]
    if expires_on:
        paragraphs.append(
            f"It is valid until {expires_on}. We'll remind you before then so you can "
            "take the refresher in time."
        )
    fine_print = ()
    if code and verify_link:
        fine_print = (
            f"Anyone can check your certificate is real and current by scanning its QR "
            f"code or entering code {code} at {verify_link}",
        )
    return Content(
        subject=f"Your certificate: {course}",
        heading="Course complete",
        greeting_name=name,
        paragraphs=tuple(paragraphs),
        action=Action("See my certificates", link),
        fine_print=fine_print,
        preheader=f"Your Certificate of Completion for {course} is attached.",
    )


def certificate_expiring(name: str, course: str, expires_on: str, days: int, link: str) -> Content:
    if days <= 0:
        subject = f"Your certificate has expired: {course}"
        line = (
            f'Your certificate for "{course}" expired on {expires_on}. Take the refresher '
            "to be certified again, and check with your supervisor before doing that work."
        )
    else:
        subject = f"Your certificate expires in {days} days: {course}"
        line = (
            f'Your certificate for "{course}" is valid until {expires_on}. Plan your '
            "refresher now so you stay certified."
        )
    return Content(
        subject=subject,
        heading="Certificate expired" if days <= 0 else "Certificate expiring soon",
        greeting_name=name,
        paragraphs=(line,),
        action=Action("Open Soteria Forge", link),
        preheader=line[:120],
    )


def certificate_expiry_digest(name: str, items: list[str], link: str) -> Content:
    count = len(items)
    return Content(
        subject=f"Certifications expiring soon ({count})",
        heading="Certifications expiring soon",
        greeting_name=name,
        paragraphs=(
            f"{count} certification(s) in your organization reached a reminder point today:",
        ),
        items=tuple(items),
        action=Action("See expiring certifications", link),
        fine_print=(
            "Learners with an email address were reminded too. Assign the refresher "
            "course so they can renew in time.",
        ),
        preheader=f"{count} certification(s) expire soon or have expired.",
    )


def test_message(org: str) -> Content:
    return Content(
        subject="Soteria Forge test email",
        heading="Email is working",
        paragraphs=(
            f"This is a test email from Soteria Forge{f' for {org}' if org else ''}.",
            "If you can read it, outgoing email is set up correctly.",
        ),
    )


def completion_notice(
    name: str,
    learner: str,
    course: str,
    completed_on: str,
    *,
    code: str,
    verify_link: str,
    expires_on: str = "",
    matrix_line: str = "",
    link: str = "",
    role: str = "supervisor",
) -> Content:
    """To a supervisor or HR: someone finished a course."""
    paragraphs = [f'{learner} finished "{course}" on {completed_on}.']
    if expires_on:
        paragraphs.append(f"The certificate is valid until {expires_on}.")
    if matrix_line:
        paragraphs.append(matrix_line)
    why = (
        "You get this because you're listed as their supervisor."
        if role == "supervisor"
        else "You get this because your address is on this organization's HR list."
    )
    return Content(
        subject=f"{learner} completed {course}",
        heading="Training completed",
        greeting_name=name,
        paragraphs=tuple(paragraphs),
        action=Action("Open the training matrix", link) if link else None,
        fine_print=(
            f"Check the certificate at {verify_link} with code {code}.",
            why,
        ),
        preheader=f"{learner} completed {course}.",
    )


def completion_digest(items: list[str], day: str, link: str = "") -> Content:
    """To HR, once a day: everyone who finished a course on `day`."""
    count = len(items)
    return Content(
        subject=f"Training completed on {day} ({count})",
        heading="Training completed",
        paragraphs=(f"{count} course completion(s) on {day}:",),
        items=tuple(items),
        action=Action("Open the training matrix", link) if link else None,
        fine_print=(
            "Each certificate can be checked on the verify page with the code shown.",
            "You get this because your address is on this organization's HR list.",
        ),
        preheader=f"{count} course completion(s) on {day}.",
    )
