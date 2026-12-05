use std::io::Cursor;
use std::path::PathBuf;
use std::process::Command;

use forge_media::video::{self, Plan, VideoInfo, VideoOptions};
use forge_media::{check_upload, process_image, sniff, Family, ImageOptions, Rejection};
use image::{DynamicImage, ImageFormat, Rgb, RgbImage, Rgba, RgbaImage};

fn encode(img: &DynamicImage, format: ImageFormat) -> Vec<u8> {
    let mut out = Cursor::new(Vec::new());
    img.write_to(&mut out, format).unwrap();
    out.into_inner()
}

fn photo(w: u32, h: u32) -> DynamicImage {
    DynamicImage::ImageRgb8(RgbImage::from_fn(w, h, |x, y| {
        Rgb([(x % 256) as u8, (y % 256) as u8, 128])
    }))
}

/// A JPEG with an Exif block saying "turn 90 degrees clockwise" (orientation 6).
fn rotated_jpeg(w: u32, h: u32) -> Vec<u8> {
    let jpeg = encode(&photo(w, h), ImageFormat::Jpeg);
    let mut tiff = b"MM\0\x2a\0\0\0\x08".to_vec();
    tiff.extend([0, 1]); // one entry
    tiff.extend([0x01, 0x12, 0, 3, 0, 0, 0, 1, 0, 6, 0, 0]); // Orientation = 6
    tiff.extend([0, 0, 0, 0]);
    let mut app1 = b"Exif\0\0".to_vec();
    app1.extend(tiff);
    let len = (app1.len() + 2) as u16;
    let mut out = vec![0xFF, 0xD8, 0xFF, 0xE1];
    out.extend(len.to_be_bytes());
    out.extend(app1);
    out.extend(&jpeg[2..]);
    out
}

#[test]
fn sniffs_common_types() {
    let jpeg = encode(&photo(4, 4), ImageFormat::Jpeg);
    let png = encode(&photo(4, 4), ImageFormat::Png);
    assert_eq!(sniff(&jpeg).unwrap().mime, "image/jpeg");
    assert_eq!(sniff(&png).unwrap().mime, "image/png");
    assert_eq!(sniff(b"GIF89a....").unwrap().mime, "image/gif");
    assert_eq!(sniff(b"RIFF\0\0\0\0WEBPVP8 ").unwrap().mime, "image/webp");
    assert_eq!(sniff(b"RIFF\0\0\0\0WAVEfmt ").unwrap().mime, "audio/wav");
    assert_eq!(
        sniff(b"\0\0\0\x18ftypmp42\0\0\0\0isomavc1").unwrap().mime,
        "video/mp4"
    );
    assert_eq!(
        sniff(b"\0\0\0\x14ftypqt  \0\0\0\0qt  ").unwrap().mime,
        "video/quicktime"
    );
    assert_eq!(
        sniff(b"\0\0\0\x18ftypheic\0\0\0\0mif1heic").unwrap().mime,
        "image/heic"
    );
    assert_eq!(
        sniff(b"\0\0\0\x1cftypavif\0\0\0\0avifmif1miaf")
            .unwrap()
            .mime,
        "image/avif"
    );
    assert_eq!(
        sniff(b"\0\0\0\x18ftypM4A \0\0\0\0M4A isom").unwrap().mime,
        "audio/mp4"
    );
    assert_eq!(
        sniff(b"\x1a\x45\xdf\xa3\x9f\x42\x86\x81\x01\x42\x82\x84webm")
            .unwrap()
            .mime,
        "video/webm"
    );
    assert_eq!(sniff(b"ID3\x04\0\0").unwrap().mime, "audio/mpeg");
    assert_eq!(sniff(b"%PDF-1.7\n").unwrap().mime, "application/pdf");
    assert_eq!(sniff(b"PK\x03\x04\x14\0").unwrap().mime, "application/zip");
    assert_eq!(sniff(b"hello, world").map(|k| k.mime), None);
}

