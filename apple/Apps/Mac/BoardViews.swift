import SwiftUI
import ForgeBrand
import ForgeLive

/// The Hazard Board grid: categories across, points down. Played clues are dimmed.
/// With `onPick` (the instructor window) a cell opens its clue.
struct BoardGridView: View {
    @Environment(\.forgeTheme) private var theme
    private var palette: BoardPalette { BoardPalette(theme: theme) }
    let board: BoardState
    var large = false
    var onPick: ((Int, Int) -> Void)?

    var body: some View {
        HStack(alignment: .top, spacing: large ? 14 : 6) {
            ForEach(Array(board.categories.enumerated()), id: \.offset) { ci, category in
                VStack(spacing: large ? 14 : 6) {
                    Text(category.title.uppercased())
                        .font(large ? .system(size: 26, weight: .heavy) : .caption.bold())
                        .multilineTextAlignment(.center)
                        .frame(maxWidth: .infinity, minHeight: large ? 90 : 34)
                        .padding(large ? 10 : 4)
                        .background(palette.header, in: RoundedRectangle(cornerRadius: 8))
                    ForEach(Array(category.clues.enumerated()), id: \.offset) { index, cell in
                        Button {
                            onPick?(ci, index)
                        } label: {
                            Text(cell.used ? "" : "\(cell.points)")
                                .font(BrandFont.score(large ? 48 : 15))
                                .foregroundStyle(palette.points)
                                .frame(maxWidth: .infinity, minHeight: large ? 110 : 34)
                                .background(cell.used ? palette.used : palette.cell, in: RoundedRectangle(cornerRadius: 8))
                        }
                        .buttonStyle(.plain)
                        .disabled(onPick == nil || cell.used)
                    }
                }
            }
        }
        .foregroundStyle(.white)
    }
}

/// A clue as the room sees it: prompt, options, the clock, and after the reveal the
/// right answer with how the room answered (counts, never names).
struct ClueScreen: View {
    @Environment(\.forgeTheme) private var theme
    private var palette: BoardPalette { BoardPalette(theme: theme) }
    let clue: BoardClue
    let serverNow: () -> Date
    var large = false
    /// The instructor sees the answer before the reveal; the big screen never does.
    var showKey = false

    var body: some View {
        VStack(spacing: large ? 28 : 12) {
            HStack {
                Text("\(clue.categoryTitle.uppercased()) · \(clue.points)")
                    .font(large ? .system(size: 30, weight: .heavy) : .headline)
                Spacer()
                if clue.isOpen, let closes = ServerTime.parse(clue.closesAt) {
                    TimelineView(.periodic(from: .now, by: 1)) { _ in
                        let left = max(0, Int(closes.timeIntervalSince(serverNow()).rounded(.up)))
                        Text("\(left)")
                            .font(BrandFont.score(large ? 64 : 24))
                            .foregroundStyle(left <= 5 ? theme.danger : theme.gold)
                    }
                } else if !clue.isRevealed {
                    Text("Time's up").font(large ? .largeTitle.bold() : .headline)
                }
            }
            Text(clue.prompt)
                .font(large ? .system(size: 52, weight: .bold) : .title3.bold())
                .multilineTextAlignment(.center)
                .frame(maxWidth: .infinity)
            VStack(spacing: large ? 14 : 6) {
                ForEach(clue.options) { option in
                    let right = (clue.isRevealed || showKey) && option.id == clue.correctOptionId
                    HStack {
                        Text(option.text).font(large ? .system(size: 34, weight: .semibold) : .body)
                        Spacer()
                        if clue.isRevealed || showKey, clue.counts != nil {
                            Text("\(clue.count(option.id))").font(large ? .title.bold() : .body.bold()).monospacedDigit()
                        }
                    }
                    .padding(large ? 18 : 8)
                    .background(right ? palette.right : palette.option, in: RoundedRectangle(cornerRadius: 10))
                }
            }
            HStack {
                Text("\(clue.answered) answered").font(large ? .title2 : .caption)
                Spacer()
                if clue.isRevealed, let explain = clue.explain, !explain.isEmpty {
                    Text(explain).font(large ? .title2 : .caption)
                }
            }
            .foregroundStyle(.white.opacity(0.85))
        }
        .foregroundStyle(.white)
        .padding(large ? 48 : 14)
        .background(palette.clue, in: RoundedRectangle(cornerRadius: BrandMetric.radiusXl))
        .overlay(RoundedRectangle(cornerRadius: BrandMetric.radiusXl).stroke(theme.ember.opacity(0.6), lineWidth: large ? 3 : 1))
    }
}

