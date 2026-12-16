import SwiftUI

// iPhone Duo and every other screen (phase 9). Apple's foldable has a 466 x 678 pt outer
// display (compact width, like an iPhone) and a 669 x 951 pt inner one (regular width,
// like an iPad mini). The app reads only size classes and the space it is given, never
// the device model or UIScreen, so each display gets a layout of its own, and folding or
// unfolding mid-lesson keeps every answer and tap: the layout changes, the views (and
// their state) stay the same.
//
// Half open, the fold crosses the screen. Builds made with the iOS 27.1 SDK
// (FORGE_DUO_SDK, set by the forgekit-duo CI job) keep the scene and the controls on
// either side of it instead of under it.

/// Where the fold is, when the device is partly open and it crosses this view.
struct Fold: Equatable {
    /// The fold's band, in this view's coordinates.
    var frame: CGRect
    /// True when the fold runs top to bottom (book pose): the halves sit side by side.
    var vertical: Bool { frame.height > frame.width }
}

extension GeometryProxy {
    /// The active fold over this view, if any.
    var fold: Fold? {
        #if FORGE_DUO_SDK
        if #available(iOS 27.1, *) {
            for region in reservedRegions(kind: .division) where region.isActive {
                let band = region.frame.intersection(CGRect(origin: .zero, size: size))
                if !band.isNull, !band.isEmpty { return Fold(frame: band) }
            }
        }
        #endif
        return nil
    }
}

/// The scene with its activity panel: stacked on a phone, side by side when there is
/// room (an unfolded Duo, an iPad, a phone on its side), and on either side of the fold
/// when the device is half open.
struct AdaptiveStage<Stage: View, Panel: View>: View {
    @Environment(\.horizontalSizeClass) private var width
    @Environment(\.verticalSizeClass) private var height
    var hasPanel: Bool
    @ViewBuilder var stage: Stage
    @ViewBuilder var panel: Panel
    /// The panel's natural height, so a short panel under the scene takes only what it needs.
    @State private var panelHeight: CGFloat = 0

    /// The side panel's width when the two sit side by side.
    static var sideWidth: CGFloat { 360 }

    var body: some View {
        GeometryReader { proxy in
            let fold = proxy.fold
            let sideBySide = fold.map(\.vertical) ?? (hasPanel && (width == .regular || height == .compact) && proxy.size.width >= 600)
            let layout = sideBySide ? AnyLayout(HStackLayout(alignment: .top, spacing: gap(fold))) : AnyLayout(VStackLayout(spacing: gap(fold)))
            layout {
                stage
                    .frame(width: stageWidth(fold, proxy.size, sideBySide), height: stageHeight(fold, sideBySide))
                    .frame(maxWidth: .infinity, maxHeight: sideBySide || fold != nil ? .infinity : nil)
                if hasPanel {
                    // Always the same ScrollView, so a fold or a turn keeps the panel's state.
                    ScrollView {
                        panel.onGeometryChange(for: CGFloat.self, of: \.size.height) { panelHeight = $0 }
                    }
                    .scrollBounceBehavior(.basedOnSize)
                    .frame(width: sideBySide ? panelWidth(fold, proxy.size) : nil)
                    .frame(height: sideBySide || fold != nil ? nil : min(panelHeight, proxy.size.height * 0.55))
                    .frame(maxHeight: sideBySide || fold != nil ? .infinity : nil)
                }
            }
            .frame(width: proxy.size.width, height: proxy.size.height, alignment: .top)
        }
    }

    private func gap(_ fold: Fold?) -> CGFloat {
        guard let fold else { return 8 }
        return fold.vertical ? fold.frame.width : fold.frame.height
    }

    private func stageWidth(_ fold: Fold?, _ size: CGSize, _ sideBySide: Bool) -> CGFloat? {
        if let fold, fold.vertical { return fold.frame.minX }
        return nil
    }

    private func stageHeight(_ fold: Fold?, _ sideBySide: Bool) -> CGFloat? {
        if let fold, !fold.vertical { return fold.frame.minY }
        return nil
    }

    private func panelWidth(_ fold: Fold?, _ size: CGSize) -> CGFloat {
        if let fold, fold.vertical { return max(size.width - fold.frame.maxX, 0) }
        return min(Self.sideWidth, size.width * 0.4)
    }
}
