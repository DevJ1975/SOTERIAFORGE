//! The client report as a 16:9 PowerPoint deck with native, editable charts.
//!
//! The package is written directly as Office Open XML. The theme, slide master, blank
//! layout and presentation properties in `ooxml/` come from python-pptx's default
//! template (MIT), the same parts the Python renderer produced.

use std::fmt::Write as _;

use crate::image::Logo;
use crate::report_pdf::scale;
use crate::spec::{Chart, ChartKind, Report, Section, Table};
use crate::zip::Zip;

const EMU_PER_INCH: f64 = 914_400.0;
const SLIDE_W: i64 = 12_192_000;
const SLIDE_H: i64 = 6_858_000;
const GREY: &str = "667085";
const LIGHT: &str = "F2F4F7";
const SLATE: &str = "98A2B3";
const ORANGE: &str = "F79009";
const GRID: &str = "E4E7EC";

const NS: &str = r#"xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main""#;
const REL_NS: &str = "http://schemas.openxmlformats.org/officeDocument/2006/relationships";
const XML_HEAD: &str = "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>\n";

fn emu(inches: f64) -> i64 {
    (inches * EMU_PER_INCH).round() as i64
}

/// Text made safe for XML: escaped, and without the control characters XML forbids.
fn esc(value: &str) -> String {
    let mut out = String::with_capacity(value.len());
    for c in value.chars() {
        match c {
            '&' => out.push_str("&amp;"),
            '<' => out.push_str("&lt;"),
            '>' => out.push_str("&gt;"),
            '"' => out.push_str("&quot;"),
            '\t' | '\n' | '\r' => out.push(' '),
            c if (c as u32) < 0x20 || c == '\u{FFFE}' || c == '\u{FFFF}' => {}
            c => out.push(c),
        }
    }
    out
}

fn accent_hex(value: &str) -> String {
    let v = value.trim().trim_start_matches('#');
    if v.len() == 6 && v.bytes().all(|b| b.is_ascii_hexdigit()) {
        v.to_ascii_uppercase()
    } else {
        "1F4E79".into()
    }
}

struct Slide {
    shapes: String,
    next_id: u32,
    /// (type, target) relationships after rId1, the layout.
    rels: Vec<(&'static str, String)>,
}

impl Slide {
    fn new() -> Slide {
        Slide {
            shapes: String::new(),
            next_id: 2,
            rels: Vec::new(),
        }
    }

    fn id(&mut self) -> u32 {
        let id = self.next_id;
        self.next_id += 1;
        id
    }

    fn rel(&mut self, kind: &'static str, target: String) -> String {
        self.rels.push((kind, target));
        format!("rId{}", self.rels.len() + 1)
    }

    fn rect(&mut self, x: i64, y: i64, w: i64, h: i64, fill: &str) {
        let id = self.id();
        let _ = write!(
            self.shapes,
            r#"<p:sp><p:nvSpPr><p:cNvPr id="{id}" name="Rectangle {id}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:solidFill><a:srgbClr val="{fill}"/></a:solidFill><a:ln><a:noFill/></a:ln></p:spPr><p:txBody><a:bodyPr rtlCol="0" anchor="ctr"/><a:lstStyle/><a:p><a:endParaRPr lang="en-US"/></a:p></p:txBody></p:sp>"#
        );
    }

    #[allow(clippy::too_many_arguments)]
    fn text(
        &mut self,
        x: i64,
        y: i64,
        w: i64,
        h: i64,
        value: &str,
        size: u32,
        bold: bool,
        color: &str,
    ) {
        let id = self.id();
        let b = u8::from(bold);
        let sz = size * 100;
        let _ = write!(
            self.shapes,
            r#"<p:sp><p:nvSpPr><p:cNvPr id="{id}" name="TextBox {id}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr><p:txBody><a:bodyPr wrap="square" rtlCol="0"><a:spAutoFit/></a:bodyPr><a:lstStyle/><a:p><a:r><a:rPr lang="en-US" sz="{sz}" b="{b}" dirty="0"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill></a:rPr><a:t>{}</a:t></a:r></a:p></p:txBody></p:sp>"#,
            esc(value)
        );
    }

