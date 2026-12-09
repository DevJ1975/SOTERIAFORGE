import SwiftUI
import ForgeBrand
import ForgeLive

/// A crew game on a learner's device, full screen while it is played.
struct CrewGamePlayView: View {
    @Environment(\.forgeTheme) private var theme
    let session: LiveSession
    let game: CrewGameState

    var body: some View {
        VStack(spacing: BrandMetric.space4) {
            Text(game.kind.title.uppercased())
                .font(BrandFont.caption.weight(.bold))
                .foregroundStyle(theme.ember)
            switch game.kind {
            case .hazardBingo:
                if let bingo = game.bingo { BingoCardView(session: session, bingo: bingo) }
            case .twoSafeOneNot, .tugOfWar:
                if let round = game.roundState {
                    GameRoundView(session: session, game: game, round: round)
                } else {
                    waiting("Get ready. The first round is coming up.")
                }
            }
            Spacer(minLength: 0)
            footer
        }
        .padding()
        .background(theme.cream.ignoresSafeArea())
    }

    private func waiting(_ text: String) -> some View {
        VStack(spacing: BrandMetric.space3) {
            ProgressView()
            Text(text).font(BrandFont.body).foregroundStyle(theme.ink2).multilineTextAlignment(.center)
        }
        .frame(maxHeight: .infinity)
    }

    @ViewBuilder private var footer: some View {
        if let tug = game.tug {
            RopeView(tug: tug, compact: true)
        } else if let teams = game.teams, let top = teams.first {
            Text("Leading: \(top.name) · \(top.score ?? 0)").font(BrandFont.small).foregroundStyle(theme.ink2)
        }
        if let points = game.myPoints, game.kind != .hazardBingo {
            Text("Your points: \(points)").font(BrandFont.caption).foregroundStyle(theme.muted)
        }
    }
}

/// Two Safe One Not and Tug-of-War: the open question, answered once.
struct GameRoundView: View {
    @Environment(\.forgeTheme) private var theme
    let session: LiveSession
    let game: CrewGameState
    let round: CrewGameState.Round

    var body: some View {
        VStack(spacing: BrandMetric.space4) {
            HStack {
                Text("Round \(round.index + 1) of \(game.rounds)").font(BrandFont.caption).foregroundStyle(theme.muted)
                Spacer()
                if round.isOpen, let closes = ServerTime.parse(round.closesAt) {
                    TimelineView(.periodic(from: .now, by: 1)) { _ in
                        let left = max(0, Int(closes.timeIntervalSince(session.serverNow()).rounded(.up)))
                        Label("\(left)s", systemImage: "timer").monospacedDigit()
                    }
                }
            }
            Text(round.prompt).font(.title2.bold()).multilineTextAlignment(.center).foregroundStyle(theme.ink)
            VStack(spacing: 10) {
                ForEach(round.options) { option in
                    Button {
                        Task { await session.gameMove(option: option.id) }
                    } label: {
                        HStack {
                            Text(option.text).multilineTextAlignment(.leading)
                            Spacer()
                            if round.myAnswer?.optionId == option.id { Image(systemName: "checkmark") }
                            if round.isRevealed && round.correct == option.id {
                                Image(systemName: game.kind == .twoSafeOneNot ? "exclamationmark.triangle.fill" : "star.fill")
                                    .foregroundStyle(game.kind == .twoSafeOneNot ? theme.danger : theme.gold)
                            }
                        }
                        .padding(.vertical, 6)
                    }
                    .buttonStyle(.bordered)
                    .controlSize(.large)
                    .tint(tint(option.id) ?? theme.ember)
                    .disabled(!round.isOpen || round.myAnswer != nil)
                }
            }
            outcome
            if round.isRevealed, let explain = round.explain, !explain.isEmpty {
                Text(explain).font(.callout).multilineTextAlignment(.center).foregroundStyle(theme.ink2)
            }
        }
    }

    @ViewBuilder private var outcome: some View {
        if round.isRevealed, let mine = round.myAnswer {
            Text(mine.correct == true ? "Right! +\(mine.points ?? 0)" : "Not this time")
                .font(.headline)
                .foregroundStyle(mine.correct == true ? theme.success : theme.ember)
        } else if round.isRevealed {
            Text("You didn't answer this one.").foregroundStyle(theme.muted)
        } else if round.myAnswer != nil {
            Text("Locked in. Wait for the reveal.").foregroundStyle(theme.muted)
        } else if !round.isOpen {
            Text("Time's up.").foregroundStyle(theme.muted)
        }
    }

    private func tint(_ option: String) -> Color? {
        guard round.isRevealed else { return nil }
        if option == round.correct { return game.kind == .twoSafeOneNot ? theme.danger : theme.success }
        if option == round.myAnswer?.optionId { return theme.muted }
        return nil
    }
}

