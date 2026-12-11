//! Package paths: relative, `/`-separated, no empty, `.` or `..` parts, and nothing
//! percent-encoded (so `%2e%2e` cannot turn into `..` later, in a URL).

use crate::PackageError;

/// Return `value` if it is a safe path inside a package, else `UnsafePath`.
pub fn safe_path(value: &str) -> Result<&str, PackageError> {
    let unsafe_ = value.is_empty()
        || value.chars().count() > 1024
        || value.contains(['\\', '\0', ':'])
        || value.starts_with('/')
        || value.split('/').any(|part| matches!(part, "" | "." | ".."))
        || has_percent_escape(value);
    if unsafe_ {
        Err(PackageError::UnsafePath)
    } else {
        Ok(value)
    }
}

/// True when `value` holds `%` and two hex digits, which a URL decoder would change.
fn has_percent_escape(value: &str) -> bool {
    value
        .as_bytes()
        .windows(3)
        .any(|w| w[0] == b'%' && w[1].is_ascii_hexdigit() && w[2].is_ascii_hexdigit())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn accepts_plain_relative_paths() {
        for ok in ["index.html", "a/b/c.js", "100%.txt", "%zz", "x-y_z.v2.html"] {
            assert_eq!(safe_path(ok), Ok(ok), "{ok}");
        }
    }

    #[test]
    fn refuses_escapes_and_encodings() {
        let long = "a".repeat(1025);
        for bad in [
            "",
            "../evil",
            "/evil",
            "folder\\evil",
            "%2e%2e/evil",
            "a//b",
            "a/./b",
            "a/..",
            "c:/x",
            "a\0b",
            "dir/",
            &long,
        ] {
            assert_eq!(safe_path(bad), Err(PackageError::UnsafePath), "{bad:?}");
        }
    }
}
