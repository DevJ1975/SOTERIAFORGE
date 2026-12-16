import SwiftUI
import AVKit
import ForgeAPI
import ForgeBrand
import ForgeLearn

/// A slide deck (lesson format 1), the way most Forge courses are written: the iPad
/// version of the web deck player (libs/player/src/lib/slide-deck-player.component.ts).
///
/// One slide at a time with Back and Next (and the arrow keys on a keyboard). Each
/// slide plays its recorded narration when it appears, shows its uploaded clip in place
/// of its first video or picture, and holds Next until its on-slide questions are
/// answered right, exactly like the web. The last slide's button finishes the lesson.
struct SlideDeckView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme

    let lessonId: String
    let deck: SlideDeck
    let published: PublishedLesson
    /// The lesson's quiz questions, so a "check" block can say which one it means.
    let questions: [Question]
    let offline: Bool
    let onFinished: () -> Void

    @State private var index = 0
    /// Slide questions answered so far, by block id (loaded from the server, then live).
    @State private var answers: [String: SlideAnswer] = [:]
    @State private var narrator = Narrator()
    /// The learner turned narration off; remembered across lessons.
    @AppStorage("forgeNarrationMuted") private var muted = false

    private var slides: [Slide] { deck.visibleSlides }
    private var slide: Slide? { slides.indices.contains(index) ? slides[index] : nil }

    /// Next waits while a slide question on this slide isn't solved yet.
    private var waiting: Bool {
        slide?.blocks.contains { block in
            if case .question(let id, _, _, _, _) = block { return answers[id]?.solved != true }
            return false
        } ?? false
    }

    private var xpEarned: Int { answers.values.reduce(0) { $0 + $1.xpAwarded } }

    var body: some View {
        VStack(alignment: .leading, spacing: BrandMetric.space3) {
            if let slide {
                SlideCard(
                    lessonId: lessonId,
                    slide: slide,
                    clipRef: published.clips?[slide.id],
                    questions: questions,
                    offline: offline,
                    answers: $answers
                )
                .id(slide.id)
                .transition(.opacity)
                narrationBar(slide)
                navigation
            } else {
                Text("This lesson has no slides yet.").font(BrandFont.body).foregroundStyle(theme.ink2)
            }
        }
        .animation(.easeInOut(duration: 0.2), value: index)
        .task {
            // Not enrolled yet (403) or nothing answered: start fresh, as on the web.
            if let saved = try? await app.learn.slideAnswers(lessonId) {
                answers = Dictionary(saved.map { ($0.blockId, $0) }, uniquingKeysWith: { _, last in last })
            }
        }
        .task(id: index) { await playNarration() }
        .onChange(of: muted) { _, isMuted in
            if isMuted { narrator.stop() } else { Task { await playNarration() } }
        }
        .onDisappear { narrator.stop() }
    }

    // MARK: - Narration

    @ViewBuilder private func narrationBar(_ slide: Slide) -> some View {
        let recorded = published.narration?[slide.id] != nil
        let script = slide.narration?.script ?? ""
        if recorded || !script.isEmpty {
            VStack(alignment: .leading, spacing: BrandMetric.space2) {
                if recorded {
                    HStack(spacing: BrandMetric.space3) {
                        Button {
                            if narrator.playing { narrator.pause() } else { Task { await playNarration(force: true) } }
                        } label: {
                            Label(narrator.playing ? "Pause narration" : "Play narration",
                                  systemImage: narrator.playing ? "pause.circle.fill" : "play.circle.fill")
                        }
                        .buttonStyle(.forgeSecondary)
                        Toggle("Auto-play", isOn: Binding(get: { !muted }, set: { muted = !$0 }))
                            .toggleStyle(.switch)
                            .tint(theme.ember)
                            .fixedSize()
                    }
                }
                // The script doubles as captions: for a noisy shop floor, for no
                // headphones, and for learners who can't hear the narration.
                if !script.isEmpty {
                    DisclosureGroup("Read along") {
                        Text(script).font(BrandFont.body).foregroundStyle(theme.ink2)
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .padding(.top, BrandMetric.space1)
                    }
                    .tint(theme.ink)
                }
            }
            .font(BrandFont.small)
        }
    }

    /// Start this slide's recorded narration (unless muted, or `force` from the button).
    private func playNarration(force: Bool = false) async {
        narrator.stop()
        guard force || !muted, let slide, let ref = published.narration?[slide.id] else { return }
        // A missing file is skipped quietly: the slide still works without its voice.
        guard let url = try? await app.assets.url(for: ref) else { return }
        guard !Task.isCancelled, self.slide?.id == slide.id else { return }
        narrator.play(url)
    }

    // MARK: - Back / Next

    private var navigation: some View {
        VStack(alignment: .leading, spacing: BrandMetric.space2) {
            HStack(spacing: BrandMetric.space3) {
                Button {
                    index = max(0, index - 1)
                } label: {
                    Label("Back", systemImage: "chevron.left")
                }
                .buttonStyle(.forgeSecondary)
                .disabled(index == 0)
                .keyboardShortcut(.leftArrow, modifiers: [])

                Spacer(minLength: 0)
                VStack(spacing: 2) {
                    Text("Slide \(index + 1) of \(slides.count)")
                        .font(BrandFont.caption)
                        .foregroundStyle(theme.muted)
                        .monospacedDigit()
                    if xpEarned > 0 {
                        Label("\(xpEarned) XP", systemImage: "star.fill")
                            .font(BrandFont.caption)
                            .foregroundStyle(theme.ember)
                    }
                }
                .accessibilityElement(children: .combine)
                Spacer(minLength: 0)

                if index < slides.count - 1 {
                    Button {
                        index += 1
                    } label: {
                        Label("Next", systemImage: "chevron.right").labelStyle(TrailingIconLabelStyle())
                    }
                    .buttonStyle(.forgePrimary)
                    .disabled(waiting)
                    .keyboardShortcut(.rightArrow, modifiers: [])
                } else {
                    Button("I've finished the slides") {
                        narrator.stop()
                        onFinished()
                    }
                    .buttonStyle(.forgePrimary)
                    .disabled(waiting)
                }
            }
            ProgressBar(value: slides.isEmpty ? 0 : Double(index + 1) / Double(slides.count))
            if waiting {
                Text("Answer the question to carry on.").font(BrandFont.small).foregroundStyle(theme.ink2)
            }
        }
    }
}

