//! The client report as a landscape US Letter PDF.

use crate::image::Logo;
use crate::pdf::{self, Align, Pen, Rgb, GREY, INK, LIGHT, RULE, WHITE};
use crate::spec::{Chart, ChartKind, Report, Section, Table};
use crate::text::{encode, fit, wrap, Font};

const PAGE_W: f32 = 792.0;
const PAGE_H: f32 = 612.0;
const MARGIN: f32 = 43.2;
const BOTTOM: f32 = 50.4;
const TOP: f32 = PAGE_H - MARGIN;
const WIDTH: f32 = PAGE_W - 2.0 * MARGIN;

const ORANGE: Rgb = Rgb::hex(0xF79009);
const SLATE: Rgb = Rgb::hex(0x98A2B3);
const GRID: Rgb = Rgb::hex(0xE4E7EC);

// Table text.
const CELL_SIZE: f32 = 8.0;
const CELL_LEADING: f32 = 10.0;
const CELL_PAD_X: f32 = 6.0;
const CELL_PAD_Y: f32 = 3.0;

// Section heading: space above, the line, space below.
const H2_SIZE: f32 = 14.0;
const H2_HEIGHT: f32 = 14.0 + 18.0 + 4.0;

struct Layout {
    pages: Vec<Pen>,
    pen: Pen,
    y: f32,
    accent: Rgb,
}

impl Layout {
    fn new_page(&mut self) {
        let done = std::mem::replace(&mut self.pen, Pen::new());
        self.pages.push(done);
        self.y = TOP;
    }

    /// Start a new page unless `height` still fits on this one.
    fn need(&mut self, height: f32) {
        if self.y - height < BOTTOM && self.y < TOP {
            self.new_page();
        }
    }

    fn heading(&mut self, title: &str) {
        self.y -= 14.0;
        let line = fit(&encode(title), Font::HelveticaBold, H2_SIZE, WIDTH);
        self.pen.text_encoded(
            MARGIN,
            self.y - 13.0,
            Font::HelveticaBold,
            H2_SIZE,
            self.accent,
            Align::Left,
            &line,
        );
        self.y -= 22.0;
    }
}

pub fn render(report: &Report, logo: Option<&Logo>) -> Vec<u8> {
    let accent = Rgb::parse(&report.accent, Rgb::hex(0x1F4E79));
    let mut l = Layout {
        pages: Vec::new(),
        pen: Pen::new(),
        y: TOP,
        accent,
    };

    banner(&mut l, report, logo);
    l.y -= 12.0;
    scorecard(&mut l, report);
    for section in &report.pdf {
        match section {
            Section::Chart(chart) => {
                l.y -= 12.0;
                l.need(CHART_H);
                draw_chart(&mut l.pen, MARGIN, l.y - CHART_H, chart, accent);
                l.y -= CHART_H;
            }
            Section::Table(table) => draw_table(&mut l, table),
        }
    }
    l.new_page();

    let total = l.pages.len();
    let footer = encode(&report.footer);
    for (index, pen) in l.pages.iter_mut().enumerate() {
        let left = fit(&footer, Font::Helvetica, 7.0, WIDTH - 80.0);
        pen.text_encoded(MARGIN, 28.8, Font::Helvetica, 7.0, GREY, Align::Left, &left);
        pen.text(
            PAGE_W - MARGIN,
            28.8,
            Font::Helvetica,
            7.0,
            GREY,
            Align::Right,
            &format!("Page {} of {}", index + 1, total),
        );
    }
    pdf::write(l.pages, PAGE_W, PAGE_H, &report.title, &report.author, logo)
}

