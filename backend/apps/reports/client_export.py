"""The client report as a PDF or a PowerPoint deck.

Both are built in memory from the dict `client_report.build` returns. The tenant's logo
arrives as PNG bytes already fetched and checked by `logo.py` (or None), and the
tenant's primary brand colour is used when it is a plain hex value.

The wording and number formats live here, in `kpis`, `tables` and `spec`. The layout is
done by the Rust module `forge_report` (rust/forge-report) when it is installed, which
is many times faster; otherwise, or if it fails, by reportlab and python-pptx below.
"""

import datetime
import io
import json
import logging
import re
import zipfile

from django.utils import timezone

try:  # The Rust renderer ships as a wheel (backend/rust-wheels.lock).
    import forge_report
except ImportError:  # pragma: no cover - depends on the image
    forge_report = None

log = logging.getLogger(__name__)

SLIDE_ROWS = 12
MAX_TABLE_SLIDES = 5

HEX = re.compile(r"#?([0-9a-fA-F]{6})")
DEFAULT_ACCENT = "1F4E79"
PRIMARY_COLOR_KEY = "--assurance-color-primary"

STATUS_LABELS = {
    "compliant": "Compliant",
    "at_risk": "Due soon",
    "non_compliant": "Overdue",
    "current": "Current",
    "expiring": "Expiring",
    "expired": "Expired",
    "needs_practice": "Needs practice",
}


def accent(tenant) -> str:
    """The tenant's primary colour as RRGGBB, or the default navy."""
    value = ((tenant.branding or {}).get("colors") or {}).get(PRIMARY_COLOR_KEY, "")
    match = HEX.fullmatch(value.strip()) if isinstance(value, str) else None
    return match.group(1).upper() if match else DEFAULT_ACCENT