/// Hazard Bingo: this learner's card. Tap a hazard once it has been called.
struct BingoCardView: View {
    @Environment(\.forgeTheme) private var theme
    let session: LiveSession
    let bingo: CrewGameState.Bingo

    var body: some View {
        let called = Set(bingo.called.map(\.id))
        VStack(spacing: BrandMetric.space3) {
            if let last = bingo.called.last {
                VStack(spacing: 2) {
                    Text("Just called").font(BrandFont.caption).foregroundStyle(theme.muted)
                    Text(last.text).font(BrandFont.sectionTitle).foregroundStyle(theme.ink).multilineTextAlignment(.center)
                }
            } else {
                Text("Watch the big screen. Tap a hazard on your card when it's called.")
                    .font(BrandFont.body)
                    .foregroundStyle(theme.ink2)
                    .multilineTextAlignment(.center)
            }
            if let card = bingo.card {
                let columns = Array(repeating: GridItem(.flexible(), spacing: 6), count: max(bingo.size, 1))
                LazyVGrid(columns: columns, spacing: 6) {
                    ForEach(Array(card.enumerated()), id: \.element.id) { index, cell in
                        Button {
                            Task { await session.gameMove(cell: index) }
                        } label: {
                            Text(cell.text)
                                .font(.system(size: bingo.size >= 5 ? 11 : 13, weight: .semibold))
                                .multilineTextAlignment(.center)
                                .minimumScaleFactor(0.7)
                                .foregroundStyle(cell.marked ? .white : theme.ink)
                                .frame(maxWidth: .infinity, minHeight: 64)
                                .padding(4)
                                .background(
                                    cell.marked ? theme.ember : theme.surface,
                                    in: RoundedRectangle(cornerRadius: BrandMetric.radiusSm)
                                )
                                .overlay(
                                    RoundedRectangle(cornerRadius: BrandMetric.radiusSm)
                                        .stroke(called.contains(cell.id) && !cell.marked ? theme.gold : theme.line, lineWidth: 2)
                                )
                        }
                        .buttonStyle(.plain)
                        .disabled(cell.marked || !called.contains(cell.id))
                        .accessibilityLabel(cell.text)
                        .accessibilityValue(cell.marked ? "Marked" : (called.contains(cell.id) ? "Called" : "Not called yet"))
                    }
                }
            }
            if let place = bingo.myPlace {
                Label(place == 1 ? "BINGO! You were first." : "BINGO! You finished \(ordinal(place)).", systemImage: "star.fill")
                    .font(.headline)
                    .foregroundStyle(theme.gold)
            } else if bingo.myLines > 0 {
                Text("\(bingo.myLines) line\(bingo.myLines == 1 ? "" : "s")").foregroundStyle(theme.success)
            }
        }
    }

    private func ordinal(_ n: Int) -> String {
        let last = n % 10
        let suffix = (11...13).contains(n % 100) ? "th" : (last == 1 ? "st" : last == 2 ? "nd" : last == 3 ? "rd" : "th")
        return "\(n)\(suffix)"
    }
}

/// The Tug-of-War rope: the knot moves toward the crew that's pulling ahead.
struct RopeView: View {
    @Environment(\.forgeTheme) private var theme
    let tug: CrewGameState.Tug
    var compact = false

    var body: some View {
        let a = tug.teams.first
        let b = tug.teams.count > 1 ? tug.teams[1] : nil
        VStack(spacing: compact ? 4 : 12) {
            HStack {
                Text(a?.name ?? "").font(compact ? BrandFont.small.weight(.bold) : .title.bold())
                Spacer()
                Text(b?.name ?? "").font(compact ? BrandFont.small.weight(.bold) : .title.bold())
            }
            .foregroundStyle(compact ? theme.ink : .white)
            GeometryReader { geometry in
                let width = geometry.size.width
                // Position 100 pulls the knot all the way to crew A (left).
                let knot = width / 2 - CGFloat(tug.position) / 100 * width / 2
                ZStack(alignment: .leading) {
                    Capsule().fill(theme.amber.opacity(0.5)).frame(height: compact ? 6 : 14)
                    Rectangle().fill(theme.line).frame(width: 2, height: compact ? 20 : 48).offset(x: width / 2 - 1)
                    Circle()
                        .fill(theme.ember)
                        .frame(width: compact ? 18 : 44, height: compact ? 18 : 44)
                        .offset(x: knot - (compact ? 9 : 22))
                        .animation(.spring(duration: 0.6), value: tug.position)
                }
                .frame(maxHeight: .infinity)
            }
            .frame(height: compact ? 22 : 56)
            .accessibilityElement()
            .accessibilityLabel("Tug-of-War rope")
            .accessibilityValue(tug.position == 0 ? "Even" : "\(tug.position > 0 ? a?.name ?? "" : b?.name ?? "") ahead by \(abs(tug.position)) percent")
        }
    }
}
