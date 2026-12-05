//! `imsmanifest.xml`: decoded, parsed without entities, then held to the import rules.

use roxmltree::{Document, Node, ParsingOptions};

use crate::path::safe_path;
use crate::{PackageError, MAX_XML_NODES};

const XML_NS: &str = "http://www.w3.org/XML/1998/namespace";

/// The SCORM edition a package declares.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Version {
    Scorm12,
    Scorm2004,
}

impl Version {
    /// As stored on `Package.scorm_version`.
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Scorm12 => "1.2",
            Self::Scorm2004 => "2004",
        }
    }
}

/// What the manifest says, before the launch file is looked for.
#[derive(Debug, PartialEq, Eq)]
pub(crate) struct Manifest {
    pub version: Version,
    /// The SCO's `href`, already a safe relative path.
    pub href: String,
    pub title: String,
}

/// Turn the manifest's bytes into text. XML is UTF-8 unless a byte-order mark or the
/// declaration says otherwise; UTF-16 and ISO-8859-1 are the others seen in the wild.
fn decode(raw: &[u8]) -> Result<String, PackageError> {
    if let Some(rest) = raw.strip_prefix(b"\xEF\xBB\xBF") {
        return String::from_utf8(rest.to_vec()).map_err(|_| PackageError::InvalidZip);
    }
    let utf16 = |rest: &[u8], le: bool| {
        if !rest.len().is_multiple_of(2) {
            return Err(PackageError::InvalidZip);
        }
        let units = rest.as_chunks::<2>().0.iter().map(|p| {
            if le {
                u16::from_le_bytes([p[0], p[1]])
            } else {
                u16::from_be_bytes([p[0], p[1]])
            }
        });
        char::decode_utf16(units)
            .collect::<Result<String, _>>()
            .map_err(|_| PackageError::InvalidZip)
    };
    if let Some(rest) = raw.strip_prefix(b"\xFF\xFE") {
        return utf16(rest, true);
    }
    if let Some(rest) = raw.strip_prefix(b"\xFE\xFF") {
        return utf16(rest, false);
    }
    if let Ok(text) = std::str::from_utf8(raw) {
        return Ok(text.to_owned());
    }
    // Not UTF-8: only a declared single-byte Latin-1 is accepted.
    let head = String::from_utf8_lossy(&raw[..raw.len().min(200)]).to_ascii_lowercase();
    let declared = head
        .strip_prefix("<?xml")
        .and_then(|d| d.split("?>").next())
        .and_then(|d| d.split("encoding").nth(1))
        .map(|d| d.trim_start_matches([' ', '=', '"', '\'']))
        .unwrap_or("");
    if ["iso-8859-1", "latin-1", "latin1", "iso8859-1"]
        .iter()
        .any(|e| declared.starts_with(e))
    {
        return Ok(raw.iter().map(|&b| b as char).collect());
    }
    Err(PackageError::InvalidZip)
}

fn named<'a, 'i>(node: &Node<'a, 'i>, name: &str) -> bool {
    node.is_element() && node.tag_name().name() == name
}

fn text<'a>(node: &Node<'a, '_>) -> Option<&'a str> {
    node.first_child()
        .filter(|c| c.is_text())
        .and_then(|c| c.text())
}

/// Python's `urlsplit` would find a scheme (`x:`) or authority (`//`) or a query or
/// fragment in `href`.
fn not_local(href: &str) -> bool {
    let scheme = href.find(':').is_some_and(|i| {
        let s = &href[..i];
        i > 0
            && s.starts_with(|c: char| c.is_ascii_alphabetic())
            && s.chars()
                .all(|c| c.is_ascii_alphanumeric() || "+-.".contains(c))
    });
    scheme || href.starts_with("//") || href.contains(['?', '#'])
}

