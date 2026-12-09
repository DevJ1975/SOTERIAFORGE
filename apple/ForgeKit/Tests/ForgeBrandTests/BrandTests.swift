import XCTest
import SwiftUI
@testable import ForgeBrand

final class BrandTests: XCTestCase {
    func testHexColorsParse() {
        XCTAssertNotNil(Color(hex: "#DC481B"))
        XCTAssertNotNil(Color(hex: "#fff"))
        XCTAssertNotNil(Color(hex: "#DC481B80"))
        XCTAssertNil(Color(hex: "var(--sf-ember)"))
        XCTAssertNil(Color(hex: "#12"))
    }

    func testTenantOverridesReplaceOnlyValidTokens() {
        let theme = ForgeTheme(overrides: ["--sf-ember": "#0057B8", "--sf-gold": "blue", "--other": "#000000"])
        XCTAssertEqual(theme.hexes[.ember], "#0057B8")
        XCTAssertEqual(theme.hexes[.gold], BrandToken.gold.hex)
        XCTAssertEqual(ForgeTheme.forge.hexes[.ember], "#DC481B")
    }

    /// The Swift palette matches the web's tokens.css (the source of truth for both).
    func testTokensMatchTheWeb() throws {
        let css = URL(fileURLWithPath: #filePath)
            .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
            .deletingLastPathComponent().deletingLastPathComponent()
            .appendingPathComponent("libs/ui/src/styles/forge/tokens.css")
        guard let text = try? String(contentsOf: css, encoding: .utf8) else {
            throw XCTSkip("tokens.css isn't in this checkout")
        }
        for token in BrandToken.allCases {
            let pattern = "\(token.cssName):\\s*(#[0-9A-Fa-f]{6})"
            let regex = try NSRegularExpression(pattern: pattern)
            let range = NSRange(text.startIndex..., in: text)
            let match = try XCTUnwrap(regex.firstMatch(in: text, range: range), "\(token.cssName) missing from tokens.css")
            let value = String(text[Range(match.range(at: 1), in: text)!])
            XCTAssertEqual(value.uppercased(), token.hex.uppercased(), token.cssName)
        }
    }
}