fn banner(l: &mut Layout, report: &Report, logo: Option<&Logo>) {
    let logo_box = (158.4, 64.8);
    let text_w = if logo.is_some() {
        WIDTH - logo_box.0 - 14.4
    } else {
        WIDTH
    };
    let name = wrap(&encode(&report.heading), Font::HelveticaBold, 18.0, text_w);
    let sub = wrap(
        &encode(&report.subheading),
        Font::HelveticaBold,
        14.0,
        text_w,
    );
    let intro = wrap(&encode(&report.intro), Font::Helvetica, 10.0, text_w);
    let text_h =
        name.len() as f32 * 22.0 + 6.0 + sub.len() as f32 * 18.0 + 4.0 + intro.len() as f32 * 12.0;
    let logo_size = logo.map(|lg| lg.fit(logo_box.0, logo_box.1));
    let block = text_h.max(logo_size.map_or(0.0, |s| s.1));
    let top = l.y;
    let mut y = top - (block - text_h) / 2.0;
    for line in &name {
        y -= 22.0;
        l.pen.text_encoded(
            MARGIN,
            y + 5.0,
            Font::HelveticaBold,
            18.0,
            l.accent,
            Align::Left,
            line,
        );
    }
    y -= 6.0;
    for line in &sub {
        y -= 18.0;
        l.pen.text_encoded(
            MARGIN,
            y + 4.0,
            Font::HelveticaBold,
            14.0,
            INK,
            Align::Left,
            line,
        );
    }
    y -= 4.0;
    for line in &intro {
        y -= 12.0;
        l.pen.text_encoded(
            MARGIN,
            y + 3.0,
            Font::Helvetica,
            10.0,
            INK,
            Align::Left,
            line,
        );
    }
    if let Some((w, h)) = logo_size {
        let ly = top - (block + h) / 2.0;
        l.pen.image(PAGE_W - MARGIN - w, ly, w, h);
    }
    l.y = top - block;
}

const TILE_H: f32 = 64.0;

fn scorecard(l: &mut Layout, report: &Report) {
    let w = WIDTH / 3.0;
    for row in report.tiles.chunks(3) {
        l.need(TILE_H);
        let top = l.y;
        for col in 0..3 {
            let x = MARGIN + col as f32 * w;
            l.pen.stroke_rect(x, top - TILE_H, w, TILE_H, 0.5, RULE);
            let Some(tile) = row.get(col) else { continue };
            let inner = w - 16.0;
            let label = fit(&encode(&tile.label), Font::Helvetica, 8.0, inner);
            let value = fit(&encode(&tile.value), Font::HelveticaBold, 18.0, inner);
            let note = fit(&encode(&tile.note), Font::Helvetica, 7.0, inner);
            l.pen.text_encoded(
                x + 8.0,
                top - 16.0,
                Font::Helvetica,
                8.0,
                GREY,
                Align::Left,
                &label,
            );
            l.pen.text_encoded(
                x + 8.0,
                top - 38.0,
                Font::HelveticaBold,
                18.0,
                l.accent,
                Align::Left,
                &value,
            );
            l.pen.text_encoded(
                x + 8.0,
                top - 53.0,
                Font::Helvetica,
                7.0,
                GREY,
                Align::Left,
                &note,
            );
        }
        l.y -= TILE_H;
    }
}

// --- Charts -----------------------------------------------------------------------

const CHART_H: f32 = 200.0;

/// A tidy upper bound and step for a value axis that starts at 0.
pub(crate) fn scale(max: f64) -> (f64, f64) {
    if max <= 0.0 || !max.is_finite() {
        return (5.0, 1.0);
    }
    let rough = max / 5.0;
    let power = 10f64.powf(rough.log10().floor());
    let step = [1.0, 2.0, 2.5, 5.0, 10.0]
        .iter()
        .map(|m| m * power)
        .find(|s| *s >= rough)
        .unwrap_or(10.0 * power);
    let step = if max >= 1.0 { step.max(1.0) } else { step };
    ((max / step).ceil() * step, step)
}

fn number(v: f64) -> String {
    if (v - v.round()).abs() < 1e-9 {
        format!("{}", v.round() as i64)
    } else {
        format!("{v:.1}")
    }
}