/// "Next ›" with the arrow after the word.
struct TrailingIconLabelStyle: LabelStyle {
    func makeBody(configuration: Configuration) -> some View {
        HStack(spacing: 4) {
            configuration.title
            configuration.icon
        }
    }
}

/// Plays one slide's recorded narration. One player for the whole deck, so moving to
/// the next slide always stops the last voice before the new one starts.
@MainActor
@Observable
final class Narrator {
    private(set) var playing = false
    private var player: AVPlayer?
    private var ended: NSObjectProtocol?

    func play(_ url: URL) {
        stop()
        // .playback so narration is heard with the ring switch on silent, as a lesson
        // video would be. Mixing is off: two voices at once helps nobody.
        try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .spokenAudio)
        let item = AVPlayerItem(url: url)
        let next = AVPlayer(playerItem: item)
        ended = NotificationCenter.default.addObserver(forName: .AVPlayerItemDidPlayToEndTime, object: item, queue: .main) { [weak self] _ in
            MainActor.assumeIsolated { self?.playing = false }
        }
        player = next
        next.play()
        playing = true
    }

    func pause() {
        player?.pause()
        playing = false
    }

    func stop() {
        player?.pause()
        player = nil
        if let ended { NotificationCenter.default.removeObserver(ended) }
        ended = nil
        playing = false
    }
}

