import SwiftUI
import ForgeLive

/// The Hazard Board grid: categories across, points down. Played clues are dimmed.
/// With `onPick` (the instructor window) a cell opens its clue.
struct BoardGridView: View {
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
                        .background(BoardPalette.header, in: RoundedRectangle(cornerRadius: 8))
                    ForEach(Array(category.clues.enumerated()), id: \.offset) { index, cell in
                        Button {
                            onPick?(ci, index)
                        } label: {
                            Text(cell.used ? "" : "\(cell.points)")
                                .font(large ? .system(size: 48, weight: .black, design: .rounded) : .headline)
                                .foregroundStyle(BoardPalette.points)
                                .frame(maxWidth: .infinity, minHeight: large ? 110 : 34)
                                .background(cell.used ? BoardPalette.used : BoardPalette.cell, in: RoundedRectangle(cornerRadius: 8))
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
                            .font(large ? .system(size: 64, weight: .black, design: .rounded) : .title.bold())
                            .monospacedDigit()
                            .foregroundStyle(left <= 5 ? .red : .white)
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
                    .background(right ? Color.green.opacity(0.75) : Color.white.opacity(0.12), in: RoundedRectangle(cornerRadius: 10))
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
        .background(BoardPalette.cell.opacity(0.95), in: RoundedRectangle(cornerRadius: 16))
    }
}

/// Crew scores, highest first.
struct ScoreStrip: View {
    let teams: [BoardState.Team]
    var large = false

    var body: some View {
        HStack(spacing: large ? 18 : 8) {
            ForEach(teams) { team in
                VStack(spacing: 2) {
                    Text(team.name).font(large ? .title2.bold() : .caption.bold())
                    Text("\(team.score)").font(large ? .system(size: 40, weight: .black, design: .rounded) : .headline).monospacedDigit()
                }
                .padding(.horizontal, large ? 22 : 8)
                .padding(.vertical, large ? 10 : 4)
                .background(BoardPalette.header, in: RoundedRectangle(cornerRadius: 10))
            }
        }
        .foregroundStyle(.white)
    }
}

/// The whole board screen for the TV or projector.
struct BoardScreen: View {
    let board: BoardState
    let showGrid: Bool
    let serverNow: () -> Date

    var body: some View {
        VStack(spacing: 28) {
            Text(board.title).font(.system(size: 40, weight: .heavy)).foregroundStyle(.white)
            if let clue = board.clue, !showGrid {
                ClueScreen(clue: clue, serverNow: serverNow, large: true)
            } else {
                BoardGridView(board: board, large: true)
            }
            if !board.teams.isEmpty { ScoreStrip(teams: board.teams, large: true) }
        }
        .padding(48)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(BoardPalette.background)
    }
}

enum BoardPalette {
    static var background: LinearGradient {
        LinearGradient(
            colors: [Color(red: 0.05, green: 0.07, blue: 0.16), Color(red: 0.02, green: 0.02, blue: 0.06)],
            startPoint: .top,
            endPoint: .bottom
        )
    }
    static var header: Color { Color(red: 0.85, green: 0.35, blue: 0.08) }
    static var cell: Color { Color(red: 0.10, green: 0.16, blue: 0.40) }
    static var used: Color { Color(red: 0.08, green: 0.10, blue: 0.20) }
    static var points: Color { Color(red: 1.0, green: 0.80, blue: 0.25) }
}

/// The class's answers to a beat: on the instructor's panel, and on the big screen at
/// a reveal (or when the presenter presses R). Counts only, never names.
struct ResultsView: View {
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
                        Capsule().fill(Color.orange.opacity(0.85))
                            .frame(width: geometry.size.width * row.share)
                    }
                    .frame(height: large ? 14 : 6)
                    .background(Capsule().fill(.white.opacity(0.12)))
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
