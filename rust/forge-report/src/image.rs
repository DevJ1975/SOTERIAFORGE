//! The tenant logo: a PNG, decoded once for the PDF and copied as-is into the deck.

use std::io::Cursor;

use crate::Error;

/// The largest logo side we accept, in pixels. Django already shrinks logos to fit.
const MAX_SIDE: u32 = 4096;

pub struct Logo {
    pub png: Vec<u8>,
    pub width: u32,
    pub height: u32,
    /// zlib-compressed 8-bit RGB samples.
    pub rgb: Vec<u8>,
    /// zlib-compressed 8-bit alpha samples, when the picture has transparency.
    pub alpha: Option<Vec<u8>>,
}

impl Logo {
    pub fn decode(png_bytes: &[u8]) -> Result<Logo, Error> {
        let bad = |why: &str| Error::Logo(why.to_string());
        let mut decoder = png::Decoder::new(Cursor::new(png_bytes));
        decoder.set_transformations(png::Transformations::EXPAND | png::Transformations::STRIP_16);
        let mut reader = decoder.read_info().map_err(|e| bad(&e.to_string()))?;
        let (width, height) = (reader.info().width, reader.info().height);
        if width == 0 || height == 0 || width > MAX_SIDE || height > MAX_SIDE {
            return Err(bad("unsupported size"));
        }
        let size = reader
            .output_buffer_size()
            .ok_or_else(|| bad("too large"))?;
        let mut buf = vec![0; size];
        let info = reader
            .next_frame(&mut buf)
            .map_err(|e| bad(&e.to_string()))?;
        buf.truncate(info.buffer_size());
        let pixels = (width * height) as usize;
        let mut rgb = Vec::with_capacity(pixels * 3);
        let mut alpha = Vec::with_capacity(pixels);
        match info.color_type {
            png::ColorType::Rgba => {
                for p in buf.as_chunks::<4>().0 {
                    rgb.extend_from_slice(&p[..3]);
                    alpha.push(p[3]);
                }
            }
            png::ColorType::Rgb => rgb = buf,
            png::ColorType::GrayscaleAlpha => {
                for p in buf.as_chunks::<2>().0 {
                    rgb.extend_from_slice(&[p[0], p[0], p[0]]);
                    alpha.push(p[1]);
                }
            }
            png::ColorType::Grayscale => {
                for &g in &buf {
                    rgb.extend_from_slice(&[g, g, g]);
                }
            }
            png::ColorType::Indexed => return Err(bad("palette not expanded")),
        }
        if rgb.len() != pixels * 3 {
            return Err(bad("unexpected sample layout"));
        }
        let opaque = alpha.is_empty() || alpha.iter().all(|&a| a == 255);
        Ok(Logo {
            png: png_bytes.to_vec(),
            width,
            height,
            rgb: deflate(&rgb),
            alpha: if opaque { None } else { Some(deflate(&alpha)) },
        })
    }

    /// (width, height) scaled to fit in a `max_w` by `max_h` box, keeping the aspect.
    pub fn fit(&self, max_w: f32, max_h: f32) -> (f32, f32) {
        let scale = (max_w / self.width as f32).min(max_h / self.height as f32);
        (self.width as f32 * scale, self.height as f32 * scale)
    }
}

/// zlib stream (what PDF's FlateDecode reads).
pub fn deflate(data: &[u8]) -> Vec<u8> {
    miniz_oxide::deflate::compress_to_vec_zlib(data, 6)
}
