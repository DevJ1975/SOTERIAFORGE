import SwiftUI
import ForgeCore

/// Hunts without looking at the scene (phase 9, accessibility): every place in the kit as
/// a list to tick. A ticked place sends a tap at its centre, which the server grades like
/// any other tap. The list is the kit's, the same for every hunt, so it gives nothing away.
public struct HuntList: View {
    let plan: BeatPlan
    @Binding var taps: [Tap]
    @State private var expanded = false
    @Environment(\.accessibilityVoiceOverEnabled) private var voiceOver

    public init(plan: BeatPlan, taps: Binding<[Tap]>) {
        self.plan = plan
        _taps = taps
    }

    private var kit: SceneKitInfo? { KitLibrary.kit(for: plan.stage.kitRef) }

    public var body: some View {
        if let kit, !kit.anchors.isEmpty {
            DisclosureGroup("Choose from a list instead", isExpanded: Binding(get: { expanded || voiceOver }, set: { expanded = $0 })) {
                VStack(alignment: .leading, spacing: 6) {
                    ForEach(kit.anchors, id: \.name) { anchor in
                        let tap = Self.center(anchor.region)
                        let on = taps.contains(tap)
                        Button {
                            if on { taps.removeAll { $0 == tap } } else if taps.count < 60 { taps.append(tap) }
                        } label: {
                            Label(anchor.description ?? anchor.name, systemImage: on ? "checkmark.circle.fill" : "circle")
                                .frame(maxWidth: .infinity, alignment: .leading)
                        }
                        .buttonStyle(.plain)
                        .accessibilityAddTraits(on ? .isSelected : [])
                    }
                }
                .padding(.top, 4)
            }
            .font(.subheadline)
        }
    }

    static func center(_ r: Region) -> Tap {
        Tap(x: (r.x + r.w / 2) % 1000, y: r.y + r.h / 2)
    }
}