/// Draw `chart` in a WIDTH by CHART_H box whose bottom-left corner is (ox, oy).
pub fn draw_chart(pen: &mut Pen, ox: f32, oy: f32, chart: &Chart, accent: Rgb) {
    let palette = match chart.kind {
        ChartKind::Line => [accent, ORANGE, SLATE],
        _ => [accent, SLATE, ORANGE],
    };
    let title = fit(&encode(&chart.title), Font::HelveticaBold, 10.0, WIDTH);
    pen.text_encoded(
        ox,
        oy + 185.0,
        Font::HelveticaBold,
        10.0,
        accent,
        Align::Left,
        &title,
    );

    let (px, py, pw, ph) = (ox + 40.0, oy + 40.0, WIDTH - 200.0, 130.0);
    let max_value = chart
        .series
        .iter()
        .flat_map(|s| s.values.iter().flatten())
        .fold(0.0f64, |a, &b| a.max(b));
    let (top, step) = if chart.percent {
        (100.0, 20.0)
    } else {
        scale(max_value)
    };
    let y_of = |v: f64| py + (v.clamp(0.0, top) / top) as f32 * ph;

    // Value axis: gridlines and labels.
    let mut v = 0.0;
    while v <= top + 1e-9 {
        let y = y_of(v);
        if v > 0.0 {
            pen.line(px, y, px + pw, y, 0.5, GRID);
        }
        pen.text(
            px - 4.0,
            y - 2.5,
            Font::Helvetica,
            7.0,
            GREY,
            Align::Right,
            &number(v),
        );
        v += step;
    }
    pen.line(px, py, px + pw, py, 0.75, SLATE);

    let n = chart.categories.len().max(1);
    let slot = pw / n as f32;
    for (i, category) in chart.categories.iter().enumerate() {
        let cx = px + slot * (i as f32 + 0.5);
        let label = fit(
            &encode(category),
            Font::Helvetica,
            7.0,
            (slot - 2.0).max(8.0),
        );
        pen.text_encoded(
            cx,
            py - 10.0,
            Font::Helvetica,
            7.0,
            GREY,
            Align::Center,
            &label,
        );
    }

    match chart.kind {
        ChartKind::Column | ChartKind::Bar => {
            let count = chart.series.len().max(1);
            let bar = slot * 0.8 / count as f32;
            for (s, series) in chart.series.iter().enumerate() {
                let color = palette[s % palette.len()];
                for (i, value) in series.values.iter().enumerate().take(n) {
                    let Some(value) = *value else { continue };
                    let x = px + slot * i as f32 + slot * 0.1 + bar * s as f32;
                    let h = y_of(value) - py;
                    pen.fill_rect(x, py, bar, h, color);
                    if bar >= 11.0 {
                        let label = number(value.round());
                        pen.text(
                            x + bar / 2.0,
                            py + h + 2.0,
                            Font::Helvetica,
                            6.0,
                            GREY,
                            Align::Center,
                            &label,
                        );
                    }
                }
            }
        }
        ChartKind::Line => {
            for (s, series) in chart.series.iter().enumerate() {
                let color = palette[s % palette.len()];
                let mut run: Vec<(f32, f32)> = Vec::new();
                let mut runs = Vec::new();
                for (i, value) in series.values.iter().enumerate().take(n) {
                    match value {
                        Some(v) => run.push((px + slot * (i as f32 + 0.5), y_of(*v))),
                        None => runs.push(std::mem::take(&mut run)),
                    }
                }
                runs.push(run);
                for run in &runs {
                    pen.polyline(run, 1.5, color);
                    for &(x, y) in run {
                        pen.circle(x, y, 2.5, color);
                    }
                }
            }
        }
    }

    // Legend.
    let mut ly = oy + 160.0;
    for (s, series) in chart.series.iter().enumerate() {
        let color = palette[s % palette.len()];
        let lx = ox + WIDTH - 140.0;
        pen.fill_rect(lx, ly, 8.0, 8.0, color);
        let name = fit(&encode(&series.name), Font::Helvetica, 8.0, 125.0);
        pen.text_encoded(
            lx + 12.0,
            ly + 1.0,
            Font::Helvetica,
            8.0,
            INK,
            Align::Left,
            &name,
        );
        ly -= 14.0;
    }
}

// --- Tables -----------------------------------------------------------------------