#[test]
fn refuses_active_content_however_it_is_named() {
    let cases: [&[u8]; 6] = [
        b"<svg xmlns='http://www.w3.org/2000/svg' onload='alert(1)'/>",
        b"\xEF\xBB\xBF<!DOCTYPE html><html>",
        b"   <SCRIPT>alert(1)</SCRIPT>",
        b"<?xml version='1.0'?><x/>",
        b"MZ\x90\0\x03\0\0\0",
        b"\x7fELF\x02\x01\x01",
    ];
    for bytes in cases {
        for declared in ["image/png", "text/plain", "", "application/octet-stream"] {
            assert!(
                matches!(check_upload(declared, bytes), Err(Rejection::Active(_))),
                "{declared} {:?}",
                String::from_utf8_lossy(bytes)
            );
        }
    }
    let png = encode(&photo(2, 2), ImageFormat::Png);
    assert!(matches!(
        check_upload("image/svg+xml", &png),
        Err(Rejection::Active(_))
    ));
}

#[test]
fn the_bytes_decide_the_type() {
    let png = encode(&photo(2, 2), ImageFormat::Png);
    // A PNG named .jpg: accepted, stored as PNG.
    let v = check_upload("image/jpeg", &png).unwrap();
    assert_eq!(v.content_type, "image/png");
    assert_eq!(v.family, Family::Image);
    assert!(v.corrected);
    // No declared type at all.
    assert_eq!(check_upload("", &png).unwrap().content_type, "image/png");
    // A picture that says it is a video.
    assert!(matches!(
        check_upload("video/mp4", &png),
        Err(Rejection::Mismatch { .. })
    ));
    // A .mov sent as video/mp4 is still a video.
    let mov = b"\0\0\0\x14ftypqt  \0\0\0\0qt  ";
    let v = check_upload("video/mp4", mov).unwrap();
    assert_eq!(v.content_type, "video/quicktime");
    // Text pretending to be a PDF.
    assert!(matches!(
        check_upload("application/pdf", b"just words"),
        Err(Rejection::Mismatch { .. })
    ));
    // Text types keep the declared type.
    assert_eq!(
        check_upload("text/csv", b"a,b\n1,2\n")
            .unwrap()
            .content_type,
        "text/csv"
    );
    assert_eq!(
        check_upload("text/vtt", b"WEBVTT\n\n")
            .unwrap()
            .content_type,
        "text/vtt"
    );
    assert_eq!(
        check_upload("", "caf\u{e9}".as_bytes())
            .unwrap()
            .content_type,
        "text/plain"
    );
    // Declared types outside the accepted families, whatever the bytes.
    assert!(matches!(
        check_upload("application/javascript", &png),
        Err(Rejection::Unknown)
    ));
    assert!(matches!(
        check_upload("application/x-msdownload", &png),
        Err(Rejection::Unknown)
    ));
    // Unknown binary, HEIC and empty files.
    assert!(matches!(
        check_upload("application/octet-stream", &[0, 1, 2, 3, 0xFE]),
        Err(Rejection::Unknown)
    ));
    let heic = b"\0\0\0\x18ftypheic\0\0\0\0mif1heic";
    assert!(matches!(
        check_upload("image/heic", heic),
        Err(Rejection::Heic)
    ));
    assert!(matches!(
        check_upload("text/plain", b""),
        Err(Rejection::Empty)
    ));
}

#[test]
fn shrinks_pictures_and_makes_thumbnails() {
    let jpeg = encode(&photo(3000, 2000), ImageFormat::Jpeg);
    let done = process_image(&jpeg, &ImageOptions::default()).unwrap();
    assert_eq!((done.width, done.height), (3000, 2000));
    let main = done.main.unwrap();
    assert_eq!(
        (main.width, main.height, main.mime),
        (1920, 1280, "image/jpeg")
    );
    assert_eq!((done.thumb.width, done.thumb.height), (480, 320));
    assert_eq!(sniff(&main.bytes).unwrap().mime, "image/jpeg");
    // Small pictures keep their size.
    let small = encode(&photo(300, 200), ImageFormat::Png);
    let done = process_image(&small, &ImageOptions::default()).unwrap();
    let main = done.main.unwrap();
    assert_eq!(
        (main.width, main.height, main.mime),
        (300, 200, "image/jpeg")
    );
}