    /// The logo fitted in a box whose top-right corner is (right, top).
    fn logo(&mut self, logo: &Logo, right: f64, top: f64, max_w: f64, max_h: f64) {
        let scale = (max_w / logo.width as f64).min(max_h / logo.height as f64);
        let (w, h) = (logo.width as f64 * scale, logo.height as f64 * scale);
        let rid = self.rel("image", "../media/image1.png".into());
        let id = self.id();
        let (x, y, cx, cy) = (emu(right - w), emu(top), emu(w), emu(h));
        let _ = write!(
            self.shapes,
            r#"<p:pic><p:nvPicPr><p:cNvPr id="{id}" name="Logo {id}" descr="Logo"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr><p:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill><p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>"#
        );
    }

    fn chart_frame(&mut self, chart_number: usize) {
        let rid = self.rel("chart", format!("../charts/chart{chart_number}.xml"));
        let id = self.id();
        let (x, y, w, h) = (emu(0.5), emu(1.2), emu(12.3), emu(5.6));
        let _ = write!(
            self.shapes,
            r#"<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="{id}" name="Chart {id}"/><p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr><p:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></p:xfrm><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart"><c:chart xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" r:id="{rid}"/></a:graphicData></a:graphic></p:graphicFrame>"#
        );
    }

    fn table(&mut self, header: &[String], rows: &[Vec<String>], accent: &str) {
        let id = self.id();
        let columns = header.len().max(1);
        let total = emu(12.3);
        let first = if columns == 1 {
            total
        } else {
            emu(12.3 * if columns > 4 { 0.34 } else { 0.5 })
        };
        let rest = if columns > 1 {
            (total - first) / (columns as i64 - 1)
        } else {
            0
        };
        let row_h = emu(0.4);
        let (x, y, h) = (emu(0.5), emu(1.2), row_h * (rows.len() as i64 + 1));
        let _ = write!(
            self.shapes,
            r#"<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="{id}" name="Table {id}"/><p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr><p:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{total}" cy="{h}"/></p:xfrm><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table"><a:tbl><a:tblPr firstRow="1" bandRow="1"/><a:tblGrid>"#
        );
        for col in 0..columns {
            let w = if col == 0 { first } else { rest };
            let _ = write!(self.shapes, r#"<a:gridCol w="{w}"/>"#);
        }
        self.shapes.push_str("</a:tblGrid>");
        let mut row = |values: &[String], fill: &str, color: &str, bold: bool| {
            let _ = write!(self.shapes, r#"<a:tr h="{row_h}">"#);
            for col in 0..columns {
                let value = values.get(col).map(String::as_str).unwrap_or("");
                let b = u8::from(bold);
                let run = if value.is_empty() {
                    r#"<a:endParaRPr lang="en-US" sz="1100"/>"#.to_string()
                } else {
                    format!(
                        r#"<a:r><a:rPr lang="en-US" sz="1100" b="{b}" dirty="0"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill></a:rPr><a:t>{}</a:t></a:r>"#,
                        esc(value)
                    )
                };
                let _ = write!(
                    self.shapes,
                    r#"<a:tc><a:txBody><a:bodyPr/><a:lstStyle/><a:p>{run}</a:p></a:txBody><a:tcPr anchor="ctr">{}<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill></a:tcPr></a:tc>"#,
                    BORDERS
                );
            }
            self.shapes.push_str("</a:tr>");
        };
        row(header, accent, "FFFFFF", true);
        for (i, values) in rows.iter().enumerate() {
            row(
                values,
                if i % 2 == 0 { "FFFFFF" } else { LIGHT },
                "1D2939",
                false,
            );
        }
        self.shapes
            .push_str("</a:tbl></a:graphicData></a:graphic></p:graphicFrame>");
    }

    fn xml(&self) -> String {
        format!(
            r#"{XML_HEAD}<p:sld {NS}><p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>{}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>"#,
            self.shapes
        )
    }

    fn rels_xml(&self) -> String {
        let mut out = format!(
            r#"{XML_HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{REL_NS}/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>"#
        );
        for (i, (kind, target)) in self.rels.iter().enumerate() {
            let _ = write!(
                out,
                r#"<Relationship Id="rId{}" Type="{REL_NS}/{kind}" Target="{target}"/>"#,
                i + 2
            );
        }
        out.push_str("</Relationships>");
        out
    }
}

/// Thin light borders on every table cell (lnL, lnR, lnT, lnB, in schema order).
const BORDERS: &str = r#"<a:lnL w="6350"><a:solidFill><a:srgbClr val="D0D5DD"/></a:solidFill></a:lnL><a:lnR w="6350"><a:solidFill><a:srgbClr val="D0D5DD"/></a:solidFill></a:lnR><a:lnT w="6350"><a:solidFill><a:srgbClr val="D0D5DD"/></a:solidFill></a:lnT><a:lnB w="6350"><a:solidFill><a:srgbClr val="D0D5DD"/></a:solidFill></a:lnB>"#;

struct Deck<'a> {
    report: &'a Report,
    logo: Option<&'a Logo>,
    accent: String,
    slides: Vec<Slide>,
    /// (chart XML, workbook bytes)
    charts: Vec<(String, Vec<u8>)>,
}

impl Deck<'_> {
    fn titled(&mut self, title: &str) -> Slide {
        let mut slide = Slide::new();
        slide.rect(0, 0, SLIDE_W, emu(0.12), &self.accent.clone());
        slide.text(
            emu(0.5),
            emu(0.3),
            emu(10.6),
            emu(0.8),
            title,
            26,
            true,
            &self.accent.clone(),
        );
        slide.text(
            emu(0.5),
            emu(6.95),
            emu(12.3),
            emu(0.4),
            &self.report.slide_footer,
            10,
            false,
            GREY,
        );
        if let Some(logo) = self.logo {
            slide.logo(logo, 12.83, 0.25, 1.6, 0.7);
        }
        slide
    }
}

pub fn render(report: &Report, logo: Option<&Logo>) -> Vec<u8> {
    let accent = accent_hex(&report.accent);
    let mut deck = Deck {
        report,
        logo,
        accent: accent.clone(),
        slides: Vec::new(),
        charts: Vec::new(),
    };

    // Title slide.
    let mut slide = Slide::new();
    slide.rect(0, emu(2.4), SLIDE_W, emu(2.6), &accent);
    if let Some(logo) = logo {
        slide.logo(logo, 12.5, 0.6, 4.0, 1.5);
    }
    slide.text(
        emu(0.8),
        emu(2.6),
        emu(11.5),
        emu(1.0),
        &report.heading,
        36,
        true,
        "FFFFFF",
    );
    slide.text(
        emu(0.8),
        emu(3.5),
        emu(11.5),
        emu(0.7),
        &report.subheading,
        22,
        false,
        "FFFFFF",
    );
    slide.text(
        emu(0.8),
        emu(4.2),
        emu(11.5),
        emu(0.5),
        &report.title_line,
        14,
        false,
        "FFFFFF",
    );
    deck.slides.push(slide);

    // Scorecard.
    let mut slide = deck.titled("Summary");
    for (index, tile) in report.tiles.iter().enumerate() {
        let (col, row) = ((index % 3) as f64, (index / 3) as f64);
        let (left, top) = (0.5 + col * 4.15, 1.3 + row * 1.8);
        slide.rect(emu(left), emu(top), emu(3.95), emu(1.6), LIGHT);
        slide.text(
            emu(left + 0.2),
            emu(top + 0.1),
            emu(3.6),
            emu(0.4),
            &tile.label,
            12,
            false,
            GREY,
        );
        slide.text(
            emu(left + 0.2),
            emu(top + 0.45),
            emu(3.6),
            emu(0.7),
            &tile.value,
            30,
            true,
            &accent,
        );
        slide.text(
            emu(left + 0.2),
            emu(top + 1.1),
            emu(3.6),
            emu(0.4),
            &tile.note,
            10,
            false,
            GREY,
        );
    }
    deck.slides.push(slide);

    for section in &report.pptx {
        match section {
            Section::Chart(chart) => {
                let mut slide = deck.titled(&chart.title);
                deck.charts
                    .push((chart_xml(chart, &accent), workbook(chart)));
                slide.chart_frame(deck.charts.len());
                deck.slides.push(slide);
            }
            Section::Table(table) => table_slides(&mut deck, table),
        }
    }
    package(deck)
}

fn table_slides(deck: &mut Deck, table: &Table) {
    let per = deck.report.slide_rows.max(1);
    let pages: Vec<&[Vec<String>]> = if table.rows.is_empty() {
        vec![&[]]
    } else {
        table.rows.chunks(per).collect()
    };
    let shown = pages.len().min(deck.report.max_table_slides.max(1));
    for (number, page) in pages.iter().take(shown).enumerate() {
        let label = if shown == 1 {
            table.title.clone()
        } else {
            format!("{} ({}/{})", table.title, number + 1, shown)
        };
        let mut slide = deck.titled(&label);
        if page.is_empty() {
            slide.text(
                emu(0.5),
                emu(1.4),
                emu(12.0),
                emu(1.0),
                "Nothing to report.",
                16,
                false,
                GREY,
            );
        } else {
            let accent = deck.accent.clone();
            slide.table(&table.header, page, &accent);
        }
        if number + 1 == shown && pages.len() > shown {
            let omitted = table.rows.len() - shown * per;
            let note = deck.report.more_rows.replace("{n}", &omitted.to_string());
            slide.text(
                emu(0.5),
                emu(6.5),
                emu(12.0),
                emu(0.4),
                &note,
                11,
                false,
                GREY,
            );
        }
        deck.slides.push(slide);
    }
}

/// Spreadsheet column letters: 0 -> A, 25 -> Z, 26 -> AA.
fn column(mut index: usize) -> String {
    let mut out = Vec::new();
    loop {
        out.push(b'A' + (index % 26) as u8);
        if index < 26 {
            break;
        }
        index = index / 26 - 1;
    }
    out.reverse();
    String::from_utf8(out).unwrap_or_default()
}

fn value_text(v: f64) -> String {
    if v.is_finite() {
        format!("{v}")
    } else {
        "0".into()
    }
}

fn chart_xml(chart: &Chart, accent: &str) -> String {
    let line = chart.kind == ChartKind::Line;
    let palette = if line {
        [accent, ORANGE, SLATE]
    } else {
        [accent, SLATE, ORANGE]
    };
    let n = chart.categories.len();
    let last_row = n + 1;
    let mut cats = format!(
        r#"<c:cat><c:strRef><c:f>Sheet1!$A$2:$A${last_row}</c:f><c:strCache><c:ptCount val="{n}"/>"#
    );
    for (i, c) in chart.categories.iter().enumerate() {
        let _ = write!(cats, r#"<c:pt idx="{i}"><c:v>{}</c:v></c:pt>"#, esc(c));
    }
    cats.push_str("</c:strCache></c:strRef></c:cat>");

    let mut series = String::new();
    for (s, ser) in chart.series.iter().enumerate() {
        let col = column(s + 1);
        let color = palette[s % palette.len()];
        let sp = if line {
            format!(
                r#"<c:spPr><a:ln w="28575" cap="rnd"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill><a:round/></a:ln></c:spPr><c:marker><c:symbol val="circle"/><c:size val="7"/><c:spPr><a:solidFill><a:srgbClr val="{color}"/></a:solidFill><a:ln><a:solidFill><a:srgbClr val="{color}"/></a:solidFill></a:ln></c:spPr></c:marker>"#
            )
        } else {
            format!(
                r#"<c:spPr><a:solidFill><a:srgbClr val="{color}"/></a:solidFill></c:spPr><c:invertIfNegative val="0"/>"#
            )
        };
        let _ = write!(
            series,
            r#"<c:ser><c:idx val="{s}"/><c:order val="{s}"/><c:tx><c:strRef><c:f>Sheet1!${col}$1</c:f><c:strCache><c:ptCount val="1"/><c:pt idx="0"><c:v>{}</c:v></c:pt></c:strCache></c:strRef></c:tx>{sp}{cats}<c:val><c:numRef><c:f>Sheet1!${col}$2:${col}${last_row}</c:f><c:numCache><c:formatCode>General</c:formatCode><c:ptCount val="{n}"/>"#,
            esc(&ser.name)
        );
        for (i, v) in ser.values.iter().enumerate().take(n) {
            if let Some(v) = v {
                let _ = write!(
                    series,
                    r#"<c:pt idx="{i}"><c:v>{}</c:v></c:pt>"#,
                    value_text(*v)
                );
            }
        }
        series.push_str("</c:numCache></c:numRef></c:val>");
        if line {
            series.push_str(r#"<c:smooth val="0"/>"#);
        }
        series.push_str("</c:ser>");
    }

    let labels = r#"<c:dLbls><c:numFmt formatCode="0" sourceLinked="0"/><c:spPr><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr><c:txPr><a:bodyPr/><a:lstStyle/><a:p><a:pPr><a:defRPr sz="1000"><a:solidFill><a:srgbClr val="475467"/></a:solidFill></a:defRPr></a:pPr><a:endParaRPr lang="en-US"/></a:p></c:txPr><c:showLegendKey val="0"/><c:showVal val="1"/><c:showCatName val="0"/><c:showSerName val="0"/><c:showPercent val="0"/><c:showBubbleSize val="0"/></c:dLbls>"#;
    let (cat_pos, val_pos) = if chart.kind == ChartKind::Bar {
        ("l", "b")
    } else {
        ("b", "l")
    };
    let plot = if line {
        format!(
            r#"<c:lineChart><c:grouping val="standard"/><c:varyColors val="0"/>{series}{labels}<c:marker val="1"/><c:axId val="50010"/><c:axId val="50020"/></c:lineChart>"#
        )
    } else {
        let dir = if chart.kind == ChartKind::Bar {
            "bar"
        } else {
            "col"
        };
        format!(
            r#"<c:barChart><c:barDir val="{dir}"/><c:grouping val="clustered"/><c:varyColors val="0"/>{series}{labels}<c:gapWidth val="80"/><c:axId val="50010"/><c:axId val="50020"/></c:barChart>"#
        )
    };
    let (max, unit) = if chart.percent {
        (100.0, 20.0)
    } else {
        let top = chart
            .series
            .iter()
            .flat_map(|s| s.values.iter().flatten())
            .fold(0.0f64, |a, &b| a.max(b));
        scale(top)
    };
    let tick_text = r#"<c:txPr><a:bodyPr/><a:lstStyle/><a:p><a:pPr><a:defRPr sz="1100"><a:solidFill><a:srgbClr val="667085"/></a:solidFill></a:defRPr></a:pPr><a:endParaRPr lang="en-US"/></a:p></c:txPr>"#;
    let axis_line = r#"<c:spPr><a:ln w="9525"><a:solidFill><a:srgbClr val="98A2B3"/></a:solidFill></a:ln></c:spPr>"#;
    let legend = if chart.series.len() > 1 {
        r#"<c:legend><c:legendPos val="b"/><c:overlay val="0"/></c:legend>"#
    } else {
        ""
    };
    format!(
        r#"{XML_HEAD}<c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><c:date1904 val="0"/><c:roundedCorners val="0"/><c:chart><c:autoTitleDeleted val="1"/><c:plotArea><c:layout/>{plot}<c:catAx><c:axId val="50010"/><c:scaling><c:orientation val="{orient}"/></c:scaling><c:delete val="0"/><c:axPos val="{cat_pos}"/><c:numFmt formatCode="General" sourceLinked="0"/><c:majorTickMark val="none"/><c:minorTickMark val="none"/><c:tickLblPos val="nextTo"/>{axis_line}{tick_text}<c:crossAx val="50020"/><c:crosses val="autoZero"/><c:auto val="1"/><c:lblAlgn val="ctr"/><c:lblOffset val="100"/><c:noMultiLvlLbl val="0"/></c:catAx><c:valAx><c:axId val="50020"/><c:scaling><c:orientation val="minMax"/><c:max val="{max}"/><c:min val="0"/></c:scaling><c:delete val="0"/><c:axPos val="{val_pos}"/><c:majorGridlines><c:spPr><a:ln w="6350"><a:solidFill><a:srgbClr val="{GRID}"/></a:solidFill></a:ln></c:spPr></c:majorGridlines><c:numFmt formatCode="0" sourceLinked="0"/><c:majorTickMark val="none"/><c:minorTickMark val="none"/><c:tickLblPos val="nextTo"/><c:spPr><a:ln><a:noFill/></a:ln></c:spPr>{tick_text}<c:crossAx val="50010"/><c:crosses val="autoZero"/><c:crossBetween val="between"/><c:majorUnit val="{unit}"/></c:valAx></c:plotArea>{legend}<c:plotVisOnly val="1"/><c:dispBlanksAs val="gap"/></c:chart><c:txPr><a:bodyPr/><a:lstStyle/><a:p><a:pPr><a:defRPr sz="1200"/></a:pPr><a:endParaRPr lang="en-US"/></a:p></c:txPr><c:externalData r:id="rId1"><c:autoUpdate val="0"/></c:externalData></c:chartSpace>"#,
        // Horizontal bars read top-down in category order.
        orient = if chart.kind == ChartKind::Bar {
            "maxMin"
        } else {
            "minMax"
        },
    )
}

/// The chart's data as an .xlsx, so "Edit Data" works in PowerPoint.
fn workbook(chart: &Chart) -> Vec<u8> {
    let cell_text = |r: usize, c: usize, v: &str| {
        format!(
            r#"<c r="{}{r}" t="inlineStr"><is><t xml:space="preserve">{}</t></is></c>"#,
            column(c),
            esc(v)
        )
    };
    let mut rows = String::from(r#"<row r="1">"#);
    for (s, ser) in chart.series.iter().enumerate() {
        rows.push_str(&cell_text(1, s + 1, &ser.name));
    }
    rows.push_str("</row>");
    for (i, category) in chart.categories.iter().enumerate() {
        let r = i + 2;
        let _ = write!(rows, r#"<row r="{r}">"#);
        rows.push_str(&cell_text(r, 0, category));
        for (s, ser) in chart.series.iter().enumerate() {
            if let Some(Some(v)) = ser.values.get(i) {
                let _ = write!(
                    rows,
                    r#"<c r="{}{r}"><v>{}</v></c>"#,
                    column(s + 1),
                    value_text(*v)
                );
            }
        }
        rows.push_str("</row>");
    }
    let sheet = format!(
        r#"{XML_HEAD}<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{rows}</sheetData></worksheet>"#
    );
    let mut zip = Zip::new();
    zip.add("[Content_Types].xml", format!(r#"{XML_HEAD}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>"#).as_bytes());
    zip.add("_rels/.rels", format!(r#"{XML_HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{REL_NS}/officeDocument" Target="xl/workbook.xml"/></Relationships>"#).as_bytes());
    zip.add("xl/workbook.xml", format!(r#"{XML_HEAD}<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="{REL_NS}"><sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>"#).as_bytes());
    zip.add("xl/_rels/workbook.xml.rels", format!(r#"{XML_HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{REL_NS}/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="{REL_NS}/styles" Target="styles.xml"/></Relationships>"#).as_bytes());
    zip.add("xl/styles.xml", format!(r#"{XML_HEAD}<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/></cellXfs></styleSheet>"#).as_bytes());
    zip.add("xl/worksheets/sheet1.xml", sheet.as_bytes());
    zip.finish()
}

fn package(deck: Deck) -> Vec<u8> {
    let report = deck.report;
    let slides = deck.slides.len();
    let charts = deck.charts.len();
    let mut zip = Zip::new();

    let mut types = format!(
        r#"{XML_HEAD}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/><Default Extension="xlsx" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"/><Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/><Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/><Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/><Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/><Override PartName="/ppt/presProps.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presProps+xml"/><Override PartName="/ppt/viewProps.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.viewProps+xml"/><Override PartName="/ppt/tableStyles.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.tableStyles+xml"/><Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/><Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>"#
    );
    for i in 1..=slides {
        let _ = write!(
            types,
            r#"<Override PartName="/ppt/slides/slide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>"#
        );
    }
    for i in 1..=charts {
        let _ = write!(
            types,
            r#"<Override PartName="/ppt/charts/chart{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.drawingml.chart+xml"/>"#
        );
    }
    types.push_str("</Types>");
    zip.add("[Content_Types].xml", types.as_bytes());

    zip.add("_rels/.rels", format!(r#"{XML_HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{REL_NS}/officeDocument" Target="ppt/presentation.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/><Relationship Id="rId3" Type="{REL_NS}/extended-properties" Target="docProps/app.xml"/></Relationships>"#).as_bytes());
    zip.add("docProps/core.xml", format!(r#"{XML_HEAD}<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><dc:title>{}</dc:title><dc:creator>{}</dc:creator></cp:coreProperties>"#, esc(&report.title), esc(&report.author)).as_bytes());
    zip.add("docProps/app.xml", format!(r#"{XML_HEAD}<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"><Application>Soteria Forge</Application><Slides>{slides}</Slides></Properties>"#).as_bytes());

    let mut ids = String::new();
    let mut rels = format!(
        r#"{XML_HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{REL_NS}/slideMaster" Target="slideMasters/slideMaster1.xml"/><Relationship Id="rId2" Type="{REL_NS}/presProps" Target="presProps.xml"/><Relationship Id="rId3" Type="{REL_NS}/viewProps" Target="viewProps.xml"/><Relationship Id="rId4" Type="{REL_NS}/theme" Target="theme/theme1.xml"/><Relationship Id="rId5" Type="{REL_NS}/tableStyles" Target="tableStyles.xml"/>"#
    );
    for i in 1..=slides {
        let _ = write!(ids, r#"<p:sldId id="{}" r:id="rId{}"/>"#, 255 + i, i + 5);
        let _ = write!(
            rels,
            r#"<Relationship Id="rId{}" Type="{REL_NS}/slide" Target="slides/slide{i}.xml"/>"#,
            i + 5
        );
    }
    rels.push_str("</Relationships>");
    zip.add(
        "ppt/presentation.xml",
        format!(r#"{XML_HEAD}<p:presentation {NS} saveSubsetFonts="1"><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst><p:sldIdLst>{ids}</p:sldIdLst><p:sldSz cx="{SLIDE_W}" cy="{SLIDE_H}"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>"#).as_bytes(),
    );
    zip.add("ppt/_rels/presentation.xml.rels", rels.as_bytes());
    zip.add(
        "ppt/slideMasters/slideMaster1.xml",
        include_bytes!("../ooxml/slideMaster1.xml"),
    );
    zip.add("ppt/slideMasters/_rels/slideMaster1.xml.rels", format!(r#"{XML_HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{REL_NS}/slideLayout" Target="../slideLayouts/slideLayout1.xml"/><Relationship Id="rId2" Type="{REL_NS}/theme" Target="../theme/theme1.xml"/></Relationships>"#).as_bytes());
    zip.add(
        "ppt/slideLayouts/slideLayout1.xml",
        include_bytes!("../ooxml/slideLayout1.xml"),
    );
    zip.add("ppt/slideLayouts/_rels/slideLayout1.xml.rels", format!(r#"{XML_HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{REL_NS}/slideMaster" Target="../slideMasters/slideMaster1.xml"/></Relationships>"#).as_bytes());
    zip.add(
        "ppt/theme/theme1.xml",
        include_bytes!("../ooxml/theme1.xml"),
    );
    zip.add(
        "ppt/presProps.xml",
        include_bytes!("../ooxml/presProps.xml"),
    );
    zip.add(
        "ppt/viewProps.xml",
        include_bytes!("../ooxml/viewProps.xml"),
    );
    zip.add(
        "ppt/tableStyles.xml",
        include_bytes!("../ooxml/tableStyles.xml"),
    );
    if let Some(logo) = deck.logo {
        zip.add("ppt/media/image1.png", &logo.png);
    }
    for (i, slide) in deck.slides.iter().enumerate() {
        let n = i + 1;
        zip.add(&format!("ppt/slides/slide{n}.xml"), slide.xml().as_bytes());
        zip.add(
            &format!("ppt/slides/_rels/slide{n}.xml.rels"),
            slide.rels_xml().as_bytes(),
        );
    }
    for (i, (xml, book)) in deck.charts.iter().enumerate() {
        let n = i + 1;
        zip.add(&format!("ppt/charts/chart{n}.xml"), xml.as_bytes());
        zip.add(&format!("ppt/charts/_rels/chart{n}.xml.rels"), format!(r#"{XML_HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{REL_NS}/package" Target="../embeddings/Microsoft_Excel_Sheet{n}.xlsx"/></Relationships>"#).as_bytes());
        zip.add(
            &format!("ppt/embeddings/Microsoft_Excel_Sheet{n}.xlsx"),
            book,
        );
    }
    zip.finish()
}

#[cfg(test)]
mod tests {
    use super::{column, esc};

    #[test]
    fn column_letters() {
        assert_eq!(column(0), "A");
        assert_eq!(column(25), "Z");
        assert_eq!(column(26), "AA");
        assert_eq!(column(27), "AB");
    }

    #[test]
    fn escapes_and_drops_control_characters() {
        assert_eq!(esc("A & <B> \"c\"\u{1}"), "A &amp; &lt;B&gt; &quot;c&quot;");
    }
}
