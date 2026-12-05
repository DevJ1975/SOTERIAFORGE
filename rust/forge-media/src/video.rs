//! Videos: probe, then remux or transcode to a web-safe MP4, and grab a poster frame.
//!
//! The encoding itself is done by `ffmpeg` (libx264, on the CPU: Railway has no GPU).
//! This module decides what to do and how, and keeps ffmpeg on a short leash: the
//! demuxer is forced from the sniffed type (so a file can't steer ffmpeg into playlists
//! or other protocols), only local files are allowed, metadata is dropped, and every
//! run has a time limit.

use std::ffi::OsString;
use std::io::Read;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::thread;
use std::time::Duration;

use serde::{Deserialize, Serialize};
use wait_timeout::ChildExt;

use crate::MediaError;

/// How videos are processed. The defaults suit short training clips on a small CPU.
#[derive(Debug, Clone)]
pub struct VideoOptions {
    pub ffmpeg: PathBuf,
    pub ffprobe: PathBuf,
    /// The output fits in this box (turned to match portrait videos).
    pub max_width: u32,
    pub max_height: u32,
    /// x264 constant rate factor: lower is better and bigger. 23 is x264's default.
    pub crf: u8,
    /// x264 preset. `veryfast` keeps a small CPU busy for roughly real time at 720p.
    pub preset: String,
    pub audio_kbps: u32,
    /// Longer videos are refused (belong on Vimeo).
    pub max_duration_ms: u64,
    /// Inputs bigger than this on either side are refused.
    pub max_input_side: u32,
    /// Hard limit for one ffmpeg run.
    pub timeout: Duration,
    /// ffmpeg threads; 0 lets ffmpeg choose.
    pub threads: u32,
}

impl Default for VideoOptions {
    fn default() -> Self {
        VideoOptions {
            ffmpeg: "ffmpeg".into(),
            ffprobe: "ffprobe".into(),
            max_width: 1280,
            max_height: 720,
            crf: 23,
            preset: "veryfast".into(),
            audio_kbps: 128,
            max_duration_ms: 15 * 60 * 1000,
            max_input_side: 8192,
            timeout: Duration::from_secs(30 * 60),
            threads: 0,
        }
    }
}

/// What ffprobe found in a video.
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct VideoInfo {
    /// The container ffprobe read, such as `mov,mp4,m4a,3gp,3g2,mj2`.
    pub container: String,
    pub duration_ms: u64,
    pub video_codec: String,
    pub pix_fmt: String,
    /// Stored size of the frames.
    pub width: u32,
    pub height: u32,
    /// Rotation phones record instead of turning the frames, in degrees.
    pub rotation: i32,
    pub audio_codec: Option<String>,
}

impl VideoInfo {
    /// The size the video is shown at, after rotation.
    pub fn display_size(&self) -> (u32, u32) {
        if self.rotation.rem_euclid(180) == 90 {
            (self.height, self.width)
        } else {
            (self.width, self.height)
        }
    }
}

/// What will be done to a video.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase", tag = "action")]
pub enum Plan {
    /// Already H.264 / AAC in MP4 and small enough: copy the streams into a new MP4
    /// (metadata dropped, index moved to the front so it starts playing at once).
    Remux,
    /// Re-encode to H.264 / AAC at this size (display orientation).
    Transcode { width: u32, height: u32 },
}

/// The ffmpeg demuxer for a sniffed video type. Anything else is refused.
pub fn demuxer_for(mime: &str) -> Result<&'static str, MediaError> {
    Ok(match mime {
        "video/mp4" | "video/quicktime" | "video/3gpp" => "mov",
        "video/webm" | "video/x-matroska" => "matroska",
        "video/x-msvideo" => "avi",
        "video/ogg" => "ogg",
        other => return Err(MediaError::Unsupported(format!("{other} videos"))),
    })
}

fn even(n: u32) -> u32 {
    (n / 2 * 2).max(2)
}

/// Decide what to do with a probed video. Pure, so it is tested without ffmpeg.
pub fn plan(info: &VideoInfo, opts: &VideoOptions) -> Result<Plan, MediaError> {
    if info.duration_ms > opts.max_duration_ms {
        return Err(MediaError::TooLong {
            duration_ms: info.duration_ms,
            max_ms: opts.max_duration_ms,
        });
    }
    if info.width > opts.max_input_side || info.height > opts.max_input_side {
        return Err(MediaError::TooLarge {
            width: info.width,
            height: info.height,
        });
    }
    let (dw, dh) = info.display_size();
    // Portrait videos get the box turned on its side.
    let (bw, bh) = if dh > dw {
        (opts.max_height, opts.max_width)
    } else {
        (opts.max_width, opts.max_height)
    };
    let fits = dw <= bw && dh <= bh;
    let mp4 = info.container.split(',').any(|c| c == "mp4" || c == "mov");
    let audio_ok = matches!(info.audio_codec.as_deref(), None | Some("aac"));
    if mp4 && fits && audio_ok && info.video_codec == "h264" && info.pix_fmt == "yuv420p" {
        return Ok(Plan::Remux);
    }
    let scale = f64::min(
        1.0,
        f64::min(f64::from(bw) / f64::from(dw), f64::from(bh) / f64::from(dh)),
    );
    Ok(Plan::Transcode {
        width: even((f64::from(dw) * scale).round() as u32),
        height: even((f64::from(dh) * scale).round() as u32),
    })
}

