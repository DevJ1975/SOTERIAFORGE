import SwiftUI
import CoreImage
import CoreImage.CIFilterBuiltins

/// A QR code for a join link, drawn crisp at any size.
public struct QRCodeView: View {
    public var text: String

    public init(text: String) {
        self.text = text
    }

    public var body: some View {
        if let image = Self.render(text) {
            Image(decorative: image, scale: 1)
                .interpolation(.none)
                .resizable()
                .aspectRatio(1, contentMode: .fit)
        } else {
            Color.clear
        }
    }

    static func render(_ text: String) -> CGImage? {
        let filter = CIFilter.qrCodeGenerator()
        filter.message = Data(text.utf8)
        filter.correctionLevel = "M"
        guard let output = filter.outputImage else { return nil }
        return CIContext().createCGImage(output, from: output.extent)
    }
}
