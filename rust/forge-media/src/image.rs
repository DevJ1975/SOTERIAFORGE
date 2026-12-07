//! Pictures: decode safely, turn upright, shrink, strip metadata, make thumbnails.

use std::io::Cursor;

use image::codecs::jpeg::JpegEncoder;
use image::codecs::png::{CompressionType, FilterType as PngFilter, PngEncoder};
use image::imageops::FilterType;
use image::{DynamicImage, ImageDecoder, ImageFormat, ImageReader, Limits};
use serde::Serialize;

use crate::MediaError;

/// How pictures are processed. The defaults suit slides and lesson pictures.
#[derive(Debug, Clone, Copy)]
pub struct ImageOptions {
    /// The longest side of the stored picture, in pixels. Larger pictures are shrunk.
    pub max_side: u32,
    /// The longest side of the thumbnail.
    pub thumb_side: u32,
    /// JPEG quality, 1 to 100.
    pub quality: u8,
    /// Pictures with more pixels than this are refused before they are decoded, so a
    /// tiny file that claims to be enormous can't exhaust memory.
    pub max_pixels: u64,
}

impl Default for ImageOptions {
    fn default() -> Self {
        ImageOptions {
            max_side: 1920,
            thumb_side: 480,
            quality: 82,
            max_pixels: 64_000_000,
        }
    }
}

/// One encoded picture.
#[derive(Debug, Clone, Serialize)]
pub struct Rendition {
    #[serde(skip)]
    pub bytes: Vec<u8>,
    pub mime: &'static str,
    pub width: u32,
    pub height: u32,
}

/// The result of [`process_image`].
#[derive(Debug, Clone)]
pub struct ProcessedImage {
    /// The picture to store in place of the upload, or `None` to keep the upload as
    /// it is (animated GIFs, which re-encoding would freeze).
    pub main: Option<Rendition>,
    pub thumb: Rendition,
    /// The upright size of the uploaded picture.
    pub width: u32,
    pub height: u32,
}

fn decode(bytes: &[u8], max_pixels: u64) -> Result<(DynamicImage, ImageFormat), MediaError> {
    let reader = ImageReader::new(Cursor::new(bytes))
        .with_guessed_format()
        .map_err(|e| MediaError::Decode(e.to_string()))?;
    let format = reader
        .format()
        .ok_or_else(|| MediaError::Unsupported("unknown picture format".into()))?;
    if !matches!(
        format,
        ImageFormat::Jpeg | ImageFormat::Png | ImageFormat::Gif | ImageFormat::WebP
    ) {
        return Err(MediaError::Unsupported(format!("{format:?} pictures")));
    }
    // Read the header first and refuse oversized pictures before allocating pixels.
    let (w, h) = reader
        .into_dimensions()
        .map_err(|e| MediaError::Decode(e.to_string()))?;
    if u64::from(w) * u64::from(h) > max_pixels {
        return Err(MediaError::TooLarge {
            width: w,
            height: h,
        });
    }
    let mut reader = ImageReader::with_format(Cursor::new(bytes), format);
    let mut limits = Limits::default();
    limits.max_image_width = Some(w);
    limits.max_image_height = Some(h);
    // RGBA 16-bit, plus room for the decoder's own buffers.
    limits.max_alloc = Some(max_pixels.saturating_mul(8) + 64 * 1024 * 1024);
    reader.limits(limits);
    let mut decoder = reader
        .into_decoder()
        .map_err(|e| MediaError::Decode(e.to_string()))?;
    let orientation = decoder
        .orientation()
        .map_err(|e| MediaError::Decode(e.to_string()))?;
    let mut img =
        DynamicImage::from_decoder(decoder).map_err(|e| MediaError::Decode(e.to_string()))?;
    img.apply_orientation(orientation);
    Ok((img, format))
}

fn has_transparency(img: &DynamicImage) -> bool {
    if !img.color().has_alpha() {
        return false;
    }
    img.to_rgba8().pixels().any(|p| p.0[3] < 255)
}

fn flatten_on_white(img: &DynamicImage) -> DynamicImage {
    if !img.color().has_alpha() {
        return img.clone();
    }
    let mut rgba = img.to_rgba8();
    for p in rgba.pixels_mut() {
        let a = u16::from(p.0[3]);
        for c in p.0.iter_mut().take(3) {
            *c = ((u16::from(*c) * a + 255 * (255 - a)) / 255) as u8;
        }
        p.0[3] = 255;
    }
    DynamicImage::ImageRgba8(rgba)
}

fn encode_jpeg(img: &DynamicImage, quality: u8) -> Result<Rendition, MediaError> {
    let rgb = img.to_rgb8();
    let mut out = Vec::new();
    JpegEncoder::new_with_quality(&mut out, quality.clamp(1, 100))
        .encode_image(&rgb)
        .map_err(|e| MediaError::Encode(e.to_string()))?;
    Ok(Rendition {
        bytes: out,
        mime: "image/jpeg",
        width: rgb.width(),
        height: rgb.height(),
    })
}

fn encode_png(img: &DynamicImage) -> Result<Rendition, MediaError> {
    let rgba = img.to_rgba8();
    let mut out = Vec::new();
    rgba.write_with_encoder(PngEncoder::new_with_quality(
        &mut out,
        CompressionType::Best,
        PngFilter::Adaptive,
    ))
    .map_err(|e| MediaError::Encode(e.to_string()))?;
    Ok(Rendition {
        bytes: out,
        mime: "image/png",
        width: rgba.width(),
        height: rgba.height(),
    })
}

/// Encode as JPEG, or as PNG when the picture has see-through pixels.
fn encode(img: &DynamicImage, quality: u8) -> Result<Rendition, MediaError> {
    if has_transparency(img) {
        encode_png(img)
    } else {
        encode_jpeg(img, quality)
    }
}

fn fit(img: &DynamicImage, side: u32, filter: FilterType) -> DynamicImage {
    if img.width() <= side && img.height() <= side {
        img.clone()
    } else {
        img.resize(side, side, filter)
    }
}

/// Process an uploaded picture: turn it upright (camera orientation), shrink it to
/// `max_side`, re-encode it (which drops camera metadata such as GPS position), and
/// make a thumbnail.
pub fn process_image(bytes: &[u8], opts: &ImageOptions) -> Result<ProcessedImage, MediaError> {
    let (img, format) = decode(bytes, opts.max_pixels)?;
    let (width, height) = (img.width(), img.height());
    let main = if format == ImageFormat::Gif {
        None
    } else {
        Some(encode(
            &fit(&img, opts.max_side, FilterType::Lanczos3),
            opts.quality,
        )?)
    };
    let thumb = encode(
        &fit(&img, opts.thumb_side, FilterType::Triangle),
        opts.quality,
    )?;
    Ok(ProcessedImage {
        main,
        thumb,
        width,
        height,
    })
}

/// A square profile photo: upright, centre-cropped, `side` pixels, JPEG, no metadata.
pub fn avatar(bytes: &[u8], side: u32, max_pixels: u64) -> Result<Rendition, MediaError> {
    let (img, _) = decode(bytes, max_pixels)?;
    let edge = img.width().min(img.height());
    let square = img.crop_imm(
        (img.width() - edge) / 2,
        (img.height() - edge) / 2,
        edge,
        edge,
    );
    let sized = if edge > side {
        square.resize_exact(side, side, FilterType::Lanczos3)
    } else {
        square
    };
    // A profile photo is always shown on a solid background, so flatten to JPEG,
    // onto white rather than the black that dropping the alpha channel would give.
    encode_jpeg(&flatten_on_white(&sized), 85)
}