#[test]
fn turns_phone_photos_upright_and_drops_exif() {
    let jpeg = rotated_jpeg(400, 200);
    assert!(jpeg.windows(4).any(|w| w == b"Exif"));
    let done = process_image(&jpeg, &ImageOptions::default()).unwrap();
    assert_eq!((done.width, done.height), (200, 400));
    let main = done.main.unwrap();
    assert_eq!((main.width, main.height), (200, 400));
    assert!(!main.bytes.windows(4).any(|w| w == b"Exif"));
}

#[test]
fn keeps_transparency_as_png() {
    let img = DynamicImage::ImageRgba8(RgbaImage::from_fn(64, 64, |x, _| {
        Rgba([255, 0, 0, if x < 32 { 0 } else { 255 }])
    }));
    let done = process_image(&encode(&img, ImageFormat::Png), &ImageOptions::default()).unwrap();
    assert_eq!(done.main.unwrap().mime, "image/png");
    // An alpha channel that is fully opaque is just a photo.
    let opaque = DynamicImage::ImageRgba8(RgbaImage::from_pixel(8, 8, Rgba([1, 2, 3, 255])));
    let done = process_image(&encode(&opaque, ImageFormat::Png), &ImageOptions::default()).unwrap();
    assert_eq!(done.main.unwrap().mime, "image/jpeg");
}

#[test]
fn keeps_gifs_as_they_are() {
    let gif = encode(&photo(50, 40), ImageFormat::Gif);
    let done = process_image(&gif, &ImageOptions::default()).unwrap();
    assert!(done.main.is_none());
    assert_eq!((done.thumb.width, done.thumb.height), (50, 40));
}

fn crc32(data: &[u8]) -> u32 {
    let mut crc = !0u32;
    for &b in data {
        crc ^= u32::from(b);
        for _ in 0..8 {
            crc = if crc & 1 == 1 {
                (crc >> 1) ^ 0xEDB8_8320
            } else {
                crc >> 1
            };
        }
    }
    !crc
}

#[test]
fn refuses_decompression_bombs_before_decoding() {
    // A PNG header claiming 100,000 x 100,000 pixels.
    let mut png = encode(&photo(1, 1), ImageFormat::Png);
    png[16..20].copy_from_slice(&100_000u32.to_be_bytes());
    png[20..24].copy_from_slice(&100_000u32.to_be_bytes());
    let crc = crc32(&png[12..29]);
    png[29..33].copy_from_slice(&crc.to_be_bytes());
    let err = process_image(&png, &ImageOptions::default()).unwrap_err();
    assert!(err.to_string().contains("too big"), "{err}");
    // Garbage after a JPEG signature.
    assert!(process_image(b"\xFF\xD8\xFF\xE0garbage", &ImageOptions::default()).is_err());
}

#[test]
fn avatars_are_square_jpegs() {
    let png = encode(&photo(900, 600), ImageFormat::Png);
    let a = forge_media::avatar(&png, 512, 40_000_000).unwrap();
    assert_eq!((a.width, a.height, a.mime), (512, 512, "image/jpeg"));
    let tiny =
        forge_media::avatar(&encode(&photo(100, 80), ImageFormat::Png), 512, 40_000_000).unwrap();
    assert_eq!((tiny.width, tiny.height), (80, 80));
}

