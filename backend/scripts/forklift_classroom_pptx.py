"""Build the trainer's PowerPoint for "Forklift Operator: Classroom (Warehouse)".

    cd backend && uv run --with python-pptx python scripts/forklift_classroom_pptx.py OUT.pptx

The same ten modules and slide outline as the SCORM decks (apps/standards/slides), in the
Soteria Forge brand, 16:9, with speaker notes holding the discussion prompts and trainer
tips. python-pptx is not a backend dependency: `uv run --with` puts it in a throwaway
environment. Text boxes are sized from the text (see `fit`), so nothing overflows.
"""

import argparse
import math
import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.util import Emu, Inches, Pt

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from apps.standards.slides.forklift import (  # noqa: E402
    COURSE_TITLE,
    DATA_DIR,
    DOES_NOT_CERTIFY,
    deck_specs,
    load_quiz,
)

KIT = BACKEND.parent / "materials" / "soteria-forge-design-kit" / "logo" / "png"
LOGO_DARK = KIT / "forge-lockup-horizontal-on-dark.png"
LOGO_LIGHT = KIT / "forge-lockup-horizontal-on-light.png"

CHARCOAL = RGBColor(0x1B, 0x1E, 0x23)
EMBER = RGBColor(0xDC, 0x48, 0x1B)
EMBER_TEXT = RGBColor(0xB3, 0x3A, 0x12)
EMBER_SOFT = RGBColor(0xFF, 0xF1, 0xEB)
CREAM = RGBColor(0xF6, 0xF3, 0xEC)
INK_2 = RGBColor(0x4B, 0x55, 0x63)
GOLD = RGBColor(0xFF, 0xC7, 0x74)
LINE = RGBColor(0xE6, 0xE1, 0xD8)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Inter"

W, H = Inches(13.333), Inches(7.5)
MARGIN = Inches(0.8)
# Inter's average advance is about 0.52 em for sentence text (bold a little wider).
CHAR_EM = {False: 0.52, True: 0.56}
LINE_EM = 1.22


def fit(text: str, width_in: float, height_in: float, top: int, low: int, bold=False) -> int:
    """The largest point size (top..low) at which `text` wraps into the box."""
    for size in range(top, low - 1, -1):
        if lines_needed(text, width_in, size, bold) * size * LINE_EM / 72 <= height_in:
            return size
    raise ValueError(f"Text does not fit at {low} pt: {text[:60]}...")


def lines_needed(text: str, width_in: float, size: int, bold=False) -> int:
    per_line = max(1, int(width_in * 72 / (size * CHAR_EM[bold])))
    total = 0
    for paragraph in text.split("\n"):
        line, count = 0, 1
        for word in paragraph.split():
            need = len(word) + (1 if line else 0)
            if line + need > per_line:
                count += 1 + (len(word) - 1) // per_line
                line = len(word) % per_line or per_line
            else:
                line += need
        total += count
    return total


