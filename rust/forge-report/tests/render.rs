//! End-to-end: specs in, well-formed PDF and PowerPoint out.

use std::io::Read;

fn report_spec(rows: usize) -> String {
    let table_rows: Vec<Vec<String>> = (0..rows)
        .map(|i| {
            vec![
                format!("Learner {i} with a fairly long name that wraps"),
                "Compliant".into(),
                "3/4".into(),
            ]
        })
        .collect();
    serde_json::json!({
        "accent": "#0E7C66",
        "title": "Acme Compliance & Competency Report",
        "heading": "Acme & Sons <Logistics>",
        "subheading": "Compliance & Competency Report",
        "intro": "Period 01 Jan 2026 to 05 Dec 2026.",
        "titleLine": "Period 01 Jan 2026 to 05 Dec 2026",
        "footer": "Acme · Report",
        "slideFooter": "Acme · 2026",
        "tiles": [{"label": "Compliance rate", "value": "91.4%", "note": "assignments not overdue"}],
        "pdf": [
            {"chart": {"title": "By course (%)", "kind": "column", "categories": ["A", "B"],
                       "series": [{"name": "Compliance", "values": [80.5, null]}]}},
            {"chart": {"title": "Trend", "kind": "line", "categories": ["Jan", "Feb", "Mar"],
                       "series": [{"name": "Score", "values": [50, null, 70]}]}},
            {"table": {"title": "Roster", "header": ["Learner", "Status", "Done"], "rows": table_rows}},
            {"table": {"title": "Empty", "header": ["A"], "rows": []}}
        ],
        "pptx": [
            {"chart": {"title": "Evaluations", "kind": "bar", "categories": ["Current", "Expired"],
                       "series": [{"name": "Evaluations", "values": [120, 6]}], "percent": false}},
            {"table": {"title": "Roster", "header": ["Learner", "Status", "Done"], "rows": table_rows}}
        ]
    })
    .to_string()
}

fn pages(pdf: &[u8]) -> usize {
    let text = String::from_utf8_lossy(pdf);
    text.matches("/Type /Page\n").count()
        + text.matches("/Type /Page ").count()
        + text.matches("/Type /Page/").count()
}

#[test]
fn report_pdf_is_a_pdf_and_breaks_long_tables_across_pages() {
    let short = forge_report::report_pdf(&report_spec(5), None).unwrap();
    assert!(short.starts_with(b"%PDF-"));
    assert!(short.ends_with(b"%%EOF") || short.ends_with(b"%%EOF\n"));
    let long = forge_report::report_pdf(&report_spec(400), None).unwrap();
    assert!(long.len() > short.len());
    assert!(
        pages(&long) > pages(&short),
        "{} vs {}",
        pages(&long),
        pages(&short)
    );
}

fn unzip(bytes: &[u8]) -> Vec<(String, Vec<u8>)> {
    // Walk the local headers of our own writer's output (stored or deflated).
    let mut out = Vec::new();
    let mut at = 0;
    while at + 30 <= bytes.len() && bytes[at..at + 4] == [0x50, 0x4b, 0x03, 0x04] {
        let u16_at = |o: usize| u16::from_le_bytes([bytes[at + o], bytes[at + o + 1]]) as usize;
        let u32_at = |o: usize| {
            u32::from_le_bytes([
                bytes[at + o],
                bytes[at + o + 1],
                bytes[at + o + 2],
                bytes[at + o + 3],
            ]) as usize
        };
        let (method, size, name_len, extra) = (u16_at(8), u32_at(18), u16_at(26), u16_at(28));
        let name = String::from_utf8(bytes[at + 30..at + 30 + name_len].to_vec()).unwrap();
        let start = at + 30 + name_len + extra;
        let body = &bytes[start..start + size];
        let data = if method == 8 {
            let mut data = Vec::new();
            flate2::read::DeflateDecoder::new(body)
                .read_to_end(&mut data)
                .unwrap();
            data
        } else {
            body.to_vec()
        };
        out.push((name, data));
        at = start + size;
    }
    out
}

