//! Completion certificates: one landscape US Letter page each, in a single PDF.

use crate::image::Logo;
use crate::pdf::{self, Align, Pen, Rgb, GREY, INK, RULE};
use crate::qr;
use crate::spec::{Certificate, Certificates};
use crate::text::{encode, fit, wrap, Font};

const PAGE_W: f32 = 792.0;
const PAGE_H: f32 = 612.0;
const CENTER: f32 = PAGE_W / 2.0;
const TEXT_W: f32 = 600.0;
// The verification QR code: bottom right, inside the inner rule, left of the corner mark.
const QR_SIZE: f32 = 72.0;
const QR_X: f32 = PAGE_W - 30.0 - 38.0 - QR_SIZE;
const QR_Y: f32 = 50.0;

pub fn render(spec: &Certificates, logo: Option<&Logo>) -> Vec<u8> {
    let accent = Rgb::parse(&spec.accent, Rgb::hex(0x1F4E79));
    let pages = spec
        .certificates
        .iter()
        .map(|c| page(spec, c, accent, logo))
        .collect();
    pdf::write(pages, PAGE_W, PAGE_H, &spec.title, &spec.author, logo)
}

/// The largest size from `start` down to `min` at which `text` fits `max` points.
fn shrink(text: &[u8], font: Font, start: f32, min: f32, max: f32) -> f32 {
    let mut size = start;
    while size > min && font.width_encoded(text, size) > max {
        size -= 1.0;
    }
    size
}

