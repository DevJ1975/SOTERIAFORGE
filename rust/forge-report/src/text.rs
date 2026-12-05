//! Text for the standard PDF fonts: WinAnsi encoding, widths and line wrapping.

use crate::metrics;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Font {
    Helvetica,
    HelveticaBold,
    Times,
    TimesBold,
    TimesItalic,
}

impl Font {
    pub const ALL: [Font; 5] = [
        Font::Helvetica,
        Font::HelveticaBold,
        Font::Times,
        Font::TimesBold,
        Font::TimesItalic,
    ];

    /// Resource name in the page's font dictionary.
    pub fn resource(self) -> &'static [u8] {
        match self {
            Font::Helvetica => b"F1",
            Font::HelveticaBold => b"F2",
            Font::Times => b"F3",
            Font::TimesBold => b"F4",
            Font::TimesItalic => b"F5",
        }
    }

    /// PostScript name of the standard font.
    pub fn base(self) -> &'static [u8] {
        match self {
            Font::Helvetica => b"Helvetica",
            Font::HelveticaBold => b"Helvetica-Bold",
            Font::Times => b"Times-Roman",
            Font::TimesBold => b"Times-Bold",
            Font::TimesItalic => b"Times-Italic",
        }
    }

    fn widths(self) -> &'static [u16; 256] {
        match self {
            Font::Helvetica => &metrics::HELVETICA,
            Font::HelveticaBold => &metrics::HELVETICA_BOLD,
            Font::Times => &metrics::TIMES,
            Font::TimesBold => &metrics::TIMES_BOLD,
            Font::TimesItalic => &metrics::TIMES_ITALIC,
        }
    }

    /// Width in points of already encoded text.
    pub fn width_encoded(self, bytes: &[u8], size: f32) -> f32 {
        let table = self.widths();
        let units: u32 = bytes.iter().map(|&b| u32::from(table[b as usize])).sum();
        units as f32 * size / 1000.0
    }

    #[cfg(test)]
    pub fn width(self, text: &str, size: f32) -> f32 {
        self.width_encoded(&encode(text), size)
    }
}

/// Windows-1252 (WinAnsiEncoding) bytes for `text`. Characters the standard fonts can't
/// show become `?`, and line breaks and tabs become spaces.
pub fn encode(text: &str) -> Vec<u8> {
    text.chars().map(winansi).collect()
}

fn winansi(c: char) -> u8 {
    let code = c as u32;
    match code {
        0x09 | 0x0A | 0x0D => b' ',
        0x20..=0x7E | 0xA0..=0xFF => code as u8,
        _ => match c {
            '€' => 0x80,
            '‚' => 0x82,
            'ƒ' => 0x83,
            '„' => 0x84,
            '…' => 0x85,
            '†' => 0x86,
            '‡' => 0x87,
            'ˆ' => 0x88,
            '‰' => 0x89,
            'Š' => 0x8A,
            '‹' => 0x8B,
            'Œ' => 0x8C,
            'Ž' => 0x8E,
            '‘' => 0x91,
            '’' => 0x92,
            '“' => 0x93,
            '”' => 0x94,
            '•' => 0x95,
            '–' => 0x96,
            '—' => 0x97,
            '˜' => 0x98,
            '™' => 0x99,
            'š' => 0x9A,
            '›' => 0x9B,
            'œ' => 0x9C,
            'ž' => 0x9E,
            'Ÿ' => 0x9F,
            '\u{2212}' => b'-',
            '\u{2010}' | '\u{2011}' => b'-',
            _ => b'?',
        },
    }
}

/// Break encoded text into lines no wider than `max` points. Breaks at spaces; a word
/// longer than a line is split where it must be.
pub fn wrap(bytes: &[u8], font: Font, size: f32, max: f32) -> Vec<Vec<u8>> {
    let mut lines = Vec::new();
    let mut line: Vec<u8> = Vec::new();
    let mut line_width = 0.0;
    let space = font.width_encoded(b" ", size);
    for word in bytes.split(|&b| b == b' ').filter(|w| !w.is_empty()) {
        let word_width = font.width_encoded(word, size);
        let needed = if line.is_empty() {
            word_width
        } else {
            line_width + space + word_width
        };
        if needed <= max {
            if !line.is_empty() {
                line.push(b' ');
            }
            line.extend_from_slice(word);
            line_width = needed;
            continue;
        }
        if !line.is_empty() {
            lines.push(std::mem::take(&mut line));
        }
        if word_width <= max {
            line.extend_from_slice(word);
            line_width = word_width;
            continue;
        }
        // A word wider than the line: split it by characters.
        let mut piece = Vec::new();
        let mut piece_width = 0.0;
        for &b in word {
            let w = font.width_encoded(&[b], size);
            if piece_width + w > max && !piece.is_empty() {
                lines.push(std::mem::take(&mut piece));
                piece_width = 0.0;
            }
            piece.push(b);
            piece_width += w;
        }
        line = piece;
        line_width = piece_width;
    }
    if !line.is_empty() || lines.is_empty() {
        lines.push(line);
    }
    lines
}

/// `bytes` cut to fit `max` points, ending in an ellipsis when cut.
pub fn fit(bytes: &[u8], font: Font, size: f32, max: f32) -> Vec<u8> {
    if font.width_encoded(bytes, size) <= max {
        return bytes.to_vec();
    }
    let ellipsis = font.width_encoded(&[0x85], size);
    let mut out = Vec::new();
    let mut width = 0.0;
    for &b in bytes {
        let w = font.width_encoded(&[b], size);
        if width + w + ellipsis > max {
            break;
        }
        out.push(b);
        width += w;
    }
    while out.last() == Some(&b' ') {
        out.pop();
    }
    out.push(0x85);
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn encodes_latin1_and_typographic_quotes() {
        assert_eq!(encode("Müller’s – ok"), b"M\xfcller\x92s \x96 ok".to_vec());
        assert_eq!(encode("日本"), b"??".to_vec());
    }

    #[test]
    fn widths_match_the_afm() {
        // Helvetica "Hello" = 722 + 556 + 222 + 222 + 556 = 2278 units.
        assert!((Font::Helvetica.width("Hello", 10.0) - 22.78).abs() < 1e-4);
    }

    #[test]
    fn wraps_on_spaces_and_splits_long_words() {
        let lines = wrap(b"one two three", Font::Helvetica, 10.0, 40.0);
        assert_eq!(lines, vec![b"one two".to_vec(), b"three".to_vec()]);
        let long = wrap(b"abcdefghijklmnop", Font::Helvetica, 10.0, 30.0);
        assert!(long.len() > 1);
        assert!(long
            .iter()
            .all(|l| Font::Helvetica.width_encoded(l, 10.0) <= 30.0));
        assert_eq!(
            wrap(b"", Font::Helvetica, 10.0, 30.0),
            vec![Vec::<u8>::new()]
        );
    }

    #[test]
    fn fit_adds_an_ellipsis() {
        let cut = fit(b"Powered industrial trucks", Font::Helvetica, 7.0, 40.0);
        assert_eq!(cut.last(), Some(&0x85));
        assert!(Font::Helvetica.width_encoded(&cut, 7.0) <= 40.0);
        assert_eq!(fit(b"Short", Font::Helvetica, 7.0, 40.0), b"Short".to_vec());
    }
}
