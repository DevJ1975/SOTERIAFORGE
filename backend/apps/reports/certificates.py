"""Certificates of Completion as PDF: one for a learner, or a batch for an admin.

A certificate is drawn from a completed `Enrollment` and its `IssuedCertificate`
(apps/learning/certificates.py), which holds the check code printed on it and in its QR
code, and the date it stops being current. The layout is done by the Rust module
`forge_report` (rust/forge-report) when it is installed; otherwise by reportlab, with the
same content in a simpler frame.
"""

import io
import json
import logging
import re

from django.conf import settings
from django.utils import timezone

from apps.learning import certificates as issued

from .client_export import DEFAULT_ACCENT, accent, forge_report

log = logging.getLogger(__name__)

HEADING = "Certificate of Completion"
# A batch larger than this is refused; narrow the dates or pick a course.
MAX_BATCH = 2000


def _day(value) -> str:
    return value.strftime("%d %B %Y")


def _completed_on(enrollment) -> str:
    return _day(timezone.localtime(enrollment.completed_at).date())


def _short(value) -> str:
    return value.strftime("%b %-d, %Y")


def course_details(course) -> str:
    """ "14 lessons · 10.5 hours": what the course was, from its published lessons."""
    from django.db.models import Count, Sum

    from apps.learning.models import Lesson

    found = Lesson.objects.filter(module__course=course, alternative_for__isnull=True).aggregate(
        n=Count("id"), minutes=Sum("estimated_minutes")
    )
    parts = []
    if found["n"]:
        parts.append(f"{found['n']} lesson{'s' if found['n'] != 1 else ''}")
    if found["minutes"]:
        hours = round(found["minutes"] / 60, 1)
        parts.append(f"{hours:g} hour{'s' if hours != 1 else ''}")
    return " · ".join(parts)


def entry(enrollment, cert=None, details: str = "") -> dict:
    """One certificate (select_related member, course). `cert` is its IssuedCertificate."""
    note = (getattr(enrollment.course, "certificate_note", "") or "").strip()
    if cert is None:
        return {
            "recipient": enrollment.member.label,
            "course": enrollment.course.title,
            "completedOn": _completed_on(enrollment),
            "certificateId": str(enrollment.pk),
            "details": details,
            "note": note,
        }
    shown = issued.display_code(cert.code)
    completed = timezone.localtime(cert.completed_at).date()
    short_url = issued.verify_url().split("://", 1)[-1]
    item = {
        "recipient": cert.recipient,
        "course": cert.course_title,
        "completedOn": _day(completed),
        "completedShort": _short(completed),
        "certificateId": shown,
        "verify": f"Check this certificate at {short_url} with code {shown}, or scan the QR code.",
        "verifyShort": short_url,
        "qr": issued.verify_url(cert.code),
        "details": details,
        "note": note,
    }
    if cert.expires_on:
        item["expiresOn"] = _day(cert.expires_on)
        item["expiresShort"] = _short(cert.expires_on)
    return item


def spec(tenant, enrollments) -> dict:
    found = issued.issue_many(enrollments)
    details = {}
    for e in enrollments:
        if e.course_id not in details:
            details[e.course_id] = course_details(e.course)
    return {
        "accent": accent(tenant),
        "title": f"{tenant.name} {HEADING}",
        "author": "Soteria Forge",
        "issuer": tenant.name,
        "heading": HEADING,
        "certificates": [entry(e, found.get(e.pk), details[e.course_id]) for e in enrollments],
    }


def filename(tenant, enrollments) -> str:
    def slug(value: str) -> str:
        return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:60] or "certificate"

    if len(enrollments) == 1:
        e = enrollments[0]
        return f"certificate-{slug(e.course.title)}-{slug(e.member.label)}.pdf"
    return f"{slug(tenant.pk)}-certificates-{timezone.localdate()}.pdf"


def forge_design() -> bool:
    return settings.CERTIFICATE_DESIGN != "classic"


# Fields only the Forge design reads; the Rust spec denies unknown fields.
FORGE_ONLY = ("details", "note", "verifyShort", "completedShort", "expiresShort")


def render(tenant, enrollments, logo: bytes | None = None) -> bytes:
    document = spec(tenant, enrollments)
    if forge_design():
        from . import forge_design as design

        return design.certificate_pdf(document, logo)
    for cert in document["certificates"]:
        for key in FORGE_ONLY:
            cert.pop(key, None)
    # An older wheel refuses the QR and expiry fields (its spec denies unknown fields).
    if forge_report is not None and getattr(forge_report, "CERTIFICATE_SPEC", 1) >= 2:
        try:
            return forge_report.certificates_pdf(json.dumps(document), logo)
        except forge_report.RenderError:
            log.exception("forge_report.certificates_pdf failed; using reportlab")
    return python_pdf(document, logo)


