import SwiftUI
import AVFoundation
import os
#if os(macOS)
import AVKit
#endif

/// The Trainovations intro (the explainer video's 7 s logo animation) over the first
/// window at launch, after the static launch screen (a plain charcoal color, so the
/// animation starts from the same blank backdrop).
///
/// - Once per app launch, first window only (a second iPad window doesn't replay it).
/// - Tap, the Skip button, or Esc (Mac) ends it; the 7 s video ends it on its own.
/// - Sound: on iOS the audio session is ambient, so the silent switch mutes it and
///   other audio keeps playing. On the Mac it plays at system volume.
/// - Reduce Motion: the finished logo as a still for 1.5 s, no fade.
/// - Launch argument `-ForgeSkipIntro` turns it off (UI tests, screenshots).
/// Whether the intro is on screen, so things that open at launch (the first-login tour)
/// can wait for it instead of popping up on top of the logo.
@MainActor @Observable
final class IntroStatus {
    static let shared = IntroStatus()
    /// Starts true: the intro always plays over the first window of a launch (unless a
    /// test turned it off), and the shell can appear before the overlay does.
    private(set) var playing = !ProcessInfo.processInfo.arguments.contains("-ForgeSkipIntro")
    fileprivate func set(_ value: Bool) { playing = value }
}

struct IntroSplashModifier: ViewModifier {
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var showing: Bool

    init() {
        _showing = State(initialValue: IntroGate.claim())
    }

    func body(content: Content) -> some View {
        content.overlay {
            if showing {
                IntroSplash {
                    IntroStatus.shared.set(false)
                    if reduceMotion {
                        showing = false
                    } else {
                        withAnimation(.easeOut(duration: 0.45)) { showing = false }
                    }
                }
                .transition(.opacity)
            }
        }
    }
}

extension View {
    /// Plays the Trainovations intro over this view once per app launch.
    func introSplash() -> some View {
        modifier(IntroSplashModifier())
    }
}

/// Hands the intro to the first window that asks, once per launch.
enum IntroGate {
    private static let played = OSAllocatedUnfairLock(initialState: false)

    static func claim() -> Bool {
        if ProcessInfo.processInfo.arguments.contains("-ForgeSkipIntro") { return false }
        return played.withLock { done in
            if done { return false }
            done = true
            return true
        }
    }
}

struct IntroSplash: View {
    let onFinish: () -> Void

    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var player: AVPlayer?
    @State private var still = false
    @State private var finished = false

    var body: some View {
        ZStack {
            // The video's edge color, so letterboxed screens read as one frame.
            Color(red: 0x11 / 255, green: 0x13 / 255, blue: 0x17 / 255)
                .ignoresSafeArea()

            if let player, !still {
                IntroPlayerView(player: player)
                    .aspectRatio(16 / 9, contentMode: .fit)
                    // Blend the video's top and bottom into the backdrop on any screen
                    // shape (the logo sits in the middle third, so the fade never touches it).
                    .mask(LinearGradient(
                        stops: [
                            .init(color: .clear, location: 0),
                            .init(color: .black, location: 0.22),
                            .init(color: .black, location: 0.78),
                            .init(color: .clear, location: 1),
                        ],
                        startPoint: .top,
                        endPoint: .bottom
                    ))
                    .accessibilityHidden(true)
            } else if still || reduceMotion {
                VStack(spacing: 18) {
                    Image("TrainovationsLogo")
                        .resizable()
                        .scaledToFit()
                        .frame(maxWidth: 560)
                    Text("PRESENTS")
                        .font(.system(size: 13, weight: .semibold))
                        .tracking(4)
                        .foregroundStyle(Color.white.opacity(0.7))
                }
                .padding(.horizontal, 40)
                .accessibilityHidden(true)
            }

            VStack {
                Spacer()
                HStack {
                    Spacer()
                    Button("Skip intro", action: finish)
                        .buttonStyle(IntroSkipStyle())
                        .keyboardShortcut(.cancelAction)
                }
            }
            .padding(20)
        }
        .contentShape(Rectangle())
        .onTapGesture(perform: finish)
        .accessibilityElement(children: .contain)
        .accessibilityLabel("Trainovations presents Soteria Forge")
        .task { await run() }
        .onDisappear { player?.pause() }
    }

    private func run() async {
        guard !reduceMotion,
              let url = Bundle.main.url(forResource: "trainovations-intro", withExtension: "mp4")
        else {
            await showStill()
            return
        }
        #if os(iOS)
        // Ambient: honors the silent switch and doesn't stop the learner's music.
        try? AVAudioSession.sharedInstance().setCategory(.ambient, options: [.mixWithOthers])
        #endif
        let player = AVPlayer(url: url)
        player.preventsDisplaySleepDuringVideoPlayback = false
        self.player = player
        player.play()

        // Up to 10 s: ends when the video does, or falls back to the still if it can't play.
        for _ in 0..<40 {
            try? await Task.sleep(for: .milliseconds(250))
            if finished { return }
            guard let item = player.currentItem else { break }
            if item.status == .failed {
                await showStill()
                return
            }
            if item.status == .readyToPlay, item.duration.isNumeric,
               item.currentTime() >= item.duration - CMTime(value: 1, timescale: 10) {
                break
            }
        }
        finish()
    }

    private func showStill() async {
        still = true
        try? await Task.sleep(for: .seconds(1.5))
        finish()
    }

    private func finish() {
        guard !finished else { return }
        finished = true
        player?.pause()
        onFinish()
    }
}

private struct IntroSkipStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.system(size: 14, weight: .semibold))
            .foregroundStyle(Color(red: 0xF6 / 255, green: 0xF3 / 255, blue: 0xEC / 255))
            .padding(.horizontal, 16)
            .frame(minHeight: 44)
            .background(Capsule().fill(Color.black.opacity(configuration.isPressed ? 0.75 : 0.5)))
            .overlay(Capsule().strokeBorder(Color.white.opacity(0.35)))
            .contentShape(Capsule())
    }
}

#if os(iOS)
private struct IntroPlayerView: UIViewRepresentable {
    let player: AVPlayer

    func makeUIView(context: Context) -> PlayerView {
        let view = PlayerView()
        view.backgroundColor = .clear
        view.playerLayer.videoGravity = .resizeAspect
        view.playerLayer.player = player
        return view
    }

    func updateUIView(_ view: PlayerView, context: Context) {}

    final class PlayerView: UIView {
        override static var layerClass: AnyClass { AVPlayerLayer.self }
        var playerLayer: AVPlayerLayer { layer as! AVPlayerLayer }
    }
}
#else
private struct IntroPlayerView: NSViewRepresentable {
    let player: AVPlayer

    func makeNSView(context: Context) -> AVPlayerView {
        let view = AVPlayerView()
        view.controlsStyle = .none
        view.videoGravity = .resizeAspect
        view.allowsPictureInPicturePlayback = false
        view.player = player
        return view
    }

    func updateNSView(_ view: AVPlayerView, context: Context) {}
}
#endif