/// One slide: its background, title and blocks.
struct SlideCard: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme

    let lessonId: String
    let slide: Slide
    let clipRef: String?
    let questions: [Question]
    let offline: Bool
    @Binding var answers: [String: SlideAnswer]

    @State private var background: URL?
    @State private var acknowledged: Set<String> = []

    /// Text colour for the slide's own background; the theme's ink on a plain card.
    private var ink: Color {
        switch slide.prefersLightText {
        case true?: .white
        case false?: Color(hex: "#111827") ?? theme.ink
        case nil: theme.ink
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: BrandMetric.space3) {
            if !slide.title.isEmpty {
                Text(slide.title)
                    .font(BrandFont.pageTitle)
                    .foregroundStyle(ink)
                    .accessibilityAddTraits(.isHeader)
            }
            ForEach(slide.blocks) { block in
                if block.id == slide.clipBlockId, let clipRef {
                    SlideClip(ref: clipRef)
                } else {
                    blockView(block)
                }
            }
            if slide.clipBlockId == nil, let clipRef {
                SlideClip(ref: clipRef)
            }
        }
        .padding(BrandMetric.space5)
        .frame(maxWidth: .infinity, minHeight: 320, alignment: .topLeading)
        .background { backgroundView }
        .clipShape(RoundedRectangle(cornerRadius: BrandMetric.radiusLg))
        .overlay(RoundedRectangle(cornerRadius: BrandMetric.radiusLg).stroke(theme.line))
        .task {
            if case .picture(let ref, _)? = slide.background {
                background = try? await app.assets.url(for: ref)
            }
        }
    }

    @ViewBuilder private var backgroundView: some View {
        switch slide.background {
        case .color(let hex)?:
            (Color(hex: hex) ?? theme.surface)
        case .picture(_, let dim)?:
            ZStack {
                theme.charcoal
                if let background {
                    AsyncImage(url: background) { image in
                        image.resizable().scaledToFill()
                    } placeholder: {
                        Color.clear
                    }
                }
                // The same 55% shade the web lays over a dimmed picture, so white text
                // stays readable on a busy photo.
                if dim { Color.black.opacity(0.55) }
            }
        case nil:
            theme.surface
        }
    }

    @ViewBuilder private func blockView(_ block: SlideBlock) -> some View {
        switch block {
        case .text(_, let text):
            Text(text).font(BrandFont.body).foregroundStyle(ink).fixedSize(horizontal: false, vertical: true)
        case .bullets(_, let items):
            VStack(alignment: .leading, spacing: BrandMetric.space2) {
                ForEach(Array(items.enumerated()), id: \.offset) { _, item in
                    HStack(alignment: .firstTextBaseline, spacing: BrandMetric.space2) {
                        Circle().fill(theme.ember).frame(width: 7, height: 7).accessibilityHidden(true)
                        Text(item).font(BrandFont.body).foregroundStyle(ink).fixedSize(horizontal: false, vertical: true)
                    }
                }
            }
        case .picture(_, let ref, let alt):
            SlidePicture(ref: ref, alt: alt)
        case .video(_, let url, _):
            // Vimeo and YouTube play in their own player. "Must finish" can't be
            // checked inside another company's player, so like the web it doesn't hold
            // Next; the lesson's quiz is what proves the learner watched.
            if let embed = VideoLink.embedURL(url) {
                WebEmbed(url: embed, referrer: app.webOrigin)
                    .aspectRatio(16 / 9, contentMode: .fit)
                    .clipShape(RoundedRectangle(cornerRadius: BrandMetric.radiusMd))
                    .overlay { if offline { OfflineMediaNote() } }
            } else if let link = URL(string: url) {
                Link(destination: link) { Label("Open the video", systemImage: "play.rectangle") }
                    .buttonStyle(.forgeSecondary)
            }
        case .callout(_, let tone, let text):
            Callout(tone: tone, text: text)
        case .check(_, let questionId):
            Label(
                "\(questions.first { $0.id == questionId }?.prompt ?? "Question") (answer it below)",
                systemImage: "questionmark.circle"
            )
            .font(BrandFont.bodyMedium)
            .foregroundStyle(ink)
        case .game:
            // Same as the web: the game lives in its own lesson; the slide only points
            // at it.
            Label("Game: play it in this course's game lesson", systemImage: "gamecontroller")
                .font(BrandFont.bodyMedium)
                .foregroundStyle(ink)
        case .acknowledge(let id, let text):
            Toggle(isOn: Binding(
                get: { acknowledged.contains(id) },
                set: { if $0 { acknowledged.insert(id) } else { acknowledged.remove(id) } }
            )) {
                Text(text).font(BrandFont.bodyMedium).foregroundStyle(ink)
            }
            .toggleStyle(CheckboxToggleStyle(tint: theme.ember))
        case .question(let id, let prompt, let choices, let multiple, let xp):
            SlideQuestionCard(
                lessonId: lessonId,
                blockId: id,
                prompt: prompt,
                choices: choices,
                multiple: multiple,
                xp: xp,
                offline: offline,
                state: Binding(get: { answers[id] }, set: { answers[id] = $0 })
            )
        case .unknown:
            // A block from a newer Forge: skip it rather than refuse the whole lesson.
            EmptyView()
        }
    }
}