fn info(
    container: &str,
    codec: &str,
    w: u32,
    h: u32,
    rotation: i32,
    audio: Option<&str>,
) -> VideoInfo {
    VideoInfo {
        container: container.into(),
        duration_ms: 12_000,
        video_codec: codec.into(),
        pix_fmt: "yuv420p".into(),
        width: w,
        height: h,
        rotation,
        audio_codec: audio.map(Into::into),
    }
}

#[test]
fn plans_remux_or_transcode() {
    let o = VideoOptions::default();
    let mp4 = "mov,mp4,m4a,3gp,3g2,mj2";
    assert_eq!(
        video::plan(&info(mp4, "h264", 1280, 720, 0, Some("aac")), &o).unwrap(),
        Plan::Remux
    );
    assert_eq!(
        video::plan(&info(mp4, "h264", 640, 360, 0, None), &o).unwrap(),
        Plan::Remux
    );
    // 1080p phone video: shrink to 720p.
    assert_eq!(
        video::plan(&info(mp4, "h264", 1920, 1080, 0, Some("aac")), &o).unwrap(),
        Plan::Transcode {
            width: 1280,
            height: 720
        }
    );
    // Portrait (stored landscape with rotation): fit 720 x 1280.
    assert_eq!(
        video::plan(&info(mp4, "hevc", 1920, 1080, -90, Some("aac")), &o).unwrap(),
        Plan::Transcode {
            width: 720,
            height: 1280
        }
    );
    // HEVC, VP9 and odd audio are re-encoded even when small.
    assert!(matches!(
        video::plan(&info(mp4, "hevc", 640, 360, 0, None), &o).unwrap(),
        Plan::Transcode { .. }
    ));
    assert!(matches!(
        video::plan(&info("matroska,webm", "vp9", 640, 360, 0, Some("opus")), &o).unwrap(),
        Plan::Transcode {
            width: 640,
            height: 360
        }
    ));
    assert!(matches!(
        video::plan(&info(mp4, "h264", 640, 360, 0, Some("pcm_s16le")), &o).unwrap(),
        Plan::Transcode { .. }
    ));
    // Odd sizes become even.
    assert_eq!(
        video::plan(&info(mp4, "mpeg4", 641, 361, 0, None), &o).unwrap(),
        Plan::Transcode {
            width: 640,
            height: 360
        }
    );
    // Limits.
    let mut long = info(mp4, "h264", 640, 360, 0, None);
    long.duration_ms = 16 * 60 * 1000;
    assert!(video::plan(&long, &o)
        .unwrap_err()
        .to_string()
        .contains("Vimeo"));
    assert!(video::plan(&info(mp4, "h264", 10_000, 360, 0, None), &o).is_err());
}

#[test]
fn ffmpeg_is_kept_to_local_files_and_a_forced_demuxer() {
    let o = VideoOptions::default();
    let i = info("mov,mp4", "hevc", 1920, 1080, 0, Some("aac"));
    let args: Vec<String> = video::ffmpeg_args(
        &PathBuf::from("/tmp/in"),
        &PathBuf::from("/tmp/out.mp4"),
        "mov",
        Plan::Transcode {
            width: 1280,
            height: 720,
        },
        &i,
        &o,
    )
    .into_iter()
    .map(|a| a.into_string().unwrap())
    .collect();
    let joined = args.join(" ");
    for needle in [
        "-protocol_whitelist file -f mov -i /tmp/in",
        "-c:v libx264 -preset veryfast -crf 23",
        "scale=1280:720",
        "-c:a aac -b:a 128k",
        "-map_metadata -1",
        "-movflags +faststart",
        "-f mp4 -y /tmp/out.mp4",
    ] {
        assert!(joined.contains(needle), "{needle} not in {joined}");
    }
    assert!(video::demuxer_for("video/x-flv").is_err());
}

