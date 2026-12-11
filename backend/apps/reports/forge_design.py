"""The Forge-branded certificate, wallet card and digital badge.

Drawn to match the approved design canvas ("Forge completion certificate, card and badge"):
charcoal frame, ember-to-gold stripe, the Soteria Forge lockup, Inter for text and
Fraunces for the learner's name, a QR code that opens the public check page, and the
platform signature (settings.CERTIFICATE_SIGNATURE_FILE / _SIGNER_NAME / _SIGNER_TITLE).

Every function takes the same `document` dict that `certificates.spec()` builds, so the
content is decided in one place. The wallet card and the badge carry the same check code
as the certificate: whichever a supervisor holds, the code opens the same /verify page.

The wallet card is a Soteria Forge completion card. It says so, and says it is not a
U.S. Department of Labor / OSHA Outreach card, on every copy (DISCLAIMER).
"""

import io
import os
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape

from django.conf import settings

ASSETS = Path(__file__).resolve().parent / "assets" / "forge"

CHARCOAL = "#1B1E23"
EMBER = "#DC481B"
EMBER_DARK = "#AE3A14"
FLAME = "#F69A3C"
GOLD = "#FFC774"
CREAM = "#F6F3EC"
LINE = "#E6E1D8"
INK_2 = "#4B5563"
MUTED_ON_DARK = "#C9C4BA"

DISCLAIMER = (
    "A Soteria Forge course completion certificate. It is not a U.S. Department of "
    "Labor (DOL) or OSHA Outreach Training Program card."
)
CARD_DISCLAIMER = (
    "Soteria Forge course completion card. This is not a U.S. Department of Labor (DOL) "
    "or OSHA Outreach Training Program card."
)

FONTS = {
    "Forge-Regular": "Inter-Regular.ttf",
    "Forge-SemiBold": "Inter-SemiBold.ttf",
    "Forge-Bold": "Inter-Bold.ttf",
    "Forge-ExtraBold": "Inter-ExtraBold.ttf",
    "Forge-Serif": "Fraunces-SemiBold.ttf",
    "Forge-SerifItalic": "Fraunces-MediumItalic.ttf",
}