#[test]
fn report_pptx_is_a_complete_package() {
    let deck = forge_report::report_pptx(&report_spec(30), None).unwrap();
    let parts = unzip(&deck);
    let names: Vec<&str> = parts.iter().map(|(n, _)| n.as_str()).collect();
    assert_eq!(names[0], "[Content_Types].xml");
    for needed in [
        "ppt/presentation.xml",
        "ppt/slideMasters/slideMaster1.xml",
        "ppt/slideLayouts/slideLayout1.xml",
        "ppt/theme/theme1.xml",
        "ppt/charts/chart1.xml",
        "ppt/embeddings/Microsoft_Excel_Sheet1.xlsx",
    ] {
        assert!(names.contains(&needed), "missing {needed}");
    }
    // Title, summary, one chart, and 30 rows at 12 a slide.
    let slides = names
        .iter()
        .filter(|n| n.starts_with("ppt/slides/slide"))
        .count();
    assert_eq!(slides, 2 + 1 + 3);
    let types = String::from_utf8(parts[0].1.clone()).unwrap();
    assert!(types.contains("/ppt/slides/slide6.xml"));
    let title = parts
        .iter()
        .find(|(n, _)| n == "ppt/slides/slide1.xml")
        .unwrap();
    let title = String::from_utf8(title.1.clone()).unwrap();
    assert!(title.contains("Acme &amp; Sons &lt;Logistics&gt;"));
    let chart = parts
        .iter()
        .find(|(n, _)| n == "ppt/charts/chart1.xml")
        .unwrap();
    let chart = String::from_utf8(chart.1.clone()).unwrap();
    assert!(chart.contains(r#"<c:barDir val="bar"/>"#) && chart.contains("<c:v>120</c:v>"));
}

#[test]
fn certificates_one_page_each_and_logo_once() {
    let logo = {
        let mut png = Vec::new();
        let mut encoder = png::Encoder::new(&mut png, 2, 1);
        encoder.set_color(png::ColorType::Rgba);
        encoder.set_depth(png::BitDepth::Eight);
        encoder
            .write_header()
            .unwrap()
            .write_image_data(&[255, 0, 0, 255, 0, 0, 255, 128])
            .unwrap();
        png
    };
    let spec = serde_json::json!({
        "accent": "123456",
        "title": "Certificates",
        "issuer": "Acme",
        "certificates": (0..3).map(|i| serde_json::json!({
            "recipient": format!("Person {i}"),
            "course": "Forklift safety",
            "completedOn": "05 December 2026",
            "certificateId": "abc"
        })).collect::<Vec<_>>()
    })
    .to_string();
    let pdf = forge_report::certificates_pdf(&spec, Some(&logo)).unwrap();
    assert_eq!(pages(&pdf), 3);
    let text = String::from_utf8_lossy(&pdf);
    assert_eq!(
        text.matches("/Subtype /Image").count(),
        2,
        "the picture and its alpha mask, once"
    );
}

#[test]
fn certificate_with_qr_and_expiry() {
    let spec = serde_json::json!({
        "accent": "DC481B",
        "title": "Certificate",
        "issuer": "Acme",
        "certificates": [{
            "recipient": "Ada Lovelace",
            "course": "Forklift operator",
            "completedOn": "05 December 2026",
            "expiresOn": "05 December 2029",
            "certificateId": "ABCD-EFGH-JKMN",
            "verify": "Check it at soteriaforge.online/verify",
            "qr": "https://soteriaforge.online/verify/ABCD-EFGH-JKMN"
        }]
    })
    .to_string();
    let pdf = forge_report::certificates_pdf(&spec, None).unwrap();
    assert_eq!(pages(&pdf), 1);
    assert_eq!(forge_report::CERTIFICATE_SPEC, 2);
}

#[test]
fn bad_input_is_an_error_not_a_panic() {
    assert!(forge_report::report_pdf("{}", None).is_err());
    assert!(forge_report::report_pptx("not json", None).is_err());
    assert!(forge_report::report_pdf(&report_spec(1), Some(b"not a png")).is_err());
    let empty = r#"{"accent":"x","title":"t","issuer":"i","certificates":[]}"#;
    assert!(forge_report::certificates_pdf(empty, None).is_err());
}