#[test]
fn parses_ffprobe_output() {
    let json = br#"{"streams":[
        {"codec_type":"video","codec_name":"h264","width":1920,"height":1080,"pix_fmt":"yuv420p",
         "side_data_list":[{"side_data_type":"Display Matrix","rotation":-90}]},
        {"codec_type":"audio","codec_name":"aac"}],
        "format":{"format_name":"mov,mp4,m4a,3gp,3g2,mj2","duration":"12.345"}}"#;
    let i = video::parse_probe(json).unwrap();
    assert_eq!(i.duration_ms, 12_345);
    assert_eq!(i.rotation, -90);
    assert_eq!(i.display_size(), (1080, 1920));
    assert_eq!(i.audio_codec.as_deref(), Some("aac"));
    let no_video = br#"{"streams":[{"codec_type":"audio","codec_name":"mp3"}],"format":{}}"#;
    assert!(matches!(
        video::parse_probe(no_video),
        Err(forge_media::MediaError::NoVideo)
    ));
}

fn have_ffmpeg() -> bool {
    Command::new("ffmpeg")
        .arg("-version")
        .output()
        .is_ok_and(|o| o.status.success())
}

/// End to end with the real ffmpeg, when it is installed (CI installs it).
#[test]
fn transcodes_a_real_video() {
    if !have_ffmpeg() {
        eprintln!("ffmpeg not installed; skipping");
        return;
    }
    let dir = std::env::temp_dir().join(format!("forge-media-{}", std::process::id()));
    std::fs::create_dir_all(&dir).unwrap();
    let src = dir.join("in.webm");
    let status = Command::new("ffmpeg")
        .args([
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=size=1920x1080:rate=10:duration=2",
        ])
        .args(["-f", "lavfi", "-i", "sine=frequency=440:duration=2"])
        .args([
            "-c:v",
            "libvpx-vp9",
            "-deadline",
            "realtime",
            "-cpu-used",
            "8",
            "-c:a",
            "libopus",
        ])
        .args(["-metadata", "title=secret location"])
        .arg(&src)
        .status()
        .unwrap();
    assert!(status.success());
    let head = std::fs::read(&src).unwrap();
    let kind = sniff(&head).unwrap();
    assert_eq!(kind.mime, "video/webm");
    let dst = dir.join("out.mp4");
    let r = video::transcode(&src, &dst, kind.mime, &VideoOptions::default()).unwrap();
    assert_eq!(
        r.plan,
        Plan::Transcode {
            width: 1280,
            height: 720
        }
    );
    assert_eq!(r.output.video_codec, "h264");
    assert_eq!(r.output.audio_codec.as_deref(), Some("aac"));
    assert_eq!((r.output.width, r.output.height), (1280, 720));
    let out = std::fs::read(&dst).unwrap();
    assert_eq!(sniff(&out).unwrap().mime, "video/mp4");
    assert!(!out.windows(15).any(|w| w == b"secret location"));
    // A second pass over our own output is only a remux.
    let again = video::transcode(
        &dst,
        &dir.join("again.mp4"),
        "video/mp4",
        &VideoOptions::default(),
    )
    .unwrap();
    assert_eq!(again.plan, Plan::Remux);
    // Poster frame.
    let png = video::frame_png(&dst, "video/mp4", 1000, &VideoOptions::default()).unwrap();
    let poster = process_image(&png, &ImageOptions::default()).unwrap();
    assert_eq!((poster.width, poster.height), (1280, 720));
    // Past the end falls back to the first frame.
    assert!(
        !video::frame_png(&dst, "video/mp4", 60_000, &VideoOptions::default())
            .unwrap()
            .is_empty()
    );
    // Not a video at all.
    let bogus = dir.join("bogus.mp4");
    std::fs::write(
        &bogus,
        b"\0\0\0\x18ftypmp42\0\0\0\0isomavc1 and then nonsense",
    )
    .unwrap();
    assert!(video::transcode(
        &bogus,
        &dir.join("x.mp4"),
        "video/mp4",
        &VideoOptions::default()
    )
    .is_err());
    let _ = std::fs::remove_dir_all(&dir);
}