fn page(spec: &Certificates, cert: &Certificate, accent: Rgb, logo: Option<&Logo>) -> Pen {
    let mut pen = Pen::new();

    // Frame: a tinted ground, a strong outer border and a fine inner rule.
    pen.fill_rect(18.0, 18.0, PAGE_W - 36.0, PAGE_H - 36.0, accent.tint(0.96));
    pen.stroke_rect(18.0, 18.0, PAGE_W - 36.0, PAGE_H - 36.0, 4.0, accent);
    pen.stroke_rect(
        30.0,
        30.0,
        PAGE_W - 60.0,
        PAGE_H - 60.0,
        0.75,
        accent.tint(0.35),
    );
    // Corner marks.
    for (x, y, dx, dy) in [
        (30.0, 30.0, 1.0, 1.0),
        (PAGE_W - 30.0, 30.0, -1.0, 1.0),
        (30.0, PAGE_H - 30.0, 1.0, -1.0),
        (PAGE_W - 30.0, PAGE_H - 30.0, -1.0, -1.0),
    ] {
        pen.fill_rect(x, y, 28.0 * dx, 4.0 * dy, accent);
        pen.fill_rect(x, y, 4.0 * dx, 28.0 * dy, accent);
    }

    // Issuer: the logo when there is one, then the name in spaced capitals.
    let mut y = PAGE_H - 62.0;
    if let Some(logo) = logo {
        let (w, h) = logo.fit(200.0, 56.0);
        pen.image(CENTER - w / 2.0, y - h, w, h);
        y -= h + 22.0;
    } else {
        y -= 26.0;
    }
    let issuer = fit(
        &encode(&spec.issuer.to_uppercase()),
        Font::HelveticaBold,
        11.0,
        TEXT_W - 60.0,
    );
    pen.text_spaced(
        CENTER,
        y,
        Font::HelveticaBold,
        11.0,
        GREY,
        Align::Center,
        &issuer,
        2.0,
    );

    y -= 52.0;
    let heading = encode(&spec.heading);
    let size = shrink(&heading, Font::TimesBold, 40.0, 24.0, TEXT_W);
    pen.text_encoded(
        CENTER,
        y,
        Font::TimesBold,
        size,
        accent,
        Align::Center,
        &heading,
    );

    y -= 20.0;
    pen.line(CENTER - 70.0, y, CENTER + 70.0, y, 1.5, accent);

    y -= 34.0;
    pen.text(
        CENTER,
        y,
        Font::TimesItalic,
        15.0,
        GREY,
        Align::Center,
        "This certifies that",
    );

    y -= 46.0;
    let name = encode(&cert.recipient);
    let size = shrink(&name, Font::TimesBold, 36.0, 18.0, TEXT_W);
    let name = fit(&name, Font::TimesBold, size, TEXT_W);
    pen.text_encoded(CENTER, y, Font::TimesBold, size, INK, Align::Center, &name);
    y -= 12.0;
    pen.line(CENTER - 220.0, y, CENTER + 220.0, y, 0.75, RULE);

    y -= 30.0;
    pen.text(
        CENTER,
        y,
        Font::TimesItalic,
        15.0,
        GREY,
        Align::Center,
        "has successfully completed",
    );

    y -= 34.0;
    let course = encode(&cert.course);
    let size = shrink(&course, Font::HelveticaBold, 22.0, 15.0, TEXT_W);
    let lines = wrap(&course, Font::HelveticaBold, size, TEXT_W);
    for line in lines.iter().take(2) {
        let line = fit(line, Font::HelveticaBold, size, TEXT_W);
        pen.text_encoded(
            CENTER,
            y,
            Font::HelveticaBold,
            size,
            accent,
            Align::Center,
            &line,
        );
        y -= size + 6.0;
    }
    if let Some(detail) = cert.detail.as_deref().filter(|d| !d.is_empty()) {
        y -= 2.0;
        let detail = fit(&encode(detail), Font::Helvetica, 11.0, TEXT_W);
        pen.text_encoded(
            CENTER,
            y,
            Font::Helvetica,
            11.0,
            INK,
            Align::Center,
            &detail,
        );
    }

    // Footer: three labelled values over short rules. With a QR code the columns move
    // left to make room for it at the bottom right (clear of the corner mark).
    let has_qr = cert
        .qr
        .as_deref()
        .filter(|q| !q.is_empty())
        .is_some_and(|q| qr::draw(&mut pen, q, QR_X, QR_Y, QR_SIZE, INK));
    if has_qr {
        pen.text_spaced(
            QR_X + QR_SIZE / 2.0,
            QR_Y - 10.0,
            Font::Helvetica,
            6.5,
            GREY,
            Align::Center,
            b"SCAN TO VERIFY",
            1.0,
        );
    }
    let (middle, col_w, gap) = if has_qr {
        ((30.0 + QR_X) / 2.0, 170.0, 20.0)
    } else {
        (CENTER, 200.0, 30.0)
    };
    let base = 92.0;
    let second = match cert.expires_on.as_deref().filter(|e| !e.is_empty()) {
        Some(expires) => ("VALID UNTIL", expires),
        None => ("ISSUED BY", spec.issuer.as_str()),
    };
    let columns = [
        ("DATE OF COMPLETION", cert.completed_on.as_str()),
        second,
        ("CERTIFICATE ID", cert.certificate_id.as_str()),
    ];
    for (i, (label, value)) in columns.iter().enumerate() {
        let cx = middle + (i as f32 - 1.0) * (col_w + gap);
        pen.line(
            cx - col_w / 2.0,
            base + 22.0,
            cx + col_w / 2.0,
            base + 22.0,
            0.75,
            accent.tint(0.35),
        );
        let size = if i == 2 { 8.5 } else { 11.0 };
        let font = if i == 2 {
            Font::Helvetica
        } else {
            Font::HelveticaBold
        };
        let shown = fit(&encode(value), font, size, col_w);
        pen.text_encoded(cx, base + 6.0, font, size, INK, Align::Center, &shown);
        pen.text_spaced(
            cx,
            base - 8.0,
            Font::Helvetica,
            7.0,
            GREY,
            Align::Center,
            label.as_bytes(),
            1.0,
        );
    }
    if let Some(verify) = cert.verify.as_deref().filter(|v| !v.is_empty()) {
        let room = if has_qr {
            2.0 * (middle - 40.0)
        } else {
            TEXT_W
        };
        let verify = fit(&encode(verify), Font::Helvetica, 7.5, room);
        pen.text_encoded(
            middle,
            48.0,
            Font::Helvetica,
            7.5,
            GREY,
            Align::Center,
            &verify,
        );
    }
    pen
}
