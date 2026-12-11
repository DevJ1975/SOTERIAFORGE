//! QR codes drawn as vector squares, so they stay sharp at any print size.

use qrcode::{EcLevel, QrCode};

use crate::pdf::{Pen, Rgb, WHITE};

/// Modules of light margin around the code. The spec asks for 4; 2 scans reliably on a
/// white tile and keeps the code larger in the space we have.
const QUIET: usize = 2;

/// Draw `data` as a QR code in a `size`-point white square whose lower-left corner is
/// (`x`, `y`). Returns false (drawing nothing) when the data is too long to encode.
pub fn draw(pen: &mut Pen, data: &str, x: f32, y: f32, size: f32, ink: Rgb) -> bool {
    let Ok(code) = QrCode::with_error_correction_level(data.as_bytes(), EcLevel::M) else {
        return false;
    };
    let width = code.width();
    let module = size / (width + 2 * QUIET) as f32;
    let dark = code.to_colors();
    pen.fill_rect(x, y, size, size, WHITE);

    // One rectangle per horizontal run of dark modules keeps the content stream small.
    let mut rects = Vec::new();
    for row in 0..width {
        let top = y + size - (row + QUIET) as f32 * module;
        let mut col = 0;
        while col < width {
            if dark[row * width + col] == qrcode::Color::Dark {
                let start = col;
                while col < width && dark[row * width + col] == qrcode::Color::Dark {
                    col += 1;
                }
                rects.push((
                    x + (start + QUIET) as f32 * module,
                    top - module,
                    (col - start) as f32 * module,
                    module,
                ));
            } else {
                col += 1;
            }
        }
    }
    pen.fill_rects(&rects, ink);
    true
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn encodes_a_verification_url() {
        let mut pen = Pen::new();
        assert!(draw(
            &mut pen,
            "https://soteriaforge.online/verify/ABCD-EFGH-JKMN",
            0.0,
            0.0,
            72.0,
            Rgb::hex(0)
        ));
    }

    #[test]
    fn too_long_draws_nothing() {
        let mut pen = Pen::new();
        assert!(!draw(
            &mut pen,
            &"x".repeat(5000),
            0.0,
            0.0,
            72.0,
            Rgb::hex(0)
        ));
    }
}
