import SwiftUI
import ForgeAPI
import ForgeBrand
import ForgeLearn

/// A lesson's quiz, in either of its two modes (the web's knowledge-check component,
/// apps/learner/src/app/pages/lesson/knowledge-check.component.ts):
///
/// - **check**: each question is checked on its own as soon as it's answered, and can
///   be tried again until it's right. The first try is what counts for the score.
/// - **graded**: answer everything, then submit once. Attempts may be limited, and a
///   resend after a dropped connection never spends a second one (Idempotency-Key).
///
/// The server grades everything; the app never holds an answer key. So the quiz needs
/// a connection, and says so plainly when there isn't one.
struct QuizView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    let lessonId: String
    let quiz: LessonQuiz
    let offline: Bool
    /// Called with the completion when an answer finishes the lesson.
    let onCompleted: (LessonCompletion?) -> Void

    @State private var answers: [String: QuestionAnswer] = [:]
    /// check mode: the latest result per question.
    @State private var checks: [String: CheckResult] = [:]
    /// graded mode: the last scored attempt.
    @State private var attempt: AttemptResult?
    /// One key per attempt, so a resend after a timeout is answered from the first try.
    @State private var attemptKey = UUID().uuidString
    @State private var busy = false
    @State private var error: String?

    var body: some View {
        VStack(alignment: .leading, spacing: BrandMetric.space4) {
            VStack(alignment: .leading, spacing: BrandMetric.space1) {
                Text(quiz.title.isEmpty ? "Knowledge check" : quiz.title)
                    .font(BrandFont.sectionTitle)
                    .foregroundStyle(theme.ink)
                    .accessibilityAddTraits(.isHeader)
                Text(quiz.isCheck
                     ? "Check each answer as you go. You can try again until it's right."
                     : "Answer every question, then submit. You need \(quiz.passThreshold)% to pass."
                        + (quiz.maxAttempts.map { " You have \($0) attempt\($0 == 1 ? "" : "s")." } ?? ""))
                    .font(BrandFont.small)
                    .foregroundStyle(theme.ink2)
            }
            if offline {
                Label("The quiz needs a connection: answers are graded by Forge.", systemImage: "wifi.slash")
                    .font(BrandFont.small)
                    .foregroundStyle(theme.ink2)
            }
            ForEach(Array(quiz.questions.enumerated()), id: \.element.id) { index, question in
                questionCard(question, number: index + 1)
            }
            if !quiz.isCheck { gradedFooter }
            if let error {
                Text(error).font(BrandFont.small).foregroundStyle(theme.danger)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .forgeCard()
        .disabled(busy)
    }

    // MARK: - One question

    private func questionCard(_ question: Question, number: Int) -> some View {
        let solved = quiz.isCheck && (checks[question.id]?.solved ?? quiz.answered?[question.id]?.solved ?? false)
        let marked = mark(for: question)
        return VStack(alignment: .leading, spacing: BrandMetric.space2) {
            Text("\(number). \(question.prompt)")
                .font(BrandFont.bodyMedium)
                .foregroundStyle(theme.ink)
                .fixedSize(horizontal: false, vertical: true)
            // For learners who read little: hear the question (Coach Ray's clip, or the
            // device's voice) and see what it's about.
            ListenButton(key: "quiz-\(question.id)", text: question.speech, clip: question.audio)
            if let image = question.image {
                QuizPicture(picture: image)
                    .frame(maxWidth: 520, maxHeight: 260)
            }
            QuestionInput(question: question, answer: binding(for: question), mark: marked)
                .disabled(solved || (!quiz.isCheck && attempt?.passed == true))
            if quiz.isCheck {
                if let result = checks[question.id] {
                    Label(
                        result.correct
                            ? (result.firstTry ? "Correct on your first try." : "Correct. This was a retry.")
                            : "Not quite. Review the question and try again.",
                        systemImage: result.correct ? "checkmark.circle.fill" : "xmark.circle.fill"
                    )
                    .font(BrandFont.small)
                    .foregroundStyle(result.correct ? theme.success : theme.danger)
                    if let feedback = result.feedback, !feedback.isEmpty {
                        Text(feedback).font(BrandFont.small).foregroundStyle(theme.ink2)
                    }
                } else if solved {
                    Label("Answered earlier.", systemImage: "checkmark.circle.fill")
                        .font(BrandFont.small)
                        .foregroundStyle(theme.success)
                }
                if !solved {
                    Button("Check answer") { Task { await check(question) } }
                        .buttonStyle(.forgeSecondary)
                        .disabled(!(answers[question.id]?.isComplete ?? false) || offline)
                }
            }
        }
        .padding(BrandMetric.space3)
        .background(theme.surface, in: RoundedRectangle(cornerRadius: BrandMetric.radiusMd))
        .overlay(
            RoundedRectangle(cornerRadius: BrandMetric.radiusMd)
                .stroke(marked == nil ? theme.line : (marked! ? theme.success : theme.danger), lineWidth: 1.5)
        )
    }

    /// Green or red edge once a question has been graded; nil before.
    private func mark(for question: Question) -> Bool? {
        if quiz.isCheck { return checks[question.id]?.correct }
        return attempt?.perQuestion.first { $0.questionId == question.id }?.correct
    }

    private func binding(for question: Question) -> Binding<QuestionAnswer> {
        Binding(
            get: { answers[question.id] ?? QuestionAnswer(questionId: question.id) },
            set: { answer in
                answers[question.id] = answer
                // A changed answer clears the old verdict so the edge doesn't lie.
                checks[question.id] = nil
            }
        )
    }

    // MARK: - Graded mode

    @ViewBuilder private var gradedFooter: some View {
        if let attempt {
            VStack(alignment: .leading, spacing: BrandMetric.space1) {
                Label(
                    attempt.passed ? "Passed with \(attempt.scorePct)%." : "\(attempt.scorePct)%. You need \(quiz.passThreshold)% to pass.",
                    systemImage: attempt.passed ? "checkmark.seal.fill" : "exclamationmark.circle"
                )
                .font(BrandFont.bodyMedium)
                .foregroundStyle(attempt.passed ? theme.success : theme.danger)
                Text("Attempts used: \(attempt.attemptsUsed)" + (attempt.attemptsRemaining.map { " · remaining: \($0)" } ?? ""))
                    .font(BrandFont.caption)
                    .foregroundStyle(theme.muted)
            }
        }
        let canSubmit = attempt == nil || (!(attempt!.passed) && attempt!.attemptsRemaining != 0)
        if canSubmit {
            let ready = quiz.questions.allSatisfy { answers[$0.id]?.isComplete ?? false }
            Button(busy ? "Submitting…" : (attempt == nil ? "Submit answers" : "Try again")) {
                Task { await submit() }
            }
            .buttonStyle(.forgePrimary)
            .disabled(!ready || busy || offline)
            if !ready {
                Text("Answer every question to submit.").font(BrandFont.caption).foregroundStyle(theme.muted)
            }
        }
    }

    // MARK: - Talking to the server

    private func check(_ question: Question) async {
        guard let answer = answers[question.id] else { return }
        busy = true
        defer { busy = false }
        error = nil
        do {
            let result = try await app.learn.check(lessonId, answer)
            checks[question.id] = result
            if let completion = result.completion { onCompleted(completion) }
        } catch {
            self.error = message(error)
        }
    }

    private func submit() async {
        busy = true
        defer { busy = false }
        error = nil
        do {
            let list = quiz.questions.compactMap { answers[$0.id] }
            let result = try await app.learn.submitQuiz(lessonId, list, key: attemptKey)
            attempt = result
            // The next attempt is a new one; this key has been spent.
            attemptKey = UUID().uuidString
            if let completion = result.completion { onCompleted(completion) }
        } catch {
            // Same key on a retry: if the first try did reach the server, its answer
            // comes back instead of a second attempt being used.
            self.error = message(error)
        }
    }

    private func message(_ error: Error) -> String {
        if isOffline(error) { return "No connection. Your answers are still here; try again when you're back online." }
        return (error as? APIError)?.message ?? "Couldn't send your answer. Please try again."
    }
}

/// The answer area of one question, by type. Big tap targets: people answer these on a
/// shop-floor iPad, often with gloves.
struct QuestionInput: View {
    @Environment(\.forgeTheme) private var theme
    let question: Question
    @Binding var answer: QuestionAnswer
    /// Graded right (true), wrong (false), or not yet (nil).
    let mark: Bool?

    var body: some View {
        switch question.type {
        case "fill_in":
            TextField("Your answer", text: Binding(get: { answer.text ?? "" }, set: { answer.text = $0 }))
                .textFieldStyle(.roundedBorder)
                .font(BrandFont.body)
                .autocorrectionDisabled()
        case "ordering":
            OrderingInput(question: question, answer: $answer)
        case "matching" where !(question.matching?.images ?? [:]).isEmpty:
            PictureMatchInput(question: question, answer: $answer)
        case "matching":
            matching
        default:
            choices
        }
    }

    private var hasPictureOptions: Bool { question.options.contains { $0.image != nil } }

    /// mcq, true_false (one answer) and multi_select (several).
    @ViewBuilder private var choices: some View {
        if hasPictureOptions { pictureChoices } else { wordChoices }
    }

    private func choose(_ option: Question.Option, multiple: Bool, selected: Set<String>) {
        var next = selected
        let on = selected.contains(option.id)
        if multiple {
            if on { next.remove(option.id) } else { next.insert(option.id) }
        } else {
            next = [option.id]
        }
        // Keep the options' order so the request is stable.
        answer.selectedOptionIds = question.options.map(\.id).filter(next.contains)
    }

    /// Picture answers: a grid of big photo tiles, the photo is the answer. Words under
    /// it when the author gave some; VoiceOver reads the words or the picture's
    /// description.
    private var pictureChoices: some View {
        let multiple = question.type == "multi_select"
        let selected = Set(answer.selectedOptionIds ?? [])
        return VStack(alignment: .leading, spacing: BrandMetric.space2) {
            if multiple {
                Text("Choose all that apply.").font(BrandFont.caption).foregroundStyle(theme.muted)
            }
            LazyVGrid(columns: [GridItem(.adaptive(minimum: 150), spacing: BrandMetric.space2)], spacing: BrandMetric.space2) {
                ForEach(Array(question.options.enumerated()), id: \.element.id) { index, option in
                    let on = selected.contains(option.id)
                    Button { choose(option, multiple: multiple, selected: selected) } label: {
                        VStack(spacing: BrandMetric.space1) {
                            if let image = option.image {
                                QuizPicture(picture: image, decorative: true)
                                    .aspectRatio(4 / 3, contentMode: .fit)
                            }
                            HStack(spacing: BrandMetric.space1) {
                                Text(String(Character(UnicodeScalar(65 + index)!)))
                                    .font(BrandFont.bodyMedium)
                                    .foregroundStyle(on ? theme.ember : theme.muted)
                                if !option.text.isEmpty {
                                    Text(option.text).font(BrandFont.body).foregroundStyle(theme.ink)
                                        .multilineTextAlignment(.leading)
                                }
                                Spacer(minLength: 0)
                                Image(systemName: on ? "checkmark.circle.fill" : "circle")
                                    .foregroundStyle(on ? theme.ember : theme.muted)
                            }
                        }
                        .padding(BrandMetric.space2)
                        .frame(maxWidth: .infinity, minHeight: 140)
                        .background(on ? theme.emberSoft : theme.cream, in: RoundedRectangle(cornerRadius: BrandMetric.radiusSm))
                        .overlay(
                            RoundedRectangle(cornerRadius: BrandMetric.radiusSm)
                                .stroke(on ? theme.ember : Color.clear, lineWidth: 3)
                        )
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityElement(children: .ignore)
                    .accessibilityLabel(Text(option.name))
                    .accessibilityAddTraits(on ? [.isButton, .isSelected] : .isButton)
                }
            }
        }
    }

    private var wordChoices: some View {
        let multiple = question.type == "multi_select"
        let selected = Set(answer.selectedOptionIds ?? [])
        return VStack(alignment: .leading, spacing: BrandMetric.space2) {
            if multiple {
                Text("Choose all that apply.").font(BrandFont.caption).foregroundStyle(theme.muted)
            }
            ForEach(question.options) { option in
                let on = selected.contains(option.id)
                Button { choose(option, multiple: multiple, selected: selected) } label: {
                    HStack(alignment: .firstTextBaseline, spacing: BrandMetric.space2) {
                        Image(systemName: multiple ? (on ? "checkmark.square.fill" : "square") : (on ? "largecircle.fill.circle" : "circle"))
                            .foregroundStyle(on ? theme.ember : theme.muted)
                        Text(option.text).font(BrandFont.body).foregroundStyle(theme.ink)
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
    }

    /// One menu per left-hand item. Sent as `"left:right"` pairs, like the web.
    private var matching: some View {
        let left = question.matching?.left ?? []
        let right = question.matching?.right ?? []
        var chosen: [String: String] = [:]
        for pair in answer.selectedOptionIds ?? [] {
            let parts = pair.split(separator: ":", maxSplits: 1).map(String.init)
            if parts.count == 2, !parts[1].isEmpty { chosen[parts[0]] = parts[1] }
        }
        return VStack(alignment: .leading, spacing: BrandMetric.space2) {
            ForEach(left, id: \.self) { item in
                HStack {
                    Text(item).font(BrandFont.body).foregroundStyle(theme.ink)
                    Spacer()
                    Picker(item, selection: Binding(
                        get: { chosen[item] ?? "" },
                        set: { value in
                            var next = chosen
                            next[item] = value.isEmpty ? nil : value
                            // Only send once every row is matched (isComplete then holds).
                            answer.selectedOptionIds = left.allSatisfy { next[$0] != nil }
                                ? left.map { "\($0):\(next[$0]!)" }
                                : nil
                        }
                    )) {
                        Text("Choose a match…").tag("")
                        ForEach(right, id: \.self) { Text($0).tag($0) }
                    }
                    .pickerStyle(.menu)
                    .tint(theme.ember)
                }
            }
        }
    }
}

/// Put the items in order: drag the handles, or use Move up / Move down (VoiceOver and
/// Switch Control users, and anyone who finds dragging fiddly).
struct OrderingInput: View {
    @Environment(\.forgeTheme) private var theme
    let question: Question
    @Binding var answer: QuestionAnswer

    var body: some View {
        let order = currentOrder
        VStack(alignment: .leading, spacing: BrandMetric.space2) {
            Text("Put these in the right order.").font(BrandFont.caption).foregroundStyle(theme.muted)
            ForEach(Array(order.enumerated()), id: \.element) { index, id in
                HStack(spacing: BrandMetric.space2) {
                    Text("\(index + 1).").font(BrandFont.bodyMedium).foregroundStyle(theme.muted).monospacedDigit()
                    if let image = question.options.first(where: { $0.id == id })?.image {
                        QuizPicture(picture: image, decorative: true).frame(width: 56, height: 56)
                    }
                    Text(text(id)).font(BrandFont.body).foregroundStyle(theme.ink)
                    Spacer()
                    Button { move(index, by: -1) } label: { Image(systemName: "chevron.up") }
                        .disabled(index == 0)
                        .accessibilityLabel("Move up")
                    Button { move(index, by: 1) } label: { Image(systemName: "chevron.down") }
                        .disabled(index == order.count - 1)
                        .accessibilityLabel("Move down")
                }
                .buttonStyle(.bordered)
                .padding(BrandMetric.space2)
                .background(theme.cream, in: RoundedRectangle(cornerRadius: BrandMetric.radiusSm))
                .accessibilityElement(children: .contain)
                .accessibilityLabel("\(index + 1). \(text(id))")
            }
        }
        .onAppear {
            // Count the starting order as an answer too: a learner who thinks it's
            // already right can submit it as it stands.
            if answer.order == nil { answer.order = question.options.map(\.id) }
        }
    }

    private var currentOrder: [String] { answer.order ?? question.options.map(\.id) }

    private func text(_ id: String) -> String {
        question.options.first { $0.id == id }?.name ?? id
    }

    private func move(_ index: Int, by step: Int) {
        var order = currentOrder
        let target = index + step
        guard order.indices.contains(target) else { return }
        order.swapAt(index, target)
        answer.order = order
    }
}

/// Photo drag-and-drop for a matching question (the web's picture-match component):
/// each left-hand item is a photo with a slot under it; drag a word tile onto the
/// photo, or tap the word, then tap the photo. Tapping works with VoiceOver, Switch
/// Control and gloves, so dragging is never the only way. Sent as `"left:right"` pairs
/// like any matching answer, and graded by the server.
struct PictureMatchInput: View {
    @Environment(\.forgeTheme) private var theme
    let question: Question
    @Binding var answer: QuestionAnswer
    @State private var picked: String?
    /// Matches made so far. Only a full set goes into the answer (`isComplete` counts
    /// any pairs as an answer), so a half-done board lives here.
    @State private var partial: [String: String]?

    private var left: [String] { question.matching?.left ?? [] }
    private var right: [String] { question.matching?.right ?? [] }
    private var images: [String: Question.Picture] { question.matching?.images ?? [:] }

    /// The current matches: the half-done board, else read back from the answer.
    private var chosen: [String: String] {
        if let partial { return partial }
        var out: [String: String] = [:]
        for pair in answer.selectedOptionIds ?? [] {
            let parts = pair.split(separator: ":", maxSplits: 1).map(String.init)
            if parts.count == 2, !parts[1].isEmpty { out[parts[0]] = parts[1] }
        }
        return out
    }

    var body: some View {
        VStack(alignment: .leading, spacing: BrandMetric.space3) {
            Text("Drag each word onto its picture. Or tap a word, then tap the picture.")
                .font(BrandFont.caption)
                .foregroundStyle(theme.muted)
            FlowTiles(items: right, picked: $picked, images: images)
            LazyVGrid(columns: [GridItem(.adaptive(minimum: 150), spacing: BrandMetric.space2)], spacing: BrandMetric.space2) {
                ForEach(Array(left.enumerated()), id: \.element) { index, item in
                    photo(item, number: index + 1)
                }
            }
        }
    }

    private func photo(_ item: String, number: Int) -> some View {
        let match = chosen[item]
        return Button { place(on: item) } label: {
            VStack(spacing: BrandMetric.space1) {
                if let image = images[item] {
                    QuizPicture(picture: image, contentMode: .fill, decorative: true)
                        .aspectRatio(4 / 3, contentMode: .fit)
                } else {
                    Text(item).font(BrandFont.bodyMedium).foregroundStyle(theme.ink)
                        .frame(maxWidth: .infinity, minHeight: 80)
                }
                Text(match ?? "Drop a word here")
                    .font(match == nil ? BrandFont.caption : BrandFont.bodyMedium)
                    .foregroundStyle(match == nil ? theme.muted : theme.ink)
                    .frame(maxWidth: .infinity, minHeight: 48)
                    .background(
                        RoundedRectangle(cornerRadius: BrandMetric.radiusSm)
                            .strokeBorder(match == nil ? theme.line : theme.ember,
                                          style: StrokeStyle(lineWidth: 2, dash: match == nil ? [6] : []))
                    )
            }
            .padding(BrandMetric.space2)
            .background(theme.cream, in: RoundedRectangle(cornerRadius: BrandMetric.radiusSm))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .dropDestination(for: String.self) { dropped, _ in
            guard let word = dropped.first, right.contains(word) else { return false }
            set(item, word)
            return true
        }
        .accessibilityLabel(Text("Picture \(number): \(images[item]?.alt ?? item). "
            + (match.map { "Matched with \($0)." } ?? (picked.map { "Place \($0) here." } ?? "Empty."))))
        .accessibilityAction(named: "Remove word") { if match != nil { set(item, nil) } }
    }

    private func place(on item: String) {
        guard let word = picked else { return }
        set(item, word)
        picked = nil
    }

    private func set(_ item: String, _ word: String?) {
        var next = chosen
        next[item] = word
        partial = next
        // Only a full set is an answer (isComplete then holds), as with the menus.
        answer.selectedOptionIds = left.allSatisfy { next[$0] != nil }
            ? left.map { "\($0):\(next[$0]!)" }
            : nil
    }
}

/// The word tiles to drag (or tap) onto the pictures.
private struct FlowTiles: View {
    @Environment(\.forgeTheme) private var theme
    let items: [String]
    @Binding var picked: String?
    let images: [String: Question.Picture]

    var body: some View {
        LazyVGrid(columns: [GridItem(.adaptive(minimum: 120), spacing: BrandMetric.space2)], spacing: BrandMetric.space2) {
            ForEach(items, id: \.self) { item in
                let on = picked == item
                Button { picked = on ? nil : item } label: {
                    HStack(spacing: BrandMetric.space1) {
                        if let image = images[item] {
                            QuizPicture(picture: image, decorative: true).frame(width: 40, height: 40)
                        }
                        Text(item).font(BrandFont.bodyMedium).foregroundStyle(theme.ink)
                    }
                    .padding(.horizontal, BrandMetric.space3)
                    .frame(maxWidth: .infinity, minHeight: 48)
                    .background(on ? theme.emberSoft : theme.surface, in: RoundedRectangle(cornerRadius: BrandMetric.radiusSm))
                    .overlay(RoundedRectangle(cornerRadius: BrandMetric.radiusSm).stroke(on ? theme.ember : theme.line, lineWidth: 2))
                }
                .buttonStyle(.plain)
                .draggable(item)
                .accessibilityAddTraits(on ? .isSelected : [])
            }
        }
    }
}
