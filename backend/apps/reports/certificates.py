"""Certificates of Completion as PDF: one for a learner, or a batch for an admin.

A certificate is drawn from a completed `Enrollment` every time, so nothing extra is
stored. The layout is done by the Rust module `forge_report` (rust/forge-report) when it
is installed; otherwise by reportlab, with the same content in a simpler frame.
"""

import io
import json
import logging
import re

from django.utils import timezone

from .client_export import DEFAULT_ACCENT, accent, forge_report

log = logging.getLogger(__name__)

HEADING = "Certificate of Completion"
# A batch larger than this is refused; narrow the dates or pick a course.
MAX_BATCH = 2000


def _completed_on(enrollment) -> str:
    return timezone.localtime(enrollment.completed_at).date().strftime("%d %B %Y")


def entry(enrollment) -> dict:
    """One certificate (select_related member, course)."""
    return {
        "recipient": enrollment.member.label,
        "course": enrollment.course.title,
        "completedOn": _completed_on(enrollment),
        "certificateId": str(enrollment.pk),
    }


def spec(tenant, enrollments) -> dict:
    return {
        "accent": accent(tenant),
        "title": f"{tenant.name} {HEADING}",
        "author": "Soteria Forge",
        "issuer": tenant.name,
        "heading": HEADING,
        "certificates": [entry(e) for e in enrollments],
    }


def filename(tenant, enrollments) -> str:
    def slug(value: str) -> str:
        return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:60] or "certificate"

    if len(enrollments) == 1:
        e = enrollments[0]
        return f"certificate-{slug(e.course.title)}-{slug(e.member.label)}.pdf"
    return f"{slug(tenant.pk)}-certificates-{timezone.localdate()}.pdf"


def render(tenant, enrollments, logo: bytes | None = None) -> bytes:
    document = spec(tenant, enrollments)
    if forge_report is not None:
        try:
            return forge_report.certificates_pdf(json.dumps(document), logo)
        except forge_report.RenderError:
            log.exception("forge_report.certificates_pdf failed; using reportlab")
    return python_pdf(document, logo)


def python_pdf(document: dict, logo: bytes | None = None) -> bytes:
    """The reportlab fallback: same content, plainer frame."""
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
        columns = [
            ("DATE OF COMPLETION", cert["completedOn"]),
            ("ISSUED BY", document["issuer"]),
            ("CERTIFICATE ID", cert["certificateId"]),
        ]
        for index, (label, value) in enumerate(columns):
            x = centre + (index - 1) * 230
            canvas.setFillColor(ink)
            canvas.setFont("Helvetica", 8.5 if index == 2 else 11)
            canvas.drawCentredString(x, 98, value)
            canvas.setFillColor(grey)
            canvas.setFont("Helvetica", 7)
            canvas.drawCentredString(x, 84, label)
        canvas.showPage()
    canvas.save()
    return buffer.getvalue()