fn input_args(src: &Path, demuxer: &str) -> Vec<OsString> {
    let mut a: Vec<OsString> = ["-nostdin", "-hide_banner", "-loglevel", "error"]
        .iter()
        .map(OsString::from)
        .collect();
    a.extend(["-protocol_whitelist", "file", "-f", demuxer, "-i"].map(OsString::from));
    a.push(src.as_os_str().to_owned());
    a
}

/// The ffmpeg arguments that carry out `plan`. Pure, so it is tested without ffmpeg.
pub fn ffmpeg_args(
    src: &Path,
    dst: &Path,
    demuxer: &str,
    plan: Plan,
    info: &VideoInfo,
    opts: &VideoOptions,
) -> Vec<OsString> {
    let mut a = input_args(src, demuxer);
    let push = |a: &mut Vec<OsString>, items: &[&str]| a.extend(items.iter().map(OsString::from));
    push(&mut a, &["-map", "0:v:0", "-map", "0:a:0?"]);
    match plan {
        Plan::Remux => push(&mut a, &["-c", "copy"]),
        Plan::Transcode { width, height } => {
            let crf = opts.crf.to_string();
            // ffmpeg turns rotated videos upright before the filter, so the size is
            // the display size.
            let vf = format!("scale={width}:{height}:flags=lanczos,setsar=1");
            push(
                &mut a,
                &[
                    "-c:v",
                    "libx264",
                    "-preset",
                    &opts.preset,
                    "-crf",
                    &crf,
                    "-profile:v",
                    "high",
                    "-pix_fmt",
                    "yuv420p",
                    "-vf",
                    &vf,
                ],
            );
            if info.audio_codec.is_some() {
                let kbps = format!("{}k", opts.audio_kbps);
                push(&mut a, &["-c:a", "aac", "-b:a", &kbps, "-ac", "2"]);
            }
            if opts.threads > 0 {
                let t = opts.threads.to_string();
                push(&mut a, &["-threads", &t]);
            }
        }
    }
    push(
        &mut a,
        &[
            "-sn",
            "-dn",
            "-map_metadata",
            "-1",
            "-map_chapters",
            "-1",
            "-movflags",
            "+faststart",
            "-max_muxing_queue_size",
            "1024",
            "-f",
            "mp4",
            "-y",
        ],
    );
    a.push(dst.as_os_str().to_owned());
    a
}

/// Run a program with a time limit; returns its stdout. Its stderr becomes the error.
fn run(program: &Path, args: &[OsString], timeout: Duration) -> Result<Vec<u8>, MediaError> {
    let mut child = Command::new(program)
        .args(args)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|e| MediaError::Tool(format!("{} could not start: {e}", program.display())))?;
    // Drain both pipes on threads so a chatty process can't fill one and stall.
    let mut out = child.stdout.take().expect("piped stdout");
    let mut err = child.stderr.take().expect("piped stderr");
    let out_thread = thread::spawn(move || {
        let mut buf = Vec::new();
        let _ = out.read_to_end(&mut buf);
        buf
    });
    let err_thread = thread::spawn(move || {
        let mut buf = Vec::new();
        let _ = err.by_ref().take(64 * 1024).read_to_end(&mut buf);
        let _ = std::io::copy(&mut err, &mut std::io::sink());
        buf
    });
    let status = match child
        .wait_timeout(timeout)
        .map_err(|e| MediaError::Tool(e.to_string()))?
    {
        Some(status) => status,
        None => {
            let _ = child.kill();
            let _ = child.wait();
            return Err(MediaError::Timeout(timeout.as_secs()));
        }
    };
    let stdout = out_thread.join().unwrap_or_default();
    let stderr = err_thread.join().unwrap_or_default();
    if !status.success() {
        let text = String::from_utf8_lossy(&stderr);
        let last = text
            .lines()
            .rev()
            .find(|l| !l.trim().is_empty())
            .unwrap_or("");
        return Err(MediaError::Tool(format!(
            "{} failed ({status}): {}",
            program.file_name().unwrap_or_default().to_string_lossy(),
            last.chars().take(300).collect::<String>()
        )));
    }
    Ok(stdout)
}

#[derive(Deserialize)]
struct ProbeOut {
    #[serde(default)]
    streams: Vec<ProbeStream>,
    format: Option<ProbeFormat>,
}

