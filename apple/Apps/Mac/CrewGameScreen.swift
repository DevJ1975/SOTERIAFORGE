import SwiftUI
import ForgeBrand
import ForgeLive

/// A crew game on the TV or projector: counts, crew scores and the rope. Never a name,
/// and never the answer before the reveal.
struct CrewGameScreen: View {
    @Environment(\.forgeTheme) private var theme
    let game: CrewGameState
    let serverNow: @MainActor () -> Date

    var body: some View {
        VStack(spacing: 32) {
            HStack {
                Label(game.kind.title.uppercased(), systemImage: gameIcon(game.kind))
                    .font(.system(size: 26, weight: .heavy))
                    .foregroundStyle(theme.ember)
                Spacer()
                Text(game.title).font(.system(size: 26, weight: .semibold)).foregroundStyle(theme.darkText)
            }
            switch game.kind {
            case .hazardBingo: bingo
            case .twoSafeOneNot, .tugOfWar: question
            }
            Spacer(minLength: 0)
            if let tug = game.tug {
                RopeScreen(tug: tug)
            } else if let teams = game.teams, !teams.isEmpty {
                HStack(spacing: 18) {
                    ForEach(teams.prefix(6)) { team in
                        VStack {
                            Text(team.name).font(.system(size: 22, weight: .semibold)).foregroundStyle(theme.darkText)
                            Text("\(team.score ?? 0)").font(BrandFont.score(40)).foregroundStyle(theme.gold)
                        }
                        .frame(maxWidth: .infinity)
                        .padding()
                        .background(theme.charcoal, in: RoundedRectangle(cornerRadius: 18))
                    }
                }
            }
        }
        .padding(56)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(LinearGradient(colors: [theme.charcoal, theme.darkBg], startPoint: .top, endPoint: .bottom))
    }

    @ViewBuilder private var bingo: some View {
        if let bingo = game.bingo {
            VStack(spacing: 24) {
                if let last = bingo.called.last {
                    Text("Now calling").font(.system(size: 26, weight: .medium)).foregroundStyle(theme.darkText)
                    Text(last.text)
                        .font(.system(size: 72, weight: .heavy))
                        .foregroundStyle(.white)
                        .multilineTextAlignment(.center)
                        .id(last.id)
                        .transition(.scale.combined(with: .opacity))
                } else {
                    Text("Find your card on your phone. Tap a hazard when it's called.")
                        .font(.system(size: 36, weight: .semibold))
                        .foregroundStyle(.white)
                        .multilineTextAlignment(.center)
                }
                if bingo.called.count > 1 {
                    Text("Called: " + bingo.called.dropLast().suffix(8).map(\.text).joined(separator: " · "))
                        .font(.system(size: 20))
                        .foregroundStyle(theme.darkText)
                        .multilineTextAlignment(.center)
                }
                if bingo.winnerCount > 0 {
                    Label("\(bingo.winnerCount) BINGO\(bingo.winnerCount == 1 ? "" : "S")", systemImage: "star.fill")
                        .font(.system(size: 44, weight: .heavy))
                        .foregroundStyle(theme.gold)
                }
            }
            .animation(.spring(duration: 0.5), value: bingo.called.count)
        }
    }

    @ViewBuilder private var question: some View {
        if let round = game.roundState {
            VStack(spacing: 28) {
                HStack {
                    Text("Round \(round.index + 1) of \(game.rounds)").font(.system(size: 22)).foregroundStyle(theme.darkText)
                    Spacer()
                    if round.isOpen, let closes = ServerTime.parse(round.closesAt) {
                        TimelineView(.periodic(from: .now, by: 1)) { _ in
                            let left = max(0, Int(closes.timeIntervalSince(serverNow()).rounded(.up)))
                            Text("\(left)").font(BrandFont.score(56)).foregroundStyle(left <= 5 ? theme.flame : .white)
                        }
                    } else {
                        Text("\(round.answered) answered").font(.system(size: 22)).foregroundStyle(theme.darkText)
                    }
                }
                Text(round.prompt)
                    .font(.system(size: 48, weight: .bold))
                    .foregroundStyle(.white)
                    .multilineTextAlignment(.center)
                VStack(spacing: 16) {
                    ForEach(round.options) { option in
                        let key = round.isRevealed && round.correct == option.id
                        HStack {
                            Text(option.text).font(.system(size: 32, weight: .semibold))
                            Spacer()
                            if round.isRevealed {
                                Text("\(round.count(option.id))").font(BrandFont.score(32))
                            }
                        }
                        .foregroundStyle(key ? .white : theme.darkText)
                        .padding(.horizontal, 28)
                        .padding(.vertical, 18)
                        .background(
                            key ? (game.kind == .twoSafeOneNot ? theme.danger : theme.success) : theme.charcoal,
                            in: RoundedRectangle(cornerRadius: 18)
                        )
                    }
                }
                if round.isRevealed, let explain = round.explain, !explain.isEmpty {
                    Text(explain).font(.system(size: 26)).foregroundStyle(theme.darkText).multilineTextAlignment(.center)
                }
            }
        } else {
            Text("Get your crew ready. Answer on your phone.")
                .font(.system(size: 40, weight: .semibold))
                .foregroundStyle(.white)
                .frame(maxHeight: .infinity)
        }
    }
}

/// The rope, big: the knot slides toward the crew pulling ahead.
struct RopeScreen: View {
    @Environment(\.forgeTheme) private var theme
    let tug: CrewGameState.Tug

    var body: some View {
        let a = tug.teams.first
        let b = tug.teams.count > 1 ? tug.teams[1] : nil
        VStack(spacing: 18) {
            HStack {
                side(a, alignment: .leading)
                Spacer()
                side(b, alignment: .trailing)
            }
            GeometryReader { geometry in
                let width = geometry.size.width
                let knot = width / 2 - CGFloat(tug.position) / 100 * width / 2
                ZStack(alignment: .leading) {
                    Capsule().fill(theme.amber.opacity(0.6)).frame(height: 16)
                    Rectangle().fill(.white.opacity(0.6)).frame(width: 3, height: 70).offset(x: width / 2 - 1.5)
                    Circle().fill(theme.ember).frame(width: 56, height: 56).offset(x: knot - 28)
                        .animation(.spring(duration: 0.8), value: tug.position)
                }
                .frame(maxHeight: .infinity)
            }
            .frame(height: 80)
            if abs(tug.position) >= 100 {
                Text("\((tug.position > 0 ? a : b)?.name ?? "") win the pull!")
                    .font(.system(size: 48, weight: .heavy))
                    .foregroundStyle(theme.gold)
            }
        }
    }

    private func side(_ team: CrewGameState.Team?, alignment: HorizontalAlignment) -> some View {
        VStack(alignment: alignment, spacing: 4) {
            Text(team?.name ?? "").font(.system(size: 34, weight: .bold)).foregroundStyle(.white)
            Text("\(team?.right ?? 0) right · \(team?.players ?? 0) playing")
                .font(.system(size: 20))
                .foregroundStyle(theme.darkText)
        }
    }
}