@lru_cache(maxsize=1)
def _fonts() -> dict:
    """Register the bundled fonts once; {name: set of code points it can draw}."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    covered = {}
    for name, file in FONTS.items():
        font = TTFont(name, str(ASSETS / file))
        pdfmetrics.registerFont(font)
        covered[name] = set(font.face.charToGlyph.keys())
    return covered


def _font_for(text: str, wanted: str) -> str:
    """`wanted`, unless it lacks a character (Fraunces ships Latin only): then Inter."""
    covered = _fonts()
    if all(ord(ch) in covered[wanted] for ch in text):
        return wanted
    return "Forge-Bold" if wanted.startswith("Forge-Serif") else "Forge-Regular"


@lru_cache(maxsize=1)
def signature_png() -> bytes | None:
    path = settings.CERTIFICATE_SIGNATURE_FILE
    if not path or not os.path.isfile(path):
        return None
    with open(path, "rb") as handle:
        return handle.read()


def signer_line() -> str:
    parts = [settings.CERTIFICATE_SIGNER_NAME, settings.CERTIFICATE_SIGNER_TITLE]
    return ", ".join(p for p in parts if p)


# --- Shared drawing helpers -------------------------------------------------------


def _color(hex_value: str):
    from reportlab.lib import colors

    return colors.HexColor(hex_value)


def _fit(canvas, text: str, font: str, size: float, minimum: float, room: float) -> float:
    while size > minimum and canvas.stringWidth(text, font, size) > room:
        size -= 0.5
    return size


def _wrap(canvas, text: str, font: str, size: float, room: float) -> list[str]:
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if line and canvas.stringWidth(trial, font, size) > room:
            lines.append(line)
            line = word
        else:
            line = trial
    if line:
        lines.append(line)
    return lines


def _stripe(canvas, x, y, w, h):
    canvas.saveState()
    path = canvas.beginPath()
    path.rect(x, y, w, h)
    canvas.clipPath(path, stroke=0, fill=0)
    canvas.linearGradient(
        x, y, x + w, y, (_color(EMBER), _color(FLAME), _color(GOLD)), (0, 0.6, 1), extend=False
    )
    canvas.restoreState()


def _image(canvas, data: bytes, x, y, *, height=None, width=None, max_width=None, alpha=None):
    """Draw PNG bytes with its bottom-left at (x, y); returns the drawn (w, h)."""
    from reportlab.lib.utils import ImageReader

    picture = ImageReader(io.BytesIO(data))
    iw, ih = picture.getSize()
    if height is not None:
        h = height
        w = iw * h / ih
        if max_width and w > max_width:
            w, h = max_width, ih * max_width / iw
    else:
        w = width
        h = ih * w / iw
    canvas.saveState()
    if alpha is not None:
        canvas.setFillAlpha(alpha)
    canvas.drawImage(picture, x, y, w, h, mask="auto")
    canvas.restoreState()
    return w, h


@lru_cache(maxsize=4)
def _asset(name: str) -> bytes:
    return (ASSETS / name).read_bytes()


def _qr(canvas, value: str, x, y, size, *, accent=EMBER):
    """A QR code on a white tile with its bottom-left at (x, y)."""
    from reportlab.graphics import renderPDF
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from reportlab.graphics.shapes import Drawing

    canvas.saveState()
    canvas.setFillColor(_color("#FFFFFF"))
    canvas.setStrokeColor(_color(LINE))
    canvas.setLineWidth(0.6)
    canvas.rect(x, y, size, size, stroke=1, fill=1)
    pad = size * 0.06
    inner = size - 2 * pad
    widget = QrCodeWidget(value, barLevel="M", barBorder=0, barFillColor=_color(CHARCOAL))
    x0, y0, x1, y1 = widget.getBounds()
    drawing = Drawing(inner, inner, transform=[inner / (x1 - x0), 0, 0, inner / (y1 - y0), 0, 0])
    drawing.add(widget)
    renderPDF.draw(drawing, canvas, x + pad, y + pad)
    canvas.restoreState()


def _signature(canvas, x, y_line, width, *, on_dark=False, small=False):
    """The signing line at y_line, the signature image sitting on it, the name below."""
    ink = _color(CREAM if on_dark else CHARCOAL)
    canvas.setStrokeColor(ink)
    canvas.setLineWidth(0.7)
    canvas.line(x, y_line, x + width, y_line)
    picture = signature_png()
    if picture:
        _image(canvas, picture, x + 2, y_line + 1.5, height=16 if small else 36, max_width=width)
    line = signer_line() or "Authorized signature"
    if line:
        canvas.setFillColor(_color(MUTED_ON_DARK if on_dark else INK_2))
        canvas.setFont("Forge-Regular", 4.6 if small else 8.6)
        canvas.drawString(x, y_line - (7 if small else 12), line)


# --- Certificate (US Letter, landscape) -------------------------------------------

PT = 0.72  # the canvas design is 1100 x 850 px; the page is 792 x 612 pt


def certificate_pdf(document: dict, tenant_logo: bytes | None = None) -> bytes:
    from reportlab.lib.pagesizes import landscape, letter
    from reportlab.pdfgen.canvas import Canvas

    _fonts()
    width, height = landscape(letter)
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=(width, height))
    canvas.setTitle(document["title"])
    canvas.setAuthor(document["author"])
    for cert in document["certificates"]:
        _certificate_page(canvas, document, cert, width, height, tenant_logo)
        canvas.showPage()
    canvas.save()
    return buffer.getvalue()


def _certificate_page(canvas, document, cert, width, height, tenant_logo):
    s = PT
    # Charcoal frame, cream sheet with a gold rule, the stripe and a faint shield.
    canvas.setFillColor(_color(CHARCOAL))
    canvas.rect(0, 0, width, height, stroke=0, fill=1)
    frame = 22 * s
    sx, sy, sw, sh = frame, frame, width - 2 * frame, height - 2 * frame
    canvas.setFillColor(_color(CREAM))
    canvas.setStrokeColor(_color(GOLD))
    canvas.setLineWidth(1.4)
    canvas.rect(sx, sy, sw, sh, stroke=1, fill=1)
    canvas.saveState()
    clip = canvas.beginPath()
    clip.rect(sx, sy, sw, sh)
    canvas.clipPath(clip, stroke=0, fill=0)
    _image(
        canvas,
        _asset("forge-shield-512.png"),
        sx + sw - 370 * s,
        sy + 110 * s,
        width=440 * s,
        alpha=0.045,
    )
    canvas.restoreState()
    _stripe(canvas, sx, sy + sh - 10 * s, sw, 10 * s)
    canvas.setStrokeColor(_color(LINE))
    canvas.setLineWidth(0.7)
    inset = 14 * s
    canvas.rect(sx + inset, sy + inset, sw - 2 * inset, sh - 2 * inset - 10 * s, stroke=1, fill=0)

    left = sx + 72 * s
    right = sx + sw - 72 * s
    top = sy + sh - 54 * s
    accent = f"#{document.get('accent') or EMBER.lstrip('#')}"
    accent = EMBER if accent.upper() in ("#", "#2563EB") else accent

    # Header: Forge lockup left, issuing company right (with its logo when it has one).
    _image(
        canvas, _asset("forge-lockup-horizontal-on-light.png"), left, top - 48 * s, height=48 * s
    )
    issuer = document["issuer"]
    canvas.setFont("Forge-Bold", 12.2)
    issuer_size = _fit(canvas, issuer, "Forge-Bold", 12.2, 8, 260)
    canvas.setFillColor(_color(INK_2))
    canvas.setFont("Forge-Bold", 7.9)
    canvas.drawRightString(right, top - 14 * s, "ISSUED BY")
    canvas.setFillColor(_color(CHARCOAL))
    canvas.setFont("Forge-Bold", issuer_size)
    canvas.drawRightString(right, top - 38 * s, issuer)
    if tenant_logo:
        from reportlab.lib.utils import ImageReader

        try:  # an odd logo never stops a certificate
            iw, ih = ImageReader(io.BytesIO(tenant_logo)).getSize()
        except Exception:
            iw = ih = 0
        if iw and ih:
            name_w = max(canvas.stringWidth(issuer, "Forge-Bold", issuer_size), 60)
            lw = min(130 * s, iw * 34 * s / ih)
            _image(canvas, tenant_logo, right - name_w - 14 - lw, top - 44 * s, width=lw)

    # Heading block.
    y = top - 48 * s - 52 * s - 12 * s
    canvas.setFillColor(_color(accent))
    canvas.rect(left, y + 3, 40 * s, 3 * s, stroke=0, fill=1)
    canvas.setFont("Forge-ExtraBold", 9.4)
    heading = document["heading"].upper()
    text = canvas.beginText(left + 56 * s, y)
    text.setFont("Forge-ExtraBold", 9.4)
    text.setCharSpace(2.2)
    text.textOut(heading)
    # Tc stays in the page's text state: reset it, or every later line is spaced out too.
    text.setCharSpace(0)
    canvas.drawText(text)
    y -= 22 * s + 14 * s
    canvas.setFillColor(_color(INK_2))
    canvas.setFont("Forge-Regular", 12.2)
    canvas.drawString(left, y, "This certifies that")

    name = cert["recipient"]
    name_font = _font_for(name, "Forge-Serif")
    name_size = _fit(canvas, name, name_font, 46, 24, right - left - 40)
    y -= 8 * s + name_size * 0.95
    canvas.setFillColor(_color(CHARCOAL))
    canvas.setFont(name_font, name_size)
    canvas.drawString(left, y, name)

    y -= 22 * s + 14 * s
    canvas.setFillColor(_color(INK_2))
    canvas.setFont("Forge-Regular", 12.2)
    canvas.drawString(left, y, "has successfully completed")
    course_lines = _wrap(canvas, cert["course"], "Forge-ExtraBold", 21.6, 520)[:2]
    for line in course_lines:
        y -= 8 * s + 21.6
        canvas.setFillColor(_color(CHARCOAL))
        canvas.setFont("Forge-ExtraBold", 21.6)
        canvas.drawString(left, y, line)
    if cert.get("details"):
        y -= 10 * s + 11
        canvas.setFillColor(_color(INK_2))
        canvas.setFont("Forge-Regular", 10.8)
        canvas.drawString(left, y, cert["details"][:120])

    # Footer: QR tile right, three facts and the signature left.
    bottom = sy + 44 * s
    note = cert.get("note") or ""
    small_lines = _wrap(canvas, f"{note} {DISCLAIMER}".strip(), "Forge-Regular", 7.2, right - left)[
        :3
    ]
    canvas.setFillColor(_color(INK_2))
    canvas.setFont("Forge-Regular", 7.2)
    for index, line in enumerate(reversed(small_lines)):
        canvas.drawString(left, bottom + index * 10.5, line)
    footer_base = bottom + len(small_lines) * 10.5 + 14 * s

    qr_size = 120 * s
    qr_x = right - qr_size
    if cert.get("qr"):
        _qr(canvas, cert["qr"], qr_x, footer_base + 14 * s, qr_size)
        canvas.setFillColor(_color(INK_2))
        canvas.setFont("Forge-Bold", 7.2)
        canvas.drawCentredString(qr_x + qr_size / 2, footer_base, "SCAN TO VERIFY")
    facts_right = qr_x - 40 * s
    col_w = (facts_right - left - 2 * 24 * s) / 3

    sig_y = footer_base + 16 * s
    _signature(canvas, left, sig_y, col_w * 2 + 24 * s)
    if cert.get("verifyShort"):
        canvas.setFillColor(_color(INK_2))
        canvas.setFont("Forge-Regular", 7.9)
        canvas.drawString(
            left + 2 * (col_w + 24 * s), sig_y - 12 * s, f"Check it at {cert['verifyShort']}"
        )

    facts_y = sig_y + 52 * s + 24 * s
    canvas.setStrokeColor(_color(LINE))
    canvas.setLineWidth(0.7)
    canvas.line(left, facts_y + 40 * s, facts_right, facts_y + 40 * s)
    second = (
        ("VALID UNTIL", cert["expiresOn"])
        if cert.get("expiresOn")
        else ("VALID UNTIL", "No expiry")
    )
    facts = [("COMPLETED", cert["completedOn"]), second, ("CERTIFICATE ID", cert["certificateId"])]
    for index, (label, value) in enumerate(facts):
        fx = left + index * (col_w + 24 * s)
        canvas.setFillColor(_color(INK_2))
        canvas.setFont("Forge-Bold", 7.2)
        canvas.drawString(fx, facts_y + 22 * s, label)
        canvas.setFillColor(_color(CHARCOAL))
        size = _fit(canvas, value, "Forge-SemiBold", 11.5, 7, col_w)
        canvas.setFont("Forge-SemiBold", size)
        canvas.drawString(fx, facts_y, value)


# --- Wallet card (CR80: 3.375 x 2.125 in), front and back --------------------------

CARD_W, CARD_H = 243.0, 153.0
CS = CARD_W / 675  # the canvas design is 675 x 425 px


def card_pdf(document: dict) -> bytes:
    """One two-page PDF per card: page 1 the front, page 2 the back."""
    from reportlab.pdfgen.canvas import Canvas

    _fonts()
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=(CARD_W, CARD_H))
    canvas.setTitle(document["title"].replace("Certificate", "Completion Card"))
    canvas.setAuthor(document["author"])
    for cert in document["certificates"]:
        _card_front(canvas, document, cert)
        canvas.showPage()
        _card_back(canvas, document, cert)
        canvas.showPage()
    canvas.save()
    return buffer.getvalue()


def _card_front(canvas, document, cert):
    s = CS
    canvas.setFillColor(_color(CHARCOAL))
    canvas.rect(0, 0, CARD_W, CARD_H, stroke=0, fill=1)
    _image(
        canvas, _asset("forge-shield-512.png"), CARD_W - 260 * s, -70 * s, width=320 * s, alpha=0.07
    )
    canvas.saveState()
    path = canvas.beginPath()
    path.rect(0, 0, 14 * s, CARD_H)
    canvas.clipPath(path, stroke=0, fill=0)
    canvas.linearGradient(0, CARD_H, 0, 0, (_color(FLAME), _color(EMBER)), extend=False)
    canvas.restoreState()

    left, right, top = 54 * s, CARD_W - 40 * s, CARD_H - 34 * s
    _image(canvas, _asset("forge-lockup-horizontal-on-dark.png"), left, top - 34 * s, height=34 * s)
    canvas.setFillColor(_color(GOLD))
    canvas.setFont("Forge-ExtraBold", 4.2)
    canvas.drawRightString(right, top - 20 * s, "COMPLETION CARD")

    name = cert["recipient"]
    font = _font_for(name, "Forge-Serif")
    size = _fit(canvas, name, font, 14.4, 8, right - left)
    y = top - 34 * s - 38 * s - size * 0.8
    canvas.setFillColor(_color(CREAM))
    canvas.setFont(font, size)
    canvas.drawString(left, y, name)
    for i, line in enumerate(_wrap(canvas, cert["course"], "Forge-Bold", 7.2, 470 * s)[:2]):
        y -= (12 * s + 7.2) if i == 0 else 8.8
        canvas.setFont("Forge-Bold", 7.2)
        canvas.drawString(left, y, line)
    y -= 9 * s + 5.4
    canvas.setFillColor(_color(MUTED_ON_DARK))
    canvas.setFont("Forge-Regular", 5)
    canvas.drawString(left, y, document["issuer"][:60])

    facts = [
        ("COMPLETED", cert.get("completedShort") or cert["completedOn"]),
        ("VALID UNTIL", cert.get("expiresShort") or cert.get("expiresOn") or "No expiry"),
        ("CARD ID", cert["certificateId"]),
    ]
    col = (470 * s - 2 * 16 * s) / 3
    base = 30 * s
    for index, (label, value) in enumerate(facts):
        fx = left + index * (col + 16 * s)
        canvas.setFillColor(_color(GOLD))
        canvas.setFont("Forge-Bold", 3.3)
        canvas.drawString(fx, base + 22 * s, label)
        canvas.setFillColor(_color(CREAM))
        canvas.setFont("Forge-SemiBold", _fit(canvas, value, "Forge-SemiBold", 5, 3.5, col))
        canvas.drawString(fx, base, value)


def _card_back(canvas, document, cert):
    s = CS
    canvas.setFillColor(_color(CREAM))
    canvas.rect(0, 0, CARD_W, CARD_H, stroke=0, fill=1)
    _stripe(canvas, 0, CARD_H - 10 * s, CARD_W, 10 * s)
    left, right, top = 40 * s, CARD_W - 40 * s, CARD_H - 38 * s
    qr = 156 * s
    if cert.get("qr"):
        _qr(canvas, cert["qr"], left, top - qr, qr)
    tx = left + qr + 28 * s
    room = right - tx
    canvas.setFillColor(_color(EMBER))
    canvas.setFont("Forge-ExtraBold", 4)
    canvas.drawString(tx, top - 10 * s, "CHECK THIS CARD")
    canvas.setFillColor(_color(CHARCOAL))
    text = (
        f"Scan the code, or go to {cert.get('verifyShort') or 'the check page'} and enter "
        "the card ID. The page shows whether it is current, expired or revoked."
    )
    y = top - 10 * s - 9
    for line in _wrap(canvas, text, "Forge-Regular", 5.4, room)[:4]:
        canvas.setFont("Forge-Regular", 5.4)
        canvas.drawString(tx, y, line)
        y -= 7.8
    canvas.setFont("Forge-Bold", 7.2)
    canvas.drawString(tx, y - 4, cert["certificateId"])

    _signature(canvas, left, 52, 260 * s, small=True)

    lines = _wrap(
        canvas,
        f"{CARD_DISCLAIMER} Issued by {document['issuer']}.",
        "Forge-Regular",
        3.7,
        right - left,
    )[:3]
    canvas.setFillColor(_color(INK_2))
    canvas.setFont("Forge-Regular", 3.7)
    for index, line in enumerate(reversed(lines)):
        canvas.drawString(left, 26 * s + index * 5.2, line)
    canvas.setStrokeColor(_color(LINE))
    canvas.setLineWidth(0.4)
    canvas.line(left, 26 * s + len(lines) * 5.2 + 4, right, 26 * s + len(lines) * 5.2 + 4)


# --- Digital badge (SVG) ----------------------------------------------------------

OUTER = "M200,16 L366,62 V196 C366,300 296,378 200,420 C104,378 34,300 34,196 V62 Z"
INNER = "M200,40 L344,80 V196 C344,288 283,356 200,394 C117,356 56,288 56,196 V80 Z"
FLAME_PATH = (
    "M30,0 C33,12 44,16 44,28 C44,40 37,48 30,48 C23,48 16,40 16,28 "
    "C16,20 22,16 25,9 C26,13 28,12 28,6 C28,3 29,1 30,0 Z"
)
CORE_PATH = "M30,22 C31,28 36,30 36,35 C36,40 33,44 30,44 C27,44 24,40 24,35 C24,30 29,28 30,22 Z"

BADGE_STATES = {
    # state: (shield fill, ring, flame, banner, title colour, faded)
    "current": (CHARCOAL, EMBER, GOLD, EMBER, CREAM, False),
    "expiring": (CHARCOAL, FLAME, FLAME, FLAME, CREAM, False),
    "expired": ("#4B5563", "#9AA0A6", MUTED_ON_DARK, "#6B7280", "#E5E7EB", True),
    "revoked": ("#4B5563", "#9AA0A6", MUTED_ON_DARK, "#6B7280", "#E5E7EB", True),
    "renewed": ("#4B5563", "#9AA0A6", MUTED_ON_DARK, "#6B7280", "#E5E7EB", True),
}


def _badge_lines(course: str) -> tuple[str, list[str]]:
    """(small top line, one or two title lines) from a course title."""
    kicker, _, rest = course.partition(":")
    if rest.strip() and len(kicker) <= 28:
        top, title = kicker.strip().upper(), rest.strip()
    else:
        top, title = "COURSE COMPLETE", course.strip()
    words, lines, line = title.split(), [], ""
    for word in words:
        trial = f"{line} {word}".strip()
        if line and len(trial) > 16:
            lines.append(line)
            line = word
        else:
            line = trial
    if line:
        lines.append(line)
    if len(lines) > 2:
        lines = [lines[0], " ".join(lines[1:])[:17].rstrip() + "…"]
    return top, lines


def badge_svg(course: str, year: int, state: str = "current", code: str = "") -> str:
    fill, ring, flame, banner, title_ink, faded = BADGE_STATES.get(state, BADGE_STATES["current"])
    kicker_ink = MUTED_ON_DARK if faded else GOLD
    top, lines = _badge_lines(course)
    size = 34 if all(len(line) <= 13 for line in lines) else 28
    if len(lines) == 1:
        title = (
            f'<text x="200" y="238" text-anchor="middle" font-size="{size}" '
            f'font-weight="800" fill="{title_ink}">{escape(lines[0])}</text>'
        )
    else:
        title = "".join(
            f'<text x="200" y="{226 + i * (size + 4)}" text-anchor="middle" font-size="{size}" '
            f'font-weight="800" fill="{title_ink}">{escape(line)}</text>'
            for i, line in enumerate(lines)
        )
    status = {"expired": "EXPIRED", "revoked": "REVOKED", "renewed": "RENEWED"}.get(state)
    year_line = f"COMPLETED {year}" if not status else f"{status} · COMPLETED {year}"
    label = f"{course} completion badge, Soteria Forge verified, {year}"
    if status:
        label += f", {status.lower()}"
    if code:
        label += f", certificate {code}"
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 440" width="400" height="440" '
        f'role="img" aria-label="{escape(label, {chr(34): "&quot;"})}" '
        'font-family="Inter, Helvetica, Arial, sans-serif">'
        f"<title>{escape(label)}</title>"
        f'<path d="{OUTER}" fill="{fill}"/>'
        f'<path d="{INNER}" fill="none" stroke="{ring}" stroke-width="6"/>'
        f'<path d="M56,92 L200,52 L344,92" fill="none" stroke="{GOLD}" stroke-width="2" '
        'opacity="0.6"/>'
        f'<path transform="translate(160,74) scale(1.35)" d="{FLAME_PATH}" fill="{flame}"/>'
        f'<path transform="translate(160,74) scale(1.35)" d="{CORE_PATH}" fill="{EMBER}"/>'
        f'<text x="200" y="196" text-anchor="middle" font-size="{15 if len(top) <= 18 else 12}" '
        f'font-weight="700" letter-spacing="{3 if len(top) <= 18 else 2}" '
        f'fill="{kicker_ink}">{escape(top[:26])}</text>'
        f"{title}"
        f'<text x="200" y="{276 if len(lines) == 1 else 288}" text-anchor="middle" '
        f'font-size="{14 if len(year_line) <= 16 else 12}" font-weight="600" '
        f'letter-spacing="{2 if len(year_line) <= 16 else 1}" '
        f'fill="{MUTED_ON_DARK}">{year_line}</text>'
        f'<path d="M18,300 H382 L366,322 L382,344 H18 L34,322 Z" fill="{banner}" '
        f'transform="translate(0,{0 if len(lines) == 1 else 14})"/>'
        f'<text x="200" y="{328 if len(lines) == 1 else 342}" text-anchor="middle" font-size="14" '
        'font-weight="800" letter-spacing="3" fill="#FFFFFF">SOTERIA FORGE · VERIFIED</text>'
        "</svg>"
    )