def render_card(tenant, enrollments) -> bytes:
    """The wallet card(s): two pages each, front then back, at credit-card size."""
    from . import forge_design as design

    return design.card_pdf(spec(tenant, enrollments))


def card_filename(tenant, enrollments) -> str:
    return filename(tenant, enrollments).replace("certificate", "completion-card", 1)


def python_pdf(document: dict, logo: bytes | None = None) -> bytes:
    """The reportlab fallback: same content, plainer frame."""
    from reportlab.graphics import renderPDF
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from reportlab.graphics.shapes import Drawing
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import landscape, letter
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen.canvas import Canvas

    width, height = landscape(letter)
    centre = width / 2
    brand = colors.HexColor(f"#{document['accent'] or DEFAULT_ACCENT}")
    grey = colors.HexColor("#667085")
    ink = colors.HexColor("#1D2939")
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=(width, height))
    canvas.setTitle(document["title"])
    canvas.setAuthor(document["author"])
    picture = ImageReader(io.BytesIO(logo)) if logo else None

    def fitted(text, font, size, minimum, room):
        while size > minimum and canvas.stringWidth(text, font, size) > room:
            size -= 1
        return size

    for cert in document["certificates"]:
        canvas.setStrokeColor(brand)
        canvas.setLineWidth(4)
        canvas.rect(18, 18, width - 36, height - 36)
        canvas.setLineWidth(0.75)
        canvas.rect(30, 30, width - 60, height - 60)
        y = height - 62
        if picture:
            w, h = picture.getSize()
            scale = min(200 / w, 56 / h)
            canvas.drawImage(
                picture, centre - w * scale / 2, y - h * scale, w * scale, h * scale, mask="auto"
            )
            y -= h * scale + 22
        else:
            y -= 26
        canvas.setFillColor(grey)
        canvas.setFont("Helvetica-Bold", 11)
        canvas.drawCentredString(centre, y, document["issuer"].upper())
        y -= 52
        canvas.setFillColor(brand)
        canvas.setFont("Times-Bold", 40)
        canvas.drawCentredString(centre, y, document["heading"])
        y -= 54
        canvas.setFillColor(grey)
        canvas.setFont("Times-Italic", 15)
        canvas.drawCentredString(centre, y, "This certifies that")
        y -= 46
        size = fitted(cert["recipient"], "Times-Bold", 36, 18, 600)
        canvas.setFillColor(ink)
        canvas.setFont("Times-Bold", size)
        canvas.drawCentredString(centre, y, cert["recipient"])
        y -= 42
        canvas.setFillColor(grey)
        canvas.setFont("Times-Italic", 15)
        canvas.drawCentredString(centre, y, "has successfully completed")
        y -= 34
        size = fitted(cert["course"], "Helvetica-Bold", 22, 12, 600)
        canvas.setFillColor(brand)
        canvas.setFont("Helvetica-Bold", size)
        canvas.drawCentredString(centre, y, cert["course"])
        middle, step = centre, 230
        if cert.get("qr"):
            # Bottom right, inside the inner rule and clear of the corner; columns move left.
            size, qx, qy = 72, width - 30 - 38 - 72, 50
            widget = QrCodeWidget(cert["qr"], barLevel="M", barBorder=2)
            x0, y0, x1, y1 = widget.getBounds()
            drawing = Drawing(
                size, size, transform=[size / (x1 - x0), 0, 0, size / (y1 - y0), 0, 0]
            )
            drawing.add(widget)
            canvas.setFillColor(colors.white)
            canvas.rect(qx, qy, size, size, stroke=0, fill=1)
            renderPDF.draw(drawing, canvas, qx, qy)
            canvas.setFillColor(grey)
            canvas.setFont("Helvetica", 6.5)
            canvas.drawCentredString(qx + size / 2, qy - 10, "SCAN TO VERIFY")
            middle, step = (30 + qx) / 2, 190
        second = (
            ("VALID UNTIL", cert["expiresOn"])
            if cert.get("expiresOn")
            else ("ISSUED BY", document["issuer"])
        )
        columns = [
            ("DATE OF COMPLETION", cert["completedOn"]),
            second,
            ("CERTIFICATE ID", cert["certificateId"]),
        ]
        if cert.get("verify"):
            canvas.setFillColor(grey)
            canvas.setFont("Helvetica", 7.5)
            canvas.drawCentredString(middle, 48, cert["verify"])
        for index, (label, value) in enumerate(columns):
            x = middle + (index - 1) * step
            canvas.setFillColor(ink)
            canvas.setFont("Helvetica", 8.5 if index == 2 else 11)
            canvas.drawCentredString(x, 98, value)
            canvas.setFillColor(grey)
            canvas.setFont("Helvetica", 7)
            canvas.drawCentredString(x, 84, label)
        canvas.showPage()
    canvas.save()
    return buffer.getvalue()