struct Row {
    cells: Vec<Vec<Vec<u8>>>,
    height: f32,
}

fn layout_row(values: &[String], widths: &[f32], font: Font) -> Row {
    let cells: Vec<Vec<Vec<u8>>> = widths
        .iter()
        .enumerate()
        .map(|(i, w)| {
            let value = values.get(i).map(String::as_str).unwrap_or("");
            wrap(&encode(value), font, CELL_SIZE, w - 2.0 * CELL_PAD_X)
        })
        .collect();
    let lines = cells.iter().map(Vec::len).max().unwrap_or(1).max(1);
    Row {
        cells,
        height: lines as f32 * CELL_LEADING + 2.0 * CELL_PAD_Y + 2.0,
    }
}

fn draw_row(pen: &mut Pen, top: f32, row: &Row, widths: &[f32], font: Font, fill: Rgb, ink: Rgb) {
    pen.fill_rect(MARGIN, top - row.height, WIDTH, row.height, fill);
    let mut x = MARGIN;
    for (cell, &w) in row.cells.iter().zip(widths) {
        let text_h = cell.len() as f32 * CELL_LEADING;
        let first = top - (row.height - text_h) / 2.0 - 7.5;
        for (i, line) in cell.iter().enumerate() {
            pen.text_encoded(
                x + CELL_PAD_X,
                first - i as f32 * CELL_LEADING,
                font,
                CELL_SIZE,
                ink,
                Align::Left,
                line,
            );
        }
        pen.stroke_rect(x, top - row.height, w, row.height, 0.25, RULE);
        x += w;
    }
}

fn draw_table(l: &mut Layout, table: &Table) {
    let columns = table.header.len().max(1);
    if table.rows.is_empty() {
        l.need(H2_HEIGHT + 18.0);
        l.heading(&table.title);
        l.pen.text(
            MARGIN,
            l.y - 10.0,
            Font::Helvetica,
            10.0,
            INK,
            Align::Left,
            "Nothing to report.",
        );
        l.y -= 18.0;
        return;
    }
    let first = WIDTH * if columns > 4 { 0.34 } else { 0.5 };
    let rest = if columns > 1 {
        (WIDTH - first) / (columns - 1) as f32
    } else {
        0.0
    };
    let widths: Vec<f32> = if columns == 1 {
        vec![WIDTH]
    } else {
        (0..columns)
            .map(|i| if i == 0 { first } else { rest })
            .collect()
    };
    let header = layout_row(&table.header, &widths, Font::HelveticaBold);
    let rows: Vec<Row> = table
        .rows
        .iter()
        .map(|r| layout_row(r, &widths, Font::Helvetica))
        .collect();

    if table.keep_together {
        let total = H2_HEIGHT + header.height + rows.iter().map(|r| r.height).sum::<f32>();
        if total <= TOP - BOTTOM {
            l.need(total);
        }
    }
    l.need(H2_HEIGHT + header.height + rows[0].height);
    l.heading(&table.title);
    draw_row(
        &mut l.pen,
        l.y,
        &header,
        &widths,
        Font::HelveticaBold,
        l.accent,
        WHITE,
    );
    l.y -= header.height;
    for (i, row) in rows.iter().enumerate() {
        if l.y - row.height < BOTTOM {
            l.new_page();
            draw_row(
                &mut l.pen,
                l.y,
                &header,
                &widths,
                Font::HelveticaBold,
                l.accent,
                WHITE,
            );
            l.y -= header.height;
        }
        let fill = if i % 2 == 0 { WHITE } else { LIGHT };
        draw_row(&mut l.pen, l.y, row, &widths, Font::Helvetica, fill, INK);
        l.y -= row.height;
    }
}

#[cfg(test)]
mod tests {
    use super::scale;

    #[test]
    fn value_axis_scale_is_tidy() {
        assert_eq!(scale(143.0), (150.0, 50.0));
        assert_eq!(scale(7.0), (8.0, 2.0));
        assert_eq!(scale(3.0), (3.0, 1.0));
        assert_eq!(scale(0.0), (5.0, 1.0));
    }
}
