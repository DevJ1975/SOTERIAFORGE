//! A small PDF canvas over `pdf-writer`: pages of vector drawing and text in the
//! standard fonts, plus the logo as an image.

use pdf_writer::{Content, Filter, Finish, Name, Pdf, Rect, Ref, Str, TextStr};

use crate::image::{deflate, Logo};
use crate::text::{encode, Font};

#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Rgb(pub f32, pub f32, pub f32);

impl Rgb {
    pub const fn hex(v: u32) -> Rgb {
        Rgb(
            ((v >> 16) & 0xFF) as f32 / 255.0,
            ((v >> 8) & 0xFF) as f32 / 255.0,
            (v & 0xFF) as f32 / 255.0,
        )
    }

    /// `RRGGBB` or `#RRGGBB`; anything else is `fallback`.
    pub fn parse(value: &str, fallback: Rgb) -> Rgb {
        let v = value.trim().trim_start_matches('#');
        if v.len() == 6 && v.bytes().all(|b| b.is_ascii_hexdigit()) {
            u32::from_str_radix(v, 16).map(Rgb::hex).unwrap_or(fallback)
        } else {
            fallback
        }
    }

    /// Mixed with white: `amount` 0 is this colour, 1 is white.
    pub fn tint(self, amount: f32) -> Rgb {
        let m = |c: f32| c + (1.0 - c) * amount;
        Rgb(m(self.0), m(self.1), m(self.2))
    }
}

pub const WHITE: Rgb = Rgb::hex(0xFFFFFF);
pub const INK: Rgb = Rgb::hex(0x1D2939);
pub const GREY: Rgb = Rgb::hex(0x667085);
pub const LIGHT: Rgb = Rgb::hex(0xF2F4F7);
pub const RULE: Rgb = Rgb::hex(0xD0D5DD);

pub const LOGO: Name<'static> = Name(b"Im1");

/// One page being drawn. Coordinates are PDF points from the bottom-left corner.
pub struct Pen {
    pub c: Content,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Align {
    Left,
    Center,
    Right,
}

impl Pen {
    pub fn new() -> Pen {
        Pen { c: Content::new() }
    }

    pub fn fill_rect(&mut self, x: f32, y: f32, w: f32, h: f32, color: Rgb) {
        self.c.set_fill_rgb(color.0, color.1, color.2);
        self.c.rect(x, y, w, h);
        self.c.fill_nonzero();
    }

    /// Fill many rectangles in one colour as a single path (QR code modules).
    pub fn fill_rects(&mut self, rects: &[(f32, f32, f32, f32)], color: Rgb) {
        if rects.is_empty() {
            return;
        }
        self.c.set_fill_rgb(color.0, color.1, color.2);
        for &(x, y, w, h) in rects {
            self.c.rect(x, y, w, h);
        }
        self.c.fill_nonzero();
    }

    pub fn stroke_rect(&mut self, x: f32, y: f32, w: f32, h: f32, width: f32, color: Rgb) {
        self.c.set_line_width(width);
        self.c.set_stroke_rgb(color.0, color.1, color.2);
        self.c.rect(x, y, w, h);
        self.c.stroke();
    }

    pub fn line(&mut self, x1: f32, y1: f32, x2: f32, y2: f32, width: f32, color: Rgb) {
        self.c.set_line_width(width);
        self.c.set_stroke_rgb(color.0, color.1, color.2);
        self.c.move_to(x1, y1);
        self.c.line_to(x2, y2);
        self.c.stroke();
    }

    pub fn polyline(&mut self, points: &[(f32, f32)], width: f32, color: Rgb) {
        let Some((first, rest)) = points.split_first() else {
            return;
        };
        self.c.set_line_width(width);
        self.c.set_stroke_rgb(color.0, color.1, color.2);
        self.c
            .set_line_join(pdf_writer::types::LineJoinStyle::RoundJoin);
        self.c.move_to(first.0, first.1);
        for p in rest {
            self.c.line_to(p.0, p.1);
        }
        self.c.stroke();
    }

    pub fn circle(&mut self, x: f32, y: f32, r: f32, color: Rgb) {
        // Four Bézier quarter arcs.
        let k = 0.552_284_8 * r;
        self.c.set_fill_rgb(color.0, color.1, color.2);
        self.c.move_to(x + r, y);
        self.c.cubic_to(x + r, y + k, x + k, y + r, x, y + r);
        self.c.cubic_to(x - k, y + r, x - r, y + k, x - r, y);
        self.c.cubic_to(x - r, y - k, x - k, y - r, x, y - r);
        self.c.cubic_to(x + k, y - r, x + r, y - k, x + r, y);
        self.c.close_path();
        self.c.fill_nonzero();
    }

