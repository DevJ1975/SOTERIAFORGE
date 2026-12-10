//! The input: what to draw, already worded and formatted by Django.
//!
//! Django keeps the wording (labels, number and date formats) in one place,
//! `apps/reports/client_export.py`, and sends this as JSON. This crate only lays it out.

use serde::Deserialize;

/// The client compliance & competency report.
#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Report {
    /// The tenant's brand colour, `RRGGBB` (with or without `#`).
    pub accent: String,
    /// Document title for the file's metadata.
    pub title: String,
    #[serde(default = "default_author")]
    pub author: String,
    /// Big heading: the tenant's name.
    pub heading: String,
    /// "Compliance & Competency Report".
    pub subheading: String,
    /// Under the heading in the PDF.
    pub intro: String,
    /// Under the heading on the title slide.
    pub title_line: String,
    /// Left side of the PDF page footer.
    pub footer: String,
    /// Bottom line of every titled slide.
    pub slide_footer: String,
    pub tiles: Vec<Tile>,
    /// PDF body after the scorecard, in order.
    #[serde(default)]
    pub pdf: Vec<Section>,
    /// Slides after the scorecard, in order. A table may take several slides.
    #[serde(default)]
    pub pptx: Vec<Section>,
    #[serde(default = "default_slide_rows")]
    pub slide_rows: usize,
    #[serde(default = "default_max_table_slides")]
    pub max_table_slides: usize,
    /// Shown on the last slide of a table cut short by `max_table_slides`;
    /// `{n}` becomes the number of rows left out.
    #[serde(default = "default_more_rows")]
    pub more_rows: String,
}

fn default_author() -> String {
    "Soteria Forge".into()
}
fn default_slide_rows() -> usize {
    12
}
fn default_max_table_slides() -> usize {
    5
}
fn default_more_rows() -> String {
    "{n} more rows are in the PDF and CSV exports.".into()
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Tile {
    pub label: String,
    pub value: String,
    pub note: String,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum Section {
    Chart(Chart),
    Table(Table),
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum ChartKind {
    /// Vertical bars.
    Column,
    /// Horizontal bars.
    Bar,
    /// Lines with markers.
    Line,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Chart {
    pub title: String,
    pub kind: ChartKind,
    pub categories: Vec<String>,
    pub series: Vec<Series>,
    /// A 0-100 scale; otherwise the scale fits the data.
    #[serde(default = "yes")]
    pub percent: bool,
}

fn yes() -> bool {
    true
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Series {
    pub name: String,
    pub values: Vec<Option<f64>>,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Table {
    pub title: String,
    pub header: Vec<String>,
    pub rows: Vec<Vec<String>>,
    /// PDF: start the table on a new page rather than split it, when it fits on one.
    #[serde(default)]
    pub keep_together: bool,
}

/// One or more completion certificates, one page each.
#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Certificates {
    pub accent: String,
    /// Document title for the file's metadata.
    pub title: String,
    #[serde(default = "default_author")]
    pub author: String,
    /// The issuing organisation (the tenant).
    pub issuer: String,
    #[serde(default = "default_cert_heading")]
    pub heading: String,
    pub certificates: Vec<Certificate>,
}

fn default_cert_heading() -> String {
    "Certificate of Completion".into()
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Certificate {
    pub recipient: String,
    pub course: String,
    /// Already formatted, e.g. "05 Dec 2026".
    pub completed_on: String,
    /// Shown small at the bottom so a reader can quote it.
    pub certificate_id: String,
    /// Optional extra line under the course, e.g. "Final score 92%".
    #[serde(default)]
    pub detail: Option<String>,
    /// Optional line at the foot of the page, e.g. a verification address.
    #[serde(default)]
    pub verify: Option<String>,
    /// Already formatted end of validity, e.g. "05 December 2028". Shown in the footer
    /// in place of "Issued by" (the issuer is already at the top of the page).
    #[serde(default)]
    pub expires_on: Option<String>,
    /// A URL drawn as a QR code at the bottom right: the public verification page.
    #[serde(default)]
    pub qr: Option<String>,
}
