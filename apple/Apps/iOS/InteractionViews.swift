import SwiftUI
import ForgeBrand
import ForgeCore
import ForgeLive
import ForgeStage

/// The answer area under the scene for the beat's interaction: vote, put in order,
/// inspect, or hunt (the taps themselves go on the scene; see FollowView).
struct InteractionPanel: View {
    @Environment(\.forgeTheme) private var theme
    let session: LiveSession
    let plan: BeatPlan
    let interaction: Interaction
    @Binding var taps: [Tap]

    @State private var order: [Step] = []
    @State private var opened: Set<String> = []

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(alignment: .firstTextBaseline) {
                Text(interaction.prompt).font(BrandFont.bodyMedium.weight(.semibold)).foregroundStyle(theme.ink)
                Spacer()
                Countdown(session: session)
            }
            if let answer = session.currentAnswer {
                ResultCard(grade: answer.result, interaction: interaction)
            } else if timeUp {
                Label("Time's up", systemImage: "clock.badge.xmark").foregroundStyle(.secondary)
            } else {
                answerArea
            }
            if let error = session.error {
                Text(error).font(BrandFont.caption).foregroundStyle(theme.danger)
            }
        }
        .forgeCard()
        .padding(.horizontal, 8)
        .onAppear(perform: reset)
        .onChange(of: plan.beatId) { _, _ in reset() }
    }

    private var timeUp: Bool {
        guard let deadline = session.deadline else { return false }
        return session.serverNow() > deadline.addingTimeInterval(2)
    }

    private func reset() {
        order = interaction.steps ?? []
        opened = []
        taps = []
    }

    @ViewBuilder private var answerArea: some View {
        switch interaction.type {
        case .vote:
            VStack(spacing: 8) {
                ForEach(interaction.options ?? []) { option in
                    Button {
                        Task { await session.submit(.vote(plan.beatId, option: option.id)) }
                    } label: {
                        Text(option.text).frame(maxWidth: .infinity, alignment: .leading)
                    }
                    .buttonStyle(.forgeSecondary)
                }
            }
            .disabled(session.submitting)
        case .sequence:
            List {
                ForEach(order) { step in
                    Text(step.text)
                }
                .onMove { from, to in order.move(fromOffsets: from, toOffset: to) }
            }
            .environment(\.editMode, .constant(.active))
            .listStyle(.plain)
            .frame(minHeight: CGFloat(order.count) * 48)
            submit("Lock in this order") { .sequence(plan.beatId, order: order.map(\.id)) }
        case .inspect:
            let hotspots = plan.visible.filter { (interaction.hotspots ?? []).contains($0.id) }
            ForEach(hotspots) { spot in
                Button {
                    opened.insert(spot.id)
                } label: {
                    VStack(alignment: .leading, spacing: 4) {
                        Label(spot.label ?? spot.id, systemImage: opened.contains(spot.id) ? "checkmark.circle.fill" : "circle")
                        if opened.contains(spot.id) {
                            Text(spot.detail ?? spot.text ?? "").font(.callout).foregroundStyle(.secondary)
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                }
                .buttonStyle(.plain)
            }
            submit("Done inspecting") { .inspect(plan.beatId, opened: Array(opened)) }
                .disabled(opened.count < hotspots.count)
        case .hunt:
            Text(taps.isEmpty ? "Tap each hazard you can see on the scene." : "\(taps.count) tap\(taps.count == 1 ? "" : "s"). Tap more, or send.")
                .foregroundStyle(.secondary)
            HuntList(plan: plan, taps: $taps)
            HStack {
                Button("Clear") { taps = [] }.disabled(taps.isEmpty)
                Spacer()
                submit("Send my hazards") { .hunt(plan.beatId, taps: taps) }
            }
        }
    }

    private func submit(_ title: String, _ body: @escaping () -> BeatAnswerBody) -> some View {
        Button(title) {
            let answer = body()
            Task { await session.submit(answer) }
        }
            .buttonStyle(.forgePrimary)
            .disabled(session.submitting)
    }
}

/// Seconds left by the server's clock.
struct Countdown: View {
    @Environment(\.forgeTheme) private var theme
    let session: LiveSession

    var body: some View {
        if let deadline = session.deadline {
            TimelineView(.periodic(from: .now, by: 1)) { _ in
                let left = max(0, Int(deadline.timeIntervalSince(session.serverNow()).rounded(.up)))
                Label("\(left)s", systemImage: "timer")
                    .monospacedDigit()
                    .foregroundStyle(left <= 5 ? theme.danger : theme.ink2)
            }
        }
    }
}

/// What this device got. Hunts say how many were missed, not which, until the reveal.
struct ResultCard: View {
    @Environment(\.forgeTheme) private var theme
    let grade: Grade
    let interaction: Interaction

    var body: some View {
        HStack(spacing: 12) {
            Image(systemName: icon).font(.title).foregroundStyle(color)
            VStack(alignment: .leading, spacing: 2) {
                Text(headline).font(.headline)
                if let detail { Text(detail).font(.subheadline).foregroundStyle(.secondary) }
            }
            Spacer()
            if grade.xp > 0 {
                Text("+\(grade.xp) XP")
                    .font(BrandFont.caption.weight(.bold))
                    .foregroundStyle(theme.emberOnSoft)
                    .padding(.horizontal, 10)
                    .padding(.vertical, 4)
                    .background(theme.emberSoft, in: Capsule())
            }
        }
    }

    private var icon: String {
        switch grade.passed {
        case .some(true): "checkmark.seal.fill"
        case .some(false): "exclamationmark.triangle.fill"
        case .none: "hand.thumbsup.fill"
        }
    }

    private var color: Color {
        switch grade.passed {
        case .some(true): theme.success
        case .some(false): theme.ember
        case .none: theme.flame
        }
    }

    private var headline: String {
        switch grade.kind {
        case "vote": "Vote in"
        case "hunt": grade.passed == true ? "You found every hazard" : "Not all of them"
        case "sequence": grade.passed == true ? "Right order" : "Not quite the right order"
        default: grade.passed == true ? "Done" : "Keep going"
        }
    }

    private var detail: String? {
        switch grade.kind {
        case "hunt":
            let found = grade.found?.count ?? 0
            let missed = grade.missed?.count ?? grade.missedCount ?? 0
            return "Found \(found) of \(found + missed). Watch the big screen for the answer."
        case "sequence":
            let total = interaction.steps?.count ?? 0
            return "\(grade.inPlace ?? 0) of \(total) in the right place."
        case "vote":
            let text = interaction.options?.first { $0.id == grade.optionId }?.text
            return text.map { "You chose: \($0)" }
        default:
            return nil
        }
    }
}

/// On a beat that reveals an earlier one: how this device did, now with what it missed.
struct RevealCard: View {
    @Environment(\.forgeTheme) private var theme
    let answer: BeatAnswerResult

    var body: some View {
        let grade = answer.result
        VStack(alignment: .leading, spacing: 6) {
            Label(grade.passed == true ? "You got it" : "Here's what you missed", systemImage: "eye")
                .font(.headline)
            if let missed = grade.missed, !missed.isEmpty {
                Text("Missed: \(missed.count) of \((grade.found?.count ?? 0) + missed.count). It's on the big screen now.")
                    .foregroundStyle(.secondary)
            }
            if grade.xp > 0 { Text("+\(grade.xp) XP").font(BrandFont.caption.weight(.bold)).foregroundStyle(theme.emberOnSoft) }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .forgeCard()
        .padding(.horizontal, 8)
    }
}

/// Hazard Board on a device: the open clue, full screen, with your team's score.
struct BoardClueView: View {
    @Environment(\.forgeTheme) private var theme
    let session: LiveSession
    let board: BoardState
    let clue: BoardClue

    var body: some View {
        VStack(spacing: 18) {
            HStack {
                Text("\(clue.categoryTitle.uppercased()) · \(clue.points)")
                    .font(BrandFont.caption.weight(.bold))
                    .foregroundStyle(theme.ember)
                Spacer()
                if clue.isOpen, let closes = ServerTime.parse(clue.closesAt) {
                    TimelineView(.periodic(from: .now, by: 1)) { _ in
                        let left = max(0, Int(closes.timeIntervalSince(session.serverNow()).rounded(.up)))
                        Label("\(left)s", systemImage: "timer").monospacedDigit()
                    }
                }
            }
            Text(clue.prompt).font(.title2.bold()).multilineTextAlignment(.center)
            VStack(spacing: 10) {
                ForEach(clue.options) { option in
                    Button {
                        Task { await session.answerClue(option.id) }
                    } label: {
                        HStack {
                            Text(option.text)
                            Spacer()
                            if clue.myAnswer?.optionId == option.id { Image(systemName: "checkmark") }
                            if clue.isRevealed && clue.correctOptionId == option.id { Image(systemName: "star.fill").foregroundStyle(theme.gold) }
                        }
                        .padding(.vertical, 6)
                    }
                    .buttonStyle(.bordered)
                    .controlSize(.large)
                    .tint(optionTint(option.id) ?? theme.ember)
                    .disabled(!clue.isOpen || clue.myAnswer != nil)
                }
            }
            Group {
                if clue.isRevealed, let mine = clue.myAnswer {
                    Text(mine.correct == true ? "Right! +\(mine.points ?? 0) for your crew" : "Not this time")
                        .font(.headline)
                        .foregroundStyle(mine.correct == true ? theme.success : theme.ember)
                } else if clue.isRevealed {
                    Text("You didn't answer this one.").foregroundStyle(.secondary)
                } else if clue.myAnswer != nil {
                    Text("Locked in. Wait for the reveal.").foregroundStyle(.secondary)
                } else if !clue.isOpen {
                    Text("Time's up.").foregroundStyle(.secondary)
                }
            }
            if let explain = clue.explain, clue.isRevealed, !explain.isEmpty {
                Text(explain).font(.callout).multilineTextAlignment(.center)
            }
            Spacer()
            TeamStrip(board: board)
        }
        .padding()
    }

    private func optionTint(_ option: String) -> Color? {
        guard clue.isRevealed else { return nil }
        if option == clue.correctOptionId { return theme.success }
        if option == clue.myAnswer?.optionId { return theme.danger }
        return nil
    }
}

struct TeamStrip: View {
    @Environment(\.forgeTheme) private var theme
    let board: BoardState

    var body: some View {
        VStack(spacing: 4) {
            if let team = board.teams.first(where: { $0.id == board.myTeamId }) {
                HStack(spacing: 6) {
                    Text(team.name).font(BrandFont.bodyMedium)
                    Text("\(team.score)").font(BrandFont.score(20)).foregroundStyle(theme.ember)
                }
            }
            Text("Your points: \(board.myPoints)").font(.caption).foregroundStyle(.secondary)
        }
    }
}