#[derive(Deserialize)]
struct ProbeStream {
    codec_type: Option<String>,
    codec_name: Option<String>,
    width: Option<u32>,
    height: Option<u32>,
    pix_fmt: Option<String>,
    duration: Option<String>,
    #[serde(default)]
    tags: serde_json::Map<String, serde_json::Value>,
    #[serde(default)]
    side_data_list: Vec<serde_json::Value>,
}

#[derive(Deserialize)]
struct ProbeFormat {
    format_name: Option<String>,
    duration: Option<String>,
}

fn seconds_to_ms(s: Option<&str>) -> Option<u64> {
    let secs: f64 = s?.parse().ok()?;
    (secs.is_finite() && secs >= 0.0).then(|| (secs * 1000.0).round() as u64)
}

/// Read ffprobe's JSON output. Public so it is tested without ffprobe.
pub fn parse_probe(json: &[u8]) -> Result<VideoInfo, MediaError> {
    let out: ProbeOut =
        serde_json::from_slice(json).map_err(|e| MediaError::Probe(e.to_string()))?;
    let video = out
        .streams
        .iter()
        .find(|s| s.codec_type.as_deref() == Some("video"))
        .ok_or(MediaError::NoVideo)?;
    let audio = out
        .streams
        .iter()
        .find(|s| s.codec_type.as_deref() == Some("audio"));
    let format = out.format.as_ref();
    let duration_ms = seconds_to_ms(format.and_then(|f| f.duration.as_deref()))
        .or_else(|| seconds_to_ms(video.duration.as_deref()))
        .unwrap_or(0);
    let rotation = video
        .side_data_list
        .iter()
        .find_map(|d| d.get("rotation").and_then(serde_json::Value::as_i64))
        .or_else(|| {
            video
                .tags
                .get("rotate")
                .and_then(|v| v.as_str())
                .and_then(|v| v.parse().ok())
        })
        .unwrap_or(0) as i32;
    Ok(VideoInfo {
        container: format
            .and_then(|f| f.format_name.clone())
            .unwrap_or_default(),
        duration_ms,
        video_codec: video.codec_name.clone().unwrap_or_default(),
        pix_fmt: video.pix_fmt.clone().unwrap_or_default(),
        width: video.width.ok_or(MediaError::NoVideo)?,
        height: video.height.ok_or(MediaError::NoVideo)?,
        rotation,
        audio_codec: audio.and_then(|a| a.codec_name.clone()),
    })
}

/// Probe a video file whose sniffed type is `mime`.
pub fn probe(src: &Path, mime: &str, opts: &VideoOptions) -> Result<VideoInfo, MediaError> {
    let demuxer = demuxer_for(mime)?;
    let mut args: Vec<OsString> = [
        "-v",
        "error",
        "-protocol_whitelist",
        "file",
        "-f",
        demuxer,
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
    ]
    .iter()
    .map(OsString::from)
    .collect();
    args.push(src.as_os_str().to_owned());
    let json = run(&opts.ffprobe, &args, Duration::from_secs(60))?;
    parse_probe(&json)
}

/// The outcome of [`transcode`].
#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct VideoResult {
    pub input: VideoInfo,
    pub plan: Plan,
    /// The written MP4.
    pub output: VideoInfo,
}

/// Turn the video at `src` (sniffed as `mime`) into a web-safe MP4 at `dst`.
pub fn transcode(
    src: &Path,
    dst: &Path,
    mime: &str,
    opts: &VideoOptions,
) -> Result<VideoResult, MediaError> {
    let demuxer = demuxer_for(mime)?;
    let input = probe(src, mime, opts)?;
    let plan = plan(&input, opts)?;
    run(
        &opts.ffmpeg,
        &ffmpeg_args(src, dst, demuxer, plan, &input, opts),
        opts.timeout,
    )?;
    let output = probe(dst, "video/mp4", opts)?;
    Ok(VideoResult {
        input,
        plan,
        output,
    })
}

/// One frame of the video at `at_ms` (or the first, if the video is shorter), as PNG
/// bytes. Feed it to [`crate::process_image`] for a JPEG poster and thumbnail.
pub fn frame_png(
    src: &Path,
    mime: &str,
    at_ms: u64,
    opts: &VideoOptions,
) -> Result<Vec<u8>, MediaError> {
    let demuxer = demuxer_for(mime)?;
    let grab = |at: u64| {
        let mut a: Vec<OsString> = vec![
            "-ss".into(),
            format!("{}.{:03}", at / 1000, at % 1000).into(),
        ];
        a.extend(input_args(src, demuxer));
        a.extend(
            [
                "-map",
                "0:v:0",
                "-frames:v",
                "1",
                "-f",
                "image2pipe",
                "-c:v",
                "png",
                "-",
            ]
            .map(OsString::from),
        );
        run(&opts.ffmpeg, &a, Duration::from_secs(120))
    };
    let png = grab(at_ms)?;
    if !png.is_empty() {
        return Ok(png);
    }
    let png = grab(0)?;
    if png.is_empty() {
        return Err(MediaError::NoVideo);
    }
    Ok(png)
}