class Builder:
    def __init__(self):
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = W, H
        self.blank = self.prs.slide_layouts[6]
        self.boxes: list[tuple[str, float, float, int, bool]] = []

    def slide(self, dark: bool, notes: str):
        slide = self.prs.slides.add_slide(self.blank)
        fill = slide.background.fill
        fill.solid()
        fill.fore_color.rgb = CHARCOAL if dark else CREAM
        slide.notes_slide.notes_text_frame.text = notes
        return slide

    def text(
        self,
        slide,
        text,
        left,
        top,
        width,
        height,
        *,
        size,
        color,
        bold=False,
        anchor=MSO_ANCHOR.TOP,
        caps=False,
        spacing=None,
        fit_to=None,
    ):
        if fit_to:
            size = fit(text, width, height, size, fit_to, bold)
        self.boxes.append((text, width, height, size, bold))
        box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
        frame = box.text_frame
        frame.word_wrap = True
        frame.auto_size = MSO_AUTO_SIZE.NONE
        frame.vertical_anchor = anchor
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
        for i, line in enumerate(text.split("\n")):
            para = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
            para.line_spacing = 1.1
            if spacing:
                para.space_after = Pt(spacing)
            run = para.add_run()
            run.text = line.upper() if caps else line
            run.font.name = FONT
            run.font.size = Pt(size)
            run.font.bold = bold
            run.font.color.rgb = color
        return box

    def rect(self, slide, left, top, width, height, color, shape=MSO_SHAPE.RECTANGLE, line=None):
        box = slide.shapes.add_shape(
            shape, Inches(left), Inches(top), Inches(width), Inches(height)
        )
        box.fill.solid()
        box.fill.fore_color.rgb = color
        if line:
            box.line.color.rgb = line
            box.line.width = Pt(1)
        else:
            box.line.fill.background()
        box.shadow.inherit = False
        return box

    def pill(self, slide, text, left, top, size=16):
        width = len(text) * size * CHAR_EM[True] / 72 + 0.6
        box = self.rect(
            slide, left, top, width, size * 2.1 / 72, EMBER_SOFT, MSO_SHAPE.ROUNDED_RECTANGLE
        )
        box.adjustments[0] = 0.5
        frame = box.text_frame
        frame.margin_left = frame.margin_right = Inches(0.3)
        frame.margin_top = frame.margin_bottom = 0
        frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        para = frame.paragraphs[0]
        para.alignment = PP_ALIGN.LEFT
        run = para.add_run()
        run.text = text
        run.font.name, run.font.size, run.font.bold = FONT, Pt(size), True
        run.font.color.rgb = EMBER_TEXT
        self.boxes.append((text, width - 0.6, size * 2.1 / 72, size, True))

    def kicker(self, slide, text, dark, top=0.75):
        self.text(
            slide,
            text,
            0.8,
            top,
            11.7,
            0.35,
            size=14,
            bold=True,
            caps=True,
            color=GOLD if dark else EMBER_TEXT,
        )

    def bar(self, slide, top):
        self.rect(slide, 0.8, top, 0.95, 0.07, EMBER, MSO_SHAPE.ROUNDED_RECTANGLE)

    def foot(self, slide, label, dark):
        logo = LOGO_DARK if dark else LOGO_LIGHT
        slide.shapes.add_picture(str(logo), Inches(0.8), Inches(6.85), height=Inches(0.3))
        self.text(slide, label, 5.0, 6.88, 7.53, 0.3, size=10, color=CREAM if dark else INK_2)
        slide.shapes[-1].text_frame.paragraphs[0].alignment = PP_ALIGN.RIGHT

    def lockup(self, slide, top=0.6):
        slide.shapes.add_picture(str(LOGO_DARK), Inches(0.8), Inches(top), height=Inches(0.62))


def notes_for(spec: dict, focus: str) -> str:
    prompts = "\n".join(f"{i}. {q}" for i, q in enumerate(spec["discuss"], 1))
    tips = "\n".join(f"- {t}" for t in spec["tips"])
    return (
        f"{focus}\n\nDiscussion prompts (live class):\n{prompts}\n\nTrainer tips:\n{tips}\n\n"
        f"OSHA: {spec['osha']}"
    )


