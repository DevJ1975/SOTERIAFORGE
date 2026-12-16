import SwiftUI
import ForgeAPI
import ForgeBrand
import ForgeLearn

/// A game lesson: one of the five no-code card games, played natively.
///
/// Like the web (libs/games/src/lib/accessible-card-game.component.ts), every game can
/// be played with taps alone: no dragging is ever required, so VoiceOver and Switch
/// Control users play the same game as everyone else. When a run is finished the app
/// sends what the learner did; the server grades it and completes the lesson on a pass.
struct CardGameView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme

    let lessonId: String
    let gameId: String
    let offline: Bool
    let onCompleted: (LessonCompletion?) -> Void

    @State private var config: CardGameConfig?
    @State private var result: ActivityResult.Grade?
    @State private var error: String?
    @State private var busy = false
    /// Bumped by "Play again" so every game starts from a clean slate.
    @State private var run = 0

    var body: some View {
        VStack(alignment: .leading, spacing: BrandMetric.space3) {
            if let config, let kind = config.knownKind {
                Text(config.title).font(BrandFont.sectionTitle).foregroundStyle(theme.ink).accessibilityAddTraits(.isHeader)
                Group {
                    switch kind {
                    case .flipReveal: FlipRevealGame(config: config, submit: submit)
                    case .matchPairs: MatchPairsGame(config: config, submit: submit)
                    case .sortBuckets: SortBucketsGame(config: config, marks: marks, submit: submit)
                    case .scenarioCards: ScenarioGame(config: config, marks: marks, submit: submit)
                    case .inspectHotspots: InspectGame(config: config, marks: marks, submit: submit)
                    }
                }
                .id(run)
                .disabled(busy || result != nil)
                if let result { resultCard(result) }
            } else if config != nil {
                Text("This game needs a newer version of the app. Update Forge from the App Store.")
                    .font(BrandFont.body)
                    .foregroundStyle(theme.ink2)
            } else if let error {
                Text(error).font(BrandFont.body).foregroundStyle(theme.danger)
                Button("Retry") { Task { await load() } }.buttonStyle(.forgeSecondary)
            } else {
                ProgressView().frame(maxWidth: .infinity, minHeight: 200)
            }
            if offline {
                Label("Games are scored by Forge, so this needs a connection.", systemImage: "wifi.slash")
                    .font(BrandFont.small)
                    .foregroundStyle(theme.ink2)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .forgeCard()
        .task { await load() }
    }

    /// The server's verdict on each item, once graded (green / red edges).
    private var marks: [String: ActivityResult.Item] {
        Dictionary((result?.items ?? []).map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
    }

    private func resultCard(_ grade: ActivityResult.Grade) -> some View {
        VStack(alignment: .leading, spacing: BrandMetric.space2) {
            if grade.unsafe {
                Label("That equipment had a defect and was put to work. In real life, tag it out.", systemImage: "exclamationmark.octagon.fill")
                    .font(BrandFont.bodyMedium)
                    .foregroundStyle(theme.danger)
            }
            Label(
                grade.passed ? "Done! \(summary(grade))" : "Not passed yet. \(summary(grade))",
                systemImage: grade.passed ? "checkmark.seal.fill" : "arrow.counterclockwise.circle"
            )
            .font(BrandFont.bodyMedium)
            .foregroundStyle(grade.passed ? theme.success : theme.ink)
            ForEach(grade.items.filter { !($0.feedback ?? "").isEmpty }, id: \.id) { item in
                Text(item.feedback ?? "").font(BrandFont.small).foregroundStyle(theme.ink2)
            }
            Button("Play again") {
                result = nil
                run += 1
            }
            .buttonStyle(.forgeSecondary)
        }
        .padding(.top, BrandMetric.space2)
    }

    private func summary(_ grade: ActivityResult.Grade) -> String {
        var text = "\(grade.correctCount) of \(grade.totalItems) right"
        if let score = grade.score { text += " (\(Int(score.rounded()))%)" }
        if let mark = grade.passMark, !grade.passed { text += ". You need \(Int(mark.rounded()))% to pass" }
        return text + "."
    }

    private func load() async {
        error = nil
        do {
            let detail = try await app.learn.game(gameId)
            config = CardGameConfig(detail.config)
            if config == nil { error = "This game couldn't be read." }
        } catch {
            self.error = isOffline(error)
                ? "This game needs a connection the first time."
                : (error as? APIError)?.message ?? "Couldn't load the game. Please try again."
        }
    }

    private func submit(_ responses: ActivityResponses) {
        Task {
            busy = true
            defer { busy = false }
            error = nil
            do {
                let answer = try await app.learn.submitActivity(lessonId, responses: responses)
                result = answer.result
                if let completion = answer.completion { onCompleted(completion) }
            } catch {
                self.error = isOffline(error)
                    ? "No connection. Your run is still here; try again when you're back online."
                    : (error as? APIError)?.message ?? "Couldn't save your run. Please try again."
            }
        }
    }
}

// MARK: - The five games

/// Tap each card to turn it over. Done when every card has been read.
private struct FlipRevealGame: View {
    @Environment(\.forgeTheme) private var theme
    let config: CardGameConfig
    let submit: (ActivityResponses) -> Void
    @State private var revealed: Set<String> = []

    var body: some View {
        let cards = config.cards ?? []
        VStack(alignment: .leading, spacing: BrandMetric.space3) {
            Text("Tap each card to turn it over.").font(BrandFont.small).foregroundStyle(theme.ink2)
            LazyVGrid(columns: [GridItem(.adaptive(minimum: 220), spacing: BrandMetric.space3)], spacing: BrandMetric.space3) {
                ForEach(cards) { card in
                    let open = revealed.contains(card.id)
                    Button {
                        withAnimation(.easeInOut(duration: 0.25)) { _ = revealed.insert(card.id) }
                    } label: {
                        VStack(alignment: .leading, spacing: BrandMetric.space2) {
                            Text(card.label).font(BrandFont.bodyMedium).foregroundStyle(open ? theme.ink : .white)
                            if open {
                                Text(card.revealText ?? "").font(BrandFont.small).foregroundStyle(theme.ink2)
                            } else {
                                Label("Tap to reveal", systemImage: "hand.tap").font(BrandFont.caption).foregroundStyle(.white.opacity(0.8))
                            }
                        }
                        .padding(BrandMetric.space3)
                        .frame(maxWidth: .infinity, minHeight: 120, alignment: .topLeading)
                        .background(open ? AnyShapeStyle(theme.surface) : AnyShapeStyle(theme.emberGradient), in: RoundedRectangle(cornerRadius: BrandMetric.radiusMd))
                        .overlay(RoundedRectangle(cornerRadius: BrandMetric.radiusMd).stroke(theme.line))
                    }
                    .buttonStyle(.plain)
                    .accessibilityHint(open ? "" : "Turns the card over")
                }
            }
            Button("Finish") { submit(ActivityResponses(revealed: cards.map(\.id).filter(revealed.contains))) }
                .buttonStyle(.forgePrimary)
                .disabled(revealed.count < cards.count)
        }
    }
}

/// Memory: turn two cards; a question and its own answer stay face up. The server
/// scores how many turns it took (pairs / attempts).
private struct MatchPairsGame: View {
    @Environment(\.forgeTheme) private var theme
    let config: CardGameConfig
    let submit: (ActivityResponses) -> Void

    /// One face-down card: which pair it belongs to, and what it says.
    private struct Tile: Identifiable, Equatable {
        var id: String
        var pair: String
        var label: String
    }

    @State private var tiles: [Tile] = []
    @State private var faceUp: [String] = []
    @State private var matched: Set<String> = []
    @State private var attempts = 0

    var body: some View {
        VStack(alignment: .leading, spacing: BrandMetric.space3) {
            Text("Turn over two cards. Find each one's match. Turns: \(attempts)")
                .font(BrandFont.small)
                .foregroundStyle(theme.ink2)
                .monospacedDigit()
            LazyVGrid(columns: [GridItem(.adaptive(minimum: 160), spacing: BrandMetric.space2)], spacing: BrandMetric.space2) {
                ForEach(tiles) { tile in
                    let up = faceUp.contains(tile.id) || matched.contains(tile.pair)
                    Button { turn(tile) } label: {
                        Text(up ? tile.label : "?")
                            .font(up ? BrandFont.body : BrandFont.pageTitle)
                            .foregroundStyle(up ? theme.ink : .white)
                            .multilineTextAlignment(.center)
                            .padding(BrandMetric.space2)
                            .frame(maxWidth: .infinity, minHeight: 96)
                            .background(
                                matched.contains(tile.pair) ? AnyShapeStyle(theme.success.opacity(0.15))
                                    : up ? AnyShapeStyle(theme.surface) : AnyShapeStyle(theme.charcoal),
                                in: RoundedRectangle(cornerRadius: BrandMetric.radiusMd)
                            )
                            .overlay(RoundedRectangle(cornerRadius: BrandMetric.radiusMd).stroke(matched.contains(tile.pair) ? theme.success : theme.line))
                    }
                    .buttonStyle(.plain)
                    .disabled(up)
                    .accessibilityLabel(up ? tile.label : "Face-down card")
                }
            }
        }
        .onAppear(perform: deal)
    }

    private func deal() {
        guard tiles.isEmpty else { return }
        let all = (config.pairs ?? []).flatMap { pair in
            [Tile(id: "\(pair.id)-q", pair: pair.id, label: pair.question.label),
             Tile(id: "\(pair.id)-a", pair: pair.id, label: pair.answer.label)]
        }
        tiles = config.shuffle == false ? all : all.shuffled()
    }

    private func turn(_ tile: Tile) {
        if faceUp.count == 2 { faceUp = [] }
        faceUp.append(tile.id)
        guard faceUp.count == 2 else { return }
        attempts += 1
        let pair = tiles.filter { faceUp.contains($0.id) }.map(\.pair)
        if pair.count == 2, pair[0] == pair[1] {
            matched.insert(pair[0])
            faceUp = []
            if matched.count == (config.pairs ?? []).count {
                submit(ActivityResponses(attempts: attempts))
            }
        } else {
            // Leave the two showing for a moment so they can be remembered.
            Task {
                try? await Task.sleep(for: .seconds(1.2))
                if faceUp.count == 2 { faceUp = [] }
            }
        }
    }
}

/// Put each card in the right bucket, using a menu per card (no dragging needed).
private struct SortBucketsGame: View {
    @Environment(\.forgeTheme) private var theme
    let config: CardGameConfig
    let marks: [String: ActivityResult.Item]
    let submit: (ActivityResponses) -> Void
    @State private var placements: [String: String] = [:]

    var body: some View {
        let cards = config.cards ?? []
        let buckets = config.buckets ?? []
        VStack(alignment: .leading, spacing: BrandMetric.space2) {
            Text("Choose where each card belongs.").font(BrandFont.small).foregroundStyle(theme.ink2)
            ForEach(cards) { card in
                HStack {
                    Text(card.label).font(BrandFont.body).foregroundStyle(theme.ink)
                    Spacer()
                    Picker(card.label, selection: Binding(get: { placements[card.id] ?? "" }, set: { placements[card.id] = $0.isEmpty ? nil : $0 })) {
                        Text("Choose…").tag("")
                        ForEach(buckets) { Text($0.label).tag($0.id) }
                    }
                    .pickerStyle(.menu)
                    .tint(theme.ember)
                }
                .padding(BrandMetric.space2)
                .background(theme.cream, in: RoundedRectangle(cornerRadius: BrandMetric.radiusSm))
                .overlay(markEdge(marks[card.id]))
            }
            Button("Check my sort") { submit(ActivityResponses(placements: placements)) }
                .buttonStyle(.forgePrimary)
                .disabled(placements.count < cards.count)
        }
    }
}

/// Read each situation and pick the best response.
private struct ScenarioGame: View {
    @Environment(\.forgeTheme) private var theme
    let config: CardGameConfig
    let marks: [String: ActivityResult.Item]
    let submit: (ActivityResponses) -> Void
    @State private var choices: [String: String] = [:]

    var body: some View {
        let scenarios = config.scenarios ?? []
        VStack(alignment: .leading, spacing: BrandMetric.space3) {
            ForEach(Array(scenarios.enumerated()), id: \.element.id) { index, scenario in
                VStack(alignment: .leading, spacing: BrandMetric.space2) {
                    Text("\(index + 1). \(scenario.prompt)").font(BrandFont.bodyMedium).foregroundStyle(theme.ink)
                        .fixedSize(horizontal: false, vertical: true)
                    ForEach(scenario.choices) { choice in
                        let on = choices[scenario.id] == choice.id
                        Button { choices[scenario.id] = choice.id } label: {
                            HStack(alignment: .firstTextBaseline, spacing: BrandMetric.space2) {
                                Image(systemName: on ? "largecircle.fill.circle" : "circle").foregroundStyle(on ? theme.ember : theme.muted)
                                Text(choice.text).font(BrandFont.body).foregroundStyle(theme.ink)
                                    .fixedSize(horizontal: false, vertical: true)
                                Spacer(minLength: 0)
                            }
                            .padding(BrandMetric.space3)
                            .frame(minHeight: 44)
                            .background(on ? theme.emberSoft : theme.cream, in: RoundedRectangle(cornerRadius: BrandMetric.radiusSm))
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .accessibilityAddTraits(on ? .isSelected : [])
                    }
                }
                .padding(BrandMetric.space2)
                .overlay(markEdge(marks[scenario.id]))
            }
            Button("Check my answers") { submit(ActivityResponses(choices: choices)) }
                .buttonStyle(.forgePrimary)
                .disabled(choices.count < scenarios.count)
        }
    }
}

/// A walk-around inspection: open every spot on the picture, judge each finding OK or
/// Defect, then decide whether the equipment goes to work.
private struct InspectGame: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    let config: CardGameConfig
    let marks: [String: ActivityResult.Item]
    let submit: (ActivityResponses) -> Void

    @State private var picture: URL?
    @State private var verdicts: [String: String] = [:]
    @State private var selected: String?

    var body: some View {
        let spots = config.spots ?? []
        VStack(alignment: .leading, spacing: BrandMetric.space3) {
            Text("Tap each numbered spot, read what you find, and judge it.").font(BrandFont.small).foregroundStyle(theme.ink2)
            ZStack {
                if let picture {
                    AsyncImage(url: picture) { image in image.resizable().scaledToFit() } placeholder: { ProgressView() }
                } else {
                    theme.cream.aspectRatio(4 / 3, contentMode: .fit)
                }
            }
            .overlay {
                GeometryReader { geometry in
                    ForEach(Array(spots.enumerated()), id: \.element.id) { index, spot in
                        Button { selected = spot.id } label: {
                            Text("\(index + 1)")
                                .font(BrandFont.bodyMedium.weight(.bold))
                                .foregroundStyle(.white)
                                .frame(width: 44, height: 44)
                                .background(Circle().fill(verdicts[spot.id] == nil ? theme.ember : theme.success))
                                .overlay(Circle().stroke(.white, lineWidth: selected == spot.id ? 3 : 1.5))
                        }
                        .buttonStyle(.plain)
                        .position(x: geometry.size.width * spot.x / 100, y: geometry.size.height * spot.y / 100)
                        .accessibilityLabel("Spot \(index + 1): \(spot.label)")
                    }
                }
            }
            .clipShape(RoundedRectangle(cornerRadius: BrandMetric.radiusMd))
            .accessibilityElement(children: .contain)
            .accessibilityLabel(config.imageAlt ?? "Inspection picture")

            // Every spot is also listed below, so the inspection works without the picture.
            ForEach(Array(spots.enumerated()), id: \.element.id) { index, spot in
                VStack(alignment: .leading, spacing: BrandMetric.space2) {
                    Button { selected = selected == spot.id ? nil : spot.id } label: {
                        HStack {
                            Text("\(index + 1). \(spot.label)").font(BrandFont.bodyMedium).foregroundStyle(theme.ink)
                            Spacer()
                            if let verdict = verdicts[spot.id] {
                                Text(verdict == "ok" ? "OK" : "Defect").font(BrandFont.caption)
                                    .foregroundStyle(verdict == "ok" ? theme.success : theme.danger)
                            }
                            Image(systemName: selected == spot.id ? "chevron.up" : "chevron.down").foregroundStyle(theme.muted)
                        }
                    }
                    .buttonStyle(.plain)
                    if selected == spot.id {
                        Text(spot.finding).font(BrandFont.body).foregroundStyle(theme.ink2)
                        Picker("Your call", selection: Binding(get: { verdicts[spot.id] ?? "" }, set: { verdicts[spot.id] = $0.isEmpty ? nil : $0 })) {
                            Text("OK").tag("ok")
                            Text("Defect").tag("defect")
                        }
                        .pickerStyle(.segmented)
                    }
                }
                .padding(BrandMetric.space2)
                .background(theme.cream, in: RoundedRectangle(cornerRadius: BrandMetric.radiusSm))
                .overlay(markEdge(marks[spot.id]))
            }

            let judged = verdicts.count == spots.count
            Text(judged ? "Now decide:" : "Judge every spot to decide.").font(BrandFont.small).foregroundStyle(theme.ink2)
            HStack(spacing: BrandMetric.space3) {
                Button(config.removeLabel ?? "Tag out and report") {
                    submit(ActivityResponses(verdicts: verdicts, decision: "remove"))
                }
                .buttonStyle(.forgeSecondary)
                Button(config.proceedLabel ?? "Begin shift") {
                    submit(ActivityResponses(verdicts: verdicts, decision: "proceed"))
                }
                .buttonStyle(.forgePrimary)
            }
            .disabled(!judged)
            .overlay(markEdge(marks["decision"]))
        }
        .task {
            let ref = config.imageUrl ?? ""
            if ref.hasPrefix("asset:") {
                picture = try? await app.assets.url(for: ref)
            } else {
                picture = URL(string: ref)
            }
        }
    }
}

/// Green or red outline once the server has graded an item.
@MainActor
private func markEdge(_ item: ActivityResult.Item?) -> some View {
    RoundedRectangle(cornerRadius: BrandMetric.radiusSm)
        .stroke(item == nil ? Color.clear : (item!.correct ? ForgeTheme.forge.success : ForgeTheme.forge.danger), lineWidth: 2)
        .allowsHitTesting(false)
}