def filename(data: dict, extension: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", data["tenant"]["id"].lower()).strip("-") or "client"
    return f"{slug}-compliance-competency-{data['period']['to']}.{extension}"


def _pct(value) -> str:
    if value is None:
        return "-"
    return f"{value:g}%" if isinstance(value, float) else f"{value}%"


def _num(value) -> str:
    return "-" if value is None else str(value)


def _day(value) -> str:
    if value is None:
        return "-"
    if isinstance(value, datetime.datetime):
        value = timezone.localtime(value).date()
    return value.strftime("%d %b %Y")


def _month(value: datetime.date) -> str:
    return value.strftime("%b %Y")


def _period(data: dict) -> str:
    return f"{_day(data['period']['from'])} to {_day(data['period']['to'])}"


def kpis(data: dict) -> list[tuple[str, str, str]]:
    """(label, value, note) for the scorecard both formats lead with."""
    s = data["summary"]
    tiles = [
        ("Compliance rate", _pct(s["complianceRate"]), "assignments not overdue"),
        ("Completion rate", _pct(s["completionRate"]), f"{s['completed']} of {s['assigned']}"),
        ("Overdue", str(s["overdue"]), "assignments past due"),
        ("Due in 30 days", str(s["dueSoon"]), "assignments"),
        ("Average quiz score", _pct(s["averageQuizScore"]), "best attempt per quiz"),
        ("First-attempt pass", _pct(s["firstAttemptPassRate"]), "quizzes passed first try"),
        ("Knowledge checks", _pct(s["knowledgeCheckFirstTryPct"]), "right first time"),
    ]
    if s["simulatorAverageScore"] is not None:
        tiles.append(("Simulator average", _pct(s["simulatorAverageScore"]), "scenario runs"))
    if s["practicalCurrentRate"] is not None:
        tiles.append(("Practical evaluations", _pct(s["practicalCurrentRate"]), "current"))
    return tiles


def tables(data: dict) -> list[tuple[str, list[str], list[list[str]]]]:
    """(title, header, rows) for every table section, shared by both formats."""
    c, k = data["compliance"], data["competency"]
    out = [
        (
            "Compliance by course",
            ["Course", "Assigned", "Completed", "On time", "Overdue", "Due soon", "Compliance"],
            [
                [
                    r["title"],
                    str(r["assigned"]),
                    str(r["completed"]),
                    str(r["completedOnTime"]),
                    str(r["overdue"]),
                    str(r["dueSoon"]),
                    _pct(r["complianceRate"]),
                ]
                for r in c["courses"]
            ],
        )
    ]
    if c["cohorts"]:
        out.append(
            (
                "Compliance by cohort",
                ["Cohort", "Learners", "Assigned", "Completed", "Overdue", "Compliance"],
                [
                    [
                        r["name"],
                        str(r["learners"]),
                        str(r["assigned"]),
                        str(r["completed"]),
                        str(r["overdue"]),
                        _pct(r["complianceRate"]),
                    ]
                    for r in c["cohorts"]
                ],
            )
        )
    workforce = c.get("workforce")
    if workforce:
        header = ["Required", "Completed", "Overdue", "Due soon", "Expired", "Compliance"]

        def counts(r):
            return [
                str(r["required"]),
                str(r["completed"]),
                str(r["overdue"]),
                str(r["dueSoon"]),
                str(r["expired"]),
                _pct(r["complianceRate"]),
            ]

        if workforce["positions"]:
            out.append(
                (
                    "Required training by position",
                    ["Position", "People", *header],
                    [[r["name"], str(r["learners"]), *counts(r)] for r in workforce["positions"]],
                )
            )
        if workforce["supervisors"]:
            out.append(
                (
                    "Required training by supervisor",
                    ["Supervisor", "Reports", *header],
                    [[r["name"], str(r["reports"]), *counts(r)] for r in workforce["supervisors"]],
                )
            )
    title = "Overdue training"
    if c["overdueTotal"] > len(c["overdue"]):
        title += f" (first {len(c['overdue'])} of {c['overdueTotal']})"
    out.append(
        (
            title,
            ["Learner", "Course", "Due", "Days overdue", "Progress"],
            [
                [
                    r["memberName"],
                    r["courseTitle"],
                    _day(r["dueAt"]),
                    str(r["daysOverdue"]),
                    _pct(r["progressPct"]),
                ]
                for r in c["overdue"]
            ],
        )
    )
    if c["regulations"]:
        out.append(
            (
                "Regulatory coverage",
                ["Citation", "Lessons", "Learners", "Covered", "Coverage"],
                [
                    [
                        r["citation"],
                        str(r["lessons"]),
                        str(r["learners"]),
                        str(r["covered"]),
                        _pct(r["coverageRate"]),
                    ]
                    for r in c["regulations"]
                ],
            )
        )
    practical = c["practical"]
    if practical and practical["certifications"]:
        out.append(
            (
                "Practical evaluations",
                ["Operator", "Equipment", "Site", "Evaluated", "Next due", "Status"],
                [
                    [
                        r["memberName"],
                        r["truckType"],
                        r["site"] or "-",
                        _day(r["evaluationDate"]),
                        _day(r["nextEvaluationDue"]),
                        STATUS_LABELS[r["status"]],
                    ]
                    for r in practical["certifications"]
                ],
            )
        )
        out.append(
            (
                "Practical skills",
                ["Skill", "Observed", "Pass rate"],
                [[r["name"], str(r["observed"]), _pct(r["passRate"])] for r in practical["skills"]],
            )
        )
    out.append(
        (
            "Quiz performance",
            ["Quiz", "Learners", "Attempts", "Avg best", "Pass rate", "First try", "Tries to pass"],
            [
                [
                    r["quizTitle"],
                    str(r["learners"]),
                    str(r["attempts"]),
                    _pct(r["averageBestScore"]),
                    _pct(r["passRate"]),
                    _pct(r["firstAttemptPassRate"]),
                    _num(r["averageAttemptsToPass"]),
                ]
                for r in k["quizzes"]
            ],
        )
    )
    if k["simulations"]:
        out.append(
            (
                "Simulator scenarios",
                ["Scenario", "Runs", "Learners", "Average score", "Pass rate"],
                [
                    [
                        r["lessonTitle"],
                        str(r["runs"]),
                        str(r["learners"]),
                        _pct(r["averageScore"]),
                        _pct(r["passRate"]),
                    ]
                    for r in k["simulations"]
                ],
            )
        )
    if k["weakTopics"]:
        out.append(
            (
                "Topics to reinforce",
                ["Lesson", "Answers", "Right first time"],
                [
                    [r["lessonTitle"], str(r["answers"]), _pct(r["firstTryPct"])]
                    for r in k["weakTopics"]
                ],
            )
        )
    out.append(
        (
            "Learner roster",
            ["Learner", "Status", "Done", "Overdue", "Avg quiz", "Quizzes passed", "Simulator"],
            [
                [
                    r["memberName"],
                    STATUS_LABELS[r["status"]],
                    f"{r['completed']}/{r['assigned']}",
                    str(r["overdue"]),
                    _pct(r["averageQuizScore"]),
                    f"{r['quizzesPassed']}/{r['quizzesTaken']}",
                    _pct(r["simulatorAverage"]),
                ]
                for r in k["learners"]
            ],
        )
    )
    return out


# --- Rust renderer -----------------------------------------------------------------


def _chart(title, kind, categories, series, percent=True) -> dict:
    return {
        "chart": {
            "title": title,
            "kind": kind,
            "categories": [str(c) for c in categories],
            "series": [{"name": name, "values": list(values)} for name, values in series],
            "percent": percent,
        }
    }


def _table(title, header, rows, keep_together=False) -> dict:
    return {
        "table": {"title": title, "header": header, "rows": rows, "keepTogether": keep_together}
    }


def spec(data: dict, tenant) -> dict:
    """What forge_report draws: the same content as the Python renderers below."""
    name = data["tenant"]["name"]
    c, k, trends = data["compliance"], data["competency"], data["trends"]
    trending = any(m["completions"] or m["quizAttempts"] for m in trends)
    months = [_month(m["month"]) for m in trends]
    course_chart = [
        ("Compliance", [r["complianceRate"] for r in c["courses"]]),
        ("Completion", [r["completionRate"] for r in c["courses"]]),
    ]
    trend_series = [
        ("Average attempt score", [m["averageQuizScore"] for m in trends]),
        ("First-attempt pass", [m["firstAttemptPassRate"] for m in trends]),
    ]
    sections = [_table(title, header, rows) for title, header, rows in tables(data)]

    pdf = []
    courses = c["courses"][:12]
    if courses:
        pdf.append(
            _chart(
                "Compliance and completion by course (%)",
                "column",
                [r["title"] for r in courses],
                [(n, v[:12]) for n, v in course_chart],
            )
        )
    if trending:
        pdf.append(_chart("Competency trend by month (%)", "line", months, trend_series))
        pdf.append(
            _table(
                "Completions by month",
                ["Month", "Completions", "Quiz attempts", "Avg score", "First try"],
                [
                    [
                        _month(m["month"]),
                        str(m["completions"]),
                        str(m["quizAttempts"]),
                        _pct(m["averageQuizScore"]),
                        _pct(m["firstAttemptPassRate"]),
                    ]
                    for m in trends
                ],
                keep_together=True,
            )
        )
    pdf += sections

    pptx = []
    courses = c["courses"][:15]
    if courses:
        pptx.append(
            _chart(
                "Compliance by course (%)",
                "column",
                [r["title"] for r in courses],
                [(n, v[:15]) for n, v in course_chart],
            )
        )
    workforce = c.get("workforce") or {}
    positions = [r for r in workforce.get("positions", []) if r["required"]][:15]
    if positions:
        pptx.append(
            _chart(
                "Required training compliance by position (%)",
                "column",
                [r["name"] for r in positions],
                [
                    ("Compliance", [r["complianceRate"] for r in positions]),
                    ("Completion", [r["completionRate"] for r in positions]),
                ],
            )
        )
    practical = c["practical"]
    if practical and practical["certifications"]:
        pptx.append(
            _chart(
                "Practical evaluations by status",
                "bar",
                ["Current", "Expiring", "Expired", "Needs practice"],
                [
                    (
                        "Evaluations",
                        [
                            practical["current"],
                            practical["expiring"],
                            practical["expired"],
                            practical["needsPractice"],
                        ],
                    )
                ],
                percent=False,
            )
        )
    quizzes = k["quizzes"][:15]
    if quizzes:
        pptx.append(
            _chart(
                "Quiz performance (%)",
                "column",
                [r["quizTitle"] for r in quizzes],
                [
                    ("Average best score", [r["averageBestScore"] for r in quizzes]),
                    ("Pass rate", [r["passRate"] for r in quizzes]),
                    ("First-attempt pass", [r["firstAttemptPassRate"] for r in quizzes]),
                ],
            )
        )
    if trending:
        pptx.append(
            _chart(
                "Completions by month",
                "column",
                months,
                [("Completions", [m["completions"] for m in trends])],
                percent=False,
            )
        )
        pptx.append(_chart("Competency trend by month (%)", "line", months, trend_series))
    pptx += sections

    return {
        "accent": accent(tenant),
        "title": f"{name} Compliance & Competency Report",
        "author": "Soteria Forge",
        "heading": name,
        "subheading": "Compliance & Competency Report",
        "intro": f"Period {_period(data)}. Compliance as of {_day(data['generatedAt'])}.",
        "titleLine": f"Period {_period(data)} · Compliance as of {_day(data['generatedAt'])}",
        "footer": f"{name} · Compliance & Competency Report · {_period(data)}",
        "slideFooter": f"{name} · {_period(data)}",
        "tiles": [{"label": a, "value": b, "note": n} for a, b, n in kpis(data)],
        "pdf": pdf,
        "pptx": pptx,
        "slideRows": SLIDE_ROWS,
        "maxTableSlides": MAX_TABLE_SLIDES,
    }


def _rust(render_name: str, data: dict, tenant, logo: bytes | None) -> bytes | None:
    """Rendered by forge_report, or None to fall back to the Python renderer."""
    if forge_report is None:
        return None
    try:
        return getattr(forge_report, render_name)(json.dumps(spec(data, tenant)), logo)
    except forge_report.RenderError:
        log.exception("forge_report.%s failed; using the Python renderer", render_name)
        return None


def to_pdf(data: dict, tenant, logo: bytes | None = None) -> bytes:
    return _rust("report_pdf", data, tenant, logo) or python_pdf(data, tenant, logo)


def to_pptx(data: dict, tenant, logo: bytes | None = None) -> bytes:
    return _rust("report_pptx", data, tenant, logo) or python_pptx(data, tenant, logo)


# --- PDF (Python fallback) ----------------------------------------------------------


def python_pdf(data: dict, tenant, logo: bytes | None = None) -> bytes:
    from reportlab.graphics.charts.barcharts import VerticalBarChart
    from reportlab.graphics.charts.legends import Legend
    from reportlab.graphics.charts.linecharts import HorizontalLineChart
    from reportlab.graphics.shapes import Drawing, String
    from reportlab.graphics.widgets.markers import makeMarker
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import landscape, letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import Image as Picture
    from reportlab.platypus import (
        KeepTogether,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    brand = colors.HexColor(f"#{accent(tenant)}")
    light = colors.HexColor("#F2F4F7")
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Title"], textColor=brand, alignment=0)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], textColor=brand, spaceBefore=14)
    body = styles["BodyText"]
    cell = ParagraphStyle("cell", parent=body, fontSize=8, leading=10)
    head = ParagraphStyle("head", parent=cell, textColor=colors.white, fontName="Helvetica-Bold")
    width = landscape(letter)[0] - 1.2 * inch

    def table(header, rows):
        if not rows:
            return Paragraph("Nothing to report.", body)
        data_rows = [[Paragraph(_escape(h), head) for h in header]] + [
            [Paragraph(_escape(v), cell) for v in row] for row in rows
        ]
        first = width * (0.34 if len(header) > 4 else 0.5)
        rest = (width - first) / (len(header) - 1)
        t = Table(data_rows, colWidths=[first] + [rest] * (len(header) - 1), repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), brand),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light]),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#D0D5DD")),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )
        return t

    def bar_chart(title, labels, series, names):
        drawing = Drawing(width, 200)
        chart = VerticalBarChart()
        chart.x, chart.y, chart.width, chart.height = 40, 40, width - 200, 130
        chart.data = series
        chart.categoryAxis.categoryNames = [label[:18] for label in labels]
        chart.categoryAxis.labels.fontSize = 7
        chart.valueAxis.valueMin, chart.valueAxis.valueMax = 0, 100
        chart.valueAxis.valueStep = 20
        palette = [brand, colors.HexColor("#98A2B3"), colors.HexColor("#F79009")]
        for index in range(len(series)):
            chart.bars[index].fillColor = palette[index % len(palette)]
        drawing.add(chart)
        legend = Legend()
        legend.x, legend.y = width - 140, 160
        legend.fontSize = 8
        legend.colorNamePairs = [(palette[i], names[i]) for i in range(len(names))]
        drawing.add(legend)
        drawing.add(String(0, 185, title, fontSize=10, fillColor=brand))
        return drawing

    heading = [
        Paragraph(_escape(data["tenant"]["name"]), h1),
        Paragraph("Compliance &amp; Competency Report", styles["Heading2"]),
        Paragraph(f"Period {_period(data)}. Compliance as of {_day(data['generatedAt'])}.", body),
    ]
    if logo:
        picture = Picture(io.BytesIO(logo))
        scale = min(2.2 * inch / picture.imageWidth, 0.9 * inch / picture.imageHeight)
        picture.drawWidth = picture.imageWidth * scale
        picture.drawHeight = picture.imageHeight * scale
        picture.hAlign = "RIGHT"
        banner = Table([[heading, picture]], colWidths=[width - 2.4 * inch, 2.4 * inch])
        banner.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (0, 0), 0),
                ]
            )
        )
        story = [banner]
    else:
        story = list(heading)
    story.append(Spacer(1, 12))
    tiles = kpis(data)
    tile_rows = [tiles[i : i + 3] for i in range(0, len(tiles), 3)]
    grid = [
        [
            Paragraph(
                f"<font size=8 color='#667085'>{_escape(label)}</font><br/>"
                f"<font size=18 color='#{accent(tenant)}'><b>{_escape(value)}</b></font><br/>"
                f"<font size=7 color='#667085'>{_escape(note)}</font>",
                ParagraphStyle("tile", parent=body, leading=20),
            )
            for label, value, note in row
        ]
        + [""] * (3 - len(row))
        for row in tile_rows
    ]
    scorecard = Table(grid, colWidths=[width / 3] * 3)
    scorecard.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#D0D5DD")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D0D5DD")),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(scorecard)

    courses = data["compliance"]["courses"][:12]
    if courses:
        story.append(Spacer(1, 12))
        story.append(
            bar_chart(
                "Compliance and completion by course (%)",
                [r["title"] for r in courses],
                [
                    [r["complianceRate"] for r in courses],
                    [r["completionRate"] for r in courses],
                ],
                ["Compliance", "Completion"],
            )
        )
    trends = data["trends"]
    if any(m["completions"] or m["quizAttempts"] for m in trends):
        drawing = Drawing(width, 200)
        chart = HorizontalLineChart()
        chart.x, chart.y, chart.width, chart.height = 40, 40, width - 200, 130
        chart.data = [
            [m["averageQuizScore"] for m in trends],
            [m["firstAttemptPassRate"] for m in trends],
        ]
        chart.categoryAxis.categoryNames = [_month(m["month"]) for m in trends]
        chart.categoryAxis.labels.fontSize = 7
        chart.valueAxis.valueMin, chart.valueAxis.valueMax = 0, 100
        chart.lines[0].strokeColor = brand
        chart.lines[1].strokeColor = colors.HexColor("#F79009")
        for index, colour in enumerate((brand, colors.HexColor("#F79009"))):
            chart.lines[index].symbol = makeMarker("FilledCircle")
            chart.lines[index].symbol.fillColor = colour
        drawing.add(chart)
        legend = Legend()
        legend.x, legend.y = width - 140, 160
        legend.fontSize = 8
        legend.colorNamePairs = [
            (brand, "Average attempt score"),
            (colors.HexColor("#F79009"), "First-attempt pass"),
        ]
        drawing.add(legend)
        drawing.add(String(0, 185, "Competency trend by month (%)", fontSize=10, fillColor=brand))
        story.append(drawing)
        story.append(
            KeepTogether(
                [
                    Paragraph("Completions by month", h2),
                    table(
                        ["Month", "Completions", "Quiz attempts", "Avg score", "First try"],
                        [
                            [
                                _month(m["month"]),
                                str(m["completions"]),
                                str(m["quizAttempts"]),
                                _pct(m["averageQuizScore"]),
                                _pct(m["firstAttemptPassRate"]),
                            ]
                            for m in trends
                        ],
                    ),
                ]
            )
        )

    for title, header, rows in tables(data):
        story.append(Paragraph(_escape(title), h2))
        story.append(table(header, rows))

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#667085"))
        canvas.drawString(
            0.6 * inch,
            0.4 * inch,
            f"{data['tenant']['name']} · Compliance & Competency Report · {_period(data)}",
        )
        canvas.drawRightString(landscape(letter)[0] - 0.6 * inch, 0.4 * inch, f"Page {doc.page}")
        canvas.restoreState()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(letter),
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.7 * inch,
        title=f"{data['tenant']['name']} Compliance & Competency Report",
        author="Soteria Forge",
    )
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()