def build(out: Path) -> Presentation:
    b = Builder()
    specs = deck_specs(DATA_DIR)
    quiz = load_quiz(DATA_DIR)
    total, passing = len(quiz["questions"]), quiz["passCount"]
    quiz_line = f"{total} questions, pass mark {passing}/{total}"

    # Course opening.
    s = b.slide(
        True,
        "Welcome the group. Explain the format: ten live classroom modules, a "
        "knowledge quiz, then practical training and an evaluation on site, on the "
        "truck.\n\n" + DOES_NOT_CERTIFY,
    )
    b.lockup(s)
    b.kicker(s, "Instructor-led course", True, top=2.3)
    b.text(s, COURSE_TITLE, 0.8, 2.75, 11.7, 1.9, size=50, bold=True, color=CREAM, fit_to=36)
    b.bar(s, 4.75)
    b.text(
        s,
        "Classroom online, live. Practical training and evaluation on site, on your truck.",
        0.8,
        5.05,
        11.0,
        1.0,
        size=22,
        color=CREAM,
        fit_to=16,
    )

    s = b.slide(
        False,
        "Walk through the course map. Ask who has driven a forklift before "
        "and on which truck types.\n\n" + DOES_NOT_CERTIFY,
    )
    b.kicker(s, "Course map", False)
    b.text(
        s,
        "Ten warehouse modules, then the knowledge quiz",
        0.8,
        1.2,
        11.7,
        0.7,
        size=30,
        bold=True,
        color=CHARCOAL,
        fit_to=22,
    )
    left = [f"{sp['n']:02d}  {sp['name']}" for sp in specs[:5]]
    right = [f"{sp['n']:02d}  {sp['name']}" for sp in specs[5:]]
    b.text(s, "\n".join(left), 0.8, 2.2, 5.6, 3.2, size=22, color=CHARCOAL, spacing=8, fit_to=16)
    b.text(s, "\n".join(right), 6.9, 2.2, 5.6, 3.2, size=22, color=CHARCOAL, spacing=8, fit_to=16)
    b.text(
        s,
        f"Knowledge quiz: {quiz_line}. Then practical training and a "
        "workplace evaluation on the truck you will drive.",
        0.8,
        5.55,
        11.7,
        0.9,
        size=18,
        color=INK_2,
        fit_to=14,
    )
    b.foot(s, COURSE_TITLE, False)

    for spec in specs:
        label = f"Module {spec['n']:02d} · {spec['name']}"
        foot = f"{COURSE_TITLE} · {label}"

        s = b.slide(True, notes_for(spec, f"Objective: {spec['objective']}"))
        b.lockup(s)
        b.kicker(s, COURSE_TITLE, True, top=2.3)
        b.text(s, label, 0.8, 2.75, 11.7, 1.9, size=50, bold=True, color=CREAM, fit_to=34)
        b.bar(s, 4.75)
        b.text(
            s,
            f"Live classroom · about {spec['minutes']} minutes. The practical part is "
            "done on site, on the truck, with your trainer.",
            0.8,
            5.05,
            11.0,
            1.0,
            size=22,
            color=CREAM,
            fit_to=16,
        )

        s = b.slide(
            False,
            notes_for(
                spec, f"Read the objective aloud and point to the OSHA reference: {spec['osha']}."
            ),
        )
        b.kicker(s, "Objective", False)
        b.text(
            s,
            spec["objective"],
            0.8,
            2.0,
            11.0,
            2.4,
            size=40,
            bold=True,
            color=CHARCOAL,
            anchor=MSO_ANCHOR.BOTTOM,
            fit_to=26,
        )
        b.pill(s, spec["osha"], 0.8, 4.7)
        b.foot(s, foot, False)

        count = len(spec["teach"])
        for i, text in enumerate(spec["teach"]):
            figures = spec["images"].get(i, [])
            s = b.slide(False, notes_for(spec, f"Rule {i + 1} of {count}: {text}"))
            b.kicker(s, f"Rule {i + 1} of {count}", False)
            if figures:
                b.text(
                    s,
                    text,
                    0.8,
                    1.5,
                    5.2,
                    4.9,
                    size=30,
                    color=CHARCOAL,
                    anchor=MSO_ANCHOR.MIDDLE,
                    fit_to=18,
                )
                top = 1.45 if len(figures) == 1 else 1.3
                img_w = 6.2 if len(figures) == 1 else 4.0
                for name, caption in figures:
                    img_h = img_w * 9 / 16
                    b.rect(
                        s,
                        6.35,
                        top,
                        img_w + 0.3,
                        img_h + 0.75,
                        WHITE,
                        MSO_SHAPE.ROUNDED_RECTANGLE,
                        line=LINE,
                    ).adjustments[0] = 0.04
                    pic = s.shapes.add_picture(
                        str(DATA_DIR / "images" / f"{name}.jpg"),
                        Inches(6.5),
                        Inches(top + 0.15),
                        width=Inches(img_w),
                    )
                    pic._element.nvPicPr.cNvPr.set("descr", caption)  # alt text
                    b.text(
                        s,
                        caption,
                        6.5,
                        top + 0.25 + img_h,
                        img_w,
                        0.4,
                        size=12,
                        color=INK_2,
                        fit_to=10,
                    )
                    top += img_h + 0.95
            else:
                b.text(
                    s,
                    text,
                    0.8,
                    1.5,
                    11.0,
                    4.9,
                    size=36,
                    color=CHARCOAL,
                    anchor=MSO_ANCHOR.MIDDLE,
                    fit_to=22,
                )
            b.foot(s, foot, False)

        s = b.slide(
            True,
            notes_for(
                spec,
                "Know the hazard: let the room say what goes wrong before you show this slide.",
            ),
        )
        b.kicker(s, "Know the hazard", True)
        b.rect(s, 0.8, 2.0, 0.1, 3.0, EMBER)
        b.text(
            s,
            spec["hazard"],
            1.2,
            2.0,
            10.9,
            3.0,
            size=30,
            color=CREAM,
            anchor=MSO_ANCHOR.MIDDLE,
            fit_to=20,
        )
        b.foot(s, foot, True)

        s = b.slide(
            False,
            notes_for(
                spec,
                "Discussion: give the group a minute per question. "
                "Ask learners to answer about their own site.",
            ),
        )
        b.kicker(s, "Discuss: live class", False)
        b.text(
            s,
            "Talk it through with your group",
            0.8,
            1.25,
            11.7,
            0.7,
            size=32,
            bold=True,
            color=CHARCOAL,
            fit_to=24,
        )
        questions = "\n".join(f"{i}.  {q}" for i, q in enumerate(spec["discuss"], 1))
        b.text(s, questions, 0.8, 2.25, 11.5, 4.2, size=26, color=CHARCOAL, spacing=14, fit_to=18)
        b.foot(s, foot, False)

        s = b.slide(
            False,
            notes_for(
                spec,
                "On your truck: this is done on site with the "
                f"trainer, not in class. Task: {spec['real']}",
            ),
        )
        b.kicker(s, "On your truck", False)
        b.text(
            s,
            spec["real"],
            0.8,
            1.6,
            11.0,
            3.0,
            size=36,
            bold=True,
            color=CHARCOAL,
            anchor=MSO_ANCHOR.BOTTOM,
            fit_to=24,
        )
        b.pill(s, "Done on site with your trainer, not in class", 0.8, 4.9)
        b.foot(s, foot, False)

        s = b.slide(True, notes_for(spec, f"Wrap up. Next: {spec['next']}."))
        b.lockup(s)
        b.kicker(s, "End of module", True, top=2.3)
        b.text(s, label, 0.8, 2.75, 11.7, 1.5, size=46, bold=True, color=CREAM, fit_to=32)
        b.bar(s, 4.35)
        b.text(s, f"Next: {spec['next']}", 0.8, 4.6, 11.0, 0.6, size=24, color=CREAM, fit_to=18)
        b.text(s, DOES_NOT_CERTIFY, 0.8, 5.35, 10.5, 1.0, size=16, color=CREAM, fit_to=12)

    s = b.slide(
        True,
        f"Close the course. Remind learners of the knowledge quiz ({quiz_line}) "
        "and that the practical training and evaluation happen on site.\n\n" + DOES_NOT_CERTIFY,
    )
    b.lockup(s)
    b.kicker(s, "Next steps", True, top=2.3)
    b.text(
        s,
        "Knowledge quiz, then the truck",
        0.8,
        2.75,
        11.7,
        1.2,
        size=46,
        bold=True,
        color=CREAM,
        fit_to=32,
    )
    b.bar(s, 4.05)
    b.text(
        s,
        f"1. Knowledge quiz: {quiz_line}.\n2. Practical training on "
        "the truck you will drive.\n3. Evaluation in your workplace by your trainer.",
        0.8,
        4.3,
        11.0,
        1.6,
        size=22,
        color=CREAM,
        spacing=6,
        fit_to=16,
    )
    b.text(s, DOES_NOT_CERTIFY, 0.8, 6.15, 11.0, 0.8, size=14, color=CREAM, fit_to=11)

    b.prs.save(out)
    return b


def check(out: Path, builder: Builder) -> None:
    """Re-open the file and confirm every text box still fits at its final size."""
    prs = Presentation(out)
    assert prs.slide_width == W and prs.slide_height == H
    for text, width, height, size, bold in builder.boxes:
        need = lines_needed(text, width, size, bold) * size * LINE_EM / 72
        assert need <= height + 0.01 or math.isclose(need, height), (text[:50], size)
    for i, slide in enumerate(prs.slides, 1):
        assert slide.has_notes_slide and slide.notes_slide.notes_text_frame.text, i
        for shape in slide.shapes:
            assert shape.left >= 0 and shape.top >= 0, (i, shape.name)
            assert shape.left + shape.width <= W + Emu(1), (i, shape.name)
            assert shape.top + shape.height <= H + Emu(1), (i, shape.name)
    print(f"{out}: {len(prs.slides)} slides, {len(builder.boxes)} text boxes fit")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    check(args.out, build(args.out))