/// A picture block, from the saved copy or a signed link.
struct SlidePicture: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    let ref: String
    let alt: String
    @State private var url: URL?
    @State private var failed = false

    var body: some View {
        Group {
            if let url {
                AsyncImage(url: url) { phase in
                    if let image = phase.image {
                        image.resizable().scaledToFit()
                    } else if phase.error != nil {
                        placeholder
                    } else {
                        ProgressView().frame(maxWidth: .infinity, minHeight: 160)
                    }
                }
            } else if failed {
                placeholder
            } else {
                ProgressView().frame(maxWidth: .infinity, minHeight: 160)
            }
        }
        .frame(maxWidth: .infinity)
        .clipShape(RoundedRectangle(cornerRadius: BrandMetric.radiusMd))
        .accessibilityElement()
        .accessibilityLabel(alt.isEmpty ? "Picture" : alt)
        .accessibilityAddTraits(.isImage)
        .task {
            url = try? await app.assets.url(for: ref)
            failed = url == nil
        }
    }

    private var placeholder: some View {
        Label(alt.isEmpty ? "Picture not available offline" : alt, systemImage: "photo")
            .font(BrandFont.small)
            .foregroundStyle(theme.muted)
            .frame(maxWidth: .infinity, minHeight: 120)
            .background(theme.cream)
    }
}

/// The video clip uploaded for a slide: plays muted on a loop, like the web, with the
/// controls there to turn the sound up.
struct SlideClip: View {
    @Environment(AppModel.self) private var app
    let ref: String
    @State private var player: AVQueuePlayer?
    @State private var looper: AVPlayerLooper?

    var body: some View {
        Group {
            if let player {
                VideoPlayer(player: player)
                    .aspectRatio(16 / 9, contentMode: .fit)
                    .clipShape(RoundedRectangle(cornerRadius: BrandMetric.radiusMd))
                    .onAppear { player.play() }
                    .onDisappear { player.pause() }
            } else {
                Color.black.opacity(0.1)
                    .aspectRatio(16 / 9, contentMode: .fit)
                    .clipShape(RoundedRectangle(cornerRadius: BrandMetric.radiusMd))
            }
        }
        .task {
            guard let url = try? await app.assets.url(for: ref) else { return }
            let queue = AVQueuePlayer()
            queue.isMuted = true
            looper = AVPlayerLooper(player: queue, templateItem: AVPlayerItem(url: url))
            player = queue
            queue.play()
        }
    }
}

/// Over an embedded video when there's no connection: Vimeo and YouTube can't be saved.
struct OfflineMediaNote: View {
    var body: some View {
        Label("Needs a connection", systemImage: "wifi.slash")
            .font(BrandFont.small)
            .padding(BrandMetric.space2)
            .background(.ultraThinMaterial, in: Capsule())
    }
}

/// A callout: hazard, tip or rule (forge-deck `Tone`).
struct Callout: View {
    @Environment(\.forgeTheme) private var theme
    let tone: String
    let text: String

    var body: some View {
        let (icon, color, name): (String, Color, String) = switch tone {
        case "hazard": ("exclamationmark.triangle.fill", theme.danger, "Hazard")
        case "rule": ("checkmark.shield.fill", theme.charcoal, "Rule")
        default: ("lightbulb.fill", theme.warning, "Tip")
        }
        HStack(alignment: .firstTextBaseline, spacing: BrandMetric.space2) {
            Image(systemName: icon).foregroundStyle(color).accessibilityLabel(name)
            Text(text).font(BrandFont.bodyMedium).foregroundStyle(theme.ink).fixedSize(horizontal: false, vertical: true)
        }
        .padding(BrandMetric.space3)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(theme.surface, in: RoundedRectangle(cornerRadius: BrandMetric.radiusMd))
        .overlay(alignment: .leading) {
            UnevenRoundedRectangle(topLeadingRadius: BrandMetric.radiusMd, bottomLeadingRadius: BrandMetric.radiusMd)
                .fill(color)
                .frame(width: 5)
        }
    }
}

/// A square check box instead of the iOS switch, for "I understand" statements.
struct CheckboxToggleStyle: ToggleStyle {
    var tint: Color

