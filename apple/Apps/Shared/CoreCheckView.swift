import SwiftUI
import ForgeCore

/// Phase 0's proof that the Rust core is linked: the sample forklift lesson, scene by
/// scene, as beat plans. Phase 2 replaces this with the scene renderer.
struct CoreCheckView: View {
    @State private var rows: [BeatPlan] = []
    @State private var problem: String?

    var body: some View {
        List {
            Section("Rust core, lesson format \(Lessons.formatVersion)") {
                if let problem {
                    Text(problem).foregroundStyle(.red)
                }
                ForEach(rows, id: \.sceneId) { plan in
                    VStack(alignment: .leading, spacing: 4) {
                        Text(plan.sceneTitle).font(.headline)
                        Text("\(plan.stage.kind.rawValue) stage, \(plan.beatCount) beats, camera \(plan.camera ?? "none")")
                            .font(.caption)
                            .foregroundStyle(.secondary)
                    }
                }
            }
        }
        .task { load() }
    }

    private func load() {
        do {
            guard let url = Bundle.main.url(forResource: "forklift-preop.lesson", withExtension: "json"),
                  let text = try? String(contentsOf: url, encoding: .utf8)
            else {
                problem = "Sample lesson missing from the app bundle."
                return
            }
            let lesson = try Lessons.normalize(text)
            let scenes = ["intro", "preop", "order", "near-miss", "decide", "wrap"]
            rows = try scenes.map { try Lessons.plan(lesson, scene: $0, beat: 0) }
        } catch {
            problem = "\(error)"
        }
    }
}