    /// Draw encoded text with its baseline at `y`, anchored at `x` per `align`.
    #[allow(clippy::too_many_arguments)]
    pub fn text_encoded(
        &mut self,
        x: f32,
        y: f32,
        font: Font,
        size: f32,
        color: Rgb,
        align: Align,
        bytes: &[u8],
    ) {
        self.text_spaced(x, y, font, size, color, align, bytes, 0.0);
    }

    /// Like `text_encoded`, with extra space after every character (letter spacing).
    #[allow(clippy::too_many_arguments)]
    pub fn text_spaced(
        &mut self,
        x: f32,
        y: f32,
        font: Font,
        size: f32,
        color: Rgb,
        align: Align,
        bytes: &[u8],
        spacing: f32,
    ) {
        if bytes.is_empty() {
            return;
        }
        let width =
            font.width_encoded(bytes, size) + spacing * bytes.len().saturating_sub(1) as f32;
        let x = match align {
            Align::Left => x,
            Align::Center => x - width / 2.0,
            Align::Right => x - width,
        };
        self.c.begin_text();
        self.c.set_font(Name(font.resource()), size);
        self.c.set_fill_rgb(color.0, color.1, color.2);
        if spacing != 0.0 {
            self.c.set_char_spacing(spacing);
        }
        self.c.next_line(x, y);
        self.c.show(Str(bytes));
        if spacing != 0.0 {
            // Character spacing is graphics state and outlives the text object.
            self.c.set_char_spacing(0.0);
        }
        self.c.end_text();
    }

    #[allow(clippy::too_many_arguments)]
    pub fn text(
        &mut self,
        x: f32,
        y: f32,
        font: Font,
        size: f32,
        color: Rgb,
        align: Align,
        s: &str,
    ) {
        self.text_encoded(x, y, font, size, color, align, &encode(s));
    }

    pub fn image(&mut self, x: f32, y: f32, w: f32, h: f32) {
        self.c.save_state();
        self.c.transform([w, 0.0, 0.0, h, x, y]);
        self.c.x_object(LOGO);
        self.c.restore_state();
    }
}

/// Assemble the pages into a PDF file.
pub fn write(
    pages: Vec<Pen>,
    width: f32,
    height: f32,
    title: &str,
    author: &str,
    logo: Option<&Logo>,
) -> Vec<u8> {
    let mut pdf = Pdf::new();
    let mut next = 1;
    let mut alloc = || {
        let r = Ref::new(next);
        next += 1;
        r
    };
    let catalog = alloc();
    let tree = alloc();
    let info = alloc();
    let fonts: Vec<(Font, Ref)> = Font::ALL.iter().map(|&f| (f, alloc())).collect();
    let image = logo.map(|_| (alloc(), alloc()));
    let page_refs: Vec<(Ref, Ref)> = pages.iter().map(|_| (alloc(), alloc())).collect();

    pdf.catalog(catalog).pages(tree);
    pdf.pages(tree)
        .kids(page_refs.iter().map(|&(page, _)| page))
        .count(page_refs.len() as i32);
    pdf.document_info(info)
        .title(TextStr(title))
        .author(TextStr(author))
        .creator(TextStr("Soteria Forge"))
        .producer(TextStr("forge-report"));
    for &(font, id) in &fonts {
        pdf.type1_font(id)
            .base_font(Name(font.base()))
            .encoding_predefined(Name(b"WinAnsiEncoding"));
    }
    if let (Some(logo), Some((img, mask))) = (logo, image) {
        let mut x = pdf.image_xobject(img, &logo.rgb);
        x.filter(Filter::FlateDecode);
        x.width(logo.width as i32)
            .height(logo.height as i32)
            .bits_per_component(8);
        x.color_space().device_rgb();
        if logo.alpha.is_some() {
            x.s_mask(mask);
        }
        x.finish();
        if let Some(alpha) = &logo.alpha {
            let mut m = pdf.image_xobject(mask, alpha);
            m.filter(Filter::FlateDecode);
            m.width(logo.width as i32)
                .height(logo.height as i32)
                .bits_per_component(8);
            m.color_space().device_gray();
            m.finish();
        }
    }
    for (pen, &(page_id, content_id)) in pages.into_iter().zip(&page_refs) {
        let mut page = pdf.page(page_id);
        page.media_box(Rect::new(0.0, 0.0, width, height))
            .parent(tree)
            .contents(content_id);
        let mut resources = page.resources();
        let mut font_dict = resources.fonts();
        for &(font, id) in &fonts {
            font_dict.pair(Name(font.resource()), id);
        }
        font_dict.finish();
        if let Some((img, _)) = image {
            resources.x_objects().pair(LOGO, img);
        }
        resources.finish();
        page.finish();
        let raw = pen.c.finish();
        pdf.stream(content_id, &deflate(&raw))
            .filter(Filter::FlateDecode);
    }
    pdf.finish()
}