    func makeBody(configuration: Configuration) -> some View {
        Button {
            configuration.isOn.toggle()
        } label: {
            HStack(alignment: .firstTextBaseline, spacing: BrandMetric.space2) {
                Image(systemName: configuration.isOn ? "checkmark.square.fill" : "square")
                    .foregroundStyle(tint)
                    .font(.title3)
                configuration.label
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityValue(configuration.isOn ? "Checked" : "Not checked")
    }
}

/// A question written on a slide. The server grades it and keeps the key until it's
/// solved; then it sends the right answers and the author's explanation.
struct SlideQuestionCard: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme

    let lessonId: String
    let blockId: String
    let prompt: String
    let choices: [SlideChoice]
    let multiple: Bool
    let xp: Int
    let offline: Bool
    @Binding var state: SlideAnswer?

    @State private var picked: Set<String> = []
    @State private var busy = false
    @State private var error: String?

    private var solved: Bool { state?.solved == true }

    var body: some View {
        VStack(alignment: .leading, spacing: BrandMetric.space2) {
            HStack(alignment: .firstTextBaseline) {
                Text(prompt).font(BrandFont.bodyMedium).foregroundStyle(theme.ink)
                    .fixedSize(horizontal: false, vertical: true)
                Spacer(minLength: BrandMetric.space2)
                if xp > 0 {
                    Text("\(xp) XP").font(BrandFont.caption).foregroundStyle(theme.ember)
                }
            }
            if multiple {
                Text("Choose all that apply.").font(BrandFont.caption).foregroundStyle(theme.muted)
            }
            ForEach(choices) { choice in
                choiceRow(choice)
            }
            if let state, let correct = state.correct, !solved {
                Label(correct ? "Correct." : "Not quite. Try again.", systemImage: correct ? "checkmark.circle.fill" : "xmark.circle.fill")
                    .font(BrandFont.small)
                    .foregroundStyle(correct ? theme.success : theme.danger)
            }
            if solved {
                Label(state?.firstCorrect == true ? "Correct on your first try." : "Solved.", systemImage: "checkmark.circle.fill")
                    .font(BrandFont.small)
                    .foregroundStyle(theme.success)
                if let explain = state?.explain, !explain.isEmpty {
                    Text(explain).font(BrandFont.small).foregroundStyle(theme.ink2)
                }
            } else {
                Button(busy ? "Checking…" : "Check answer") { Task { await check() } }
                    .buttonStyle(.forgePrimary)
                    .disabled(picked.isEmpty || busy || offline)
                if offline {
                    Text("Answers are checked by Forge, so this needs a connection.")
                        .font(BrandFont.caption)
                        .foregroundStyle(theme.muted)
                }
            }
            if let error {
                Text(error).font(BrandFont.small).foregroundStyle(theme.danger)
            }
        }
        .padding(BrandMetric.space3)
        .background(theme.surface, in: RoundedRectangle(cornerRadius: BrandMetric.radiusMd))
        .onAppear {
            if solved { picked = Set(state?.correctChoiceIds ?? []) }
        }
    }

    private func choiceRow(_ choice: SlideChoice) -> some View {
        let on = picked.contains(choice.id)
        let right = solved && (state?.correctChoiceIds.contains(choice.id) ?? false)
        return Button {
            if multiple {
                if on { picked.remove(choice.id) } else { picked.insert(choice.id) }
            } else {
                picked = [choice.id]
            }
            // A new pick clears the last verdict, so "Not quite" doesn't linger.
            if state?.solved == false { state?.correct = nil }
        } label: {
            HStack(alignment: .firstTextBaseline, spacing: BrandMetric.space2) {
                Image(systemName: right ? "checkmark.circle.fill" : (multiple ? (on ? "checkmark.square.fill" : "square") : (on ? "largecircle.fill.circle" : "circle")))
                    .foregroundStyle(right ? theme.success : (on ? theme.ember : theme.muted))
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
        .disabled(solved)
        .accessibilityAddTraits(on ? .isSelected : [])
    }

    private func check() async {
        busy = true
        defer { busy = false }
        error = nil
        do {
            let ids = choices.map(\.id).filter(picked.contains)
            state = try await app.learn.answerSlide(lessonId, blockId: blockId, choiceIds: ids)
        } catch {
            self.error = isOffline(error)
                ? "No connection. Try again when you're back online."
                : (error as? APIError)?.message ?? "Couldn't check your answer. Please try again."
        }
    }
}
