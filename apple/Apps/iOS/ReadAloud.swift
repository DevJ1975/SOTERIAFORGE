import AVFoundation
import Combine
import SwiftUI
import ForgeBrand
import ForgeLearn

/// Reads quiz questions and game instructions out loud, for the many Forge learners
/// who read little or not at all. The web does the same (ReadAloudService in
/// libs/sfx/src/lib/read-aloud.service.ts).
///
/// A recorded Coach Ray clip always wins: it's the voice learners know from the
/// lessons, it says the safety words right, and a saved course plays it offline. With
/// no clip (most tenant-built quizzes) the device's own voice reads the text, which
/// also works with no signal. One thing plays at a time; a second tap stops it.
@MainActor
@Observable
final class ReadAloud: NSObject, AVSpeechSynthesizerDelegate {
    static let shared = ReadAloud()

    /// What is being read now (a question id, "game"), or nil.
    private(set) var playing: String?
    private let synth = AVSpeechSynthesizer()
    private var player: AVPlayer?
    private var endObserver: NSObjectProtocol?
    /// The utterance being spoken, so a late "cancelled" from the last one can't clear
    /// the state of the next.
    private var speaking: ObjectIdentifier?

    override init() {
        super.init()
        synth.delegate = self
    }

    func toggle(key: String, text: String, clip: URL?, language: String? = nil) {
        if playing == key {
            stop()
            return
        }
        stop()
        playing = key
        // Speak through the speaker even with the ring switch on silent: the learner
        // tapped Listen, so they asked to hear it.
        try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .spokenAudio)
        if let clip {
            let player = AVPlayer(url: clip)
            self.player = player
            endObserver = NotificationCenter.default.addObserver(
                forName: .AVPlayerItemDidPlayToEndTime, object: player.currentItem, queue: .main
            ) { [weak self] _ in
                MainActor.assumeIsolated { if self?.playing == key { self?.stop() } }
            }
            // A clip that can't load (offline and not saved, expired link) falls back to
            // the device's voice rather than silence.
            Task { [weak self] in
                guard let item = self?.player?.currentItem else { return }
                for await status in item.publisher(for: \.status).values {
                    if status == .readyToPlay { return }
                    if status == .failed {
                        guard let self, self.playing == key, self.player?.currentItem === item else { return }
                        self.player = nil
                        self.speak(text, language: language)
                        return
                    }
                }
            }
            player.play()
        } else {
            speak(text, language: language)
        }
    }

    func stop() {
        player?.pause()
        player = nil
        if let endObserver { NotificationCenter.default.removeObserver(endObserver) }
        endObserver = nil
        speaking = nil
        if synth.isSpeaking { synth.stopSpeaking(at: .immediate) }
        playing = nil
    }

    private func speak(_ text: String, language: String?) {
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { playing = nil; return }
        let utterance = AVSpeechUtterance(string: trimmed)
        utterance.voice = AVSpeechSynthesisVoice(language: Self.speechLanguage(language))
        // A touch slower than normal: easier to follow when reading along, or listening
        // in a second language.
        utterance.rate = AVSpeechUtteranceDefaultSpeechRate * 0.9
        speaking = ObjectIdentifier(utterance)
        synth.speak(utterance)
    }

    /// Spanish is Mexican Spanish (Forge's Spanish courses, Coach Ray es-MX); English US.
    /// With no language given, the device's own language.
    static func speechLanguage(_ language: String?) -> String {
        let tag = language ?? Locale.preferredLanguages.first ?? "en-US"
        if tag.lowercased().hasPrefix("es") { return tag.count > 2 ? tag : "es-MX" }
        if tag.lowercased() == "en" { return "en-US" }
        return tag
    }

    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
        finished(ObjectIdentifier(utterance))
    }

    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didCancel utterance: AVSpeechUtterance) {
        finished(ObjectIdentifier(utterance))
    }

    private nonisolated func finished(_ id: ObjectIdentifier) {
        Task { @MainActor in
            guard self.speaking == id else { return }
            self.speaking = nil
            self.playing = nil
        }
    }
}

/// The Listen button: a big speaker button (gloved thumbs) that says what it does with
/// a picture, and the word in the learner's language.
struct ListenButton: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    let key: String
    let text: String
    /// An `asset:` ref or https link to a recorded clip, if the content has one.
    var clip: String?
    /// What is read, for VoiceOver ("the question and answers").
    var what = "the question and answers"

    private var reader: ReadAloud { .shared }
    private var on: Bool { reader.playing == key }
    private var spanish: Bool { (Locale.preferredLanguages.first ?? "").lowercased().hasPrefix("es") }

    var body: some View {
        Button {
            Task {
                let url = await QuizPicture.resolve(clip, app: app)
                reader.toggle(key: key, text: text, clip: url)
            }
        } label: {
            Label(
                spanish ? (on ? "Detener" : "Escuchar") : (on ? "Stop" : "Listen"),
                systemImage: on ? "stop.circle.fill" : "speaker.wave.2.fill"
            )
            .font(BrandFont.bodyMedium)
            .padding(.horizontal, BrandMetric.space3)
            .frame(minHeight: 48)
        }
        .buttonStyle(.bordered)
        .tint(theme.ember)
        .accessibilityLabel(Text(on ? "Stop reading" : "Listen to \(what)"))
        .onDisappear { if on { reader.stop() } }
    }
}

/// A quiz picture from an `asset:` ref (saved file or signed link) or an https link.
/// While it loads, a soft placeholder keeps the layout still; if it never loads, the
/// description is shown so the question still makes sense.
struct QuizPicture: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    let picture: Question.Picture
    var contentMode: ContentMode = .fit
    /// Decorative when the words beside it already name it (VoiceOver skips it).
    var decorative = false

    @State private var url: URL?
    @State private var failed = false

    var body: some View {
        Group {
            if let url {
                AsyncImage(url: url) { phase in
                    switch phase {
                    case .success(let image):
                        image.resizable().aspectRatio(contentMode: contentMode)
                    case .failure:
                        fallback
                    default:
                        theme.cream
                    }
                }
            } else if failed {
                fallback
            } else {
                theme.cream
            }
        }
        .clipShape(RoundedRectangle(cornerRadius: BrandMetric.radiusSm))
        .accessibilityElement()
        .accessibilityLabel(decorative ? Text("") : Text(picture.alt))
        .accessibilityHidden(decorative)
        .task(id: picture.src) {
            url = await Self.resolve(picture.src, app: app)
            failed = url == nil
        }
    }

    private var fallback: some View {
        Text(picture.alt)
            .font(BrandFont.caption)
            .foregroundStyle(theme.ink2)
            .padding(BrandMetric.space2)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .background(theme.cream)
    }

    /// The playable URL for an `asset:` ref or https link; nil for anything else.
    static func resolve(_ ref: String?, app: AppModel) async -> URL? {
        guard let ref, !ref.isEmpty else { return nil }
        if ref.hasPrefix("https://") { return URL(string: ref) }
        return try? await app.assets.url(for: ref)
    }
}