pub(crate) fn read(raw: &[u8]) -> Result<Manifest, PackageError> {
    let source = decode(raw)?;
    // Like defusedxml: a document type may be present, an entity declaration may not.
    if source.contains("<!ENTITY") {
        return Err(PackageError::InvalidZip);
    }
    let options = ParsingOptions {
        allow_dtd: true,
        nodes_limit: MAX_XML_NODES,
        ..ParsingOptions::default()
    };
    let doc =
        Document::parse_with_options(&source, options).map_err(|_| PackageError::InvalidZip)?;
    let elements: Vec<Node> = doc.descendants().filter(Node::is_element).collect();

    if elements.iter().any(|n| {
        n.attributes()
            .any(|a| a.namespace() == Some(XML_NS) && a.name() == "base")
    }) {
        return Err(PackageError::XmlBase);
    }

    let versions: Vec<&str> = elements
        .iter()
        .filter(|n| named(n, "schemaversion"))
        .map(|n| text(n).unwrap_or("").trim())
        .collect();
    let version = match versions.as_slice() {
        ["1.2"] => Version::Scorm12,
        [v] if [
            "2004",
            "2004 2nd Edition",
            "2004 3rd Edition",
            "2004 4th Edition",
            "CAM 1.3",
            "1.3",
        ]
        .contains(v) =>
        {
            Version::Scorm2004
        }
        _ => return Err(PackageError::UnsupportedVersion),
    };

    if elements
        .iter()
        .any(|n| named(n, "sequencing") || named(n, "sequencingCollection"))
    {
        return Err(PackageError::Sequencing);
    }

    let scos: Vec<&Node> = elements
        .iter()
        .filter(|n| {
            named(n, "resource")
                && n.attributes().any(|a| {
                    a.name().eq_ignore_ascii_case("scormtype")
                        && a.value().eq_ignore_ascii_case("sco")
                })
        })
        .collect();
    let [sco] = scos.as_slice() else {
        return Err(PackageError::NotSingleSco);
    };

    let items: Vec<&Node> = elements.iter().filter(|n| named(n, "item")).collect();
    let [item] = items.as_slice() else {
        return Err(PackageError::ItemMismatch);
    };
    if item.attribute("identifierref") != sco.attribute("identifier") {
        return Err(PackageError::ItemMismatch);
    }

    if sco.children().any(|c| named(&c, "dependency")) {
        return Err(PackageError::Dependency);
    }

    let href = sco.attribute("href").unwrap_or("");
    if not_local(href) {
        return Err(PackageError::LaunchHref);
    }
    let href = safe_path(href)?.to_owned();

    let title = item
        .children()
        .filter(|c| named(c, "title"))
        .find_map(|c| text(&c).filter(|t| !t.is_empty()))
        .map(|t| t.trim().chars().take(300).collect())
        .unwrap_or_else(|| "SCORM".to_owned());

    Ok(Manifest {
        version,
        href,
        title,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    pub(crate) const MANIFEST: &str = r#"<?xml version="1.0" encoding="UTF-8"?>
<manifest identifier="m" xmlns="http://www.imsproject.org/xsd/imscp_rootv1p1p2"
  xmlns:adlcp="http://www.adlnet.org/xsd/adlcp_rootv1p2">
  <metadata><schema>ADL SCORM</schema><schemaversion>1.2</schemaversion></metadata>
  <organizations default="o"><organization identifier="o"><title>Org</title>
    <item identifier="i" identifierref="sco"><title> Forklift basics </title></item>
  </organization></organizations>
  <resources><resource identifier="sco" type="webcontent" adlcp:scormtype="sco" href="index.html">
    <file href="index.html"/></resource></resources>
</manifest>"#;

    #[test]
    fn reads_a_scorm_12_manifest() {
        let m = read(MANIFEST.as_bytes()).unwrap();
        assert_eq!(m.version, Version::Scorm12);
        assert_eq!(m.href, "index.html");
        assert_eq!(m.title, "Forklift basics");
    }

    #[test]
    fn reads_2004_and_other_encodings() {
        let m = MANIFEST.replace(">1.2<", ">2004 4th Edition<");
        assert_eq!(read(m.as_bytes()).unwrap().version, Version::Scorm2004);
        let mut bom = b"\xEF\xBB\xBF".to_vec();
        bom.extend_from_slice(MANIFEST.as_bytes());
        assert!(read(&bom).is_ok());
        let mut le = vec![0xFF, 0xFE];
        le.extend(MANIFEST.encode_utf16().flat_map(u16::to_le_bytes));
        assert!(read(&le).is_ok());
        let latin = MANIFEST
            .replace("UTF-8", "ISO-8859-1")
            .replace("Forklift basics", "Gr\u{fc}n");
        let bytes: Vec<u8> = latin.chars().map(|c| c as u32 as u8).collect();
        assert_eq!(read(&bytes).unwrap().title, "Gr\u{fc}n");
    }

    #[test]
    fn refuses_entities_and_broken_xml() {
        for bad in [
            "<!DOCTYPE a [<!ENTITY x SYSTEM 'file:///etc/passwd'>]><manifest>&x;</manifest>",
            "<!DOCTYPE a [<!ENTITY a 'aaaa'><!ENTITY b '&a;&a;&a;'>]><manifest>&b;</manifest>",
            "<manifest>",
            "",
        ] {
            assert_eq!(read(bad.as_bytes()), Err(PackageError::InvalidZip), "{bad}");
        }
        // A bare document type (no entities) is allowed, as defusedxml allows it.
        let doctype = MANIFEST.replace("<manifest ", "<!DOCTYPE manifest><manifest ");
        assert!(read(doctype.as_bytes()).is_ok());
    }

    #[test]
    fn refuses_too_many_nodes() {
        let body = "<x/>".repeat(MAX_XML_NODES as usize + 1);
        let doc = format!("<manifest>{body}</manifest>");
        assert_eq!(read(doc.as_bytes()), Err(PackageError::InvalidZip));
    }

    #[test]
    fn applies_the_import_rules() {
        let cases = [
            (
                MANIFEST.replace(">1.2<", ">1.1<"),
                PackageError::UnsupportedVersion,
            ),
            (
                MANIFEST.replace("<metadata>", "<metadata><schemaversion>1.2</schemaversion>"),
                PackageError::UnsupportedVersion,
            ),
            (
                MANIFEST.replace("<metadata>", "<metadata><sequencing/>"),
                PackageError::Sequencing,
            ),
            (
                MANIFEST.replace(r#"scormtype="sco""#, r#"scormtype="asset""#),
                PackageError::NotSingleSco,
            ),
            (
                MANIFEST.replace(r#"identifierref="sco""#, r#"identifierref="x""#),
                PackageError::ItemMismatch,
            ),
            (
                MANIFEST.replace("<file href", r#"<dependency identifierref="d"/><file href"#),
                PackageError::Dependency,
            ),
            (
                MANIFEST.replace(
                    r#"href="index.html">"#,
                    r#"href="https://evil.test/sco.html">"#,
                ),
                PackageError::LaunchHref,
            ),
            (
                MANIFEST.replace(r#"href="index.html">"#, r#"href="index.html?a=1">"#),
                PackageError::LaunchHref,
            ),
            (
                MANIFEST.replace(r#"href="index.html">"#, r#"href="//evil.test/x">"#),
                PackageError::LaunchHref,
            ),
            (
                MANIFEST.replace(r#"href="index.html">"#, r#"href="../index.html">"#),
                PackageError::UnsafePath,
            ),
            (
                MANIFEST.replace("<metadata>", r#"<metadata xml:base="https://evil.test/">"#),
                PackageError::XmlBase,
            ),
        ];
        for (doc, want) in cases {
            assert_eq!(read(doc.as_bytes()), Err(want), "{doc}");
        }
    }

    #[test]
    fn untitled_item_is_called_scorm() {
        let m = MANIFEST.replace("<title> Forklift basics </title>", "");
        assert_eq!(read(m.as_bytes()).unwrap().title, "SCORM");
        let long = MANIFEST.replace("Forklift basics", &"\u{e9}".repeat(400));
        assert_eq!(read(long.as_bytes()).unwrap().title.chars().count(), 300);
    }
}