/// Crew scores, highest first.
struct ScoreStrip: View {
    @Environment(\.forgeTheme) private var theme
    private var palette: BoardPalette { BoardPalette(theme: theme) }
    let teams: [BoardState.Team]
    var large = false

    var body: some View {
        HStack(spacing: large ? 18 : 8) {
            ForEach(teams) { team in
                VStack(spacing: 2) {
                    Text(team.name).font(large ? .title2.bold() : .caption.bold())
                    Text("\(team.score)").font(BrandFont.score(large ? 40 : 15)).foregroundStyle(theme.gold)
                }
                .padding(.horizontal, large ? 22 : 8)
                .padding(.vertical, large ? 10 : 4)
                .background(palette.cell, in: RoundedRectangle(cornerRadius: 10))
            }
        }
        .foregroundStyle(.white)
    }
}

/// The whole board screen for the TV or projector.
struct BoardScreen: View {
    @Environment(\.forgeTheme) private var theme
    private var palette: BoardPalette { BoardPalette(theme: theme) }
    let board: BoardState
    let showGrid: Bool
    let serverNow: () -> Date

    var body: some View {
        VStack(spacing: 28) {
            HStack(spacing: 18) {
                ForgeShield().frame(height: 54)
                Text(board.title).font(.system(size: 40, weight: .heavy)).foregroundStyle(.white)
                Text("HAZARD BOARD").font(.system(size: 18, weight: .bold)).tracking(3).foregroundStyle(theme.ember)
            }
            if let clue = board.clue, !showGrid {
                ClueScreen(clue: clue, serverNow: serverNow, large: true)
            } else {
                BoardGridView(board: board, large: true)
            }
            if !board.teams.isEmpty { ScoreStrip(teams: board.teams, large: true) }
        }
        .padding(48)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(palette.background)
    }
}

/// Hazard Board colors from the Forge palette (or the tenant's): charcoal board, ember
/// headers, gold points, as on the web's dark Engage screens.
struct BoardPalette {
    let theme: ForgeTheme

    var background: LinearGradient {
        LinearGradient(colors: [theme.charcoal, theme.darkBg], startPoint: .top, endPoint: .bottom)
    }
    var header: Color { theme.ember }
    var cell: Color { theme.charcoal3 }
    var used: Color { theme.charcoal2 }
    var points: Color { theme.gold }
    var clue: Color { theme.charcoal2 }
    var right: Color { theme.success }
    var option: Color { theme.darkLine }
}

/// The class's answers to a beat: on the instructor's panel, and on the big screen at
/// a reveal (or when the presenter presses R). Counts only, never names.
struct ResultsView: View {
    @Environment(\.forgeTheme) private var theme
    private var palette: BoardPalette { BoardPalette(theme: theme) }
    let results: BeatResults
    var large = false

    var body: some View {
        VStack(alignment: .leading, spacing: large ? 16 : 6) {
            if large {
                Text(results.prompt).font(.system(size: 36, weight: .bold))
            }
            Text("\(results.answered) of \(max(results.present, results.answered)) answered"
                + (results.kind == "vote" ? "" : " · \(results.passed) got it"))
                .font(large ? .title2 : .caption)
                .foregroundStyle(large ? Color.white.opacity(0.85) : Color.secondary)
            ForEach(rows, id: \.label) { row in
                VStack(alignment: .leading, spacing: 4) {
                    HStack {
                        Text(row.label).font(large ? .title2.weight(.semibold) : .callout)
                        Spacer()
                        Text("\(row.count)").font(large ? .title2.bold() : .callout.bold()).monospacedDigit()
                    }
                    GeometryReader { geometry in
                        Capsule().fill(theme.emberGradient)
                            .frame(width: geometry.size.width * row.share)
                    }
                    .frame(height: large ? 14 : 6)
                    .background(Capsule().fill(large ? theme.darkLine : theme.line))
                }
            }
        }
        .padding(large ? 40 : 0)
        .foregroundStyle(large ? Color.white : Color.primary)
    }

    private struct Row {
        let label: String
        let count: Int
        let share: Double
    }

    private var rows: [Row] {
        let base = Double(max(results.answered, 1))
        if let options = results.options {
            return options.map { Row(label: $0.text, count: $0.count, share: Double($0.count) / base) }
        }
        if let targets = results.targets {
            return targets.map { Row(label: $0.text, count: $0.found, share: Double($0.found) / base) }
        }
        if results.kind == "sequence", let average = results.averageInPlace, let steps = results.steps {
            return [Row(label: "Steps in place (average)", count: Int(average.rounded()), share: average / Double(max(steps.count, 1)))]
        }
        return [Row(label: "Got it", count: results.passed, share: Double(results.passed) / base)]
    }
}
