//! Soteria Forge documents rendered in Rust: the client compliance & competency report
//! (PDF and PowerPoint) and completion certificates (PDF).
//!
//! Django works out the numbers and the wording (`backend/apps/reports/`) and sends a
//! JSON spec ([`spec`]); this crate only lays it out, fast and with no I/O. The tenant
//! logo arrives as PNG bytes already fetched and checked by Django.

mod certificate;
mod image;
mod metrics;
mod pdf;
mod pptx;
mod qr;
mod report_pdf;
pub mod spec;
mod text;
mod zip;

use std::fmt;

/// Bumped when the spec format changes in a way Django must know about.
pub const SPEC_VERSION: u32 = 1;

/// The certificate spec's own version. 2 added `expiresOn` and `qr`; Django sends them
/// only to a module that reports 2 or more (an older wheel refuses unknown fields).
pub const CERTIFICATE_SPEC: u32 = 2;

#[derive(Debug)]
pub enum Error {
    /// The spec isn't valid JSON or doesn't have the expected shape.
    Spec(String),
    /// The logo isn't a PNG we can use.
    Logo(String),
}

impl fmt::Display for Error {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Error::Spec(why) => write!(f, "invalid report spec: {why}"),
            Error::Logo(why) => write!(f, "unusable logo: {why}"),
        }
    }
}

impl std::error::Error for Error {}

fn parse<T: serde::de::DeserializeOwned>(json: &str) -> Result<T, Error> {
    serde_json::from_str(json).map_err(|e| Error::Spec(e.to_string()))
}

fn decode_logo(logo: Option<&[u8]>) -> Result<Option<image::Logo>, Error> {
    logo.filter(|b| !b.is_empty())
        .map(image::Logo::decode)
        .transpose()
}

/// The client report as PDF bytes.
pub fn report_pdf(spec_json: &str, logo_png: Option<&[u8]>) -> Result<Vec<u8>, Error> {
    let report: spec::Report = parse(spec_json)?;
    let logo = decode_logo(logo_png)?;
    Ok(report_pdf::render(&report, logo.as_ref()))
}

/// The client report as PowerPoint (.pptx) bytes.
pub fn report_pptx(spec_json: &str, logo_png: Option<&[u8]>) -> Result<Vec<u8>, Error> {
    let report: spec::Report = parse(spec_json)?;
    let logo = decode_logo(logo_png)?;
    Ok(pptx::render(&report, logo.as_ref()))
}

/// Completion certificates, one page each, as PDF bytes.
pub fn certificates_pdf(spec_json: &str, logo_png: Option<&[u8]>) -> Result<Vec<u8>, Error> {
    let spec: spec::Certificates = parse(spec_json)?;
    if spec.certificates.is_empty() {
        return Err(Error::Spec("no certificates".into()));
    }
    let logo = decode_logo(logo_png)?;
    Ok(certificate::render(&spec, logo.as_ref()))
}