def _escape(value) -> str:
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# --- PowerPoint (Python fallback) --------------------------------------------------


def python_pptx(data: dict, tenant, logo: bytes | None = None) -> bytes:
    from pptx import Presentation
    from pptx.chart.data import CategoryChartData
    from pptx.dml.color import RGBColor
    from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
    from pptx.util import Inches, Pt

    brand = RGBColor.from_string(accent(tenant))
    grey = RGBColor(0x66, 0x70, 0x85)
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    blank = deck.slide_layouts[6]

    def text(slide, value, left, top, width, height, size=14, bold=False, color=None):
        box = slide.shapes.add_textbox(left, top, width, height)
        frame = box.text_frame
        frame.word_wrap = True
        run = frame.paragraphs[0].add_run()
        run.text = value
        run.font.size = Pt(size)
        run.font.bold = bold
        if color is not None:
            run.font.color.rgb = color
        return box

    def titled(title):
        slide = deck.slides.add_slide(blank)
        bar = slide.shapes.add_shape(1, 0, 0, deck.slide_width, Inches(0.12))
        bar.fill.solid()
        bar.fill.fore_color.rgb = brand
        bar.line.fill.background()
        text(slide, title, Inches(0.5), Inches(0.3), Inches(12.3), Inches(0.8), 26, True, brand)
        text(
            slide,
            f"{data['tenant']['name']} · {_period(data)}",
            Inches(0.5),
            Inches(6.95),
            Inches(12.3),
            Inches(0.4),
            10,
            color=grey,
        )
        if logo:
            place(slide, Inches(12.83), Inches(0.25), Inches(1.6), Inches(0.7))
        return slide

    def place(slide, right, top, max_width, max_height):
        """The logo, fitted in a box whose top-right corner is (right, top)."""
        picture = slide.shapes.add_picture(io.BytesIO(logo), right, top)
        scale = min(max_width / picture.width, max_height / picture.height)
        picture.width = int(picture.width * scale)
        picture.height = int(picture.height * scale)
        picture.left = int(right - picture.width)

    # Title slide.
    slide = deck.slides.add_slide(blank)
    band = slide.shapes.add_shape(1, 0, Inches(2.4), deck.slide_width, Inches(2.6))
    band.fill.solid()
    band.fill.fore_color.rgb = brand
    band.line.fill.background()
    white = RGBColor(0xFF, 0xFF, 0xFF)
    if logo:
        place(slide, Inches(12.5), Inches(0.6), Inches(4), Inches(1.5))
    text(
        slide,
        data["tenant"]["name"],
        Inches(0.8),
        Inches(2.6),
        Inches(11.5),
        Inches(1),
        36,
        True,
        white,
    )
    text(
        slide,
        "Compliance & Competency Report",
        Inches(0.8),
        Inches(3.5),
        Inches(11.5),
        Inches(0.7),
        22,
        color=white,
    )
    text(
        slide,
        f"Period {_period(data)} · Compliance as of {_day(data['generatedAt'])}",
        Inches(0.8),
        Inches(4.2),
        Inches(11.5),
        Inches(0.5),
        14,
        color=white,
    )

    # Scorecard.
    slide = titled("Summary")
    tiles = kpis(data)
    for index, (label, value, note) in enumerate(tiles):
        col, row = index % 3, index // 3
        left, top = Inches(0.5 + col * 4.15), Inches(1.3 + row * 1.8)
        card = slide.shapes.add_shape(1, left, top, Inches(3.95), Inches(1.6))
        card.fill.solid()
        card.fill.fore_color.rgb = RGBColor(0xF2, 0xF4, 0xF7)
        card.line.fill.background()
        text(
            slide,
            label,
            left + Inches(0.2),
            top + Inches(0.1),
            Inches(3.6),
            Inches(0.4),
            12,
            color=grey,
        )
        text(
            slide,
            value,
            left + Inches(0.2),
            top + Inches(0.45),
            Inches(3.6),
            Inches(0.7),
            30,
            True,
            brand,
        )
        text(
            slide,
            note,
            left + Inches(0.2),
            top + Inches(1.1),
            Inches(3.6),
            Inches(0.4),
            10,
            color=grey,
        )

    def chart(title, kind, categories, series, number_format="0", percent=True):
        slide = titled(title)
        chart_data = CategoryChartData()
        chart_data.categories = categories
        for name, values in series:
            chart_data.add_series(name, values)
        frame = slide.shapes.add_chart(
            kind, Inches(0.5), Inches(1.2), Inches(12.3), Inches(5.6), chart_data
        )
        graph = frame.chart
        graph.has_title = False
        graph.has_legend = len(series) > 1
        axis = graph.value_axis
        axis.minimum_scale = 0
        if percent:
            axis.maximum_scale = 100
        else:
            axis.major_unit = max(
                1, round(max((v or 0 for _, vs in series for v in vs), default=1) / 5)
            )
        axis.tick_labels.number_format = "0"
        axis.tick_labels.number_format_is_linked = False
        if graph.has_legend:
            graph.legend.position = XL_LEGEND_POSITION.BOTTOM
            graph.legend.include_in_layout = False
        plot = graph.plots[0]
        plot.has_data_labels = True
        plot.data_labels.number_format = number_format
        plot.data_labels.number_format_is_linked = False
        plot.data_labels.font.size = Pt(10)
        palette = [brand, RGBColor(0x98, 0xA2, 0xB3), RGBColor(0xF7, 0x90, 0x09)]
        for index, item in enumerate(plot.series):
            if kind == XL_CHART_TYPE.LINE_MARKERS:
                item.format.line.color.rgb = palette[index % 3]
            else:
                item.format.fill.solid()
                item.format.fill.fore_color.rgb = palette[index % 3]
        return slide

    courses = data["compliance"]["courses"][:15]
    if courses:
        chart(
            "Compliance by course (%)",
            XL_CHART_TYPE.COLUMN_CLUSTERED,
            [r["title"] for r in courses],
            [
                ("Compliance", [r["complianceRate"] for r in courses]),
                ("Completion", [r["completionRate"] for r in courses]),
            ],
        )
    workforce = data["compliance"].get("workforce") or {}
    positions = [r for r in workforce.get("positions", []) if r["required"]][:15]
    if positions:
        chart(
            "Required training compliance by position (%)",
            XL_CHART_TYPE.COLUMN_CLUSTERED,
            [r["name"] for r in positions],
            [
                ("Compliance", [r["complianceRate"] for r in positions]),
                ("Completion", [r["completionRate"] for r in positions]),
            ],
        )
    practical = data["compliance"]["practical"]
    if practical and practical["certifications"]:
        chart(
            "Practical evaluations by status",
            XL_CHART_TYPE.BAR_CLUSTERED,
            ["Current", "Expiring", "Expired", "Needs practice"],
            [
                (
                    "Evaluations",
                    [
                        practical["current"],
                        practical["expiring"],
                        practical["expired"],
                        practical["needsPractice"],
                    ],
                )
            ],
            percent=False,
        )
    quizzes = data["competency"]["quizzes"][:15]
    if quizzes:
        chart(
            "Quiz performance (%)",
            XL_CHART_TYPE.COLUMN_CLUSTERED,
            [r["quizTitle"] for r in quizzes],
            [
                ("Average best score", [r["averageBestScore"] for r in quizzes]),
                ("Pass rate", [r["passRate"] for r in quizzes]),
                ("First-attempt pass", [r["firstAttemptPassRate"] for r in quizzes]),
            ],
        )
    trends = data["trends"]
    if any(m["completions"] or m["quizAttempts"] for m in trends):
        chart(
            "Completions by month",
            XL_CHART_TYPE.COLUMN_CLUSTERED,
            [_month(m["month"]) for m in trends],
            [("Completions", [m["completions"] for m in trends])],
            percent=False,
        )
        chart(
            "Competency trend by month (%)",
            XL_CHART_TYPE.LINE_MARKERS,
            [_month(m["month"]) for m in trends],
            [
                ("Average attempt score", [m["averageQuizScore"] for m in trends]),
                ("First-attempt pass", [m["firstAttemptPassRate"] for m in trends]),
            ],
        )

    for title, header, rows in tables(data):
        pages = [rows[i : i + SLIDE_ROWS] for i in range(0, len(rows), SLIDE_ROWS)] or [[]]
        shown = pages[:MAX_TABLE_SLIDES]
        for number, page in enumerate(shown, start=1):
            label = title if len(shown) == 1 else f"{title} ({number}/{len(shown)})"
            slide = titled(label)
            if not page:
                text(
                    slide,
                    "Nothing to report.",
                    Inches(0.5),
                    Inches(1.4),
                    Inches(12),
                    Inches(1),
                    16,
                    color=grey,
                )
                continue
            shape = slide.shapes.add_table(
                len(page) + 1,
                len(header),
                Inches(0.5),
                Inches(1.2),
                Inches(12.3),
                Inches(0.4 * (len(page) + 1)),
            )
            grid = shape.table
            first = Inches(12.3 * (0.34 if len(header) > 4 else 0.5))
            grid.columns[0].width = first
            for col in range(1, len(header)):
                grid.columns[col].width = int((Inches(12.3) - first) / (len(header) - 1))
            for col, value in enumerate(header):
                grid.cell(0, col).fill.solid()
                grid.cell(0, col).fill.fore_color.rgb = brand
                grid.cell(0, col).text = value
            for r, row in enumerate(page, start=1):
                for col, value in enumerate(row):
                    grid.cell(r, col).text = value
            for r in range(len(page) + 1):
                for col in range(len(header)):
                    for paragraph in grid.cell(r, col).text_frame.paragraphs:
                        for run in paragraph.runs:
                            run.font.size = Pt(11)
        if len(pages) > MAX_TABLE_SLIDES:
            omitted = len(rows) - MAX_TABLE_SLIDES * SLIDE_ROWS
            text(
                slide,
                f"{omitted} more rows are in the PDF and CSV exports.",
                Inches(0.5),
                Inches(6.5),
                Inches(12),
                Inches(0.4),
                11,
                color=grey,
            )

    buffer = io.BytesIO()
    deck.core_properties.title = f"{data['tenant']['name']} Compliance & Competency Report"
    deck.core_properties.author = "Soteria Forge"
    deck.save(buffer)
    return buffer.getvalue()


def to_zip(data: dict, tenant, logo: bytes | None = None) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(filename(data, "pdf"), to_pdf(data, tenant, logo))
        archive.writestr(filename(data, "pptx"), to_pptx(data, tenant, logo))
    return buffer.getvalue()
